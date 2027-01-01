"""KOLM v1 framing and a restricted reader for our own synthesized programs.
The outer reader checks the exact generated sources before executing any code.
Only the code field and the payload, with Python's stdlib and G++, reconstruct data.
"""
from __future__ import annotations
import hashlib,os,sys,re,struct,lzma,subprocess,tempfile,json
from pathlib import Path
HERE=Path(__file__).resolve().parent
HEADER=struct.Struct('<4sBBQ32sI')
LZ=[dict(id=lzma.FILTER_LZMA1,dict_size=524288,lc=1,lp=1,pb=1)]
FLAGS='-std=c++17 -O3 -fwrapv -mavx2 -mbmi -mbmi2 -mlzcnt -mpopcnt -march=native -mprefer-vector-width=512'
MAX=192<<20
def need(ok,why):
    if not ok:raise ValueError(why)
def digest(path):
    with Path(path).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def hashbytes(b):return hashlib.sha256(b).digest()
def squash(x):return lzma.compress(x,format=lzma.FORMAT_RAW,filters=LZ)
def unpack(x,cap):
    q=lzma.LZMADecompressor(lzma.FORMAT_RAW,filters=LZ)
    y=q.decompress(x,max_length=cap+1)
    need(q.eof and not q.unused_data and len(y)<=cap,'invalid compressed data')
    return y
def atomic(path,data):
    path=Path(path)
    need(not os.path.lexists(path),'new output required')
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:
        tmp=Path(f.name)
        try:
            f.write(data);f.close();os.link(tmp,path)
        finally:tmp.unlink(missing_ok=True)
def write_json(path,obj):
    atomic(path,(json.dumps(obj,ensure_ascii=False,indent=2)+'\n').encode())
def manifest(path):
    return json.loads(Path(path).read_text())

# The emitted program is intentionally ordinary Python text. It takes only STDIN.
# It compiles the archived C++ decoder without consulting this repository.
PRE=r'''import lzma,sys,subprocess as s,struct as h,array,re
r=sys.stdin.buffer.read
def z(k):
 return lzma.decompress(r(k),lzma.FORMAT_RAW,filters=[dict(id=lzma.FILTER_LZMA1,dict_size=524288,lc=1,lp=1,pb=1)])
s.run("g++ @FLAGS@ -x c++ - -o k".split(),input=z(C),check=True)
'''
UNORDER=r'''p=r(J)
n=h.unpack_from('<I',p)[0]
a=list(range(n));o=[];u=4
for l in range(0,n,64):
 g=range(n-l,max(0,n-l-64),-1)
 e=1
 for i in g:e*=i
 v=((e-1).bit_length()+7)//8
 b=int.from_bytes(p[u:u+v],'little');u+=v
 for i in g:
  b,t=divmod(b,i)
  o.append(a[t]);a[t]=a[i-1]
'''
BOOK=r'''b=z(L)
m,j,c=h.unpack_from('<IIB',b)
w=b[9:9+m];a=b[9+m:].decode(('utf-16le','gb18030')[c])
T=[];i=0
for v in w:
 t=i+(v>>4)+1;T.append(a[i:t]);i=t
R=iter(a[i:])
d=b[:4]+bytes((v&15)+1 for v in w)+''.join(s[-1] for s in T).encode('utf-32le')
if j<m:T[j]=None
'''
ENDING=r'''a=s.check_output(['./k',str(N)],input=d+r())
y=bytearray()
for i in range(0,len(a),524288):
 t=array.array('H',a[i:i+524288])
 y.extend(''.join(v or next(R) for v in map(T.__getitem__,t)).encode('@ENC@'))
'''
REARRANGE=r'''a=[0]*n;i=0
for t,v in enumerate(re.finditer(rb'\n{4,}',y)):
 a[o[t]]=memoryview(y)[i:v.end()];i=v.end()
y=b''.join(a)
'''
REVERSE=r'''for i in range(len(a),0,-524288):
 t=array.array('H',a[max(0,i-524288):i]);t.reverse()'''
