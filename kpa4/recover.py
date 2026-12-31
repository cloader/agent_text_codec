#!/usr/bin/env python3
"""Optional source recovery utility. Never executes code. Accepts only this release."""
import hashlib,struct,sys,zlib
from pathlib import Path
known={b'KPA4':('decode.py','9ac6f438c688cbd6263350cec46eaf1e379ea09ed4325080ece35e1455952df3')}
engine=('engine.cpp','1e7a2fc5207a005aa84be2e64213aaa62a404ed36d2675b5063a637f2330cabf')
if len(sys.argv)!=3:sys.exit('python3 recover.py ARCHIVE NEW_DIRECTORY')
src,dst=map(Path,sys.argv[1:])
H=struct.Struct('<4sBBIIIIII32s32s')
with src.open('rb') as f:
    magic,mode,enc,n,t,p,c,*_=H.unpack(f.read(H.size))
    if magic not in known or max(p,c)>65536:raise ValueError('unsupported header')
    out={}
    for (name,target),length in zip((known[magic],engine),(p,c)):
        d=zlib.decompressobj();data=d.decompress(f.read(length),65536)
        if not d.eof or d.unused_data or hashlib.sha256(data).hexdigest()!=target:raise ValueError('untrusted source')
        out[name]=data
dst.mkdir(exist_ok=False)
for name,data in out.items():
    with (dst/name).open('xb') as f:f.write(data)
print(known[magic][0])

