"""Use neighboring symbols and code classes to refine an ordered prefix tree."""
import numpy as np
import gc

def features(ids,counts,rank,rows):
    m=len(counts)
    res=np.zeros((m,sum(k for _,_,k,_ in rows)),np.float32)
    base=0
    for shift,weight,k,lut in rows:
        x=ids[shift:] if shift>0 else ids[:shift]
        y=ids[:-shift] if shift>0 else ids[-shift:]
        if lut is None:
            lut=np.zeros(m,np.int32)
            lut[rank]=np.minimum(np.arange(m),k-1)
        view=res[:,base:base+k]
        base+=k
        for i in range(0,len(x),1<<22):
            a=x[i:i+(1<<22)];b=y[i:i+(1<<22)]
            ix=a.astype(np.int32)*k+lut[b]
            view+=np.bincount(ix,minlength=m*k).reshape(m,k)
        np.sqrt(view,out=view)
        view*=weight
    res/=np.sqrt(np.maximum(1,counts[:,None]))
    return res

def cut_tree(vec,counts,rank,profile):
    order=[];depths=bytearray()
    gamma=.62
    w=counts.astype(np.float32)**gamma
    def cut(group,d):
        m=len(group)
        if m==1:
            order.append(group[0]);depths.append(d);return
        cap=1<<(15-d)
        lo=max(1,m-cap);hi=min(m-1,cap)
        if m==2 or m==2*cap or counts[group[0]]<=2 or d>=14:
            mass=np.cumsum(counts[group])
            k=max(lo,min(hi,np.searchsorted(2*mass,mass[-1])+1))
            if k>lo and mass[k-1]+mass[k-2]>mass[-1]:k-=1
            if m==2*cap:k=cap
            cut(group[:k],d+1);cut(group[k:],d+1)
            return
        points=vec[group]
        weights=w[group]
        center=weights@points/weights.sum()
        points-=center
        axis=points[0]
        for _ in range(6):
            axis=(weights*(points@axis))@points
            axis=axis/(np.sqrt(axis@axis)+1e-25)
        n=counts[group];total=n.sum()
        def split(scores):
            o=np.argsort(scores,kind='stable')
            mass=np.cumsum(n[o])
            k=1+np.argmin(abs(2*mass[:-1]-total))
            k=min(hi,max(lo,k))
            return o,k
        for _ in range(3):
            scores=points@axis
            o,k=split(scores)
            axis=(weights*(scores>=scores[o[k]]))@points
        del points
        if m>=4:
            raw=vec[group]
            np.square(raw,out=raw)
            left=n.astype(np.float32)
            mass=left@raw
            alpha=20.
            for _ in range(4):
                plus=np.zeros(m,np.float32);plus[o[k:]]=1
                high=(left*plus)@raw
                p=(left@plus)/total
                eps=alpha
                logit=np.log((high+eps*p)/(np.maximum(0,mass-high)+eps*(1-p))*(1-p)/p)
                # Bound the temporary float64 conversion, one slab at a time.
                scores=np.empty(m,dtype=logit.dtype)
                for pos in range(0,m,512):
                    scores[pos:pos+512]=raw[pos:pos+512]@logit
                o,k=split(scores)
            del raw
        cut(group[np.sort(o[:k])],d+1)
        cut(group[np.sort(o[k:])],d+1)
    cut(rank,0)
    del cut
    return np.array(order,dtype=np.int32),bytes(depths)

def make(ids,counts,profile,seed=None):
    rank=np.argsort(-counts,kind='stable')
    seq,depth=seed
    spans=1<<(16-np.frombuffer(depth,dtype='u1').astype(np.int32))
    lut=np.zeros(len(counts),np.int32)
    lut[seq]=np.cumsum(spans)-((spans+1)//2)
    # Gather Hellinger features from exact neighbors and broad prefix classes.
    rows=[(1,1.5,512,None),(-1,1.2,256,None),(2,.9,256,None),(-2,.6,128,None),
          (1,1.4,256,lut>>8),(2,.9,128,lut>>9),(-1,1.1,128,lut>>9),(-2,.45,128,lut>>9)]
    gc.collect()
    v=features(ids,counts,rank,rows)
    return cut_tree(v,counts,rank,profile)
