#!/usr/bin/env python3
"""KPA per-file research codec. No network, model weights or external dictionary."""
import argparse,json
from pathlib import Path
from framing import open_checked,restore,need,unpack,write_json,atomic,digest
def main():
    p=argparse.ArgumentParser(description=__doc__)
    action=p.add_subparsers(dest='command',required=True)
    for name in ('inspect','decompress','compress','pilot','analyze','extract'):
        sub=action.add_parser(name)
        sub.add_argument('input',type=Path)
        if name in ('compress','decompress','extract'):sub.add_argument('output',type=Path)
        if name=='decompress':sub.add_argument('--offline',action='store_true')
        if name in ('compress','pilot'):
            sub.add_argument('--recipe',default='native')
            sub.add_argument('--model',help='eight numeric fields from a plan, joined by -')
            sub.add_argument('--cache',type=Path,help='a trusted, single-source token directory')
        if name=='pilot':
            sub.add_argument('--count',type=int,required=True)
            sub.add_argument('--offset',type=int,default=0)
            sub.add_argument('--check',action='store_true')
    a=p.parse_args()
    if a.command=='decompress':out=restore(a.input,a.output,a.offline)
    elif a.command in ('inspect','extract'):
        out,py,body=open_checked(a.input)
        out['archive_sha256']=digest(a.input)
        if a.command=='extract':
            a.output.mkdir()
            n=out['parts']['native_lzma']
            atomic(a.output/'program.py',py)
            atomic(a.output/'payload.bin',body)
            atomic(a.output/'native.cpp',unpack(body[:n],65536))
            write_json(a.output/'metadata.json',out)
    elif a.command=='analyze':
        from roles import inspect_text
        out=inspect_text(a.input)
    else:
        from forge import Model
        from encoder import encode
        if a.model:model=Model.parse(a.model)
        else:model=Model(1,192,4,1) if a.input.stat().st_size>=32<<20 else Model(0,256,8,0)
        if a.command=='compress':out=encode(a.input,a.output,a.recipe,model,a.cache)
        else:out=encode(a.input,a.input,a.recipe,model,a.cache,(a.offset,a.count),a.check)
    print(json.dumps(out,ensure_ascii=False),flush=True)
if __name__=='__main__':main()
