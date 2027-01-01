"""Synthesize matching encoder and decoder translation units for one token alphabet.
A model is a typed set of choices. Input data can never supply code fragments.
"""
from __future__ import annotations
import dataclasses,re,functools
from pathlib import Path
ROOT=Path(__file__).resolve().parent
BASES=('literary.cpp','dual.cpp','wide.cpp','lean.cpp')
FOCUS=('plain','dialogue','annals','score','mixed','heading','cast','markers')
DIMS={128:(12,7),160:(12,6),192:(11,6),224:(11,5),256:(10,5),288:(10,5),320:(9,5),384:(9,4),448:(8,4),512:(8,3),640:(7,3),768:(6,3),1024:(5,2)}
SCHEDULES=(
 '',
 'if(tick>=1000000)err>>=1;',
 'if(tick>=260000)err-=err>>2;if(tick>=1250000)err-=err>>2;if(tick>=4800000)err-=err>>2;',
 'if(tick>=480000)err>>=1;if(tick>=5400000)err-=err>>2;',
 'if(tick>=170000)err-=err>>2;',
 'if(tick>=1400000)err-=err>>2;',
 'if(tick>=1000000)err>>=1;if(tick>=6600000)err>>=1;',
 'if(tick>=3200000)err>>=1;',
 # Per-node exposure and surprise are computed in lockstep at both ends.
 'U t=visits[node]++;err=err*(t<128?14:t<1024?11:t<16384?9:t<262144?7:5)>>3;',
 'U t=visits[node]++;err=err*(t<512?10:t<4096?8:t<32768?6:t<262144?5:4)>>3;',
 'U t=visits[node]++;err=err*(t<512?11:t<4096?9:t<32768?7:6)>>3;if(tick>=2400000)err-=err>>2;',
 'U &v=visits[node];U t=v;v+=U(abs(residual))>>11;err=err*(t<4096?12:t<32768?9:t<524288?7:5)>>3;',
 'U &v=visits[node];U t=v;v+=U(abs(direct))>>11;err=err*(t<1024?14:t<8192?10:t<65536?8:t<524288?6:4)>>3;',
 'err+=err>>2;if(tick>=125000)err-=err>>2;if(tick>=800000)err-=err>>2;if(tick>=6500000)err-=err>>2;',
 'err=err*(tick<50000?12:tick<200000?10:tick<700000?8:tick<2000000?6:4)>>3;',
 'U t=visits[node]++;err=err*(t<32?16:t<512?12:t<8192?10:8)>>3;if(tick>=1300000)err>>=1;',
)
@dataclasses.dataclass(frozen=True)
class Model:
    base:int
    dim:int
    steps:int
    rate:int
    focus:int=0
    link:int=0
    window:int=0
    extra:int=0
    def __post_init__(self):
        if not all(type(x) is int for x in self.values()):raise ValueError('integer model fields required')
        low=self.extra&1023
        if not (all(type(x) is int for x in self.values()) and self.base in range(len(BASES))
                and self.dim in DIMS and self.steps in (3,4,6,8,10,12)
                and self.rate in range(len(SCHEDULES)) and self.focus in range(len(FOCUS))
                and self.link in range(6) and bool(self.focus)==bool(self.link)
                and (self.window in range(4) or (self.window==4 and self.base==3 and not self.extra)
                     or (self.window in (5,6,7) and self.base==0 and low==4 and not self.focus)
                     or (self.window==8 and self.base==0 and self.extra%64==4 and not self.focus))
                and low in range(13*64) and 0<=self.extra>>10<=5 and (not self.extra>>10 or self.base==0)
                and (low<64 or self.link not in (2,3,5)) and (self.base!=0 or self.window in (0,5,6,7,8))):
            raise ValueError('invalid prediction model')
    def uses_roles(self):return self.focus!=0
    def values(self):return dataclasses.astuple(self)
    def label(self):return '-'.join(str(x) for x in self.values())
    @classmethod
    def parse(cls,label):
        val=[int(k) for k in label.split('-')]
        if len(val)!=8:raise ValueError('eight fields required')
        return cls(*val)

