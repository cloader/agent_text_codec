#!/usr/bin/env python3
"""Agent-authored character/phrase tokenizer and PPM arithmetic archive (KPA1).
Python standard library + local C++17 compiler. NumPy only for optional phrase mining.
No LLM/network in either encode or decode after synthesis."""
from pathlib import Path
import argparse,array,collections,hashlib,io,json,os,re,shutil,struct,subprocess,sys,tempfile,zlib,time
HERE=Path(__file__).resolve().parent
HEAD=struct.Struct(">4sQ32sQHBBIIIQ")
MAX=64*1024*1024
def hash_bytes(b):return hashlib.sha256(b).digest()
def zdec(p,limit):
    d=zlib.decompressobj();b=d.decompress(p,limit+1)
    if len(b)>limit or not d.eof or d.unused_data:raise ValueError("invalid bounded zlib stream")
    return b
def pack(data,n,a,o,ue,dictz,payload):
    py=zlib.compress(Path(__file__).read_bytes(),9)
    cpp=zlib.compress((HERE/("ppm_ue.cpp" if ue else "ppm.cpp")).read_bytes(),9)
    return HEAD.pack(b"KPA1",len(data),hash_bytes(data),n,a,o,int(ue),len(py),len(cpp),len(dictz),len(payload))+py+cpp+dictz+payload
def unpack(arc):
    if len(arc)<HEAD.size:raise ValueError("short archive")
    magic,size,sha,n,a,o,ue,np,nc,nd,nr=HEAD.unpack_from(arc)
    if magic!=b"KPA1" or size>MAX or not 1<=n<=size or not 1<=a<=65535 or not 0<=o<=4 or ue not in (0,1):raise ValueError("invalid metadata")
    if np>65536 or nc>65536 or nd>4*1024*1024 or nr>MAX*2 or HEAD.size+np+nc+nd+nr!=len(arc):raise ValueError("invalid archive lengths")
    off=HEAD.size;py=zdec(arc[off:off+np],65536);off+=np
    cpp=zdec(arc[off:off+nc],65536);off+=nc
    dic=zdec(arc[off:off+nd],4*1024*1024);off+=nd
    if py!=Path(__file__).read_bytes() or cpp!=(HERE/("ppm_ue.cpp" if ue else "ppm.cpp")).read_bytes():
        raise ValueError("embedded program differs from trusted local version; inspect manually, never auto-execute")
    d=[];i=0
    for _ in range(a):
        if i+2>len(dic):raise ValueError("truncated dictionary")
        m=struct.unpack_from("<H",dic,i)[0];i+=2
        if not 1<=m<=len(dic)-i:raise ValueError("invalid dictionary")
        d.append(dic[i:i+m]);i+=m
    if i!=len(dic):raise ValueError("extra dictionary bytes")
    return size,sha,n,a,o,ue,d,arc[off:],{"header":HEAD.size,"python_z":np,"cpp_z":nc,"dictionary_z":nd,"payload":nr}
def run_ppm(mode,payload,a,o,n,ue):
    compiler=shutil.which("g++") or shutil.which("clang++")
    if not compiler:raise RuntimeError("C++17 compiler g++ or clang++ not found")
    with tempfile.TemporaryDirectory(prefix="kpa-") as tmp:
        p=Path(tmp);src=HERE/("ppm_ue.cpp" if ue else "ppm.cpp")
        exe=p/("ppm.exe" if os.name=="nt" else "ppm")
        subprocess.run([compiler,"-std=c++17","-O3","-DNDEBUG",str(src),"-o",str(exe)],check=True,timeout=120)
        (p/"in").write_bytes(payload)
        subprocess.run([str(exe),mode,str(p/"in"),str(p/"out"),str(a),str(o),str(n)],check=True,timeout=900)
        if (p/"out").stat().st_size>2*MAX:raise ValueError("coder output too large")
        return (p/"out").read_bytes()
def restore(arc):
    size,sha,n,a,o,ue,d,payload,parts=unpack(arc)
    words=run_ppm("d",payload,a,o,n,ue)
    if len(words)!=2*n:raise ValueError("token count mismatch")
    ids=array.array("H");ids.frombytes(words)
    if sys.byteorder!="little":ids.byteswap()
    out=io.BytesIO()
    for x in ids:
        if x>=len(d) or out.tell()+len(d[x])>size:raise ValueError("invalid decoded token")
        out.write(d[x])
    result=out.getvalue()
    if len(result)!=size or hash_bytes(result)!=sha:raise ValueError("SHA-256 mismatch")
    return result,parts
def to_bytes(xs):
    z=array.array("H",xs)
    if sys.byteorder!="little":z.byteswap()
    return z.tobytes()
