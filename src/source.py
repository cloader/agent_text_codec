#!/usr/bin/env python3
"""Analyze one long source, learn units and construct a code tree. No decoder uses these modules."""
import bisect,tempfile
from pathlib import Path
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
os.environ['MKL_NUM_THREADS']='1'
os.environ['OMP_NUM_THREADS']='1'
import numpy as np
from framing import HERE,need,atomic,hashbytes,squash,write_json,digest,manifest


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

def pack_order(order):
    n=len(order)
    at=list(range(n));ids=at[:]
    out=bytearray(struct.pack('<I',n))
    for start in range(0,n,64):
        value,bases=0,1
        for i in range(start,min(n,start+64)):
            code=order[i]
            r=at[code]
            size=n-i
            assert 0<=r<size and ids[r]==code
            value+=int(r)*bases
            bases*=size
            ids[r]=ids[size-1];at[ids[r]]=r
        out.extend(value.to_bytes(((bases-1).bit_length()+7)//8,'little'))
    return bytes(out)

def arrange(tmp,ids,alphabet,size,literals,layout):
    """Infer document boundaries from long LF runs and save a reversible permutation."""
    if not layout or size<4<<20 or len(ids)<4 or alphabet[ids[0]]==10 or alphabet[ids[-1]]!=10:
        return ids,b'',literals,0
    at=np.searchsorted(alphabet,10)
    lf=np.flatnonzero(ids==at)
    if len(lf)<512:return ids,b'',literals,0
    # Only complete documents are movable. Every delimiter stays with its preceding document.
    k=1 if layout in (2,4) else 3
    ends=lf[k:][(lf[k:]-lf[:-k]==k)&np.r_[lf[k+1:]-lf[k:-1]!=1,True]]+1
    n=len(ends)
    if not 128<=n<=(390000 if k==1 else 65535) or ends[-1]!=len(ids) or n*4500<=size:return ids,b'',literals,0
    del lf
    starts=np.r_[0,ends[:-1]]
    for stem in ('graph','walk'):
        subprocess.run(['g++','-std=c++17','-O3',HERE/(stem+'.cpp'),'-o',tmp/stem],check=True)
    with tempfile.TemporaryFile() as f,tempfile.TemporaryFile() as g:
        f.write(struct.pack('<I',n))
        f.write((ends-starts).astype('<u4').tobytes())
        f.write(ids);f.seek(0)
        args=['15','60','-28'] if layout>=3 else []
        subprocess.run([tmp/'graph',*args],stdin=f,stdout=g,check=True)
        g.seek(0)
        walk=['.982','.62','96','1.42'] if layout>=3 else ['.974','1','100','1.6']
        order=np.frombuffer(subprocess.check_output([tmp/'walk',*walk],stdin=g),dtype='<u4')
    need(len(order)==n and np.all(np.sort(order)==np.arange(n)),'permutation')
    result=np.concatenate([ids[starts[i]:ends[i]] for i in order])
    # Literal escapes must follow the same permutation as their marker tokens.
    if literals:
        positions=np.flatnonzero(ids==len(alphabet)-1)
        need(len(positions)==len(literals),'literal count')
        boundaries=np.searchsorted(positions,np.r_[0,ends])
        literals=''.join(literals[boundaries[j]:boundaries[j+1]] for j in order)
    normal=pack_order(order)
    simple=squash(order.astype('<u4').tobytes())
    delta=squash(np.diff(np.r_[np.uint32(0),order]).astype('<u4').tobytes())
    # Include the costs of the three different reconstruction routines.
    _,kind,permutation=min((len(normal)+283,0,normal),(len(simple),1,simple),(len(delta)+57,2,delta))
    return result,permutation,literals,(1 if k==3 else 4)+kind


# Candidate segmentation and tree designs. Limits and symbols are learned afresh.
def plan(size,variant):
    from layout import REFS
    for prefix in REFS:
        if variant.startswith(prefix):
            suffix=variant[len(prefix):] or 'native'
            need(not suffix.startswith(tuple(REFS)),'nested references')
            cfg=plan(size,suffix)
            need(not cfg.get('refs'),'nested references')
            return {**cfg,'refs':prefix}
    if variant.startswith('reverse'):
        suffix=variant[7:] or 'native'
        need(not suffix.startswith('reverse'),'nested order')
        return {**plan(size,suffix),'reverse':True}
    from layout import MODE
    for prefix in MODE:
        if variant.startswith(prefix):
            suffix=variant[len(prefix):] or 'native'
            need(not suffix.startswith(('reverse',*MODE)),'nested layout')
            return {**plan(size,suffix),'wrap':prefix,'layout':0}
    patterns=('space','indent','quotes','talk','dynasty','technical','style')
    for mode,prefix in enumerate(patterns,1):
        if variant.startswith(prefix):
            suffix=variant[len(prefix):] or 'native'
            need(not suffix.startswith(('reverse',*MODE,*patterns)),'nested control grammar')
            cfg=plan(size,suffix)
            cfg['rule']+=16*mode+(256 if cfg['layout'] else 0)
            return cfg
    big=size>=32<<20
    count=min(8500,size//2600) if big else min(4500,size//5600)
    count=max(32,count)
    layout=1 if big else 0
    base=dict(limit=count,rounds=2 if big else 1,rule=3 if big else 0,cut=10,
              tree='left',rare=2,layout=layout)
    if variant=='native':return base
    options={
        'speaker':dict(limit=count,rounds=2,rule=9,tree='left',cut=10),
        'narrative':dict(limit=min(6000,int(count*1.3)),rounds=2,rule=10,tree='wide',cut=9),
        'spare':dict(limit=count//2,rounds=1,rare=1,tree='balanced',rule=0),
        'action':dict(limit=min(11500,int(count*1.65)),rule=8,rounds=2,tree='wide',cut=9),
        'speech':dict(limit=min(8000,int(count*2.5)),rule=5,rounds=2,tree='semantic',cut=10),
        'dense':dict(limit=min(14500,count*3),rounds=3 if big else 2,rule=2,cut=12),
        'units':dict(limit=min(14500,int(count*1.9)),rounds=3 if big else 2,rule=6,cut=12),
        'topic':dict(layout=3,rule=7,tree='semantic',cut=12),
        'graph':dict(layout=3),
        'columns':dict(layout=2),
        'nearby':dict(layout=4),
        'chronicle':dict(limit=min(7500,count*2),rule=8,rounds=2,tree='semantic',rare=1,cut=7),
        'heads':dict(layout=2,rule=7,tree='wide',rare=2,cut=12),
        'plain':dict(layout=0),
        'context':dict(tree='semantic'),
        'bigram':dict(limit=int(count*.8),rule=1,rare=2,tree='wide')}
    if variant not in options:
        from induction import Landmarks
        if variant in Landmarks:return {**base,'induction':variant}
        raise ValueError('unknown tokenizer')
    return {**base,**options[variant]}

def prepare(src,directory,variant):
    """Commit the cache only after all derived files are present and checked."""
    src=Path(src);directory=Path(directory)
    directory.mkdir(exist_ok=True,parents=True)
    size=src.stat().st_size
    cfg=plan(size,variant)
    need(400000<size<=192<<20,'only complete texts longer than 400000 bytes are eligible')
    if (directory/'meta.json').exists():
        meta=manifest(directory/'meta.json')
        need(meta['sha256']==digest(src) and meta['recipe']==variant and meta['options']==cfg,'stale cache')
        for name,h in meta['cache'].items():need(digest(directory/name)==h,'cache content changed')
        return meta
    raw=src.read_bytes();sha=hashbytes(raw).hex()
    try:text=raw.decode('utf8');enc=0
    except UnicodeDecodeError:
        text=raw.decode('gb18030');enc=1
        need(text.encode('gb18030')==raw,'source cannot roundtrip')
    del raw
    fmt=b'';scheme=0;refs=b''
    if cfg.get('refs'):
        from layout import reuse
        text,refs=reuse(text,cfg['refs'])
    if cfg.get('wrap'):
        from layout import fit
        text,fmt,scheme=fit(text,cfg['wrap'])
    with tempfile.TemporaryDirectory() as td:
        u,rules=learn(Path(td),text,cfg['limit'],cfg['rounds'],cfg['rule'],cfg['cut'])
    del text
    n=len(u)
    counts=np.zeros(max(2,int(u.max(initial=0))+1),np.int64)
    for off in range(0,n,1<<22):
        counts+=np.bincount(u[off:off+(1<<22)],minlength=len(counts))
    marker=0x110000+len(rules)
    literals=''
    rare=cfg['rare']
    if rare:
        mask0=counts<=rare
        mask0[0x110000:]=False
        mask=mask0[u]
        if np.any(mask):
            literals=u[mask].tobytes().decode('utf-32le')
            u=u.copy()
            counts[np.unique(u[mask])]=0
            u[mask]=marker
            counts=np.pad(counts,(0,marker+1-len(counts)))
            counts[marker]=int(mask.sum())
        del mask0,mask
    alphabet=np.flatnonzero(counts)
    need(2<=len(alphabet)<=65536,'unsupported alphabet')
    lut=np.zeros(len(counts),dtype=np.uint16)
    lut[alphabet]=np.arange(len(alphabet))
    ids=lut[u];del u
    with tempfile.TemporaryDirectory() as t:
        ids,order,literals,perm=arrange(Path(t),ids,alphabet,size,literals,cfg['layout'])
    if scheme:
        need(not order and not perm,'two order streams')
        order,perm=fmt,scheme
    if cfg.get('reverse'):
        # Move whole tokens rather than reversing the contents of learned words.
        # The final decoder reverses token order before expanding the literal escapes.
        ids=ids[::-1].copy();perm+=8
    if refs:
        order=refs+order;perm+=64
    from tree import make
    seed=codebook(ids,counts[alphabet],cfg['tree'])
    names0=[chr(k) if k<0x110000 else '一' if k==marker else rules[k-0x110000] for k in alphabet]
    if 'induction' in cfg:
        import induction
        seq,depths=induction.make(ids,counts[alphabet],seed,names0,cfg['induction'])
    else:seq,depths=make(ids,counts[alphabet],'joint',seed)
    labels=[names0[k] for k in seq]
    special=int(np.argmax(alphabet[seq]==marker)) if literals else len(labels)
    points=''.join(s[-1] for s in labels).encode('utf-32le')
    need(all(1<=len(w)<=16 for w in labels),'oversize phrase')
    codes=bytes((len(s)-1)*16+d-1 for s,d in zip(labels,depths))
    names=''.join(labels)+literals
    options=[]
    for kind,encname in enumerate(('utf-16le','gb18030')):
        body=names.encode(encname)
        if body.decode(encname)==names:
            options.append(squash(struct.pack('<IIB',len(labels),special,kind)+codes+body))
    book=order+min(options,key=len)
    lut[seq]=np.arange(len(seq))
    ids=lut[ids]
    need(len(ids)==n and len(depths)==len(labels),'invalid representation')
    # These files are for encoder search only. Nothing in this cache is required at decode time.
    files=['book','head','tokens']
    with tempfile.TemporaryDirectory(dir=directory) as stage:
        work=Path(stage)
        (work/'book').write_bytes(book)
        (work/'head').write_bytes(struct.pack('<I',len(depths))+depths+points)
        ids.astype('<u2',copy=False).tofile(work/'tokens')
        info=dict(recipe=variant,options=cfg,sha256=sha,bytes=size,tokens=n,alphabet=len(labels),
                  permutation_bytes=len(order),order_mode=perm,encoding=enc,phrases=len(rules),
                  cache={f:digest(work/f) for f in files})
        for f in files:(work/f).replace(directory/f)
        write_json(directory/'meta.json',info)
    return info
