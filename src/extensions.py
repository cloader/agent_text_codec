"""Generate two extra conditional Patricia trees over previous token classes.
The side contexts only use input decoded strictly before the predicted token.
The best index is a per-file choice and is inside the charged program.
"""
GROUPS={
 # (alphabet prefix width at preceding offsets 1,2,3,4,...; zero omits that position)
 1:((7,6),(7,0,6)),          # adjacent and skip-1
 2:((9,5),(5,9)),            # either side of a Chinese compound
 3:((5,5,5),(8,4,4)),        # three-way slots
 4:((6,4,0,5),(4,4,4,4)),    # matching syntax with a gap
 5:((8,0,7),(0,7,7)),        # ignore an intervening modifier
 6:((8,5),(6,0,6,0,4)),      # coarser long-range classes
 7:((8,4,4),(0,0,9)),        # visual suffix lookup and the third preceding token
 8:((8,0,7),(6,0,0,0,0,0,7)),
 9:((8,0,0,0,0,0,0,7),(6,0,0,0,0,7)),
 10:((4,4,4,4),(7,7)),
 11:((5,5,5),(10,6)),
 12:((6,6),(4,4,4,4))}
def key(spec):
    out='0'
    for i,bits in enumerate(spec):
        if bits:out='(('+out+'<<'+str(bits)+')|(cur[-'+str(i+1)+']>>'+str(16-bits)+'))'
    return 1<<sum(spec),out
def augment(s,model,method):
    def rep(one,two):
        nonlocal s
        if s.count(one)!=1:raise ValueError('incompatible optional roots: '+one)
        s=s.replace(one,two)
    a,b=GROUPS[method]
    na,ia=key(a);nb,ib=key(b)
    if method in (6,7):
        # Preserve the identity of the last code point even inside a multi-character token.
        rep('B depth[65536],kind[65536];','B depth[65536],kind[65536];W spelling[65536];')
        rep(' kind[word]=type;',' spelling[word]=x^(x>>16);\n kind[word]=type;')
        na,ia=65536,'spelling[a]'
        if method==7:nb,ib=65536,'mix(spelling[a]|(U(spelling[b])<<16))&65535'
    if method==10:na,ia=65536,'(a&65535)^(mix(c)&65535)'
    if method==11:nb,ib=65536,'mix((a<<16)|c)&65535'
    if method==12:
        na,ia=65536,'((kind[a]&15)<<12)|((a>>8)<<4)|(kind[b]&15)'
        nb,ib=65536,'(form&255)|((min(15u,dist))<<8)|((a>>12)<<12)'
    if max(na,nb)>65536:raise ValueError('context table too large')
    decl=f' vector<Root> addA({na}),addB({nb});\n Match mt(n);Learner learner;'
    rep(' Match mt(n);Learner learner;',decl)
    rep('   Path paths[7]{};',f'''   Root *pa=&addA[{ia}], *pb=&addB[{ib}];
   Path qa{{}},qb{{}};qa.start(pa);qb.start(pb);
   Path paths[7]{{}};''')
    rep('     int orig=learner.predict(f);','''     auto vote=[&](const Path& h){
      U key=h.level==mask?h.dual:(h.rep&mask)?h.cnt:h.cnt<<8;
      return I(pairs[key]);
     };
     f.v[13]=vote(qa);f.v[19]=vote(qb);
     int orig=learner.predict(f);''')
    rep('    rm.pos[bit]=lm.pos[bit]=pos;', '    qa.advance(mask,bit,true);qb.advance(mask,bit,true);rm.pos[bit]=lm.pos[bit]=pos;')
    rep('doc.end();topic.end();','qa.finish(pa,out);qb.finish(pb,out);doc.end();topic.end();')
    cap=8 if model.base==0 else 7
    rep(f'n*{cap}+8',f'n*{cap+2}+8')
    return s
