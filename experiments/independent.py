#!/usr/bin/env python3
"""Replay an already trusted packet from a pinned digest.
Only the standard-library KOLM header reader, the embedded source and the
payload are used. No format-specific decoder, machine-learning flags, vocabulary
or model search code is imported. Use kpa_file.py for normal validation.
"""
from __future__ import annotations
import hashlib,tempfile,sys,struct,shutil,subprocess,os,json,resource,time,platform
from pathlib import Path
HEADER=struct.Struct('<4sBBQ32sI')
HERE=Path(__file__).resolve().parent
def require(cond,msg):
    if not cond:raise ValueError(msg)
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def independent(src,archive_pin,original_pin,dst,offline=True):
    src=Path(src);dst=Path(dst).absolute()
    require(not os.path.lexists(dst),'new destination required')
    with src.open('rb') as f:
        require(hashlib.file_digest(f,'sha256').hexdigest()==archive_pin,'untrusted packet')
        f.seek(0)
        magic,version,flags,size,raw_hash,m=HEADER.unpack(f.read(HEADER.size))
        require((magic,version,flags)==(b'KOLM',1,0) and raw_hash.hex()==original_pin,'header not pinned')
        require(400000<size<=192*1024*1024 and 0<m<8192,'out of study range')
        code=f.read(m)
        require(len(code)==m,'short program')
        code.decode('utf8')
        # The payload starts at the next byte exactly. Copy it to an otherwise
        # empty working directory to avoid passing the outer file to the child.
        with tempfile.TemporaryDirectory() as temp, tempfile.NamedTemporaryFile(dir=dst.parent,delete=False) as out:
            name=Path(out.name)
            try:
                root=Path(temp);program=root/'run.py'
                program.write_bytes(code)
                cmd=[sys.executable,'-I','-S']
                if offline:
                    shutil.copyfile(HERE.parent/'src'/'guard.py',root/'guard.py')
                    cmd.append('guard.py')
                cmd.append('run.py')
                with tempfile.TemporaryFile(dir=root) as body:
                    shutil.copyfileobj(f,body,1024*1024);body.seek(0)
                    start=time.monotonic()
                    child=subprocess.Popen(cmd,cwd=root,env=dict(PATH='/usr/bin:/bin',LANG='C.UTF-8',HOME=str(root),TMPDIR=str(root)),
                                           stdin=body,stdout=out,start_new_session=True)
                    _,status,usage=os.wait4(child.pid,0)
                    child.returncode=os.waitstatus_to_exitcode(status)
                    seconds=time.monotonic()-start
                    require(child.returncode==0,'standalone replay failed')
                out.close()
                require(name.stat().st_size==size and sha(name)==original_pin,'output verification failed')
                os.link(name,dst)
            finally:name.unlink(missing_ok=True)
    return dict(archive_sha256=archive_pin,sha256=original_pin,original_bytes=size,verified=True,offline=offline,
        seconds=round(seconds,4),cpu_s=round(usage.ru_utime+usage.ru_stime,4),rss_kib=usage.ru_maxrss)
def main():
    import argparse,filecmp
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--book',help='public title, e.g. 西游记')
    p.add_argument('--without-filter',action='store_true',help='omit Linux seccomp only when using trusted local files')
    p.add_argument('--index',type=Path,default=HERE/'kpa9.json',help='trusted archive and output pins')
    p.add_argument('--jobs',type=int,default=1)
    p.add_argument('--sources',type=Path,help='compare against original files in this directory')
    args=p.parse_args()
    require(1<=args.jobs<=16,'jobs out of range')
    base=HERE.parent/'samples'
    source=(args.sources or base).resolve()
    records=json.loads(args.index.read_text())
    rows=[r for r in records if not args.book or r.get('dataset')==args.book]
    require(rows,'unknown title')
    def one(item):
        file=item['file']
        require(Path(file).name==file and Path(item['archive']).name==item['archive'],'filename')
        packet=(base/item.get('archive_dir','archives')/item['archive']).resolve()
        require(packet.is_relative_to(base),'archive outside pinned directory')
        with tempfile.TemporaryDirectory() as d:
            restored=Path(d)/'original'
            report=independent(packet,item['archive_sha256'],item['sha256'],restored,not args.without_filter)
            require(filecmp.cmp(restored,source/file,shallow=False),'wrong restored bytes')
            return report['verified']
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        checks=list(pool.map(one,rows))
    require(all(checks),'invalid result')
    print('Independently verified',len(rows),'files.')
if __name__=='__main__':main()
