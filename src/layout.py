"""Fit a reversible line model to measured widths, in Unicode code points.
Crucially, all original line endings are reproduced, including empty lines,
foreign-language spans, CRLF adjacent to extra CRs, and no final newline.
"""
from collections import Counter
from framing import need,squash
MODE={'fixed':1,'double':2,'vary':6,'seams':14,'fused':-1,'elastic':-2,'prose':-3,'hanging':-4}
def fit(text,mode):
    rows=text.split('\r\n')
    n=len(rows)
    lengths=list(map(len,rows))
    stats=Counter(x for x in lengths if 12<=x<=240)
    # For variable-width books distinguish soft wraps from paragraph starts.
    # Only the selected wrap positions are needed by the decoding program.
    strategy=MODE[mode]
    if strategy<0 and stats:
        peak,size=stats.most_common(1)[0]
        if strategy==-1:
            widths={x for x,y in stats.items() if abs(x-peak)<=5 and y>=max(12,size//100)}
        elif strategy==-2:
            widths={x for x,y in stats.items() if peak-12<=x<=peak+6 and y>=max(14,size//80)}
        elif strategy==-3:
            widths={x for x,y in stats.items() if x>=max(14,peak//2) and y>=5}
        else:
            widths={x for x,y in stats.items() if x>=peak-2 and x<=peak+3 and y>=max(14,size//60)}
    else:
        widths={v for v,num in stats.most_common(strategy) if num>=15}
    if not widths:return text,b'',0
    w=min(widths);fixed=len(widths)==1
    out=[];stream=bytearray([w]);i=0
    while i<n:
        end=i
        while end+1<n and lengths[end] in widths and lengths[end+1] and (not fixed or lengths[end+1]<=w):
            if rows[end].endswith('\r') and rows[end+1].startswith('\n'):break
            if strategy<0 and rows[end+1].startswith(('　　','  ','\t')):break
            if strategy==-4 and lengths[end]>=peak+2 and not rows[end].startswith(('　',' ')):break
            end+=1
        row=''.join(rows[i:end+1])
        if len(row)>w:
            if fixed:stream.append(int(end>i))
            else:
                stream.extend(lengths[i:end])
                stream.append(0)
        out.append(row);i=end+1
    if len(out)==len(rows):return text,b'',0
    packed=squash(stream)
    need(len(packed)<=1<<20 and len(stream)<=(16<<20),'layout too large')
    return '\r\n'.join(out),packed,16 if fixed else 32

# Learn references to prior complete lines or sentences, with optional copied
# prefix/suffix. Offsets refer to the original row order, not the graph walk.
REFS={'replica':(0,False,11),'template':(0,True,12),'passage':(1,False,19),'mirror':(1,True,18)}
def reuse(text,style):
    import struct
    sep,partial,minimum=REFS[style]
    delimiter=('\n','。')[sep]
    if text.count(delimiter)>2500000:return text,b''
    rows=text.split(delimiter)
    exact={};front={};back={};out=[]
    table=bytearray([sep]);anchor=0
    for i,s in enumerate(rows):
        if len(s)<minimum:
            out.append(s)
            continue
        previous=exact.get(s)
        exact[s]=i
        candidates=[]
        if partial and len(s)>=32:
            a=s[:12];b=s[-12:]
            candidates=[front.get(a),back.get(b)]
            front[a]=back[b]=i
        if previous is not None:
            table.extend(struct.pack('<IIHH',i-anchor,i-previous,0,0));anchor=i+1
            continue
        keep=None;score=0
        for q in candidates:
            if q is None:continue
            prior=rows[q]
            span=min(len(s),len(prior),65535)
            left=0
            while left<span and s[left]==prior[left]:left+=1
            right=0
            while left+right<span and s[-1-right]==prior[-1-right]:right+=1
            if left+right>=32 and left+right>score:
                keep=(q,left,right)
                score=left+right
        if keep:
            q,left,right=keep
            table.extend(struct.pack('<IIHH',i-anchor,i-q,left,right));anchor=i+1
            s=s[left:len(s)-right]
        out.append(s)
    if len(table)<121 or len(table)>16<<20:return text,b''
    z=squash(table)
    if len(z)>6<<20:return text,b''
    return delimiter.join(out),struct.pack('<I',len(z))+z
