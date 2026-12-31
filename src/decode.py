#!/usr/bin/env python3
"""Dispatch to a trusted KPA5 program. Never execute unverified archive code."""
import sys
from pathlib import Path

NAMES = {
    b'KPA5': ('model.py','engine.cpp'),
    b'K5MC': ('micro.py','micro.c'),
    b'K5RT': ('repeat.py',),
    b'K5LP': ('page.py',),
}

def programs(path):
    with path.open('rb') as f:
        code=f.read(4)
    if code not in NAMES:
        raise ValueError('not a KPA5 archive')
    return NAMES[code]

if __name__=='__main__':
    import os
    if len(sys.argv)!=3:sys.exit('python3 decode.py ARCHIVE NEW_OUTPUT')
    decoder=Path(__file__).resolve().parent/programs(Path(sys.argv[1]))[0]
    os.execv(sys.executable,[sys.executable,'-I','-S',str(decoder),*sys.argv[1:]])
