import sys,bz2,hashlib,zlib,struct
from pathlib import Path
a,b=map(Path,sys.argv[1:])
if a.stat().st_size>100000:raise ValueError()
r=a.read_bytes()
m,n,h,c=struct.unpack_from('<4sH32sI',r)
k=42+n
if m!=b'K5LP' or zlib.crc32(r[k:])!=c or r[42:k]!=zlib.compress(Path(__file__).read_bytes(),9):raise ValueError()
d=bz2.BZ2Decompressor()
x=d.decompress(r[k:],65537)
if len(x)>65536 or not d.eof or d.unused_data or hashlib.sha256(x).digest()!=h:raise ValueError()
with b.open('xb') as f:f.write(x)
