"""Optional, auditable source expansions. No strings from a document become code.
A delayed recurrent update must use the class seen during the corresponding
forward call even if there were intervening copied spans.
"""
def specialize(s,base,extra):
    def rep(a,b):
        nonlocal s
        if s.count(a)!=1:raise ValueError('absent or ambiguous context insertion point: '+a)
        s=s.replace(a,b)
    # Multiple adaptive topic timescales. 128 aligned lanes, four decay rates.
    if extra&4:
        rep('constexpr int HORIZON=64;', 'constexpr int HORIZON=128;')
        rep('decay.v[j]=248*128;', 'decay.v[j]=(j%4==0?216:j%4==1?236:j%4==2?248:252)*128;')
        rep('width=16,ir=8,out=10,mixing=6,shift=14;', 'width=24,ir=6,out=8,mixing=6,shift=14;')
        # Use the elapsed, previously observed context to learn topic offsets.
        rep(' U words[256]{},t=0;', ' U words[256]{},t=0;Cue broad[512]{};')
        rep('   s=((vec(in[a].v+i)+8)>>4)+mul(s,vec(decay.v+i));',
            '   s=plusSat(((plusSat(vec(in[a].v+i),vec(broad[natural[a]>>7].v+i))+8)>>4),mul(s,vec(decay.v+i)));')
        rep('     v=clip(plusSat(v,p));','''     v=clip(plusSat(v,p));
     auto &u=vec(broad[natural[words[id]]>>7].v+i);
     u=clip(plusSat(u,mul(p,V{}+short(7168))));''')
    # Use code prefixes learned from the file as classes. The array sizes are
    # checked here, and the indexes are stored for a delayed backward sweep.
    profile=(extra>>3)&7
    if not profile:return s
    # Each feature: (past token offset, number of prefix bits), learning weight.
    profiles={
       1:[([(1,6),(3,6)],6), ([(2,6),(3,6)],5), ([(1,4),(2,4),(3,4)],6), ([(1,10)],9)],
       2:[([(4,8)],7), ([(5,7)],5), ([(7,7)],4), ([(8,7)],3), ([(1,5),(4,6)],4)],
       3:[([(1,7),(2,6)],7), ([(1,8),(2,6)],8), ([(1,6),(2,4),(3,4)],5)],
       4:[([(1,5),(4,5)],4), ([(1,6),(3,5)],4), ([(2,5),(4,5)],4),
          ([(1,3),(2,3),(3,3),(4,3)],5), ([(4,9)],6), ([(5,8)],4)],
       5:[([(1,11)],11), ([(2,9)],7), ([(3,8)],6), ([(4,7)],4), ([(5,6)],3)],
       6:[([(1,7),(2,6)],6), ([(2,6),(3,6)],5), ([(1,5),(3,5)],5),
          ([(1,4),(2,4),(3,4)],5), ([(1,9)],9), ([(4,8)],5)],
       7:[([(1,7),(2,6)],7), ([(1,4),(2,3),(3,3),(4,3)],5), ([(1,6),(5,6)],4),
          ([(1,6),(8,6)],4), ([(4,8)],5), ([(5,8)],4), ([(8,7)],4), ([(12,6)],3)]}
    sequences=profiles[profile]
    sizes=[];assign=[];read=[];learn=[]
    for i,(features,factor) in enumerate(sequences):
        name=f'c{i}'
        width=sum(b for offset,b in features)
        assert width<=15 and all(1<=o<=16 and 0<b<16 for o,b in features)
        sizes.append(name+f'[{1<<width}]'+'{}')
        expr='0'
        for offset,bits in features:
            expr='(('+expr+'<<'+str(bits)+')|(prior[-'+str(offset)+']>>'+str(16-bits)+'))'
        assign.append(f'codes[slot][{i}]={expr};')
        read.append(f'x=plusSat(x,vec({name}[codes[slot][{i}]].v+i));')
        learn.append(f'change({name}[codes[past][{i}]],{factor});')
    rep(' U tick{},slot{},hist[K+1][3]{};',
        ' U tick{},slot{},hist[K+1][3]{};\n const W*prior;\n U codes[K+1]['+str(len(read))+']{};\n Emb '+','.join(sizes)+';')
    rep('  slot=tick%(K+1);','  slot=tick%(K+1);\n  '+'\n  '.join(assign))
    rep('   auto &h=vec(hidden.v+i);','   '+'\n   '.join(read)+'\n   auto &h=vec(hidden.v+i);')
    rep('   change(common[bucket(word)],cm);','   '+'\n   '.join(learn)+'\n   change(common[bucket(word)],cm);')
    rep('topic.begin(i0,i1,i2);','topic.prior=cur;topic.begin(i0,i1,i2);')
    if base!=0:
        rep('   V r=vec(gate[a].v+i);','''   V r=plusSat(vec(gate[a].v+i),vec(follow[up(a,6)].v+i));
   r=r>31744?31744:r;r=r< -30720?-30720:r;''')
        tag='follow[up(word,6)]'
    else:
        rep('   V r=plusSat(vec(gate[a].v+i),vec(gclass[up(a,6)].v+i));','''   V r=plusSat(vec(gate[a].v+i),vec(gclass[up(a,6)].v+i));
   r=plusSat(r,vec(follow[up(b,6)].v+i));''')
        tag='follow[up(hist[past][1],6)]'
    rep(' const W*prior;', ' Emb follow[64]{};\n const W*prior;')
    rep('    r=plusSat(r,q);', '''    r=plusSat(r,q);
    auto &followGate=vec('''+tag+'''.v+i);
    followGate=plusSat(followGate,mul(q,V{}+short(12288)));
    followGate=followGate>14336?14336:followGate< -14336?-14336:followGate;''')
    return s