# Dialogue state, calendrical units, score grammar, Latin product terms, headings,
# recurring speakers and learned high-information cues have different state machines.
# All operate on past symbols only. The learned role ids are paid for in the packet.
MACHINES={
 1:'''if(r==1||r==3){zone=r==1?1:2;age=0;}
     else if(r==2||r==6){zone=0;age=0;}
     else if(r==4&&zone==2)zone=0;
     if(r>=16)anchor=r;
     U cue=(zone<<6)|((r&&r<16)?r:16+(a>>11));''',
 2:'''if(r==7||r==11){zone=1;age=0;}
     else if(r>=16){zone=2;age=0;anchor=r;}
     else if(r==3||r==1){zone=3;age=0;}
     else if(r==4||r==6||age>14)zone=0;
     U cue=(zone<<6)|((a>>13)<<3)|min(7,lg(age+1));''',
 3:'''if(r==7){zone=(zone==2||zone==3)?3:1;age=0;}
     else if(age<=2&&r==8)zone=2;
     else if(age>4||r==6)zone=0;
     if(r>=16){anchor=r;zone=0;}
     U cue=(zone<<6)|((a>>12)<<2)|min(3u,age);''',
 4:'''if(r==7||r==9){zone=(zone&&r!=priorRole)?3:r==9?2:1;age=0;}
     else if(age>2||r==4||r==6)zone=0;
     if(r>=16)anchor=r;
     U cue=(zone<<6)|((kind[a]&15)<<2)|min(3u,age);''',
 5:'''if(r==6){zone=0;age=0;anchor=0;}
     else if(r==1||r==10)zone=2;
     else if(r==2||r==4||age>64)zone=3;
     else if(!zone&&age>=14)zone=1;
     if(r>=16&&age<13)anchor=r;
     U cue=(zone<<6)|((a>>13)<<3)|min(7,lg(age+1));''',
 6:'''if(r>=16){anchor=r;age=0;}
     if(r==1||r==3)zone=1;else if(r==6||r==2)zone=0;
     if(age>48)anchor=0;
     U cue=(zone<<7)|((age<5)<<6)|anchor;''',
 7:'''if(r){anchor=r;age=0;}
     if(r==6)zone=0;
     else if(r>=16)zone=(zone*17+r)&3;
     U cue=(min(3u,age)<<6)|anchor;'''
}
def semantic(s,model):
    # Stack a finite-state feature with an optional root in the sparse trie,
    # or back-propagate through a separately learned state embedding.
    before=' kind[word]=type;\n }'
    assert before in s
    s=s.replace('B depth[65536],kind[65536];','B depth[65536],kind[65536],role[65536];')
    s=s.replace(before,before+'''
 for(U j=0;j<num;j++){int k=getchar();check(k>=0&&k<64);role[alphabet[j]]=k;}''')
    def replace(a,b):
        nonlocal s
        if a not in s:raise RuntimeError('absent syntax: '+a)
        s=s.replace(a,b)
    replace('U same=0,dist=0,lastSign=0;', 'U same=0,dist=0,lastSign=0,zone=0,anchor=0,age=200,priorRole=0;')
    replace('  mt.search(data,pos);','''  U r=pos?role[a]:0;
  age++;
  '''+MACHINES[model.focus]+'''
  cue&=255;priorRole=r;
  mt.search(data,pos);''')
    # r is shadowed by the per-token array of roots in the inner block.
    slots=9 if model.base==0 else 8
    if model.link in (1,2,3,5):
        replace(f'Vec *a[{slots}];',f'Vec *a[{slots+1}];')
        replace('     int orig=learner.predict(f);',f'''     learner.a[{slots}]=&learner.w[28672+(context<<8)+cue];
     int orig=learner.predict(f);''')
    if model.link in (1,3,4):
        replace(' void begin(U a,U b,U c){',''' Emb scene[256]{};
 U trace[K+1]{};
 void begin(U a,U b,U c,U cue){''')
        replace('  hist[slot][0]=a;', '  trace[slot]=cue;hist[slot][0]=a;')
        replace('   auto &h=vec(hidden.v+i);','''   x=plusSat(x,vec(scene[cue].v+i));
   auto &h=vec(hidden.v+i);''')
        replace('   change(common[bucket(word)],cm);','''   change(scene[trace[past]],5);
   change(common[bucket(word)],cm);''')
        replace('topic.begin(i0,i1,i2);','topic.begin(i0,i1,i2,cue);')
    if model.link in (2,3,5):
        width=8192 if model.link!=5 else 65536
        phrase='((a>>11)<<8)|cue' if model.link!=5 else '((a>>8)<<8)|((anchor<<2)|min(3,lg(age+1)))'
        replace(' Match mt(n);Learner learner;', f' vector<Root> sideRoots({width});\n Match mt(n);Learner learner;')
        replace('   Path paths[7]{};', '   Root *sr=&sideRoots['+phrase+'];Path ps{};ps.start(sr);\n   Path paths[7]{};')
        replace('     int orig=learner.predict(f);','''     U classifier=ps.level==mask?ps.dual:(ps.rep&mask)?ps.cnt:ps.cnt<<8;
     U special=pairs[classifier];f.v[13]=I(special);f.v[19]=I(special>>16);
     int orig=learner.predict(f);''')
        replace('    rm.pos[bit]=lm.pos[bit]=pos;', '    ps.advance(mask,bit,true);rm.pos[bit]=lm.pos[bit]=pos;')
        replace('doc.end();topic.end();','ps.finish(sr,out);doc.end();topic.end();')
        cap=8 if model.base==0 else 7
        replace(f'n*{cap}+8',f'n*{cap+1}+8')
    return s

