"""Order characters by similarity of left/right neighbors. Only the encoder needs NumPy."""
import os
import numpy as np

def order_by_neighbors(ids,counts,rank):
    # Keep two directional histograms for each symbol. Rare neighbors share a tail bin.
    m=len(counts)
    bins=min(512,m)
    which=np.zeros(m,dtype=np.int32)
    which[rank]=np.minimum(np.arange(m),bins-1)
    hist=np.zeros((m,bins*2),dtype=np.int64)
    for a in range(0,len(ids)-1,1<<21):
        u=ids[a:a+(1<<21)];v=ids[a+1:a+1+(1<<21)];u=u[:len(v)]
        for left,right,start in ((u,v,0),(v,u,bins)):
            index=left.astype(np.int32)*bins+which[right]
            hist[:,start:start+bins]+=np.bincount(index,minlength=m*bins).reshape(m,bins)
    # Hellinger embedding and deterministic weighted bisection.
    features=np.sqrt(hist/np.maximum(1,counts[:,None]))
    del hist
    def cut(group,d):
        if len(group)<3 or d>=11:return group
        mass=counts[group]
        if mass[0]<5:return group
        points=features[group]
        weight=mass**.70
        mean=weight@points/weight.sum()
        points-=mean
        v=points[0]
        for _ in range(5):
            v=(weight*(points@v))@points
            v=v/(np.sqrt(v@v)+1e-30)
        proj=np.round(points@v,9)
        order=np.argsort(proj,kind='stable')
        cs=np.cumsum(mass[order])
        split=1+np.argmin(abs(2*cs[:-1]-cs[-1]))
        sides=[]
        for sub in (order[:split],order[split:]):
            # Restore frequency order before finding each new axis.
            sides.append(cut(group[np.sort(sub)],d+1))
        return np.concatenate(sides)
    return cut(rank,0)

