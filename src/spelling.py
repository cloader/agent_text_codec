"""Generate word-form sharing rules from the alphabet carried by one archive.
The same small dictionary produces a first code point, a last code point and
a length for each symbol. No body text or external lexicon is consulted.
"""
from __future__ import annotations
def sides(labels):
    import struct
    return b''.join(struct.pack('<I',(ord(t[0])<<4)|(len(t)-1))for t in labels)

def attach(text,variant):
    def sub(before,after):
        nonlocal text
        if text.count(before)!=1:raise ValueError('unexpected form-model insertion: '+before)
        text=text.replace(before,after)
    # Use all 16 bits for detecting single-character aliases. A collision only
    # joins classes. It cannot affect which symbol a decoded code represents.
    sub('struct Topic{','''W front[65536],rear[65536];B spanCP[65536];
U aliasCode[65536];
struct Topic{''')
    sub(' kind[word]=type;', ' rear[word]=W(x^(x>>16));kind[word]=type;')
    sub(' pool.init(n);Range ar(dec);',''' for(U j=0;j<num;j++){
  U raw=0;check(fread(&raw,4,1,stdin)==1);
  U word=alphabet[j];spanCP[word]=raw&15;U cp=raw>>4;
  front[word]=W(cp^(cp>>16));if(!spanCP[word])aliasCode[front[word]]=word+1;
 }
 pool.init(n);Range ar(dec);''')
    # An index is calculated once for a past position, then reused when
    # updating its embedding several predictions later.
    bank={
        1:[('mix(rear[A])&8191',8192,16),('mix(front[A])&8191',8192,10)],
        2:[('mix(rear[A])&8191',8192,14),('mix(rear[B0])&4095',4096,10),
           ('mix(rear[A]|(U(rear[B0])<<16))&4095',4096,6)],
        3:[('mix(rear[A])&4095',4096,12),
           ('mix(front[A]|(U(rear[B0])<<16))&8191',8192,6),
           ('(spanCP[A]<<8)|(spanCP[B0]<<4)|spanCP[C0]',4096,4),
           ('((A>>9)<<4)|spanCP[A]',2048,9)],
        4:[],
        5:[('mix(rear[A])&8191',8192,12),
           ('((A>>10)<<6)|(lastClass(B0)>>10)',4096,6),
           ('((lastClass(A)>>10)<<6)|(B0>>10)',4096,6)]
    }[variant]
    if variant==5:
        sub('struct Topic{','''U lastClass(U w){U z=aliasCode[rear[w]];return z?z-1:w;}
struct Topic{''')
    extra='';prepare='';use='';train=''
    if bank:
        extra=' U pen[K+1]['+str(len(bank))+']{};\n'
        prepare='  U A=natural[a],B0=natural[b],C0=natural[c];\n'
        for j,(index,number,weight) in enumerate(bank):
            name='piece'+str(j)
            extra+=f' Emb {name}[{number}]{{}};\n'
            prepare+=f'  pen[slot][{j}]=({index});\n'
            use+=f'   x=plusSat(x,vec({name}[pen[slot][{j}]].v+i));\n'
            train+=f'   change({name}[pen[past][{j}]],{weight});\n'
    if variant in (4,5):
        # When a compound ends in a single-character token, tie a fraction of
        # its influence to the same vector used for that standalone token.
        extra+=' U alias[K+1][2]{};\n'
        prepare+='''  U glyph=natural[a];
  alias[slot][0]=spanCP[glyph]?aliasCode[rear[glyph]]:0;
  alias[slot][1]=spanCP[glyph]?aliasCode[front[glyph]]:0;
'''
        use+='''   for(int j=0;j<2;j++){
    U z=alias[slot][j];if(z)x=plusSat(x,mul(vec(input[j][tokenId[z-1]].v+i),(j?(V{}+short(9216)):(V{}+short(16384)))));
   }
'''
        train+='''   for(int j=0;j<2;j++){
    U z=alias[past][j];if(z)change(input[j][tokenId[z-1]],j?9:16);
   }
'''
    sub(' void init(U n,const W* sym){\n  int w[]=',extra+' void init(U n,const W* sym){\n  int w[]=')
    sub('  slot=tick%(K+1);','  slot=tick%(K+1);\n'+prepare)
    sub('   auto &h=vec(hidden.v+i);',use+'   auto &h=vec(hidden.v+i);')
    sub('   change(common[bucket(word)],cm);',train+'   change(common[bucket(word)],cm);')
    return text
