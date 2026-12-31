#!/usr/bin/env python3
"""Measure three actual 7-Zip settings, one complete file per archive."""
import argparse
from measure import *
profiles={'ultra':['-mx=9'],
          'maxfb':['-mx=9','-m0=LZMA2:d=128m:fb=273:mf=bt4:mc=1000'],
          'ppmd':['-mx=9','-m0=PPMd:o=16:mem=1024m']}
def benchmark(job):
    (src,r),label=job
    name=src.stem+'.'+label
    arc=dest/(name+'.7z')
    check(not arc.exists(),'archive exists')
    opts=['-t7z',*profiles[label],'-mmt=1']
    _,et,em=run([exe,'a',*opts,arc,src.name],cwd=src.parent)
    with tempfile.TemporaryDirectory() as t:
        _,dt,dm=run([exe,'x',arc,'-o'+t,'-y','-mmt=1'])
        verify(src,Path(t)/src.name,r['sha256'])
    details=subprocess.check_output([exe,'l','-slt',arc]).decode().splitlines()
    receipt(dest,name,dict(file=src.name,original_bytes=r['bytes'],sha256=r['sha256'],algorithm='7z-'+label,
                compressed_bytes=arc.stat().st_size,archive_sha256=sha(arc),verified=True,encode_seconds=et,decode_seconds=dt,
                encode_rss_kib=em,decode_rss_kib=dm,version=version,options=opts,method=[s for s in details if s.startswith('Method = ')],binary_sha256=sha(exe)))
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('input',type=Path);p.add_argument('output',type=Path)
    p.add_argument('--exe',type=Path,default=shutil.which('7zz'))
    p.add_argument('--jobs',type=int,default=1)
    p.add_argument('--profiles',nargs='+',choices=profiles,default=list(profiles))
    a=p.parse_args()
    if not a.exe:sys.exit('7zz not found. Supply --exe /path/to/7zz')
    exe=a.exe.resolve();dest=a.output.resolve();dest.mkdir(parents=True,exist_ok=True)
    version=subprocess.check_output([exe,'i']).decode().strip().splitlines()[0]
    inputs=list(cases(a.input))
    batch([(s,k) for k in a.profiles for s in inputs],benchmark,a.jobs)

