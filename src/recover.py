#!/usr/bin/env python3
"""Extract known decoder sources into a new directory. No compilation or execution."""
import argparse,hashlib,struct,zlib
from pathlib import Path
PIN={
    'model.py':'59f8ecd248c97cd61b90a155abc274ae275bd200a4d92b65656da49227b63744',
    'engine.cpp':'f1a3009dafff73c76e785db11081b904fb26d8a0b2fcc6f107fd7435fca83183',
    'micro.py':'22b4c57d8c73c996d273229a4c8c598f9d254d45f3474a552e68be8d52b5fea7',
    'micro.c':'eddd2e7a13f2500dd57537351e97cb5cba8e6d20efd8ee767807dfec31307b77',
    'page.py':'40a5cd571106e71e4a1ae72de9c61245e48e3e130b8907d58d9f2af6327e266f',
    'repeat.py':'e5ecb471cd93069cc8dd22442fdf5ecbf50519aa67cf5ae309c04cd5213b5301',
}
NAMES={b'KPA5':('model.py','engine.cpp'),b'K5MC':('micro.py','micro.c'),
       b'K5RT':('repeat.py',),b'K5LP':('page.py',)}
def extract(archive,directory):
    files={}
    with archive.open('rb') as f:
        magic=f.read(4)
        if magic not in NAMES:raise ValueError('unknown profile')
        names=NAMES[magic]
        f.seek(0)
        if len(names)==2:
            header=struct.unpack('<4sBBIIIIII32s32s',f.read(94))
            sizes=header[5:7]
        else:
            length=70 if magic==b'K5RT' else 42
            head=f.read(length)
            if len(head)!=length:raise ValueError('short header')
            sizes=[struct.unpack_from('<H',head,4)[0]]
        for n,name in zip(sizes,names):
            if not 0<n<65536:raise ValueError('bad source size')
            d=zlib.decompressobj()
            source=d.decompress(f.read(n),65537)
            if (not d.eof or d.unused_data or len(source)>65536 or
                hashlib.sha256(source).hexdigest()!=PIN[name]):
                raise ValueError('unrecognized source')
            files[name]=source
    directory.mkdir()
    for name,source in files.items():
        with (directory/name).open('xb') as out:out.write(source)
    return directory/names[0]
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('archive',type=Path)
    p.add_argument('new_directory',type=Path)
    args=p.parse_args()
    print(extract(args.archive,args.new_directory))
