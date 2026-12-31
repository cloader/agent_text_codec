#!/usr/bin/env python3
"""Run KPA5 in fresh processes, then compare decoded bytes and SHA-256."""
from measure import *
import argparse
V5=ROOT/'src'
sys.path.insert(0,str(V5))
from decode import programs
def encode_one(job):
    src,meta=job
    archive=dest/(src.stem+'.kpa5')
    out,dt,mem=run([sys.executable,'-B',ROOT/'agent_codec.py','compress',src,archive])
    r=json.loads(out)
    check(r['sha256']==meta['sha256'] and r['original_bytes']==src.stat().st_size==meta['bytes'],'wrong input')
    check(r['compressed_bytes']==archive.stat().st_size==sum(r['parts'].values()) and sha(archive)==r['archive_sha256'],'accounting')
    receipt(dest,src.stem+'.encoded',dict(r,file=src.name,encode_seconds=dt,encode_rss_kib=mem))
def decode_one(job):
    src,meta=job
    archive=dest/(src.stem+'.kpa5')
    r=json.loads((dest/(src.stem+'.encoded.json')).read_text())
    check(r['sha256']==meta['sha256'] and r['archive_sha256']==sha(archive),'archive changed')
    with tempfile.TemporaryDirectory() as tmp:
        t=Path(tmp)
        for name in ('decode.py',*programs(archive)):shutil.copyfile(V5/name,t/name)
        _,dt,mem=run([sys.executable,'-I','-S',t/'decode.py',archive,t/'output'],cwd=t)
        verify(src,t/'output',meta['sha256'])
    receipt(dest,src.stem,dict(r,decode_seconds=dt,decode_rss_kib=mem,verified=True))
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('destination',type=Path)
    p.add_argument('--source',type=Path,default=ROOT/'samples')
    p.add_argument('--manifest',type=Path,default=ROOT/'samples/manifest.json')
    p.add_argument('--jobs',type=int,default=1)
    p.add_argument('--stages',nargs='+',choices=['encode','decode'],default=['encode','decode'])
    a=p.parse_args()
    dest=a.destination.resolve();dest.mkdir(parents=True,exist_ok=True)
    jobs=[]
    for r in json.loads(a.manifest.read_text()):
        name=r['file'] if 'file' in r else r['dataset']+'.txt'
        check(Path(name).name==name,'filename')
        src=(a.source/name).resolve()
        check(src.stat().st_size==r['bytes'] and sha(src)==r['sha256'],name)
        jobs.append((src,r))
    for stage in a.stages:
        t=time.monotonic()
        batch(jobs,encode_one if stage=='encode' else decode_one,a.jobs)
        print('batch',stage,round(time.monotonic()-t,4),flush=True)
