#!/usr/bin/env python3
"""KPA2: codepoint-gap dictionary, reversible whitespace tokens, adaptive PPM arithmetic coding."""
import argparse,array,hashlib,io,json,re,struct,subprocess,sys,tempfile,time,zlib,shutil
from pathlib import Path
import decode2 as decoder
HERE=Path(__file__).resolve().parent
HEADER=struct.Struct(">4sQ32sQHBBIIIQ")
MAX=64*1024*1024
CANDIDATES=[(3,0),(2,0),(4,0),(3,1),(2,1),(4,1),(3,2)]
def digest(b):return hashlib.sha256(b).digest()
def zdec(b,limit):
    d=zlib.decompressobj();r=d.decompress(b,limit+1)
    if len(r)>limit or not d.eof or d.unused_data:raise ValueError("invalid zlib envelope")
    return r
def varint(x):
    if x<0:raise ValueError("negative gap")
    out=bytearray()
    while x>=128:out.append((x&127)|128);x>>=7
    out.append(x);return out
def vint(data,off):
    n=0
    for shift in range(0,35,7):
        if off>=len(data):raise ValueError("truncated dictionary")
        c=data[off];off+=1;n|=(c&127)<<shift
        if c<128:return n,off
    raise ValueError("invalid varint")
def dictpack(words,encoding):
    single=[w for w in words if len(w)==1]
    multi=[w for w in words if len(w)>1]
    d=bytearray([0 if encoding=="utf-8" else 1]);d+=varint(len(single));last=-1
    for w in single:
        c=ord(w);d+=varint(c-last-1);last=c
    for w in multi:
        b=w.encode(encoding);d+=varint(len(b));d+=b
    return zlib.compress(d,9)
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
def tokenize(data):
    for enc in ("utf-8","gb18030"):
        try:
            s=data.decode(enc)
            if s.encode(enc)==data:break
        except UnicodeError:pass
    else:raise ValueError("not exact UTF-8 or GB18030")
    tokens=re.findall(r"[ \r\n]+|[^ \r\n]",s)
    tokens=[q[i:i+16000] for q in tokens for i in range(0,len(q),16000)]
    words=sorted(set(tokens),key=lambda w:(len(w)!=1,w))
    if not 1<=len(words)<=65535:raise ValueError("alphabet out of range")
    ix={w:i for i,w in enumerate(words)}
    ids=array.array("H",(ix[w] for w in tokens))
    if sys.byteorder!="little":ids.byteswap()
    dz=dictpack(words,enc)
    assert dictunpack(zdec(dz,4*MAX),len(words))==[w.encode(enc) for w in words]
    return ids.tobytes(),len(ids),len(words),dz
def compile_at(tmp):
    compiler=shutil.which("g++") or shutil.which("clang++")
    if not compiler:raise RuntimeError("C++17 compiler required")
    exe=tmp/("ppm2.exe" if sys.platform=="win32" else "ppm2")
    subprocess.run([compiler,"-std=c++17","-O3","-DNDEBUG",str(HERE/"ppm2.cpp"),"-o",str(exe)],check=True,timeout=120)
    return exe
def run(exe,mode,src,out,a,o,n,v):
    subprocess.run([str(exe),mode,str(src),str(out),str(a),str(o),str(n),str(v)],check=True,timeout=900)
def pack(data,n,a,o,v,dz,payload):
    py=zlib.compress((HERE/"decode2.py").read_bytes(),9);cpp=zlib.compress((HERE/"decode2.cpp").read_bytes(),9)
    return HEADER.pack(b"KPA2",len(data),digest(data),n,a,o,v,len(py),len(cpp),len(dz),len(payload))+py+cpp+dz+payload
unpack=decoder.unpack
restore=decoder.restore
def compress(data,exe,tmp,candidates,dec_exe=None):
    if not 1<=len(data)<=MAX:raise ValueError("input size")
    ids,n,a,dz=tokenize(data)
    i=tmp/"tokens.bin";out=tmp/"payload.bin";i.write_bytes(ids)
    results=[];best=None
    for o,v in candidates:
        t=time.perf_counter()
        run(exe,"e",i,out,a,o,n,v)
        arc=pack(data,n,a,o,v,dz,out.read_bytes())
        # Every candidate independently decodes to identical original bytes.
        if restore(arc,dec_exe or exe,tmp)!=data:raise ValueError("roundtrip mismatch")
        results.append(dict(order=o,variant=v,bytes=len(arc),seconds=round(time.perf_counter()-t,4),dictionary_bytes=len(dz)))
        print(json.dumps(results[-1]),flush=True)
        if best is None or len(arc)<len(best):best=arc
    return best,results
def main():
    p=argparse.ArgumentParser(description=__doc__);sp=p.add_subparsers(dest="cmd",required=True)
    for cmd in ("compress","decompress","inspect"):
        a=sp.add_parser(cmd);a.add_argument("input",type=Path)
        if cmd!="inspect":a.add_argument("output",type=Path)
        if cmd=="compress":
            a.add_argument("--order",type=int,choices=range(5),default=3)
            a.add_argument("--variant",type=int,choices=range(3),default=1)
            a.add_argument("--search",action="store_true")
    a=p.parse_args()
    if a.input.stat().st_size>2*MAX:raise ValueError("input too large")
    data=a.input.read_bytes()
    if a.cmd=="inspect":
        size,sha,n,al,o,v,d,pl,parts=unpack(data)
        print(json.dumps(dict(source_bytes=size,sha256=sha.hex(),tokens=n,alphabet=al,order=o,variant=v,archive_bytes=len(data),parts_bytes=parts),indent=2));return
    if a.output.exists():raise FileExistsError("output path already exists")
    with tempfile.TemporaryDirectory(prefix="kpa2-") as t:
        tmp=Path(t);exe=compile_at(tmp)
        if a.cmd=="compress":
            out,results=compress(data,exe,tmp,CANDIDATES if a.search else [(a.order,a.variant)],decoder.compile_at(tmp))
            a.output.write_bytes(out);print(f"{len(data)} -> {len(out)} B; verified")
        else:
            out=restore(data,decoder.compile_at(tmp),tmp);a.output.write_bytes(out);print(f"{len(out)} bytes SHA-256 verified")
if __name__=="__main__":
    try:main()
    except (ValueError,RuntimeError,OSError,subprocess.SubprocessError,zlib.error) as e:sys.exit(str(e))