def phrases(ids,dictionary,count):
    import numpy as np
    if len(ids)<4:return ids,dictionary
    a=np.asarray(ids,dtype=np.uint64)
    # 16-bit packed context keys, at most four tokens per candidate.
    mask=65535;choices=[]
    for n in (2,3,4):
        k=a[:len(a)-n+1].copy()
        for j in range(1,n):k=(k<<16)|a[j:len(a)-n+j+1]
        v,c=np.unique(k,return_counts=True)
        for i in np.argsort(c)[-10000:]:
            if c[i]>=5:choices.append((int(c[i])*(n-1),n,int(v[i])))
    choices.sort(reverse=True);tables={2:{},3:{},4:{}}
    for _,n,key in choices[:min(count,65535-len(dictionary))]:
        symbols=[(key>>(16*(n-1-i)))&mask for i in range(n)]
        word=b"".join(dictionary[x] for x in symbols)
        if len(word)>65535:continue
        tables[n][key]=len(dictionary);dictionary.append(word)
    out=[];i=0
    while i<len(ids):
        key=ids[i];last=None;size=1
        for n in (2,3,4):
            if i+n>len(ids):break
            key=(key<<16)|ids[i+n-1]
            hit=tables[n].get(key)
            if hit is not None:last=hit;size=n
        if last is None:out.append(ids[i]);i+=1
        else:out.append(last);i+=size
    # Renumber only used tokens by frequency.
    counts=collections.Counter(out);order=sorted(counts,key=lambda x:(-counts[x],x))
    index={x:i for i,x in enumerate(order)}
    return [index[x] for x in out],[dictionary[x] for x in order]
def tokenize(data,phrase_count):
    for encoding in ("utf-8","gb18030"):
        try:
            s=data.decode(encoding)
            if s.encode(encoding)==data:break
        except UnicodeError:pass
    else:raise ValueError("only bit-exact UTF-8 or GB18030 text supported")
    tokens=re.findall(r"[ \r\n]+|[^ \r\n]",s)
    # Long runs are split to keep each dictionary entry within uint16 length.
    tokens=[chunk for tok in tokens for chunk in (tok[i:i+16000] for i in range(0,len(tok),16000))]
    counts=collections.Counter(tokens);words=sorted(counts,key=lambda x:(-counts[x],x))
    if len(words)>65535:raise ValueError("alphabet exceeds uint16")
    index={x:i for i,x in enumerate(words)}
    ids=[index[x] for x in tokens];dictionary=[x.encode(encoding) for x in words]
    if phrase_count:ids,dictionary=phrases(ids,dictionary,phrase_count)
    d=b"".join(struct.pack("<H",len(s))+s for s in dictionary)
    return to_bytes(ids),len(ids),len(dictionary),zlib.compress(d,9)
def main():
    p=argparse.ArgumentParser(description=__doc__)
    sp=p.add_subparsers(dest="command",required=True)
    for cmd in ("compress","decompress","inspect"):
        a=sp.add_parser(cmd);a.add_argument("input",type=Path)
        if cmd!="inspect":a.add_argument("output",type=Path)
        if cmd=="compress":
            a.add_argument("--order",type=int,choices=range(5),default=3);a.add_argument("--all-context-updates",action="store_true");a.add_argument("--phrases",type=int,default=0)
    a=p.parse_args()
    if a.input.stat().st_size>2*MAX:raise ValueError("input too large")
    data=a.input.read_bytes()
    if a.command=="inspect":
        size,sha,n,alph,o,ue,d,payload,parts=unpack(data)
        print(json.dumps({"source_bytes":size,"archive_bytes":len(data),"sha256":sha.hex(),"tokens":n,"alphabet":alph,"order":o,"update_exclusion":bool(ue),"parts_bytes":parts},indent=2));return
    if a.output.exists() or a.input.resolve()==a.output.resolve():raise FileExistsError("choose a new output path")
    t=time.monotonic()
    if a.command=="compress":
        if not 1<=len(data)<=MAX or not 0<=a.phrases<=20000:raise ValueError("input or phrase count out of range")
        ids,n,alph,dz=tokenize(data,a.phrases);ue=not a.all_context_updates
        payload=run_ppm("e",ids,alph,a.order,n,ue)
        archive=pack(data,n,alph,a.order,ue,dz,payload)
        # A candidate is accepted only after compilation of trusted decoder and full byte-for-byte validation.
        res,parts=restore(archive)
        if res!=data:raise ValueError("roundtrip mismatch")
        a.output.write_bytes(archive);print(f"{len(data)} -> {len(archive)} B; {len(data)/len(archive):.4f}x; verified; {time.monotonic()-t:.2f}s")
    else:
        res,parts=restore(data);a.output.write_bytes(res);print(f"{len(res)} bytes SHA-256 verified; {time.monotonic()-t:.2f}s")
if __name__=="__main__":
    try:main()
    except (ValueError,RuntimeError,OSError,subprocess.SubprocessError,zlib.error) as e:sys.exit(str(e))