def compact(s):
    # Keep preprocessor directives and identifiers intact. The sources have no
    # inline URL strings. Whitespace trimming never changes an operator.
    out=[]
    for line in s.splitlines():
        v=line.partition('//')[0].strip()
        if not v:continue
        if not v.startswith('#'):
            v=re.sub(r'[ \t]+',' ',v)
            v=re.sub(r'\s*([{}();,])\s*',r'\1',v)
        out.append(v)
    return '\n'.join(out)+'\n'

def decoder_only(s):
    start=s.index('struct Range{')
    stop=s.index('I logs[65536]',start)
    s=s[:start]+'''struct Range{
 U lo=0,hi=~0u,x=0;
 Range(){for(int i=0;i<4;i++)read();}
 void read(){int v=getchar();check(v>=0);x=x*256+v;}
 int bit(int p,int){
  U m=lo+U((uint64_t(hi-lo)*p)>>16);
  int b=x<=m;
  if(b)hi=m;else lo=m+1;
  while((lo^hi)<(1U<<24)){read();lo<<=8;hi=(hi<<8)|255;}
  return b;
 }
 void finish(){check(getchar()==EOF&&!ferror(stdin)&&!fflush(stdout));}
};
'''+s[stop:]
    s=s.replace('template<bool dec> void run(U n,int mode){','void run(U n){').replace('Range ar(dec);','Range ar;')
    s='\n'.join(v for v in s.splitlines() if not v.strip().startswith('if(!dec)'))
    s=s.replace('if(dec){for(U i=0;i<n;i++){','{for(U i=0;i<n;i++){')
    s=s[:s.index('int main(')]+'''int main(int c,char**v){
 check(c==2);U n=strtoul(v[1],0,10);check(n>0&&n<=64000000);
 tables();run(n);
}
'''
    if re.search(r'\bdec\b',s):raise RuntimeError('unremoved encoder switch')
    return compact(s)