FIXED=r'''p='\r\n'
y=p.join(p.join(x[i:i+W] for i in range(0,len(x),W)) if len(x)>W and next(Q) else x for x in y.decode('@ENC@').split(p)).encode('@ENC@')
'''
VARIABLE=r'''p='\r\n';b=[]
for x in y.decode('@ENC@').split(p):
 i=0
 if len(x)>W:
  while (k:=next(Q)):
   b.append(x[i:i+k]);i+=k
 b.append(x[i:])
y=p.join(b).encode('@ENC@')
'''
REF_HEAD=r'''sz=h.unpack('<I',r(4))[0];J-=4+sz
references=z(sz)
'''
REF_TAIL=r'''sep=('\n','。')[references[0]]
it=iter(y.decode('@ENC@').split(sep));o=[]
for a,t,l,v in h.iter_unpack('<IIHH',references[1:]):
 for i in range(a):o.append(next(it))
 x=o[-t];o.append(x[:l]+next(it)+x[len(x)-v:] if l+v else x)
o.extend(it);y=sep.join(o).encode('@ENC@')
'''
def program(params):
    *model,m,n,enc,cpp,perm,dictionary,roles=params
    line='S,M,N,E,C,J,L,H='+','.join(map(str,[model,m,n,enc,cpp,perm,dictionary,roles]))+'\n'
    code=PRE.replace('@FLAGS@',FLAGS)
    fmt=model[-1]&48;order=model[-1]&7
    if model[-1]&64:code+=REF_HEAD
    if fmt:code+="Q=iter(z(J));W=next(Q)\n"
    elif order:
        method=(order-1)%3
        if method==0:code+=UNORDER
        elif method==1:code+="o=array.array('I',z(J));n=len(o)\n"
        else:code+="o=array.array('I',z(J));n=len(o)\nfor i in range(1,n):o[i]=(o[i]+o[i-1])&4294967295\n"
    if model[7]>>10:
        code+=BOOK.replace('if j<m:T[j]=None',"F=b''.join(h.pack('<I',ord(a[0])<<4|len(a)-1)for a in T)\nif j<m:T[j]=None")
    else:code+=BOOK
    if roles:code+='d+=z(H)\n'
    if model[7]>>10:code+='d+=F\n'
    ending=ENDING
    if model[-1]&8:
        ending=ending[:ending.index('for i in range(')]+REVERSE+ending[ending.index('\n y.extend'):]
    if fmt:ending+=FIXED if fmt==16 else VARIABLE
    code+=ending.replace('@ENC@',('utf8','gb18030')[enc])
    if order:code+=REARRANGE.replace('{4,}','{2,}' if order>3 else '{4,}')
    if model[-1]&64:code+=REF_TAIL.replace('@ENC@',('utf8','gb18030')[enc])
    return (line+code+'sys.stdout.buffer.write(y)\n').encode('utf8')
def csv_parts(code,cpp,perm,d,roles,data):
    return dict(header=HEADER.size,python=len(code),native_lzma=cpp,permutation=perm,
                dictionary=d,role_table=roles,payload=data)
def pack(meta,model,source,book,roles,stream):
    code=squash(source)
    j=meta['permutation_bytes']
    params=[*model.values(),meta['order_mode'],meta['alphabet'],meta['tokens'],meta['encoding'],len(code),j,len(book)-j,len(roles)]
    py=program(params)
    header=HEADER.pack(b'KOLM',1,0,meta['bytes'],bytes.fromhex(meta['sha256']),len(py))
    parts=csv_parts(py,len(code),j,len(book)-j,len(roles),len(stream))
    result=b''.join([header,py,code,book,roles,stream])
    need(sum(parts.values())==len(result),'accounting')
    return result,parts

def book_check(data,m):
    n,j,k=struct.unpack_from('<IIB',data)
    need(n==m and j<=m and k<=1 and len(data)>=m+9,'dictionary header')
    codes=data[9:9+m]
    offset=0
    for b in codes:
        span=32768>>(b&15)
        need(not offset%span,'invalid prefix tree')
        offset+=span
    need(offset==65536,'incomplete prefix tree')
    text=data[9+m:].decode(('utf-16le','gb18030')[k])
    length=sum((b>>4)+1 for b in codes)
    need(length<=len(text) and (j<m or length==len(text)),'dictionary body')
