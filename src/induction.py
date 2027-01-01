"""Encoder-only induction of a file-specific alphabet for the branch predictor.
All statistics are transmitted indirectly as the leaf order and prefix lengths.
No trajectory, index, vectors or classifier are needed at decode time.
"""
from __future__ import annotations
import numpy as np
from roles import LOOKUP
from tree import cut_tree
# Focus-specific landmarks influence both the nearest boundary and the
# conditioning context. A code point can only trigger its own event.
Landmarks={
    'voices':((1,2,3,14,6),64),
    'verse':((1,2,4,5,6),32),
    'rulers':((3,4,11,12,14),32),
    'cast':((1,3,14),64),
    'gaps':((4,6),64),
    'scoreline':((7,8,15),16),
    'product':((7,9,10),32),
    'section':((1,2,6,10,11),64),
    'paired':((),0),
    'cause':((),0),
    'parallel':((),0),
    'longer':((),0),
    'earlier':((),0),
    'topical':((),0)}
def make(ids,counts,seed,labels,variant):
    events,width=Landmarks[variant]
    m=len(counts)
    rank=np.argsort(-counts,kind='stable')
    pos=np.empty(m,np.int32);pos[rank]=np.arange(m)
    sequence,depths=seed
    spans=1<<(16-np.frombuffer(depths,dtype='u1').astype(np.int32))
    codes=np.zeros(m,np.int32)
    codes[sequence]=np.cumsum(spans)-((spans+1)//2)
    tags=np.array([LOOKUP.get(x[-1],0) for x in labels],np.int32)
    anchor=np.isin(tags,events)
    # The high bits of the first inductive tree are cheap provisional classes.
    # No labels from another file enter this fit.
    def family(bits):return codes>>(16-bits)
    def exact(bits):return np.minimum(pos,(1<<bits)-1)
    R=[]
    def add(w,*spec):R.append((w,tuple(spec)))
    def single(lag,bits,w):add(w,(lag,bits,exact(bits)))
    def group(lag,bits,w):add(w,(lag,bits,family(bits)))
    def joint(dx,a,dy,b,w):add(w,(dx,a,family(a)),(dy,b,family(b)))
    if variant in ('earlier','cause'):
        for t in [(1,9,1.8),(2,8,.94),(-1,7,.65)]:single(*t)
        for t in [(1,8,1.6),(2,7,1.2),(3,7,.74),(-1,7,.70)]:group(*t)
    elif variant in ('longer','topical'):
        for t in [(1,9,1.5),(-1,8,1.2),(2,8,.9),(-2,7,.62)]:single(*t)
        for t in [(1,8,1.3),(-1,7,1.06),(2,7,.92),(-2,7,.6)]:group(*t)
    else:
        for t in [(1,9,1.45),(-1,8,1.22),(2,7,.88),(-2,7,.52)]:single(*t)
        for t in [(1,8,1.4),(2,7,.92),(-1,7,1.02)]:group(*t)
    if variant in ('paired','parallel','cause','earlier','longer'):
        joint(1,5,2,4,1.15)
        if variant!='earlier':joint(2,4,3,4,.62)
        if variant=='paired':joint(-1,4,-2,4,.84)
        if variant=='parallel':
            joint(1,4,-1,5,1.05)
            joint(2,3,-2,4,.6)
        if variant in ('cause','longer'):joint(1,4,3,4,.8)
    if variant in ('topical','longer','verse','rulers','gaps','cast'):
        for lag in ((5,6,7,8) if variant=='verse' else (4,8,16,32)):
            group(lag,6,.62);group(-lag,6,.5)
    if events:
        joint(1,4,2,4,.9)
        add(1.02,(1,4,tags),(2,4,tags))
    size=sum(1<<sum(b for l,b,v in spec) for w,spec in R)+(512 if width else 0)
    mat=np.empty((m,size),np.float32)
    stride=1<<20
    n=len(ids);at=0
    # Process one joint feature at a time to avoid a dense token x vocabulary table.
    for w,spec in R:
        k=1<<sum(b for l,b,v in spec)
        v=mat[:,at:at+k];at+=k
        v.fill(0)
        start=max(0,max(l for l,_,_ in spec));stop=n+min(0,min(l for l,_,_ in spec))
        for j in range(start,stop,stride):
            z=min(stop,j+stride)
            idx=ids[j:z].astype(np.int32)
            for lag,bits,lookup in spec:
                idx<<=bits
                idx+=lookup[ids[j-lag:z-lag]]
            v+=np.bincount(idx,minlength=m*k).reshape(m,k)
        np.sqrt(v,out=v);v*=w
    if width:
        distance=(np.minimum(np.arange(width+1),7)).astype(np.int32)
        for shift in (1,-1):
            # Backward statistics are lawful here: this is an encoder-only
            # dictionary choice, never an untransmitted input into prediction.
            v=mat[:,at:at+256];at+=256;v.fill(0)
            series=ids[::shift]
            for j in range(0,n,stride):
                z=min(n,j+stride)
                start=max(0,j-width-1)
                a=series[start:z]
                indices=np.arange(len(a),dtype=np.int32)
                last=np.maximum.accumulate(np.where(anchor[a],indices,-width-2))
                prev=np.r_[-width-2,last[:-1]].astype(np.int32)
                dt=np.minimum(indices-prev,width)
                classes=tags[a[np.maximum(0,prev)]]
                classes[dt>=width]=0
                history=family(1)[np.r_[0,a[:-1]]]
                info=classes*16+distance[dt]*2+history
                idx=(a.astype(np.int32)*256+info)[j-start:]
                v+=np.bincount(idx,minlength=m*256).reshape(m,256)
            np.sqrt(v,out=v);v*=1.15 if shift==1 else .84
    if at!=size:raise RuntimeError('wrong feature count')
    mat/=np.sqrt(np.maximum(1,counts[:,None]))
    return cut_tree(mat,counts,rank,variant)
