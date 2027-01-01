"""Encoder-only bisection of character classes by multi-distance Hellinger features."""
import numpy as np

def make_features(ids,counts,rank,profile):
    m=len(counts)
    # For each character measure where it appears in relation to frequent neighbors.
    shifts={'wide':[(1,1.0,384),(-1,1.0,384),(2,.85,128),(-2,.85,128)],
            'left':[(1,1.5,512),(-1,.48,256),(2,.9,256)],
            'right':[(1,.48,256),(-1,1.5,512),(-2,.9,256)],
            'balanced':[(1,1.,512),(-1,1.,512)],
            'semantic':[(1,1.,320),(-1,1.,320),(2,.86,128),(-2,.86,128),(4,.72,64),(-4,.72,64)]}[profile]
    result=np.zeros((m,sum(k for _,_,k in shifts)),np.float32)
    start=0
    for shift,w,k in shifts:
        x=ids[shift:] if shift>0 else ids[:shift]
        y=ids[:-shift] if shift>0 else ids[-shift:]
        which=np.zeros(m,np.int32);which[rank]=np.minimum(np.arange(m),k-1)
        rows=result[:,start:start+k];start+=k
        for i in range(0,len(x),1<<22):
            a=x[i:i+(1<<22)];b=y[i:i+(1<<22)]
            idx=a.astype(np.int32)*k+which[b]
            rows+=np.bincount(idx,minlength=m*k).reshape(m,k)
        np.sqrt(rows,out=rows);rows*=w
    result/=np.sqrt(np.maximum(1,counts[:,None]))
    return result

def optimize(ids,counts,rank,profile):
    vec=make_features(ids,counts,rank,profile)
    def cut(group,depth):
        if len(group)<3 or depth>=14 or counts[group[0]]<3:return group
        points=vec[group]
        weights=counts[group].astype(np.float32)**.62
        center=weights@points/weights.sum()
        points-=center
        axis=points[0]
        for _ in range(6):
            axis=(weights*(points@axis))@points
            axis=axis/(np.sqrt(axis@axis)+1e-25)
        # Iterate weighted spherical 2-means with a mass constraint.
        for _ in range(3):
            scores=points@axis
            order=np.argsort(scores,kind='stable')
            prefix=np.cumsum(counts[group[order]])
            split=1+np.argmin(abs(2*prefix[:-1]-prefix[-1]))
            axis=(weights*(scores>=scores[order[split]]))@points
        del points
        return np.concatenate([cut(group[np.sort(sub)],depth+1) for sub in (order[:split],order[split:])])
    ordered=cut(rank,0)
    del cut
    return ordered
