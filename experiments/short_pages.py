#!/usr/bin/env python3
"""Compare short, unmodified, character-aligned portions of two public texts."""
from measure import *
import argparse
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('kpa4',type=Path,help='directory containing KPA4 encode.py and decode.py')
p.add_argument('output',type=Path)
a=p.parse_args()
rows=[]
for path,meta in cases(ROOT/'samples'):
    if meta['dataset'] not in ('西游记','呐喊'):continue
    data=path.read_bytes()
    start=len(data)//2
    while data[start]&192==128:start+=1
    for length in (1024,4096,16384,32768):
        end=start+length
        while data[end]&192==128:end-=1
        raw=data[start:end]
        raw.decode()
        with tempfile.TemporaryDirectory() as temp:
            t=Path(temp)
            source=t/'source.txt'
            source.write_bytes(raw)
            for version,folder in [('KPA4',a.kpa4.resolve()),('KPA5',ROOT/'legacy/kpa5')]:
                archive=t/(version+'.archive')
                restored=t/(version+'.out')
                result,c,crss=run([sys.executable,'-B',folder/'encode.py',source,archive])
                r=json.loads(result)
                digest=sha(source)
                check(r['sha256']==digest and archive.stat().st_size==r['compressed_bytes']==sum(r['parts'].values()),'invalid receipt')
                _,d,drss=run([sys.executable,'-I','-S',folder/'decode.py',archive,restored])
                verify(source,restored,digest)
                rows.append(dict(dataset=meta['dataset'],file=path.name,algorithm=version,offset=start,requested=length,
                    original_bytes=len(raw),compressed_bytes=r['compressed_bytes'],parts=r['parts'],sha256=digest,
                    encode_seconds=c,decode_seconds=d,encode_rss_kib=crss,decode_rss_kib=drss,verified=True))
                print(meta['dataset'],version,len(raw),r['compressed_bytes'],flush=True)
with a.output.open('x') as f:json.dump(rows,f,indent=2,ensure_ascii=False)
