#!/usr/bin/env python3
"""KPA3 GB18030 decoder. Standalone with engine.cpp, Python stdlib and g++."""
from pathlib import Path
import hashlib,json,os,struct,subprocess,sys,tempfile,zlib,array
HERE=Path(__file__).resolve().parent
H=struct.Struct('<4sBIIIIII32s32s')
def need(ok,reason):
    if not ok:raise ValueError(reason)
def sha(data):return hashlib.sha256(data).digest()
def inflate(blob,limit):
    d=zlib.decompressobj()
    b=d.decompress(blob,limit+1)
    need(len(b)<=limit and d.eof and not d.unused_data,'invalid envelope')
    return b
def put(path,data):
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:
        p=Path(f.name)
        try:
            f.write(data);f.close();os.link(p,path)
        finally:p.unlink(missing_ok=True)
def core(tmp,action,mode,n,depths,points,stream):
    need(sys.byteorder=='little','little-endian required')
    exe=tmp/'engine'
    subprocess.run(['g++','-O3','-std=c++17',str(HERE/'engine.cpp'),'-o',str(exe)],check=True)
    with (tmp/'data').open('w+b') as f:
        f.write(struct.pack('<I',len(depths)));f.write(depths);f.write(points);f.write(stream);f.seek(0)
        return subprocess.run([str(exe),action,str(n),str(mode)],stdin=f,stdout=subprocess.PIPE,check=True).stdout
def restore(src,dst):
    need(not dst.exists(),'output exists')
    need(src.stat().st_size<=256<<20,'archive too large')
    with src.open('rb') as f:
        magic,mode,size,n,p,c,d,k,digest,body=H.unpack(f.read(H.size))
        need(magic==b'KPG3' and mode<=7 and n<=64000000 and n<=size<=min(n*4,192<<20)
             and max(p,c,d)<1<<20 and k>=4 and src.stat().st_size==H.size+p+c+d+k,'header')
        py,cpp,book,stream=[f.read(i) for i in (p,c,d,k)]
    need(sha(py+cpp+book+stream)==body,'body checksum')
    for part,name in ((py,'decode_gb.py'),(cpp,'engine.cpp')):
        need(inflate(part,1<<20)==(HERE/name).read_bytes(),'decoder source mismatch')
    meta=inflate(book,5*65536)
    m=len(meta)//5
    need(2<=m<=65536 and len(meta)==m*5,'alphabet')
    chars=meta[:4*m].decode('utf-32le')
    depths=meta[4*m:]
    with tempfile.TemporaryDirectory() as t:
        ids=core(Path(t),'d',mode,n,depths,meta[:4*m],stream)
        need(len(ids)==2*n,'token count')
        out=bytearray()
        for i in range(0,len(ids),1<<21):
            out.extend(''.join(map(chars.__getitem__,array.array('H',ids[i:i+(1<<21)]))).encode('gb18030'))
    need(len(out)==size and sha(out)==digest,'decoded checksum')
    put(dst,out)
    return dict(bytes=size,sha256=digest.hex(),tokens=n,mode=mode)
if __name__=='__main__':
    if len(sys.argv)!=3:sys.exit('python3 decode_gb.py ARCHIVE OUTPUT')
    print(json.dumps(restore(*map(Path,sys.argv[1:]))))

