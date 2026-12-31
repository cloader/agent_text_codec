#!/usr/bin/env python3
"""Verify the released sample archives offline."""
from pathlib import Path
import argparse,hashlib,json,tempfile,subprocess,sys,filecmp
from trial import ROOT,sha
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('--source',type=Path,default=ROOT.parents[1]/'samples')
p.add_argument('--archives',type=Path,default=ROOT.parents[1]/'samples/archives/kpa4')
p.add_argument('--exact',action='store_true',help='require identical archive bytes as well')
p.add_argument('--recover',action='store_true',help='reconstruct both decoder files from each archive')
a=p.parse_args()
for row in json.loads((ROOT.parents[1]/'experiments/kpa4.json').read_text()):
    src=a.source/row['file'];arc=a.archives/(src.stem+'.kpa4')
    if sha(src)!=row['sha256']:raise ValueError('source mismatch')
    if a.exact and sha(arc)!=row['archive_sha256']:raise ValueError('archive mismatch')
    with tempfile.TemporaryDirectory() as t:
        t=Path(t);out=t/'restored.txt'
        decoder=ROOT/'decode.py'
        if a.recover:
            name=subprocess.check_output([sys.executable,'-B',ROOT/'recover.py',arc,t/'src']).decode().strip()
            decoder=t/'src'/name
        flags=['-I','-S'] if a.recover else ['-B']
        subprocess.run([sys.executable,*flags,decoder,arc,out],check=True,stdout=subprocess.DEVNULL)
        if sha(out)!=row['sha256'] or not filecmp.cmp(src,out,shallow=False):raise ValueError('decode mismatch')
        print(src.name,sha(out),'PASS',flush=True)
