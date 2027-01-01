"""Local, file-dependent cues. Used only during encoding.
Role zero is ordinary text. The 48 learned anchors are carried as a compressed
array, so even a decoder that never saw the source knows their exact identities.
"""
from __future__ import annotations
from pathlib import Path
from framing import unpack,need
import re,struct

SETS=(
    '', '「『“‘《〈【〔（([<{', '」』”’》〉】〕）)]>}', '曰云道問说說答言謂谓問问：:',
    '。！？!?；;', '，、,．…—', '\r\n', '0123456789０１２３４５６７８９',
    './:-+%‰％×−～〜／', 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ',
    '=|#*_@&~', '年月日季周时時分秒世纪紀岁歲第回章卷篇侯帝王国國年',
    '一二三四五六七八九十百千萬万亿億零兩两〇', '的之與与於于乃而也為为其此是了',
    '我你他她它您朕吾汝君臣卿公父母儿兒尔爾', '每元克里升米人点點亿億万萬負负胜勝赛賽隊队'
)
LOOKUP={x:k for k,chars in enumerate(SETS) for x in chars}
WEIGHTED={
 1:(1,2,3,14), 2:(3,11,12,14), 3:(7,8,15), 4:(7,8,9,10), 5:(6,1,10,11),
 6:(3,14,2), 7:(1,3,4,5,6,10,11),
}
def labels(book,prefix):
    b=unpack(book[prefix:],64<<20)
    m,j,k=struct.unpack_from('<IIB',b)
    text=b[9+m:].decode(('utf-16le','gb18030')[k])
    out=[];i=0
    for x in b[9:m+9]:
        n=(x>>4)+1
        out.append(text[i:i+n]);i+=n
    return out,j
def classes(directory,meta,focus):
    if not focus:return b''
    import numpy as np
    directory=Path(directory)
    seq,special=labels((directory/'book').read_bytes(),meta['permutation_bytes'])
    m=meta['alphabet']
    need(m==len(seq),'mismatched table')
    tags=np.array([LOOKUP.get(t[-1],0) for t in seq],dtype='u1')
    if special<m:tags[special]=0
    tokens=np.memmap(directory/'tokens',mode='r',dtype='<u2')
    # Count short-distance association with a focus-specific event, smoothing
    # rare contexts and excluding the uninformative global frequency signal.
    goal=np.isin(tags,WEIGHTED[focus])
    count=np.zeros(m,np.float64)
    corr=np.zeros_like(count)
    for i in range(0,len(tokens),1<<21):
        t=tokens[i:i+(1<<21)]
        count+=np.bincount(t,minlength=m)
        hit=goal[t]
        for dist,w in ((1,1.),(2,.66),(3,.37)):
            corr+=w*np.bincount(t[:-dist][hit[dist:]],minlength=m)
            corr+=w*.25*np.bincount(t[dist:][hit[:-dist]],minlength=m)
    mu=corr.sum()/max(count.sum(),1)
    score=(corr-count*mu)/np.sqrt(count+35)
    score*=np.array([1+.35*(len(t)>1) for t in seq])
    score[(count<8)|(tags!=0)]=-1
    if special<m:score[special]=-1
    for j,t in enumerate(np.argsort(-score,kind='stable')[:48]):
        if score[t]<=0:break
        tags[t]=j+16
    return tags.tobytes()

def inspect_text(path):
    """No strings from the input are returned, only density measurements."""
    path=Path(path)
    need(400000<path.stat().st_size<=192<<20,'outside long-text benchmark range')
    raw=path.read_bytes()
    try:s=raw.decode('utf8')
    except UnicodeDecodeError:
        s=raw.decode('gb18030')
        need(s.encode('gb18030')==raw,'invalid encoding')
    n=len(s)
    info={'bytes':len(raw),'characters':n}
    del raw
    for name,group in [('quote','“”「」：『』'),('voice','曰云道謂谓答问問說说'),
        ('time','年春秋月日岁歲元'),('office','公侯國国王君帝秦漢晋'),
        ('figures','0123456789'),('latin',SETS[9]),('line','\n'),
        ('romanized','/_.#@%+()<>'),('address',SETS[14])]:
        info[name]=round(10000*sum(s.count(x) for x in set(group))/n,3)
    info['two_lf']=s.count('\n\n')
    info['four_lf']=s.count('\n\n\n\n')
    return info
