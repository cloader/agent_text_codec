// KPA9. Causal branch prediction with integer recurrent updates.
#include <immintrin.h>
#include <algorithm>
#include <vector>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
using namespace std;
using U=uint32_t;
using W=uint16_t;
using I=int16_t;
using B=uint8_t;
void check(bool ok){if(!ok)exit(2);}
int lg(U x){return 31-__builtin_clz(x|1);}
U mix(U x){x^=x>>16;x*=0x7feb352dU;x^=x>>15;x*=0x846ca68bU;return x^(x>>16);}
struct Range{
 U lo=0,hi=~0u,x=0;
 bool dec;
 Range(bool d):dec(d){if(d)for(int i=0;i<4;i++)read();}
 void read(){int v=getchar();check(v>=0);x=x*256+v;}
 int bit(int p,int b){
  U mid=lo+U((uint64_t(hi-lo)*p)>>16);
  if(dec)b=x<=mid;
  if(b)hi=mid;else lo=mid+1;
  while((lo^hi)<(1U<<24)){
   if(dec)read();else putchar(lo>>24);
   lo<<=8;hi=(hi<<8)|255;
  }
  return b;
 }
 void finish(){
  if(!dec)for(int i=0;i<4;i++){putchar(lo>>24);lo<<=8;}
  check(getchar()==EOF&&!ferror(stdin)&&!fflush(stdout));
 }
};
// Deterministic Q6 log2(c + 1/4), Q8 logits. The sigmoid table uses 2^(1/256).
I logs[65536];int sig[8193];
U pairs[65536];
void tables(){
 for(U i=0;i<65536;i++){
  U v=4*i+1;int k=lg(v);
  logs[i]=64*(k-2)+((v<<6)>>k)-64;
 }
 for(int i=0;i<256;i++)for(int j=0;j<256;j++){
  int bias=i&&j?0:j?96:i?-96:0;
  pairs[(i<<8)+j]=W(logs[j]-logs[i])|(U(W(bias))<<16);
 }
 uint64_t x=1ULL<<31;
 for(int i=0;i<=4096;i++){
  int q=max(1,int((1ULL<<47)/((1ULL<<31)+x)));
  sig[4096+i]=65536-q;sig[4096-i]=q;
  x+=(x*45489+(1<<23))>>24;
 }
}
struct alignas(64) Vec{ I v[32]{}; };
// Calibrate confidence by context reliability. Mirror the two bit outcomes.
struct Cal {
 int residual=0,seen=0;
 int bias(){return residual/(seen+320);}
 void update(int e){
  if(seen>=4096){residual/=2;seen/=2;}
  residual+=e;seen++;
 }
} adjust[16384][32];
// Integer SIMD. Both widths use the same rounding and the same reduction modulo 2^32.
#if defined(__AVX512BW__) && defined(__AVX512VNNI__)
constexpr int LANES=32;
using V=short __attribute__((vector_size(64),may_alias));
using L=int __attribute__((vector_size(64)));
V mul(V a,V b){return (V)_mm512_mulhrs_epi16((__m512i)a,(__m512i)b);}
V plusSat(V a,V b){return (V)_mm512_adds_epi16((__m512i)a,(__m512i)b);}
L madd(L s,V a,V b){return (L)_mm512_dpwssd_epi32((__m512i)s,(__m512i)a,(__m512i)b);}
int reduce(L x){return _mm512_reduce_add_epi32((__m512i)x);}
#else
constexpr int LANES=16;
using V=short __attribute__((vector_size(32),may_alias));
using L=int __attribute__((vector_size(32)));
V mul(V a,V b){return __builtin_ia32_pmulhrsw256(a,b);}
V plusSat(V a,V b){return __builtin_ia32_paddsw256(a,b);}
L madd(L s,V a,V b){return s+__builtin_ia32_pmaddwd256(a,b);}
int reduce(L x){auto a=x+__builtin_shufflevector(x,x,4,5,6,7,0,1,2,3);auto b=a+__builtin_shufflevector(a,a,2,3,0,1,6,7,4,5);return b[0]+b[1];}
#endif
V& vec(I* p){return *reinterpret_cast<V*>(p);}
V scale(V x){x=x>384?384:x;return x< -384?-384:x;}
extern W alphabet[65536];
W tokenId[65536],branchId[65536],natural[65536];
constexpr int D=256;
struct alignas(64) Emb {I v[D];};
// Combine position embeddings, learned word classes and a product of nearby words,
// using a learned diagonal forget gate. Limit credit assignment to K words.
struct Topic{
 static constexpr U K=8;
 Emb input[3][65536]{},output[65536]{},hidden{},grad{},decay{};
 Emb gate[65536]{},delta[K+1]{},old[K+1]{},coefficient[K+1]{};
 Emb common[512]{},second[32]{},ctx[128]{},cross[4096]{};
 static constexpr int width=9,w2=5,w3=7,cm2=6,cm3=6,cm4=5;
 U up(U a,U bits){return natural[a]>>(16-bits);}
 U buddy(U a,U b){
  return (up(a,6)<<6)|up(b,6);
 }
 Emb gclass[64]{};
 Emb ac[4096]{};
 Emb abc[4096]{};
 Emb bc[4096]{};
 Emb cf[1024]{};
 U tick{},slot{},hist[K+1][3]{};
 static constexpr int rate=64,frac=3,inrate=10,outrate=5,act=13,cm=12;
 V clip(V x){x=x>6144?6144:x;return x< -6144?-6144:x;}
 void init(U n,const W* sym){
  int w[]={0,16,24,30};
  for(U j=0;j<D;j++)decay.v[j]=w[j&3]*1024;
  int ini=96;
  for(U i=0;i<n;i++)for(U a=0;a<3;a++)for(U j=0;j<D;j++){
   U key=(sym[i]*3+a)*D+j;
   input[a][i].v[j]=16*((mix(key)&1?ini:-ini));
  }
  for(U i=0;i<n;i++)gate[i]=decay;
 }
 U bucket(U a){return up(a,width);}
 void begin(U a,U b,U c){
  slot=tick%(K+1);
  hist[slot][0]=a;hist[slot][1]=b;hist[slot][2]=c;
  for(int i=0;i<D;i+=LANES){
   V x=vec(input[0][a].v+i)+vec(input[1][b].v+i)+vec(input[2][c].v+i);
   x+=vec(common[bucket(a)].v+i);
   x+=vec(second[up(a,w2)].v+i);
   x=plusSat(x,vec(ctx[up(b,w3)].v+i));
   x=plusSat(x,vec(cross[buddy(a,b)].v+i));
   x=plusSat(x,vec(ac[(up(a,6)<<6)|up(c,6)].v+i));
   V pair=mul(vec(input[0][a].v+i),vec(input[1][b].v+i));
   x=plusSat(x,vec(abc[(up(a,4)<<8)|(up(b,4)<<4)|up(c,4)].v+i));
   x=plusSat(x,vec(bc[(up(b,6)<<6)|up(c,6)].v+i));
   x=plusSat(x,vec(cf[up(a,10)].v+i));
   auto &h=vec(hidden.v+i);
   vec(old[slot].v+i)=h;
   V r=plusSat(vec(gate[a].v+i),vec(gclass[up(a,6)].v+i));
   r=r>31744?31744:r;r=r< -30720?-30720:r;
   vec(coefficient[slot].v+i)=r;
   V raw=plusSat((plusSat(x,V{}+8))>>4,mul(pair,V{}+short(16384)));
   h=plusSat(raw,mul(h,r));
   vec(grad.v+i)=V{};
  }
 }
 int predict(U node){
  L z{};
  for(int i=0;i<D;i+=LANES)z=madd(z,vec(hidden.v+i),vec(output[node].v+i));
  return (reduce(z)>>act);
 }
 void learn(U node,int direct,int residual){
  int err=((8-frac)*direct+frac*residual)>>3;
  V e=V{}+short((err*outrate)>>9),ei=V{}+short(clamp((err*inrate)>>5,-32767,32767));
  for(int i=0;i<D;i+=LANES){
   auto &x=vec(output[node].v+i);
   vec(grad.v+i)+=mul(x,ei);
   x=scale(x+mul(vec(hidden.v+i),e));
  }
 }
 void end(){
  U past=(tick+1)%(K+1);
  delta[slot]=grad;
  if(tick++<K)return;
  for(int i=0;i<D;i+=LANES){
   V g=vec(grad.v+i);
   for(U j=0;j<K;j++){
    U ix=(slot+K+1-j)%(K+1),before=(ix+K)%(K+1);
    g=mul(g,vec(coefficient[ix].v+i));
    g=plusSat(g,vec(delta[before].v+i));
   }
   for(int t=0;t<3;t++){
    auto &x=vec(input[t][hist[past][t]].v+i);
    V m=g;
    if(t<2)m=plusSat(m,mul(vec(input[1-t][hist[past][1-t]].v+i),g)<<3);
    x=clip(plusSat(x,m));
   }
   U word=hist[past][0];
   auto change=[&](Emb &row,int f){
    auto &r=vec(row.v+i);
    r=clip(r+mul(g,V{}+short(f*1024)));
   };
   change(ac[(up(hist[past][0],6)<<6)|up(hist[past][2],6)],6);
   change(abc[(up(hist[past][0],4)<<8)|(up(hist[past][1],4)<<4)|up(hist[past][2],4)],5);
   change(bc[(up(hist[past][1],6)<<6)|up(hist[past][2],6)],5);
   change(cf[up(hist[past][0],10)],10);
   change(common[bucket(word)],cm);
   change(second[up(word,w2)],cm2);
   change(ctx[up(hist[past][1],w3)],cm3);
   change(cross[buddy(word,hist[past][1])],cm4);
   {
    auto& r=vec(gate[word].v+i);
    auto prev=vec(old[past].v+i);
    V q=mul((g>2047?2047:g< -2047?-2047:g)<<4,prev);
    q=q>4096?4096:q;q=q< -4096?-4096:q;
    q=mul(q<<2,V{}+short(rate*256));
    auto& extra=vec(gclass[up(word,6)].v+i);
    extra=plusSat(extra,mul(q,V{}+short(16*1024)));
    extra=extra>16384?16384:extra;extra=extra< -16384?-16384:extra;
    r=plusSat(r,q);
    r=r>31744?31744:r;r=r< -30720?-30720:r;
   }
  }
 }
} topic;
constexpr int HORIZON=64;
struct alignas(64) Cue { I v[HORIZON]; };
// Decayed recent-topic predictor. Apply a delayed backward sweep once per half-window.
struct Document{
 Cue in[65536]{},head[65536]{},state{},grad{},decay{},errlog[256]{};
 U words[256]{},t=0;
 static constexpr int width=16,ir=8,out=10,mixing=6,shift=14;
 V clip(V x){x=x>6144?6144:x;return x< -6144?-6144:x;}
 void init(U n,const W* sym){
  int ini=64;
  for(int j=0;j<HORIZON;j++)decay.v[j]=248*128;
  for(U i=0;i<n;i++)for(U j=0;j<HORIZON;j++)
   in[i].v[j]=16*(mix(sym[i]*HORIZON+j)&1?ini:-ini);
 }
 void read(U a){
  words[t&255]=a;
  for(int i=0;i<HORIZON;i+=LANES){
   auto &s=vec(state.v+i);
   s=((vec(in[a].v+i)+8)>>4)+mul(s,vec(decay.v+i));
   vec(grad.v+i)=V{};
  }
 }
 int predict(U node){
  L y{};
  for(int i=0;i<HORIZON;i+=LANES)
   y=madd(y,vec(state.v+i),vec(head[node].v+i));
  return (reduce(y)>>shift);
 }
 void learn(U node,int error,int own){
  int d=(mixing*error+(8-mixing)*own)>>3;
  V e=V{}+short((d*out)>>10),g=V{}+short((d*ir)>>6);
  for(int i=0;i<HORIZON;i+=LANES){
   auto& h=vec(head[node].v+i);
   vec(grad.v+i)+=mul(h,g);
   h=scale(h+mul(vec(state.v+i),e));
  }
 }
 __attribute__((noinline)) void end(){
  errlog[t&255]=grad;
  if(++t%width)return;
  U total=(t<U(2*width))?width:2*width;
  Cue g{};
  for(U j=0;j<total;j++){
   U id=(t-1-j)&255;
   for(int i=0;i<HORIZON;i+=LANES){
    auto &p=vec(g.v+i);
    p=plusSat(mul(p,vec(decay.v+i)),vec(errlog[id].v+i));
    if(j>=width){
     auto& v=vec(in[words[id]].v+i);
     v=clip(plusSat(v,p));
    }
   }
  }
 }
} doc;
#if defined(__AVX512F__)
constexpr int WAYS=16;
#else
constexpr int WAYS=8;
#endif
struct Correction{
 using Z=int __attribute__((vector_size(WAYS*4)));
 using T=unsigned __attribute__((vector_size(WAYS*4)));
 using F=float __attribute__((vector_size(WAYS*4)));
 static constexpr int width=17,rate=85,prior=7*256;
 static constexpr int sh=160*256;
 vector<int> bank;
 Z ids[16/WAYS]{},data[16/WAYS]{};
 Correction():bank(16u<<width){}
 int score(U node,U w,U b,U form,U dist,U same,U lastSign,int recent,int mr,int z,int head,U c){
  U key[16]={U(recent>0),min(same,10u)|((form&15)<<8),lg(1+dist)|((w>>11)<<8),w>>10,
      (w>>10)|((b>>10)<<6),U(z>0),lastSign,U(mr>0),U(head>0),form&255u,
      (w>>8)|(U(recent>0)<<8),U(mr>0)*2+U(recent>0),min(32u,dist),
      (w>>12)|(U(z>0)<<4),(w>>11)|((b>>12)<<5)|((c>>12)<<9),(w>>8)|((b>>8)<<8)};
  Z sum{},mulr=Z{}+rate;
  U h=mix(node);T loc{};for(int i=0;i<WAYS;i++)loc[i]=i;
  for(int j=0;j<16/WAYS;j++){
   T a;
   __builtin_memcpy(&a,key+j*WAYS,4*WAYS);
   T dst=a^h;
   {
    dst^=dst>>16;dst*=0x7feb352dU;dst^=dst>>15;dst*=0x846ca68bU;
    dst=(dst^(dst>>16))&((1u<<width)-1);
   }
   ids[j]=(Z)(dst+(loc<<width));loc+=WAYS;
#if defined(__AVX512F__)
   data[j]=(Z)_mm512_i32gather_epi32((__m512i)ids[j],bank.data(),4);
#else
   data[j]=(Z)_mm256_i32gather_epi32(bank.data(),(__m256i)ids[j],4);
#endif
   Z val=(data[j]>>16)*mulr,count=(data[j]&65535)+prior;
   // |numerator| < 2^23. IEEE binary32 division followed by truncation gives
   // the exact integer quotient here, including when it is already integral.
   sum+=__builtin_convertvector(__builtin_convertvector(val,F)/__builtin_convertvector(count,F),Z);
  }
  int result=0;for(int j=0;j<WAYS;j++)result+=sum[j];
  return clamp(result,-768,768);
 }
 void learn(int p,int bit){
  int var=(U(p)*U(65536-p)+(1u<<23))>>24;
  int err=(((bit<<16)-p)+128)>>8;
  for(int j=0;j<16/WAYS;j++){
   Z n=data[j]&65535,e=data[j]>>16;
   e=(n>=sh?e/2:e)+err;
   e=e>32000?32000:e;e=e< -32000?-32000:e;
   n=(n>=sh?n>>1:n)+var;
   Z result=n|(Z)((T)e<<16);
#if defined(__AVX512F__)
   _mm512_i32scatter_epi32(bank.data(),(__m512i)ids[j],(__m512i)result,4);
#else
   for(int k=0;k<WAYS;k++)bank[ids[j][k]]=result[k];
#endif
  }
 }
};
struct Learner{
 static constexpr int speed=4;
 vector<Vec> w;
 Learner():w(65536){}
 Vec *a[9];
 void choose(int i,int j,int k,int l,int m){
  a[0]=&w[i];a[1]=&w[512+j];a[2]=&w[2048+k];
  a[3]=&w[4096+l];a[4]=&w[12288+m];
 }
 int predict(Vec& f){
  L z{};
  for(int i=0;i<32;i+=LANES)
   for(auto p:a)z=madd(z,vec(f.v+i),vec(p->v+i));
  return (reduce(z)>>14)+4096;
 }
 void learn(Vec& f,int err){
  V e=V{}+short(clamp(err/speed,-32767,32767));
  for(int i=0;i<32;i+=LANES){
   V d=mul(vec(f.v+i),e);
   for(auto p:a){
    auto &x=vec(p->v+i);
    x=plusSat(x,d);
   }
  }
 }
};
// A Patricia trie for each context. Non-branching paths occupy no nodes.
constexpr U LEAF=1u<<31;
// A branch pointer stores a four-bit split level above its 27-bit pool index.
// Recycle a discarded two-symbol tree. Freeze new splits at the global pool cap.
struct Branch{ U child[2]; W rep; B n[2]; };
struct Pool{
 Branch* p=nullptr;
 U freeptr=~0u,used=0;
 ~Pool(){delete[] p;}
 void init(U n){p=new Branch[min(78000000u,n*8+8)];}
 Branch& operator[](U i){return p[i];}
 void give(U ptr){
  if(ptr&LEAF)return;
  U x=ptr&0x7ffffff;
  p[x].child[0]=freeptr;freeptr=x;
 }
 U add(){
  if(freeptr!=~0u){U id=freeptr;freeptr=p[id].child[0];return id;}
  return used++;
 }
} pool;
struct Root{U ptr;W count,tag;};
struct Table{
 vector<Root> t;
 U mask;
 Table(U n){
  U s=1u<<clamp(lg(n)+1,15,25);
  mask=s-4;t.resize(s);
 }
 __attribute__((noinline)) Root* get(U h){
  auto p=&t[h&mask];
  W tag=W(h>>16);
  Root *q=p;
  for(int i=0;i<4;i++){
   if(!p[i].count||p[i].tag==tag){p[i].tag=tag;return p+i;}
   if(p[i].count<q->count)q=p+i;
  }
  if(q->count>2)return nullptr;
  pool.give(q->ptr);*q={0,0,tag};return q;
 }
};
struct Path{
 U *link;
 W cnt,rep,level,dual;
 Branch *split;
 void load(U *p,U c){
  link=p;cnt=c;
  U id=*p;
  if(id&LEAF){rep=W(id);level=0;dual=0;}
  else{auto& b=pool[id&0x7ffffff];rep=b.rep;level=1u<<(id>>27);split=&b;dual=(U(b.n[0])<<8)+b.n[1];}
 }
 void start(Root *r){
  if(!r||!r->count){cnt=0;link=r?&r->ptr:nullptr;}
  else load(&r->ptr,r->count);
 }
 // On a new edge, save the split and fill in the final symbol after decoding.
 // Suppress redundant counts when a longer suffix already models this prefix.
 void advance(U mask,int bit,bool update){
  if(!cnt)return;
  if(level==mask){
   auto& b=*split;auto* freq=b.n;U c=freq[bit];
   if(update&&c==255){for(int i=0;i<2;i++)freq[i]=(freq[i]+1)>>1;}
   if(update||c<3)freq[bit]++;
   load(&b.child[bit],c);
  }else if(bool(rep&mask)!=bool(bit)){
   if(pool.used>=78000000){level=0;cnt=0;link=nullptr;return;}
   U id=pool.add();
   auto& b=pool[id]; b.rep=rep;id|=(U(lg(mask))<<27u);
   b.child[1-bit]=*link;b.n[1-bit]=cnt;b.n[bit]=1;*link=id;
   link=&b.child[bit];level=0;cnt=0;
  }
 }
 void finish(Root *r,W code){
  if(!r)return;
  if(!cnt&&link)*link=LEAF|code;
  if(r->count<255)r->count++;
 }
};
// Window counts are indexed by a node of the file-specific prefix tree.
struct Recent{
 W n[65536][2]{};
 __attribute__((noinline)) void edit(W code,B depth,int v){
  U j=1;
  for(int i=15;i>=16-depth;--i){
   int b=(code>>i)&1;
   n[j][b]+=v;j=j*2+b;
  }
 }
} shortWin;
// Compare age of the most recent 0 and 1 branches, globally and after a given character.
// The character-conditioned cache is direct mapped and discards old collisions.
struct Last {
 U pos[2];
 int odds(U t){
  int x=logs[min(65535u,t-pos[0]+1)],y=logs[min(65535u,t-pos[1]+1)];
  return (x-y)/2;
 }
} occurrence[65536],recent1[1<<19];
W pairTag[1<<19];
struct Match{
 vector<U> last;
 U mask,at=0,len=0;
 U prob[512][2]{};
 Match(U n){
  mask=(1u<<clamp(lg(n),14,23))-1;last.resize(mask+1);
 }
 __attribute__((noinline)) void search(const W *s,U pos){
  U h=983231;
  for(U j=1;j<=12&&j<=pos;j++){
   h=h*2654435761u+s[pos-j];
   if(j!=3&&j!=6&&j!=12)continue;
   U k=mix(h)&mask, q=last[k];last[k]=pos;
   if(!q||q>=pos||len>=32||at==q)continue;
   U l=0;
   while(l<q&&l<48&&s[q-1-l]==s[pos-1-l])++l;
   if(l>len){len=l;at=q;}
  }
 }
 bool shortcut(Range& ar,U pos,W actual,W guess){
  U i=(len<16?len:12+lg(len))*8+min(7,lg(pos-at)/3);
  auto &p=prob[i];
  bool yes=ar.bit(int((uint64_t(p[1]+3)*65536)/(p[0]+p[1]+4)),actual==guess);
  if(++p[yes]>=4096){p[0]>>=1;p[1]>>=1;}
  return yes;
 }
 void update(W actual,W guess){
  if(len&&actual==guess){len++;at++;}else{len=0;at=0;}
 }
};
W alphabet[65536],symbol[131072];
B depth[65536],kind[65536];
Root global,ord1[65536],skip[65536];
int signbitof(int x){return (x>0)-(x<0);}
template<bool dec> void run(U n,int mode){
 U num=0;check(fread(&num,4,1,stdin)==1&&num>=2&&num<=65536);
 U next=0;
 for(U i=0;i<num;i++){
  int d=getchar();check(d>0&&d<=16);
  U span=1u<<(16-d);check(next<65536&&!(next&(span-1)));
  alphabet[i]=next;depth[next]=d;symbol[(65536+next)>>(16-d)]=i;
  next+=span;
 }
 check(next==65536);
 U form=0;
 for(U i=0;i<num;i++){
  U x=0;check(fread(&x,4,1,stdin)==1);
  U word=alphabet[i];
  B type=(x>=48&&x<=57)?1:(x>=97&&x<=122)?2:(x>=65&&x<=90)?3:
    x==10?4:x<=32||x==0x3000?5:x<128?6:x>=0x4e00&&x<=0x9fff?8+(word>>13):7;
  kind[word]=type;
 }
 pool.init(n);Range ar(dec);
 vector<W> s(n+16);
 W* data=s.data()+16;
 U nc=0;
 for(U i=0;i<num;i++){
  tokenId[alphabet[i]]=i;
  U p=(65536u+alphabet[i])>>(16-depth[alphabet[i]]);
  while((p>>=1))branchId[p]=1;
 }
 for(U i=1;i<65536;i++)if(branchId[i])branchId[i]=++nc;
 check(nc+1==num);
 // Put high-level branches and short-code words together in memory.
 U counts[18]{};
 for(U i=0;i<num;i++)++counts[depth[alphabet[i]]+1];
 for(int i=1;i<=17;i++)counts[i]+=counts[i-1];
 for(U i=0;i<num;i++){
  W code=alphabet[i],r=counts[depth[code]]++;
  natural[r]=code;tokenId[code]=r;
 }
 topic.init(num,natural);doc.init(num,natural);
 Match mt(n);Learner learner;
 Table ord2(min(n/4,2000000u)),ord3(min(n/2,4000000u)),ord4(min(n,4000000u));
 vector<Root> syntax(65536),phrase(256);
 vector<U> last1(65536),last2(1<<20);
 if(!dec)check(fread(data,2,n,stdin)==n);
 Correction corrModel;
 U same=0,dist=0,lastSign=0;
 for(U pos=0;pos<n;pos++){
  W in=0;
  if(!dec){in=data[pos];data[pos]=0;check(in<num);in=alphabet[in];}
  W *cur=data+pos;
  U a=cur[-1],b=cur[-2],c=cur[-3],d=cur[-4];
  U near2=mix(a+(b<<16))&((1<<20)-1);
  U ab=a+(b<<16),abc=mix(ab)^c;
  __builtin_prefetch(ord2.t.data()+(mix(ab)&ord2.mask));
  __builtin_prefetch(ord3.t.data()+(mix(abc)&ord3.mask));
  __builtin_prefetch(ord4.t.data()+(mix(mix(abc)^d)&ord4.mask));
  __builtin_prefetch(syntax.data()+(form&65535u));
  __builtin_prefetch(last2.data()+near2);
  __builtin_prefetch(&ord1[a]);__builtin_prefetch(&skip[b]);
  mt.search(data,pos);
  W guess=mt.len?data[mt.at]:0;
  W out=0;
  bool copy=mt.len>=13&&mt.shortcut(ar,pos,in,guess);
  if(copy)out=guess;
  same=kind[a]==kind[b]?same+1:1;
  dist=kind[a]==4?0:dist+1;
  if(kind[a]<8&&kind[a]!=4&&kind[a]!=5)lastSign=a;
  if(!copy||mt.len<16){
   auto mr=&phrase[a>>8];
   Path aux{};aux.start(mr);
   Root *r[7]={&global,ord1+a,ord2.get(mix(ab)),ord3.get(mix(abc)),ord4.get(mix(mix(abc)^d))};
   r[5]=skip+b;
   r[6]=&syntax[form&65535u];
   Path paths[7]{};
   int start=0;
   for(int j=0;j<7;j++){paths[j].start(r[j]);if(j<=4&&paths[j].cnt)start=j;}
   U node=1;U i0=tokenId[a],i1=tokenId[b],i2=tokenId[c];doc.read(i0);topic.begin(i0,i1,i2);
   U seen[2]={last1[a],last2[near2]};
   int how[2]={0,0};W previous[2]={};
   for(int j=0;j<2;j++)if(seen[j])how[j]=max(1,16-lg(1+pos-seen[j])),previous[j]=data[seen[j]-1];
   bool ok=mt.len>0;
   int leader=start;
   for(int t=0;t<16;t++){
    U k=mix((a<<16)|node)>>13;
    Last& rm=recent1[k];Last& lm=occurrence[node];
    if(pairTag[k]!=a){rm={};pairTag[k]=a;}
    U mask=32768u>>t;
    int bit=0;
    if(copy)bit=!!(guess&mask);
    else{
     Vec f;
     while(leader&&!paths[leader].cnt)--leader;
     int best=leader;
     auto &prime=paths[best];
     int pure=prime.cnt&&prime.level!=mask;
     int total=!prime.cnt?0:pure?prime.cnt:(prime.dual>>8)+(prime.dual&255);
     #pragma GCC unroll 7
     for(int j=0;j<7;j++){
      auto &h=paths[j];int pos=j==6?10:j;
      U code=h.level==mask?h.dual:(h.rep&mask)?h.cnt:h.cnt<<8;
      U packed=pairs[code];
      __builtin_memcpy(f.v+2*pos,&packed,4);
     }
     {
      int x=shortWin.n[node][0],y=shortWin.n[node][1];
      f.v[22]=logs[y]-logs[x];f.v[23]=(!x||!y)?signbitof(y-x)*96:0;
      int o=lm.odds(pos),u=rm.odds(pos);
      f.v[12]=o;f.v[13]=signbitof(o)*96;
      f.v[18]=u;f.v[19]=signbitof(u)*96;
     }
     if(ok){
      int side=(guess&mask)?1:-1;
      f.v[26]=side*int(min(12u,mt.len)*32);
     }
     f.v[27]=96;
     {
      for(int j=0;j<2;j++)if(how[j]){
       int side=(previous[j]&mask)?1:-1;
       f.v[28+2*j]=side*96;f.v[29+2*j]=side*how[j]*12;
      }
     }
     int context=best*2+pure;
     learner.choose(context*32+start*4+ok*2+(t==0),
                    context*128+lg(total)*8+min(t,7),
                    context*128+(a>>9),
                    context*512+min(511u,node),
                    context*1024+min(7,lg(total))*128+min(15,t)*8+min(7,lg(r[best]?r[best]->count:0)));
     learner.a[5]=&learner.w[24576+(context<<8)+(form&255u)];
     learner.a[6]=&learner.w[40960+(context<<11)+(a>>5)];
     learner.a[7]=&learner.w[32768+(context<<8)+((form&15)<<4)+min(15u,same)];
     learner.a[8]=&learner.w[36864+(context<<8)+((a>>12)<<4)+(b>>12)];
     f.v[14]=best?f.v[best*2]:0;
     if(best&&pure)f.v[15]=signbitof(f.v[14])*min(8,lg(r[best]->count))*24;
     U atom=aux.level==mask?aux.dual:(aux.rep&mask)?aux.cnt:aux.cnt<<8;
     U part=pairs[atom];
     __builtin_memcpy(f.v+24,&part,4);
     if(best&&pure)f.v[16]=signbitof(f.v[best*2])*t*16;
     U ix=branchId[node];int z=topic.predict(ix),global=doc.predict(ix);
     f.v[17]=clamp(global/4,-640,640);
     f.v[1]=clamp(z/4,-640,640);
     int delta=corrModel.score(node,a,b,form,dist,same,lastSign,f.v[12],f.v[18],z,global,c);
     int orig=learner.predict(f);
     int p=sig[clamp(orig+delta,0,8192)];
     int q=min(p,65536-p),side=p>32768?-1:1;
     int bin=(15-lg(q))*2+((q>>(max(0,lg(q)-1)))&1);
     auto& u=adjust[context*128+min(15,lg(total))*8+min(7,t)][bin];
     auto& v=adjust[2048+context*512+min(511u,node)][bin];
     int bu=u.bias(),corr=bu+v.bias();
     int pc=p+side*clamp(corr,-q*3/4,q*2);
     bit=ar.bit(clamp(pc,1,65535),!!(in&mask));
     corrModel.learn(p,bit);
     int err=bit*65536-p;
     u.update(err*side);v.update(err*side-bu);
     doc.learn(ix,err,bit*65536-sig[clamp(4096+global,0,8192)]);learner.learn(f,err);topic.learn(ix,bit*65536-sig[clamp(4096+z,0,8192)],err);
    }
    shortWin.n[node][bit]++;
    for(int j=0;j<2;j++)
     if(how[j]&&bit!=!!(previous[j]&mask))how[j]=0;
    ok=ok&&(bit==!!(guess&mask));
    out|=bit*mask;
    #pragma GCC unroll 7
    for(int j=0;j<7;j++)paths[j].advance(mask,bit,j>=4||!paths[j+1].cnt);
    aux.advance(mask,bit,true);
    rm.pos[bit]=lm.pos[bit]=pos;node=node*2+bit;
    if(depth[out]==t+1)break;
   }
   aux.finish(mr,out);doc.end();topic.end();
   check(depth[out]&&node==((65536u+out)>>(16-depth[out])));
   for(int j=0;j<7;j++)paths[j].finish(r[j],out);
  }
  {
   if(pos>=512)shortWin.edit(cur[-512],depth[cur[-512]],-1);
   if(copy&&mt.len>=16){shortWin.edit(out,depth[out],1);}
  }
  {
   last1[a]=last2[near2]=pos+1;
   form=(form<<4)|kind[out];
  }
  mt.update(out,guess);*cur=out;
  if(!dec)check(in==out);
 }
 if(dec){for(U i=0;i<n;i++){U x=data[i];data[i]=symbol[(65536u+x)>>(16-depth[x])];}check(fwrite(data,2,n,stdout)==n);}
 ar.finish();
}
int main(int argc,char** argv){
 check(argc==4);
 U n=strtoul(argv[2],nullptr,10);int mode=atoi(argv[3]);
 check(n<=64000000&&mode==7);
 tables();if(argv[1][0]=='d')run<true>(n,mode);else run<false>(n,mode);
}
