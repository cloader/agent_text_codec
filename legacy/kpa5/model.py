#!/usr/bin/env python3
"""KPA5 release decoder, Python standard library and matching engine.cpp only."""
from pathlib import Path
import hashlib,json,os,struct,subprocess,sys,tempfile,zlib,array
HERE=Path(__file__).resolve().parent
H=struct.Struct('<4sBBIIIIII32s32s')
def need(ok,reason):
    if not ok:raise ValueError(reason)
def sha(data):return hashlib.sha256(data).digest()
def inflate(blob,limit):
    d=zlib.decompressobj()
    b=d.decompress(blob,limit+1)
    need(len(b)<=limit and d.eof and not d.unused_data,'invalid envelope')
    return b
def put(path,data):
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:
        p=Path(f.name)
        try:
            f.write(data);f.close();os.link(p,path)
        finally:p.unlink(missing_ok=True)
def core(tmp,action,mode,n,depths,points,stream):
    need(sys.byteorder=='little','little-endian required')
    exe=tmp/'engine'
    subprocess.run(['g++',*'-O2 -std=c++17 -mavx2 -mbmi -mbmi2 -mlzcnt -mpopcnt -fwrapv'.split(),str(HERE/'engine.cpp'),'-o',str(exe)],check=True)
    with (tmp/'data').open('w+b') as f:
        f.write(struct.pack('<I',len(depths)));f.write(depths);f.write(points);f.write(stream);f.seek(0)
        return subprocess.run([str(exe),action,str(n),str(mode)],stdin=f,stdout=subprocess.PIPE,check=True).stdout
def decode_book(book):
    data=inflate(book,64<<20)
    m,marker=struct.unpack_from('<II',data)
    need(2<=m<=65536 and marker<=m and len(data)>=8+m,'alphabet')
    codes=data[8:8+m]
    depths=bytes((b&15)+1 for b in codes)
    labels=data[8+m:].decode('utf-16le')
    table=[]
    cur=0
    for i,b in enumerate(codes):
        k=(b>>4)+1
        table.append(labels[cur:cur+k])
        cur+=k
    need(cur<=len(labels) and (marker<m or cur==len(labels)),'dictionary')
    points=''.join(s[-1] for s in table).encode('utf-32le')
    if marker<m:table[marker]=None
    return table,depths,points,iter(labels[cur:])
def restore(src,dst):
    need(not dst.exists(),'output exists')
    need(src.stat().st_size<=256<<20,'archive too large')
    with src.open('rb') as f:
        magic,mode,enc,size,n,p,c,d,k,digest,body=H.unpack(f.read(H.size))
        need(magic==b'KPA5' and mode==7 and enc<=1 and n<=64000000 and n<=size<=min(n*64,192<<20)
             and max(p,c)<65536 and d<64<<20 and k>=4 and src.stat().st_size==H.size+p+c+d+k,'header')
        py,cpp,book,stream=[f.read(i) for i in (p,c,d,k)]
    need(sha(py+cpp+book+stream)==body,'body checksum')
    for part,name in ((py,'model.py'),(cpp,'engine.cpp')):
        need(inflate(part,65536)==(HERE/name).read_bytes(),'decoder source mismatch')
    table,depths,points,literals=decode_book(book)
    with tempfile.TemporaryDirectory() as t:
        ids=core(Path(t),'d',mode,n,depths,points,stream)
        need(len(ids)==2*n,'token count')
        out=bytearray()
        encoding=('utf8','gb18030')[enc]
        for i in range(0,len(ids),1<<19):
            seq=array.array('H',ids[i:i+(1<<19)])
            out.extend(''.join(s or next(literals) for s in map(table.__getitem__,seq)).encode(encoding))
            need(len(out)<=size,'overrun')
    need(next(literals,None) is None and len(out)==size and sha(out)==digest,'decoded checksum')
    put(dst,out)
    return dict(bytes=size,sha256=digest.hex(),tokens=n,mode=mode)
if __name__=='__main__':
    if len(sys.argv)!=3:sys.exit('python3 model.py ARCHIVE OUTPUT')
    print(json.dumps(restore(*map(Path,sys.argv[1:]))))
