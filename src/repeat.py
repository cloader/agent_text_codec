import struct,sys,hashlib,zlib
from pathlib import Path
a,b=map(Path,sys.argv[1:])
if a.stat().st_size>10<<20:raise ValueError()
r=a.read_bytes()
m,p,h,i,j,w,s,d,n=struct.unpack_from('<4sH32sIIIqqI',r)
k=70+p
if m!=b'K5RT' or r[70:k]!=zlib.compress(Path(__file__).read_bytes(),9) or not 3<=n<=65536 or not 1<=w<=18:raise ValueError()
v=r[k:];t=v[i:i+j]
if i+j>len(v) or len(v)+n*w+(n-2)*j>8388608:raise ValueError()
x=v[:i]+t.join(str(s+d*l).zfill(w).encode() for l in range(n))+v[i+j:]
if hashlib.sha256(x).digest()!=h:raise ValueError()
with b.open('xb') as f:f.write(x)
