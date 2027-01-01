#!/usr/bin/env python3
"""Learn a prefix tree from UTF-8 and encode a self-contained KPA5 archive."""
import argparse,bisect,json,tempfile,zlib
from pathlib import Path
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
os.environ['MKL_NUM_THREADS']='1'
os.environ['OMP_NUM_THREADS']='1'
import numpy as np
from model import HERE,need,put,sha,core,H

def make_tree(counts,order):
    """Alphabetic Shannon-Fano with capacity constraints, ordered by the learned permutation."""
    sequence=np.array(order,dtype=np.int32)
    sums=[0]+np.cumsum(counts[sequence]).tolist()
    depths=bytearray()
    def visit(l,r,d):
        if r-l==1:
            depths.append(d);return
        cap=1<<(15-d)
        x=(sums[r]+sums[l]+1)//2
        k=bisect.bisect_left(sums,x,l+1,r)
        if sums[k]+sums[k-1]>2*x:k-=1
        k=max(l+1,r-cap,min(k,r-1,l+cap))
        visit(l,k,d+1);visit(k,r,d+1)
    visit(0,len(order),0)
    return sequence,bytes(depths)

def codebook(ids,counts,kind):
    rank=np.argsort(-counts,kind='stable')
    if kind=='context':
        from grouping import order_by_neighbors
        rank=order_by_neighbors(ids,counts,rank)
    if kind in ('wide','left','right','semantic','balanced'):
        from features import optimize
        rank=optimize(ids,counts,rank,kind)
    seq,depths=make_tree(counts,rank)
    if kind=='canonical':
        # Reorder leaves canonically by length then code point.
        idx=sorted(range(len(seq)),key=lambda j:(depths[j],seq[j]))
        seq,depths=seq[idx],bytes(depths[j] for j in idx)
    return seq,depths

import subprocess,struct
def learn(tmp,text,limit,rounds,rule,cut):
    data=text.encode('utf-32le')
    n=len(data)//4
    need(n<=64000000,'input code point cap')
    if not limit:return np.frombuffer(data,dtype='<u4'),[]
    exe=tmp/'learn'
    subprocess.run(['g++','-std=c++17','-O3',str(HERE/'learn.cpp'),'-o',str(exe)],check=True)
    with (tmp/'points').open('w+b') as f:
        f.write(data);f.seek(0);del data
        body=subprocess.run([str(exe),*map(str,(n,limit,rounds,rule,cut))],stdin=f,stdout=subprocess.PIPE,check=True).stdout
    g=struct.unpack_from('<I',body)[0];rules=[]
    def label(i):return chr(i) if i<0x110000 else rules[i-0x110000]
    for a,b in struct.iter_unpack('<II',body[4:4+8*g]):rules.append(label(a)+label(b))
    return np.frombuffer(body,offset=4+8*g,dtype='<u4'),rules

def compress(src,dst,limit,rounds,rule,cut,tree,rare):
    need(not dst.exists(),'output exists')
    need(src.stat().st_size<=192<<20,'source too large')
    raw=src.read_bytes();size=len(raw);digest=sha(raw)
    try:
        text=raw.decode('utf8');enc=0
    except UnicodeDecodeError:
        text=raw.decode('gb18030');enc=1
        need(text.encode('gb18030')==raw,'lossy character mapping')
    del raw
    with tempfile.TemporaryDirectory() as td:u,rules=learn(Path(td),text,limit,rounds,rule,cut)
    del text
    n=len(u)
    counts=np.zeros(max(2,int(u.max(initial=0))+1),np.int64)
    for off in range(0,n,1<<22):
        counts+=np.bincount(u[off:off+(1<<22)],minlength=len(counts))
    # All rare individual code points share a leaf. The decoder consumes
    # their exact scalar values in encounter order, including non-BMP values.
    marker=0x110000+len(rules)
    literals=''
    if rare and n:
        mask=(u<0x110000)&(counts[u]<=rare)
        if np.any(mask):
            literals=u[mask].tobytes().decode('utf-32le')
            u=u.copy()
            counts[np.unique(u[mask])]=0
            u[mask]=marker
            counts=np.pad(counts,(0,marker+1-len(counts)))
            counts[marker]=int(mask.sum())
            del mask
    alphabet=np.flatnonzero(counts)
    if not n:alphabet=np.array([0,1])
    elif len(alphabet)==1:alphabet=np.array(sorted([int(alphabet[0]),int(alphabet[0]==0)]))
    need(len(alphabet)<=65536,'too many distinct words')
    lut=np.zeros(len(counts),dtype=np.uint16)
    lut[alphabet]=np.arange(len(alphabet))
    ids=lut[u];del u
    seq,depths=codebook(ids,counts[alphabet],tree)
    labels=[chr(i) if i<0x110000 else '一' if i==marker else rules[i-0x110000] for i in alphabet[seq]]
    special=int(np.argmax(alphabet[seq]==marker)) if literals else len(labels)
    points=''.join(s[-1] for s in labels).encode('utf-32le')
    codes=bytes((len(s)-1)*16+d-1 for s,d in zip(labels,depths))
    meta=struct.pack('<II',len(labels),special)+codes+(''.join(labels)+literals).encode('utf-16le')
    lut[seq]=np.arange(len(seq))
    stream=lut[ids].tobytes();del ids
    mode=7
    with tempfile.TemporaryDirectory() as t:
        data=core(Path(t),'e',mode,n,depths,points,stream)
    py,cpp,book=[zlib.compress(b,9) for b in ((HERE/'model.py').read_bytes(),(HERE/'engine.cpp').read_bytes(),meta)]
    parts=dict(header=H.size,python_z=len(py),cpp_z=len(cpp),dictionary_z=len(book),payload=len(data))
    body=py+cpp+book+data
    archive=H.pack(b'KPA5',mode,enc,size,n,len(py),len(cpp),len(book),len(data),digest,sha(body))+body
    need(len(archive)<=256<<20,'archive too large')
    put(dst,archive)
    return dict(mode=mode,tree=tree,rare=rare,literals=len(literals),original_bytes=size,tokens=n,alphabet=len(seq),sha256=digest.hex(),
                encoding=['utf-8','gb18030'][enc],phrases=sum(len(s)>1 for s in labels),limit=limit,rounds=rounds,rule=rule,cut=cut,
                archive_sha256=sha(archive).hex(),compressed_bytes=len(archive),parts=parts)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('input',type=Path);p.add_argument('output',type=Path)
    p.add_argument('--limit',type=int,default=None)
    p.add_argument('--rounds',type=int,choices=range(1,5),default=None)
    p.add_argument('--rule',type=int,choices=range(5),default=0)
    p.add_argument('--cut',type=int,default=10)
    p.add_argument('--tree',choices=('context','wide','left','right','balanced','semantic','rank','canonical'),default='left')
    p.add_argument('--rare',type=int,choices=range(4),default=1)
    a=p.parse_args()
    if a.limit is None:a.limit=min(4500,a.input.stat().st_size//5600)
    if a.rounds is None:a.rounds=2 if a.limit>=4000 else 1
    need(0<=a.limit<=16000 and a.cut>=2,'settings')
    print(json.dumps(compress(a.input,a.output,a.limit,a.rounds,a.rule,a.cut,a.tree,a.rare)))
