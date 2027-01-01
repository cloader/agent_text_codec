"""Per-file search plans. None of the decisions use a filename or reference hash.
Use the explicit plan option to replay a fixed set of public experiments.
"""
from dataclasses import replace
from forge import Model

def choose(f):
    if f['bytes']>=32<<20:
        # Four-LF runs each contain two two-LF runs. Their fraction is more
        # informative than choosing an absolute number of delimiters.
        if f['two_lf']>=256 and f['four_lf']*5<f['two_lf']:return 5
        return 4 if f['latin']*2>f['figures'] else 3
    if f['office']>f['voice'] and f['time']>25 and f['quote']<250:return 2
    if f['bytes']>=4<<20:return 6
    if f['line']<150 and f['voice']<180:return 7
    if f['office']*2>f['voice']:return 6
    if f['quote']>200 and f['address']>=50:return 1
    if f['voice']>55:return 6
    return 7
def wrap_hints(path):
    if path.stat().st_size>=32<<20:return []
    from layout import fit,MODE
    b=path.read_bytes()
    if b.count(b'\r\n')<64:return []
    try:s=b.decode()
    except UnicodeError:s=b.decode('gb18030')
    proposals=[]
    for method in MODE:
        y,meta,scheme=fit(s,method)
        restored=(len(s)-len(y))//2
        cost=len(meta)+(170 if scheme==16 else 210)
        if restored>cost:proposals.append((cost-restored,method))
    return [x[1] for x in sorted(proposals)]
def screens(info):
    focus=choose(info)
    if info['bytes']>=32<<20:
        b=Model(1,192,4,1)
        alt,lexical,order,skip={
            3:(1,'units','graph',3),4:(7,'topic','graph',5),
            5:(7,'columns','nearby',6)}[focus]
        trials=[('native',b),('native',replace(b,focus=focus,link=3)),
            ('native',replace(b,focus=alt,link=1)),('native',replace(b,extra=4)),
            ('native',replace(b,extra=8*skip)),('native',replace(b,dim=256,steps=6,extra=12)),
            ('native',Model(0,256,8,1)),('native',Model(2,256,8,1,focus,1,0,0)),
            ('native',Model(1,288,6,1,0,0,2,49)),('native',Model(1,256,8,2,focus,5,3,5)),
            ('native',Model(0,288,8,1,focus,2,0,5)),(lexical,b),(order,b)]
        return b,trials,1800000
    b=Model(0,256,8,0)
    alt=1 if focus!=1 else 6
    trials=[('native',b),('native',replace(b,focus=focus,link=3)),
        ('native',replace(b,focus=alt,link=5)),('native',replace(b,extra=36)),
        ('native',replace(b,dim=320,steps=10)),
        ('native',replace(b,dim=288,steps=6,rate=3,focus=focus,link=1)),
        ('native',replace(b,extra=48)),('context',b),('action',b),('speech',b),('bigram',b),('spare',b)]
    return b,trials,1070000
def automatic(info,hints=(),deep=False):
    focus=choose(info)
    if info['bytes']>=4<<20:
        base,trials,size=screens(info)
        trials.extend((t,base) for t in hints[:2])
        extra=deep and info['bytes']>=32<<20
        return dict(initial=[('native',base)],pilots=trials,count=size,diverse=True,
                    finalists=2 if extra else 3,further='corpus' if extra else 'novel' if deep else '')
    b=Model(0,256,8,0)
    glyph={1:'voices',2:'rulers',6:'cast',7:'gaps'}[focus]
    layout=hints[0] if hints else ''
    best=layout or 'native'
    trials=[('native',b),*[(hint,b) for hint in hints[:3]],(layout+'indent',b),(layout+'space',b),
        (layout+'bigram',b),(layout+glyph,b),(layout+'parallel',b),
        (best,replace(b,extra=36)),(best,replace(b,extra=4)),(best,replace(b,extra=52)),
        (best,replace(b,focus=focus,link=3)),('reverse'+layout,b)]
    if deep:
        # Consider different line sizes even when a cheap approximation favors
        # another one. The final answer depends only on the complete packet.
        for shape in hints or ('',):
            for suffix in ('','action','bigram','indent','talk','space','speaker','narrative'):
                trials.append((shape+suffix or 'native',b))
        trials.extend([('action',b),('speech',b),('dense',b),('bigram',b)])
    return dict(initial=trials,further='book' if deep else '')
def diverse_pairs(costs,initial):
    ranked=[pair for cost,pair in sorted(costs,key=lambda x:(x[0],x[1][0],x[1][1].label())) if pair not in initial]
    ordinary=[pair for pair in ranked if pair[0]=='native']
    alternatives=[pair for pair in ranked if pair[0]!='native']
    out=ordinary[:1]+alternatives[:1]
    out.extend([pair for pair in ordinary if pair not in out and pair[1].uses_roles()][:1])
    return out+[pair for pair in ranked if pair not in out]

