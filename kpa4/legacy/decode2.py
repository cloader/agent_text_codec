#!/usr/bin/env python3
"""Standalone trusted KPA2 decoding; no encoder or model dependency."""
import array,hashlib,io,struct,subprocess,sys,tempfile,zlib,shutil
from pathlib import Path
HERE=Path(__file__).resolve().parent
HEADER=struct.Struct(">4sQ32sQHBBIIIQ")
MAX=64*1024*1024
def digest(b):return hashlib.sha256(b).digest()
def zdec(b,limit):
    d=zlib.decompressobj();r=d.decompress(b,limit+1)
    if len(r)>limit or not d.eof or d.unused_data:raise ValueError("invalid zlib envelope")
    return r
def vint(data,off):
    n=0
    for shift in range(0,35,7):
        if off>=len(data):raise ValueError("truncated dictionary")
        c=data[off];off+=1;n|=(c&127)<<shift
        if c<128:return n,off
    raise ValueError("invalid varint")
def dictunpack(d,a):
    if len(d)<2 or d[0] not in (0,1):raise ValueError("invalid dictionary encoding")
    enc=("utf-8","gb18030")[d[0]];n,i=vint(d,1);words=[];last=-1
    if n>a:raise ValueError("dictionary count")
    for _ in range(n):
        gap,i=vint(d,i);last+=gap+1
        words.append(chr(last).encode(enc))
    for _ in range(a-n):
        k,i=vint(d,i)
        if not 1<=k<=len(d)-i:raise ValueError("dictionary entry size")
        words.append(d[i:i+k]);i+=k
    if i!=len(d):raise ValueError("extra dictionary data")
    return words
def compile_at(tmp):
    compiler=shutil.which("g++") or shutil.which("clang++")
    if not compiler:raise RuntimeError("C++17 compiler required")
    exe=tmp/("decode2.exe" if sys.platform=="win32" else "decode2")
    subprocess.run([compiler,"-std=c++17","-O3","-DNDEBUG",str(HERE/"decode2.cpp"),"-o",str(exe)],check=True,timeout=120)
    return exe
def unpack(arc):
    if len(arc)<HEADER.size:raise ValueError("short archive")
    magic,size,sha,n,a,o,v,np,nc,nd,nr=HEADER.unpack_from(arc)
    if magic!=b"KPA2" or not 1<=size<=MAX or not 1<=n<=size or not 1<=a<=65535 or o>4 or v>2:raise ValueError("metadata")
    if np>65536 or nc>65536 or nd>4*1024*1024 or nr>MAX*2 or HEADER.size+np+nc+nd+nr!=len(arc):raise ValueError("archive lengths")
    i=HEADER.size;py=zdec(arc[i:i+np],65536);i+=np
    cpp=zdec(arc[i:i+nc],65536);i+=nc
    if py!=Path(__file__).read_bytes() or cpp!=(HERE/"decode2.cpp").read_bytes():raise ValueError("source differs from trusted decoder")
    words=dictunpack(zdec(arc[i:i+nd],4*1024*1024),a);i+=nd
    return size,sha,n,a,o,v,words,arc[i:],dict(header=HEADER.size,python_z=np,cpp_z=nc,dictionary_z=nd,payload=nr)
def restore(arc,exe,tmp):
    size,sha,n,a,o,v,word,payload,parts=unpack(arc)
    i=tmp/"decode.in";out=tmp/"decode.out";i.write_bytes(payload)
    subprocess.run([str(exe),"d",str(i),str(out),str(a),str(o),str(n),str(v)],check=True,timeout=900)
    if out.stat().st_size!=n*2:raise ValueError("token count")
    ids=array.array("H");ids.frombytes(out.read_bytes())
    if sys.byteorder!="little":ids.byteswap()
    buf=io.BytesIO()
    for x in ids:
        if x>=a or buf.tell()+len(word[x])>size:raise ValueError("invalid symbol")
        buf.write(word[x])
    b=buf.getvalue()
    if len(b)!=size or digest(b)!=sha:raise ValueError("SHA-256 mismatch")
    return b
if __name__=="__main__":
    if len(sys.argv)!=3:sys.exit("decode2.py archive output")
    src,out=map(Path,sys.argv[1:])
    if src.stat().st_size>2*MAX:raise ValueError("archive too large")
    if out.exists():raise FileExistsError("output exists")
    with tempfile.TemporaryDirectory() as t:
        tmp=Path(t);b=restore(src.read_bytes(),compile_at(tmp),tmp)
        with out.open("xb") as f:f.write(b)
    print("SHA-256 verified",len(b))
