#!/usr/bin/env python3
"""Offline verification in isolated working directories with recovered decoders."""
from measure import *
sys.path.insert(0,str(ROOT/'src'))
from recover import extract
import argparse

def one(job):
    src,meta=job
    a=folder/(src.stem+'.kpa5')
    r=receipts[src.name]
    check(meta['sha256']==r['sha256'] and r['verified'],'receipt/input mismatch')
    if not args.allow_new:
        check(sha(a)==r['archive_sha256'] and a.stat().st_size==r['compressed_bytes']==sum(r['parts'].values()),'archive accounting')
    with tempfile.TemporaryDirectory() as d:
        t=Path(d)
        local=t/'input.kpa5'
        shutil.copyfile(a,local)
        entry=extract(local,t/'src')
        _,dt,rss=run([sys.executable,'-I','-S',entry,local,t/'out'],cwd=t)
        verify(src,t/'out',r['sha256'])
        print('PASS',src.name,a.stat().st_size,dt,rss,flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--archives',type=Path,default=ROOT/'samples/archives/kpa5')
    p.add_argument('--source',type=Path,default=ROOT/'samples')
    p.add_argument('--jobs',type=int,default=1)
    p.add_argument('--allow-new',action='store_true',help='test a different archive of the same raw file')
    args=p.parse_args()
    folder=args.archives.resolve()
    receipts={r['file']:r for r in json.loads((ROOT/'experiments/kpa5.json').read_text())}
    jobs=list(cases(args.source))
    check(len(jobs)==len(receipts)>0,'missing entries')
    batch(jobs,one,args.jobs)