def extra_screens(info,ref):
    """An independent window of the learned code stream, indexed by token."""
    variants={3:(1,2,5,7,12,8),4:(1,2,4,7,6,11),5:(1,2,3,7,10,4)}
    return [('native',replace(ref,extra=64*x)) for x in (0,*variants[choose(info)])]

def combined_screens(info,ref,first,method):
    """Compare one and two windows under the same measured context family."""
    f=first.focus or choose(info)
    ix=method.extra
    models=[ref,first,Model(3,192,4,1,0,0,0,ix),Model(1,192,4,1,0,0,0,ix),
            Model(1,224,4,1,f,1,0,ix+12),Model(0,384,8,1,f,1,0,ix+5),
            Model(0,512,8,1,0,0,0,ix+5),Model(0,512,8,1,f,2,0,5),
            Model(1,384,6,1,f,1,0,ix+53),Model(0,768,8,1,f,1,0,ix+5)]
    return [('native',m) for m in models]

def corpus_finals(lex,original,transformed,options,metrics):
    name=lex if transformed<original else 'native'
    def best(ids):return options[min(ids,key=lambda j:metrics[j])][1]
    return [(name,best(group)) for group in [(5,6,7,8,9),(2,3)]]

def book_contexts(info,recipe):
    b=Model(0,256,8,0)
    skip={1:3,2:7,6:4,7:5}[choose(info)]
    return [(recipe,replace(b,extra=code)) for code in
            (0,4,8*skip+4,32,36,56,60,448,64*5+36,64*4+60,64*7+4)]

def book_wider(pair):
    r,m=pair
    return [(r,replace(m,dim=d,steps=n)) for d,n in
            ((384,10),(512,8),(512,10),(768,10),(1024,10))]

def training_screens(method):
    # The model dimension, tokenization and side contexts do not change here.
    return [('native',Model(0,384,8,rate,0,0,0,method+5)) for rate in (0,1,*range(8,16))]

def story_screens(base):
    language=[(s,base) for s in ('native','speaker','narrative','indentspeaker','talknarrative','style','indent')]
    state=[Model(0,384,8,9,0,0,0,36),Model(0,512,8,12,0,0,0,60),
           Model(0,512,8,9,0,0,0,452),Model(0,768,10,1,6,1,0,60)]
    return language+[('native',m)for m in state]

def story_finals(options,values):
    r=options[min(range(1,7),key=lambda j:values[j])][0]
    m=options[min(range(7,11),key=lambda j:values[j])][1]
    return [('native',m),(r,m)]

def book_rates(pair):
    name,model=pair
    return [(name,replace(model,dim=512,steps=10,rate=q))for q in (9,11,12)]

def trained_finals(pair,batch,measured):
    name,m=pair
    best=batch[min(range(len(batch)),key=lambda j:measured[j])][1]
    return [(name,replace(m,rate=best.rate)),(name,best)]

def copy_candidates(ref):
    return [(name,ref)for name in ('replica','template','passage','mirror')]

def fuse_best(sizes,ref):
    # A new idea must still pay for its own program and be verified end to end.
    # Compare alternative structures at a fixed predictor before combining.
    lexical=min((p for p in sizes if p[1]==ref),key=sizes.get)[0]
    model=min(sizes,key=sizes.get)[1]
    return [(lexical,model)]

def modest_finals(pair,batch,measured):
    name,m=pair
    best=batch[min(range(len(batch)),key=lambda j:measured[j])][1]
    return [(name,Model(1,192,4,best.rate,0,0,0,(m.extra&~63)+4)),
            (name,Model(3,160,4,best.rate,0,0,4,0))]

def bounded_finals(pair,batch,measured):
    # Conserve table memory independently of the size of the recurrent state.
    name,m=pair
    rate=batch[min(range(len(batch)),key=lambda j:measured[j])][1].rate
    return [(name,Model(0,d,k,rate,0,0,5,4))for d,k in ((192,4),(256,6))]

def packed_finals(pair,batch,measured):
    # Keep the first two arithmetic streams identical to the ordinary branch
    # representation. Then change index budgets in both directions.
    two=bounded_finals(pair,batch,measured)
    name,m=two[0]
    return [(r,replace(q,window=6)) for r,q in two]+[
        (name,replace(m,window=7)),
        (name,replace(m,dim=256,steps=6,window=8,extra=(pair[1].extra&~63)+4))]

def form_screens(pair):
    name,m=pair
    if m.base!=0 or m.extra>=1024:raise ValueError('unsupported form base')
    return [(name,replace(m,extra=m.extra+(j<<10)))for j in range(6)]

def form_finals(options,values,other=()):
    # Include the unchanged predictor in the measurements and the complete
    # trials. Also check the strongest new word-form variant even if it loses
    # on the measurement window. The full-file comparison decides.
    chosen=min(range(1,6),key=lambda j:values[j])
    return [options[chosen]]+ [form_screens(item)[chosen] for item in other]
