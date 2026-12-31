#!/usr/bin/env python3
"""Independent small-text decoder. Compiles only the matching trusted local C file."""
import array,hashlib,sys,subprocess,struct,tempfile,zlib
from pathlib import Path
R=Path(__file__).resolve().parent
H=struct.Struct('<4sBBIIIIII32s32s')
def test(ok):
    if not ok:raise ValueError('invalid archive')
def sha(x):return hashlib.sha256(x).digest()
def core(op,n,m,order,data):
    test(sys.byteorder=='little')
    with tempfile.TemporaryDirectory() as td:
        exe=Path(td)/'small'
        subprocess.run(['gcc','-O2','-std=c11',R/'micro.c','-o',exe],check=True)
        return subprocess.check_output([exe,op,str(n),str(m),str(order)],input=data)
def restore(src,dst):
    test(src.stat().st_size<=12<<20 and not dst.exists())
    b=src.read_bytes()
    magic,o,e,size,n,p,c,d,k,h,v=H.unpack_from(b)
    b=b[H.size:]
    test(magic==b'K5MC' and e<=1 and 0<o<=8 and n<=1500000 and n<=size<=n*4)
    test(p+c+d+k==len(b) and sha(b)==v)
    def get(n,cap):
        nonlocal b
        z=zlib.decompressobj()
        s=z.decompress(b[:n],cap+1)
        test(z.eof and not z.unused_data and len(s)<=cap)
        b=b[n:];return s
    for name,length in [('micro.py',p),('micro.c',c)]:
        test(get(length,65536)==(R/name).read_bytes())
    table=get(d,262148)
    t=table[1:].decode('gb18030' if table[0] else 'utf-16le')
    ids=core('d',n,len(t),o,b)
    test(len(ids)==n*2)
    raw=''.join(map(t.__getitem__,array.array('H',ids)))[::-1].encode(('utf8','gb18030')[e])
    test(len(raw)==size and sha(raw)==h)
    with dst.open('xb') as f:f.write(raw)
if __name__=='__main__':restore(*map(Path,sys.argv[1:]))
