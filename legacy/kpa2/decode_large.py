#!/usr/bin/env python3
"""Independent streaming decoder for KPB2: shared decoder source, bounded UTF-8 blocks."""
import hashlib,os,struct,sys,tempfile,zlib
from pathlib import Path
import decode2 as d
H=struct.Struct(">4sQ32sIIII")
LEN=struct.Struct(">Q")
ROOT=Path(__file__).resolve().parent
def exact(f,n):
    b=f.read(n)
    if len(b)!=n:raise ValueError("truncated KPB2")
    return b
def unpack_header(f):
    magic,n,sha,count,nw,np,nc=H.unpack(exact(f,H.size))
    if magic!=b"KPB2" or n<1 or not 1<=count<=1000000 or max(nw,np,nc)>65536:raise ValueError("container header")
    w=exact(f,nw);py=exact(f,np);cpp=exact(f,nc)
    for blob,p in ((w,Path(__file__)),(py,ROOT/"decode2.py"),(cpp,ROOT/"decode2.cpp")):
        if d.zdec(blob,65536)!=p.read_bytes():raise ValueError("embedded source differs from trusted local decoder")
    return n,sha,count,py,cpp
def restore_large(src,out):
    if out.exists():raise FileExistsError("output exists")
    total=0;h=hashlib.sha256()
    with tempfile.TemporaryDirectory(prefix="kpb2-") as td:
        tmp=Path(td);exe=d.compile_at(tmp)
        with src.open("rb") as f,tempfile.NamedTemporaryFile(dir=out.parent,prefix=".kpb2-restore-",delete=False) as g:
            temp=Path(g.name)
            try:
                n,sha,count,py,cpp=unpack_header(f)
                for j in range(count):
                    length=LEN.unpack(exact(f,LEN.size))[0]
                    if length<d.HEADER.size or length>2*d.MAX:raise ValueError("block length")
                    blob=exact(f,length)
                    fields=d.HEADER.unpack_from(blob)
                    if fields[7]!=len(py) or fields[8]!=len(cpp):raise ValueError("block program size")
                    full=blob[:d.HEADER.size]+py+cpp+blob[d.HEADER.size:]
                    data=d.restore(full,exe,tmp);g.write(data);h.update(data);total+=len(data)
                    if total>n:raise ValueError("output length")
                    print("decode block",j+1,count,total,flush=True)
                if f.read(1) or total!=n or h.digest()!=sha:raise ValueError("global SHA-256 mismatch")
                g.flush();os.fsync(g.fileno());g.close()
                if out.exists():raise FileExistsError("output exists")
                os.link(temp,out);temp.unlink()
            except BaseException:
                temp.unlink(missing_ok=True);raise
    return h.hexdigest()
if __name__=="__main__":
    if len(sys.argv)!=3:sys.exit("decode_large.py archive output")
    print("SHA-256 verified",restore_large(Path(sys.argv[1]),Path(sys.argv[2])))
