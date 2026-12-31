#!/usr/bin/env python3
"""Select the trusted local decoder by archive magic."""
from pathlib import Path
import sys,json
if len(sys.argv)!=3:sys.exit('python3 unpack.py ARCHIVE OUTPUT')
p,q=map(Path,sys.argv[1:])
with p.open('rb') as f:magic=f.read(4)
if magic==b'KPA3':from decode import restore
elif magic==b'KPG3':from decode_gb import restore
else:sys.exit('unknown format')
print(json.dumps(restore(p,q)))