def perm_check(p,scheme):
    need(0<=scheme<128,'mode')
    if scheme&64:
        need(len(p)>=4,'short references')
        q=struct.unpack_from('<I',p)[0]
        need(0<q<=6<<20 and len(p)>=4+q,'reference stream')
        refs=unpack(p[4:4+q],16<<20)
        need(len(refs)>=13 and refs[0]<=1 and len(refs)%12==1,'reference table')
        anchor=0
        for gap,d,l,r in struct.iter_unpack('<IIHH',refs[1:]):
            anchor+=gap
            need(1<=d<=anchor<=2500000,'reference before start')
            anchor+=1
        p=p[4+q:];scheme-=64
    need(len(p)<=1<<20,'layout too large')
    if scheme in (16,24,32,40):
        spec=unpack(p,16<<20)
        need(1<=len(spec) and 12<=spec[0]<=240,'layout width')
        if scheme<32:need(max(spec[1:],default=0)<2,'invalid wrap flags')
        else:need(all(i==0 or i>=spec[0] for i in spec[1:]),'invalid wrap intervals')
        return
    if scheme&8:scheme-=8
    need(scheme in range(7) and bool(p)==bool(scheme),'bad order mode')
    if not p:return
    if (scheme-1)%3:
        import array
        o=array.array('I',unpack(p,390000*4))
        if (scheme-1)%3==2:
            for i in range(1,len(o)):o[i]=(o[i]+o[i-1])&4294967295
        need(2<=len(o)<=390000 and sorted(o)==list(range(len(o))),'bad order table')
        return
    n=struct.unpack_from('<I',p)[0]
    need(2<=n<=390000,'invalid document count')
    pos=4
    for i in range(0,n,64):
        den=1
        for a in range(n-i,max(0,n-i-64),-1):den*=a
        width=((den-1).bit_length()+7)//8
        need(int.from_bytes(p[pos:pos+width],'little')<den,'invalid permutation')
        pos+=width
    need(pos==len(p),'invalid permutation length')

def open_checked(arc):
    from forge import Model,core
    arc=Path(arc)
    need(HEADER.size+10<=arc.stat().st_size<=256<<20,'archive size')
    with arc.open('rb') as f:
        magic,ver,flags,size,h,p=HEADER.unpack(f.read(HEADER.size))
        need((magic,ver,flags)==(b'KOLM',1,0) and 400000<size<=MAX and 20<p<8192,'unsupported KOLM header')
        py=f.read(p);body=f.read()
    line=py.partition(b'\n')[0]
    need(len(line)<260 and re.fullmatch(rb'S,M,N,E,C,J,L,H=\[[0-9, ]+\](?:,[0-9]{1,9}){7}',line),'unrecognized decoder')
    params=[int(t) for t in re.findall(rb'\d+',line)]
    *params0,m,n,enc,c,j,d,r=params
    need(len(params0)==9,'model id')
    model=Model(*params0[:-1])
    need(2<=m<=65536 and n<=64000000 and n<=size<=64*n and enc in (0,1),'bad parameters')
    need(0<c<65536 and 0<=j<=8<<20 and 0<d<64<<20 and 0<=r<1<<18 and
         4<=len(body)-c-j-d-r and bool(r)==model.uses_roles(),'bad segments')
    need(py==program(params),'Python program not registered')
    source=unpack(body[:c],65536)
    need(source==core(model,m,decoder=True).encode(),'native program not registered')
    perm_check(body[c:c+j],params0[-1])
    book_check(unpack(body[c+j:c+j+d],64<<20),m)
    if r:
        v=unpack(body[c+j+d:c+j+d+r],m)
        need(len(v)==m and max(v)<64,'bad lexical classes')
    parts=csv_parts(py,c,j,d,r,len(body)-c-j-d-r)
    need(sum(parts.values())==arc.stat().st_size,'size mismatch')
    info=dict(original_bytes=size,sha256=h.hex(),compressed_bytes=arc.stat().st_size,
              model=model.label(),alphabet=m,tokens=n,order=params0[-1],encoding=enc,parts=parts)
    return info,py,body
def restore(arc,dst,guard=False):
    dst=Path(dst).absolute()
    need(not os.path.lexists(dst),'new output required')
    info,code,payload=open_checked(arc)
    with tempfile.TemporaryDirectory() as d:
        work=Path(d)
        entry=work/'restore.py'
        entry.write_bytes(code)
        cmd=[sys.executable,'-I','-S']
        if guard:cmd.append(str(HERE/'guard.py'))
        cmd.append(str(entry))
        with tempfile.NamedTemporaryFile(dir=dst.parent,delete=False) as out:
            tmp=Path(out.name)
            try:
                subprocess.run(cmd,input=payload,cwd=work,stdout=out,check=True,timeout=7200)
                out.close()
                need(tmp.stat().st_size==info['original_bytes'] and digest(tmp)==info['sha256'],'output mismatch')
                os.link(tmp,dst)
            finally:tmp.unlink(missing_ok=True)
    return info
