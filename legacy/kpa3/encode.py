#!/usr/bin/env python3
"""Learn a prefix tree from UTF-8 or reversible GB18030 and encode a self-contained KPA3 archive."""
import argparse,bisect,json,tempfile,zlib
from pathlib import Path
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
os.environ['MKL_NUM_THREADS']='1'
os.environ['OMP_NUM_THREADS']='1'
import numpy as np
from decode import HERE,need,put,sha,core,H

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
    seq,depths=make_tree(counts,rank)
    if kind=='canonical':
        # Reorder leaves canonically by length then code point.
        idx=sorted(range(len(seq)),key=lambda j:(depths[j],seq[j]))
        seq,depths=seq[idx],bytes(depths[j] for j in idx)
    return seq,depths

def compress(src,dst,mode,kind):
    need(not dst.exists(),'output exists')
    need(src.stat().st_size<=192<<20,'source too large')
    raw=src.read_bytes();size=len(raw);digest=sha(raw)
    try:
        text=raw.decode('utf-8')
        encoding,magic,decoder='utf-8',b'KPA3','decode.py'
    except UnicodeDecodeError:
        encoding,magic,decoder='gb18030',b'KPG3','decode_gb.py'
        text=raw.decode(encoding)
        need(text.encode(encoding)==raw,'input does not round-trip through GB18030')
    u=np.frombuffer(text.encode('utf-32le'),dtype='<u4');del raw,text
    n=len(u);need(n<=64000000,'too many code points')
    counts=np.bincount(u,minlength=2)
    alphabet=np.flatnonzero(counts)
    if not n:alphabet=np.array([0,1])
    elif len(alphabet)==1:alphabet=np.array(sorted([int(alphabet[0]),int(alphabet[0]==0)]))
    need(len(alphabet)<=65536,'too many distinct code points')
    lookup=np.zeros(len(counts),dtype=np.uint16)
    lookup[alphabet]=np.arange(len(alphabet))
    ids=lookup[u];del u
    seq,depths=codebook(ids,counts[alphabet],kind)
    codepoints=alphabet[seq].astype('<u4').tobytes()
    lookup[seq]=np.arange(len(seq))
    stream=lookup[ids].tobytes();del ids
    with tempfile.TemporaryDirectory() as t:
        data=core(Path(t),'e',mode,n,depths,codepoints,stream)
    py,cpp,book=[zlib.compress(b,9) for b in ((HERE/decoder).read_bytes(),(HERE/'engine.cpp').read_bytes(),codepoints+depths)]
    parts=dict(header=H.size,python_z=len(py),cpp_z=len(cpp),dictionary_z=len(book),payload=len(data))
    body=py+cpp+book+data
    archive=H.pack(magic,mode,size,n,len(py),len(cpp),len(book),len(data),digest,sha(body))+body
    need(len(archive)<=256<<20,'archive too large')
    put(dst,archive)
    return dict(mode=mode,tree=kind,encoding=encoding,original_bytes=size,tokens=n,alphabet=len(seq),sha256=digest.hex(),
                archive_sha256=sha(archive).hex(),compressed_bytes=len(archive),parts=parts)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('input',type=Path);p.add_argument('output',type=Path)
    p.add_argument('--mode',type=int,choices=range(8),default=7)
    p.add_argument('--tree',choices=('canonical','rank','context'),default='context')
    a=p.parse_args()
    print(json.dumps(compress(a.input,a.output,a.mode,a.tree)))