@functools.lru_cache(maxsize=8)
def template(base):return (ROOT/'cores'/BASES[base]).read_text()
def core(model,alphabet,decoder=False):
    if not 2<=alphabet<=65536:raise ValueError('bad alphabet')
    form=model.extra>>10
    if form:model=dataclasses.replace(model,extra=model.extra&1023)
    s=template(model.base)
    def sub(x,y):
        nonlocal s
        if x not in s:raise RuntimeError('unsupported template: '+x)
        s=s.replace(x,y)
    sub('constexpr int D='+('256' if model.base in (0,2) else '192')+';',f'constexpr int D={model.dim};')
    sub('static constexpr U K='+('8' if model.base in (0,2) else '4')+';',f'static constexpr U K={model.steps};')
    i,o=DIMS[model.dim]
    s=re.sub(r'inrate=\d+,outrate=\d+',f'inrate={i},outrate={o}',s)
    s=s.replace('  if(tick>=1000000)err>>=1;\n','')
    expr='  int err=((8-frac)*direct+frac*residual)>>3;'
    sub(expr,expr+('\n  '+SCHEDULES[model.rate] if model.rate else ''))
    if 'visits' in SCHEDULES[model.rate]:
        sub('struct Topic{','struct Topic{\n U visits['+str(alphabet)+']{};')
    # The file's dictionary fixes array bounds for all dense ids. Sparse codes
    # and implicit prefix nodes always keep the full 16-bit address space.
    sub('num>=2&&num<=65536',f'num=={alphabet}u')
    for old in ('input[3][65536]','output[65536]','gate[65536]','in[65536]','head[65536]'):
        sub(old,old.replace('65536',str(alphabet)))
    if model.window in (5,6,7,8):
        # Keep more local interaction features than window 4. Preserve the same
        # count layout and branch address space while bounding new allocations.
        sub('78000000','23000000')
        sub('Table ord2(min(n/4,2000000u)),ord3(min(n/2,4000000u)),ord4(min(n,4000000u));',
            'Table ord2(min(n/4,2000000u)),ord3(min(n/2,1000000u)),ord4(min(n,990000u));')
        sub('lg(n),14,23','lg(n),14,22')
        if model.window==7:
            sub('ord4(min(n,990000u))','ord4(min(n,490000u))')
            sub('lg(n),14,22','lg(n),14,21')
        if model.window==8:
            sub('ord2(min(n/4,2000000u)),ord3(min(n/2,1000000u))','ord2(min(n/4,4000000u)),ord3(min(n/2,2000000u))')
    elif model.window==4:
        # Bound the node pool before insertion and shrink the indices in pairs.
        # The branch already has a path for rejecting splits when the pool fills.
        sub('37000000','17000000')
        sub('Table ord2(min(n/4,4000000u)),ord3(min(n/2,2000000u)),ord4(min(n,1000000u));',
            'Table ord2(min(n/4,1980000u)),ord3(min(n/2,980000u)),ord4(min(n,470000u));')
        sub('lg(n),14,22','lg(n),14,21')
        sub('1<<20','1<<19')
        sub('recent1[1<<19]','recent1[1<<18]')
        sub('pairTag[1<<19]','pairTag[1<<18]')
        sub('mix((a<<16)|node)>>13','mix((a<<16)|node)>>14')
    elif model.window:
        if model.base==0:raise ValueError('the literary template has one window')
        for old,new in zip((512,8192),((128,2048),(1024,16384),(256,16384))[model.window-1]):
            win='shortWin' if old==512 else 'longWin'
            sub(f'if(pos>={old}){win}.edit(cur[-{old}],depth[cur[-{old}]],-1);',
                f'if(pos>={new}){win}.edit(cur[-{new}],depth[cur[-{new}]],-1);')
    if model.extra&1:
        # More capacity for second-order contexts, fewer displaced rare prefixes.
        s=re.sub(r'Table ord2\(min\(n/4,\d+u\)\),ord3\(min\(n/2,\d+u\)\),ord4\(min\(n,\d+u\)\);',
           'Table ord2(min(n/3,8000000u)),ord3(min(n/2,4000000u)),ord4(min(n,2000000u));',s)
        s=s.replace('37000000','60000000').replace('lg(n),14,22','lg(n),14,23')
    if model.extra&2:
        s=s.replace('mt.len>=13','mt.len>=16').replace('mt.len<16','mt.len<22').replace('copy&&mt.len>=16','copy&&mt.len>=22')
    if model.extra>=4:
        from context import specialize
        s=specialize(s,model.base,model.extra)
    if model.extra>=64:
        from extensions import augment
        s=augment(s,model,model.extra>>6)
    if model.uses_roles():s=semantic(s,model)
    if model.window in (6,7,8):
        from packed import shrink
        s=shrink(s,{6:23000000,7:19000000,8:32000000}[model.window],10 if model.extra>=64 else 8)
    if form:
        from spelling import attach
        s=attach(s,form)
    return decoder_only(s) if decoder else s
