#!/usr/bin/env python3
"""Repeat baselines on one file. Each archive is decoded and checked before removal."""
from pathlib import Path
import argparse,hashlib,subprocess,time,sys,tempfile,json,bz2,io,gzip,lzma,zipfile,os
from trial import sha,ROOT
LEG=ROOT.parent/'kpa2'
STD=['ZIP-9','gzip-9','bzip2-9','zstd-19','xz-6','xz-9']
def call(cmd,**kw):
    return subprocess.run(cmd,check=True,**kw)
def pair(src,arc,out,method,order,variant,big):
    if method in STD and not big:
        name='data' if src.name in ('journey_to_the_west_pg23962.txt','custom_demo.txt') else src.name
        def enc():
            d=src.read_bytes()
            if method=='ZIP-9':
                with zipfile.ZipFile(arc,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:z.writestr(name,d)
                return
            if method=='gzip-9':b=gzip.compress(d,compresslevel=9,mtime=0)
            elif method=='bzip2-9':b=bz2.compress(d,compresslevel=9)
            elif method=='zstd-19':b=call(['zstd','-19','-q','-T1','-c'],input=d,stdout=subprocess.PIPE).stdout
            else:b=lzma.compress(d,preset=int(method[-1]))
            arc.write_bytes(b)
        def dec():
            if method=='ZIP-9':
                with zipfile.ZipFile(arc) as z:b=z.read(name)
            elif method=='gzip-9':b=gzip.decompress(arc.read_bytes())
            elif method=='bzip2-9':b=bz2.decompress(arc.read_bytes())
            elif method=='zstd-19':b=call(['zstd','-q','-d','-c',arc],stdout=subprocess.PIPE).stdout
            else:b=lzma.decompress(arc.read_bytes())
            out.write_bytes(b)
        return enc,dec
    py=[sys.executable,'-B']
    def save(cmd,p):
        with p.open('wb') as f:call(cmd,stdout=f)
    if method=='ZIP-9':
        return lambda:call(['zip','-9','-q','-j',arc,src]),lambda:save(['unzip','-p',arc,src.name],out)
    if method in STD:
        base,level=method.split('-')
        flags={'gzip':['-n'],'xz':['-T1'],'zstd':['-q','-T1']}.get(base,[])
        return lambda:save([base,'-'+level,*flags,'-c',src],arc),lambda:save([base,'-d','-c',arc],out)
    if method=='KPB2':
        e=py+[LEG/'compress_large.py',src,arc]
        d=py+[LEG/'decode_large.py',arc,out]
    elif method=='KPA1':
        e=py+[ROOT.parent/'kpa1'/'agent_codec.py','compress',src,arc]
        d=py+[ROOT.parent/'kpa1'/'agent_codec.py','decompress',arc,out]
    else:
        e=py+[LEG/'codec2.py','compress',src,arc,'--order',str(order),'--variant',str(variant)]
        d=py+[LEG/'decode2.py',arc,out]
    return lambda:call(e,stdout=subprocess.DEVNULL),lambda:call(d,stdout=subprocess.DEVNULL)
def one(src,method):
    n=src.stat().st_size;h=sha(src);big=n>64<<20
    if big and method in ['KPA1','KPA2']:raise ValueError('64 MiB limit')
    tests=[(None,None)]
    if method=='KPA2':
        tests=[(3,0),(3,1),(4,1),(2,1)]
    results=[]
    for order,variant in tests:
        with tempfile.TemporaryDirectory() as t:
            arc=Path(t)/('a.zip' if method=='ZIP-9' else 'a')
            out=Path(t)/'out'
            enc,dec=pair(src,arc,out,method,order,variant,big)
            start=time.monotonic();enc();middle=time.monotonic();dec();end=time.monotonic()
            if out.stat().st_size!=n or sha(out)!=h:raise ValueError('restore mismatch')
            results.append(dict(algorithm=method,file=src.name,sha256=h,original_bytes=n,
                compressed_bytes=arc.stat().st_size,encode_seconds=round(middle-start,4),decode_seconds=round(end-middle,4),
                verified=True,order=order,variant=variant))
    return min(results,key=lambda r:r['compressed_bytes'])
if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('paths',type=Path,nargs='+')
    ap.add_argument('--methods',nargs='+',choices=STD+['KPA1','KPA2','KPB2'],default=STD)
    a=ap.parse_args()
    for p in a.paths:
        for m in a.methods:print(json.dumps(one(p,m)),flush=True)

