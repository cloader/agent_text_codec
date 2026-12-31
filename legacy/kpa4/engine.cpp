// KPA4. Shared integer prediction engine. Little-endian x86-64 / AVX2.
#include <algorithm>
#include <array>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <string>
#include <cstring>
#include <stdexcept>
#include <vector>
#include <immintrin.h>
#pragma GCC target("avx2,bmi,bmi2,lzcnt,popcnt")
using namespace std;
using U=uint32_t;
using W=uint16_t;
using I=int16_t;
using B=uint8_t;
void check(bool ok){if(!ok)throw runtime_error("KPA4 stream");}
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
int logs[65536],sig[8193];
void tables(){
 for(U i=0;i<65536;i++){
  U v=4*i+1;int k=lg(v);
  logs[i]=64*(k-2)+((v<<6)>>k)-64;
 }
 uint64_t x=1ULL<<31;
 for(int i=0;i<=4096;i++){
  int q=max(1,int((1ULL<<47)/((1ULL<<31)+x)));
  sig[4096+i]=65536-q;sig[4096-i]=q;
  x+=(x*45489+(1<<23))>>24;
 }
}
struct alignas(32) Vec{ I v[32]{}; };
// Calibrate confidence by context reliability. Mirror the two bit outcomes.
struct Cal {
 int residual=0,seen=0;
 int bias(){return residual/(seen+320);}
 void update(int e){
  if(seen>=4096){residual/=2;seen/=2;}
  residual+=e;seen++;
 }
} adjust[16384][32];
// Auxiliary predictive low-rank factorization trained as a separate bit predictor.
// Previous symbol, penultimate symbol and hashed bigram contribute embeddings.
// A leaky state remembers earlier inputs. Clip integer weights, truncate gradients at one step.
constexpr int D=64;
struct alignas(32) Emb {I v[D];};
struct Topic{
 Emb input[3][65536]{},output[65536]{},hidden{},grad{};
 void init(){
  for(U i=0;i<65536;i++)for(U a=0;a<3;a++)for(U j=0;j<D;j++)
    input[a][i].v[j]=mix((i*3+a)*D+j)&1?96:-96;
 }
 static __m256i scale(__m256i v){
  return _mm256_max_epi16(_mm256_set1_epi16(-384),_mm256_min_epi16(_mm256_set1_epi16(384),v));
 }
 void begin(U a,U b,U c){
  for(int j=0;j<D;j++){
   hidden.v[j]=input[0][a].v[j]+input[1][b].v[j]+input[2][c].v[j]+(hidden.v[j]>>1);
   grad.v[j]=0;
  }
 }
 int predict(U node){
  __m256i s=_mm256_setzero_si256();
  for(int i=0;i<D;i+=16){
   auto v=_mm256_load_si256((const __m256i*)(hidden.v+i));
   s=_mm256_add_epi32(s,_mm256_madd_epi16(v,_mm256_load_si256((const __m256i*)(output[node].v+i))));
  }
  auto z=_mm_add_epi32(_mm256_castsi256_si128(s),_mm256_extracti128_si256(s,1));
  z=_mm_add_epi32(z,_mm_srli_si128(z,8));z=_mm_add_epi32(z,_mm_srli_si128(z,4));
  return _mm_cvtsi128_si32(z)>>13;
 }
 void learn(U node,int err){
  __m256i e=_mm256_set1_epi16(err>>5);
  for(int i=0;i<D;i+=16){
   auto t=(__m256i*)(output[node].v+i);
   auto g=(__m256i*)(grad.v+i);
   auto v=_mm256_load_si256((const __m256i*)(hidden.v+i));
   auto x=_mm256_load_si256(t);
   _mm256_store_si256(g,_mm256_add_epi16(_mm256_load_si256(g),_mm256_mulhrs_epi16(x,e)));
   _mm256_store_si256(t,scale(_mm256_add_epi16(x,_mm256_mulhrs_epi16(v,e))));
  }
 }
 void end(U a,U b,U c){
  U ids[3]={a,b,c};
  for(int i=0;i<D;i+=16){
   auto g=_mm256_load_si256((__m256i*)(grad.v+i));
   for(int t=0;t<3;t++){
    auto p=(__m256i*)(input[t][ids[t]].v+i);
    _mm256_store_si256(p,scale(_mm256_add_epi16(_mm256_load_si256(p),g)));
   }
  }
 }
} topic;
struct Learner{
 vector<Vec> w;
 Learner():w(32768){}
 Vec *a[5];
 void choose(int i,int j,int k,int l,int m){
  a[0]=&w[i];a[1]=&w[512+j];a[2]=&w[2048+k];
  a[3]=&w[4096+l];a[4]=&w[12288+m];
 }
 int predict(const Vec& f){
  __m256i s=_mm256_setzero_si256();
  for(int i=0;i<32;i+=16){
   auto v=_mm256_load_si256((const __m256i*)(f.v+i));
   for(auto p:a)s=_mm256_add_epi32(s,_mm256_madd_epi16(v,_mm256_load_si256((__m256i*)(p->v+i))));
  }
  auto z=_mm_add_epi32(_mm256_castsi256_si128(s),_mm256_extracti128_si256(s,1));
  z=_mm_add_epi32(z,_mm_srli_si128(z,8));z=_mm_add_epi32(z,_mm_srli_si128(z,4));
  int t=_mm_cvtsi128_si32(z);
  return sig[clamp((t>>12)+4096,0,8192)];
 }
 void learn(const Vec& f,int err){
  __m256i e=_mm256_set1_epi16(err/8);
  for(int i=0;i<32;i+=16){
   auto v=_mm256_load_si256((const __m256i*)(f.v+i));
   auto d=_mm256_mulhrs_epi16(v,e);
   for(auto p:a){
    auto t=(__m256i*)(p->v+i);
    _mm256_store_si256(t,_mm256_adds_epi16(_mm256_load_si256(t),d));
   }
  }
 }
};
// A Patricia trie for each context. Non-branching paths occupy no nodes.
constexpr U LEAF=1u<<31;
// A branch pointer stores a four-bit split level above its 27-bit pool index.
// Freeze new splits at the pool cap. Existing transitions still learn.
struct Branch{ U child[2]; W rep; B n[2]; };
struct Pool{
 static constexpr U shift=18, mask=(1u<<shift)-1;
 vector<Branch*> page;
 U used=0;
 ~Pool(){for(auto p:page)delete[] p;}
 Branch& operator[](U i){return page[i>>shift][i&mask];}
 U add(){
  check(used<78000000);
  if(!(used&mask))page.push_back(new Branch[mask+1]);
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
 Root* get(U h){
  auto p=&t[h&mask];
  W tag=W(h>>16);
  Root *q=p;
  for(int i=0;i<4;i++){
   if(!p[i].count||p[i].tag==tag){p[i].tag=tag;return p+i;}
   if(p[i].count<q->count)q=p+i;
  }
  if(q->count>2)return nullptr;
  *q={0,0,tag};return q;
 }
};
struct Path{
 U *link;
 U cnt,rep,level;
 B *freq;
 void load(U *p,U c){
  link=p;cnt=c;
  U id=*p;
  if(id&LEAF){rep=W(id);level=0;}
  else{auto& b=pool[id&0x7ffffff];rep=b.rep;level=1u<<(id>>27);freq=b.n;}
 }
 void start(Root *r){
  if(!r||!r->count){cnt=0;link=r?&r->ptr:nullptr;}
  else load(&r->ptr,r->count);
 }
 void stats(U mask,int &x,int &y)const{
  if(!cnt)x=y=0;
  else if(level==mask){x=freq[0];y=freq[1];}
  else {y=(rep&mask)?cnt:0;x=cnt-y;}
 }
 // On a new edge, save the split and fill in the final symbol after decoding.
 void advance(U mask,int bit){
  if(!cnt)return;
  if(level==mask){
   auto& b=pool[*link&0x7ffffff];U c=freq[bit];
 
   if(c==255){for(int i=0;i<2;i++)freq[i]=(freq[i]+1)>>1;}
   freq[bit]++;
   load(&b.child[bit],c);
  }else if(bool(rep&mask)!=bool(bit)){
   if(pool.used>=78000000){cnt=0;link=nullptr;return;}
   U id=pool.add();
   auto& b=pool[id]; b.rep=rep;id|=(U(lg(mask))<<27u);
   b.child[1-bit]=*link;b.n[1-bit]=cnt;b.n[bit]=1;*link=id;
   link=&b.child[bit];cnt=0;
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
 void edit(W code,B depth,int v){
  U j=1;
  for(int i=15;i>=16-depth;--i){
   int b=(code>>i)&1;
   n[j][b]+=v;j=j*2+b;
  }
 }
} shortWin,longWin;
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
  mask=(1u<<clamp(lg(n),14,24))-1;last.resize(mask+1);
 }
 void search(const W *s,U pos){
  U h=983231;
  for(U j=1;j<=12&&j<=pos;j++){
   h=h*2654435761u+s[pos-j];
   if(j!=3&&j!=6&&j!=12)continue;
   U k=mix(h)&mask, q=last[k];last[k]=pos;
   if(!q||len>=32||at==q)continue;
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
void run(bool dec,U n,int mode){
 U num=0;check(fread(&num,4,1,stdin)==1&&num>=2&&num<=65536);
 U next=0;
 for(U i=0;i<num;i++){
  int d=getchar();check(d>0&&d<=16);
  U span=1u<<(16-d);check(next<65536&&!(next&(span-1)));
  alphabet[i]=next;depth[next]=d;symbol[(65536+next)>>(16-d)]=i;
  next+=span;
 }
 check(next==65536);
 bool structure=mode&4;
 U form=0;
 for(U i=0;i<num;i++){
  U x=0;check(fread(&x,4,1,stdin)==1);
  U word=alphabet[i];
  B type=(x>=48&&x<=57)?1:(x>=97&&x<=122)?2:(x>=65&&x<=90)?3:
    x==10?4:x<=32||x==0x3000?5:x<128?6:x>=0x4e00&&x<=0x9fff?8+(word>>13):7;
  kind[word]=type;
 }
 Range ar(dec);
 vector<W> s(n+16);
 W* data=s.data()+16;
 bool lz=(mode&1), extras=(mode&2);
 topic.init();
 Match mt(lz?n:0);Learner learner;
 Table ord2(min(n/4,4000000u)),ord3(min(n/2,8000000u)),ord4(min(n,8000000u));
 Table syntax(structure?min(n/5,1800000u):0);
 vector<U> last1(65536),last2(1<<20);
 for(U pos=0;pos<n;pos++){
  W in=0;
  if(!dec){check(fread(&in,2,1,stdin)==1&&in<num);in=alphabet[in];}
  W *cur=data+pos;
  U a=cur[-1],b=cur[-2],c=cur[-3],d=cur[-4];
  U near2=mix(a+(b<<16))&((1<<20)-1);
  if(lz)mt.search(data,pos);
  W guess=mt.len?data[mt.at]:0;
  W out=0;
  bool copy=mt.len>=13&&mt.shortcut(ar,pos,in,guess);
  if(copy)out=guess;
  if(!copy||mt.len<16){
   U ab=a+(b<<16),abc=mix(ab)^c;
   Root *r[7]={&global,ord1+a,ord2.get(mix(ab)),ord3.get(mix(abc)),ord4.get(mix(mix(abc)^d))};
   if(extras){
    r[5]=skip+b;
   }
   if(structure){
    r[6]=syntax.get(mix(form&0xfffffu));
   }
   Path paths[7]{};
   int start=0;
   for(int j=0;j<7;j++){paths[j].start(r[j]);if(j<=4&&paths[j].cnt)start=j;}
   U node=1;topic.begin(a,b,mix(ab)>>16);
   U seen[2]={last1[a],last2[near2]};
   int how[2]={0,0};
   for(int j=0;j<2;j++)if(seen[j])how[j]=max(1,16-lg(1+pos-seen[j]));
   bool ok=mt.len>0;
   for(int t=0;t<16;t++){
    U k=mix((a<<16)|node)>>13;
    Last& rm=recent1[k];Last& lm=occurrence[node];
    if(pairTag[k]!=a){rm={};pairTag[k]=a;}
    U mask=32768u>>t;
    int bit=0;
    if(copy)bit=!!(guess&mask);
    else{
     Vec f;
     int best=0,pure=0,total=0;
     #pragma GCC unroll 7
     for(int j=0;j<7;j++){
      int x,y;paths[j].stats(mask,x,y);
      if(!x&&!y)continue;
      int idx=j==6?20:j*2;
      int l=logs[y]-logs[x];
      f.v[idx]=l;
      if(!x||!y)f.v[idx+1]=y?96:-96;
      if(j<=4){best=j;pure=!x||!y;total=x+y;}
     }
     if(extras){
      int x=shortWin.n[node][0],y=shortWin.n[node][1];
      f.v[22]=logs[y]-logs[x];f.v[23]=(!x||!y)?signbitof(y-x)*96:0;
      x=longWin.n[node][0];y=longWin.n[node][1];
      f.v[24]=logs[y]-logs[x];
      int o=lm.odds(pos),u=rm.odds(pos);
      f.v[12]=o;f.v[13]=signbitof(o)*96;
      f.v[18]=u;f.v[19]=signbitof(u)*96;
     }
     if(ok){
      int side=(guess&mask)?1:-1;
      f.v[25]=side*96;f.v[26]=side*int(min(12u,mt.len)*32);
     }
     f.v[27]=96;
     if(structure){
      for(int j=0;j<2;j++)if(how[j]){
       int side=(data[seen[j]-1]&mask)?1:-1;
       f.v[28+2*j]=side*96;f.v[29+2*j]=side*how[j]*12;
      }
     }
     int context=best*2+pure;
     learner.choose(context*32+start*4+ok*2+(t==0),
                    context*128+lg(total)*8+min(t,7),
                    context*128+(a>>9),
                    context*512+min(511u,node),
                    context*1024+min(7,lg(total))*128+min(15,t)*8+min(7,lg(r[best]?r[best]->count:0)));
     f.v[14]=best?f.v[best*2]:0;
     if(best&&pure){
      int s=signbitof(f.v[14]);
      f.v[15]=s*min(8,lg(r[best]->count))*24;f.v[16]=s*t*16;
     }
     int z=topic.predict(node);
     f.v[1]=clamp(z/4,-640,640);
     int p=learner.predict(f);
     int q=min(p,65536-p),side=p>32768?-1:1;
     int bin=(15-lg(q))*2+((q>>(max(0,lg(q)-1)))&1);
     auto& u=adjust[context*128+min(15,lg(total))*8+min(7,t)][bin];
     auto& v=adjust[2048+context*512+min(511u,node)][bin];
     int bu=u.bias(),corr=bu+v.bias();
     int pc=p+side*clamp(corr,-q*3/4,q*2);
     bit=ar.bit(clamp(pc,1,65535),!!(in&mask));
     int err=bit*65536-p;
     u.update(err*side);v.update(err*side-bu);
     learner.learn(f,err);topic.learn(node,bit*65536-sig[clamp(4096+z,0,8192)]);
    }
    if(structure)for(int j=0;j<2;j++)
     if(how[j]&&bit!=!!(data[seen[j]-1]&mask))how[j]=0;
    ok=ok&&(bit==!!(guess&mask));
    out|=bit*mask;
    for(int j=0;j<7;j++)paths[j].advance(mask,bit);
    rm.pos[bit]=lm.pos[bit]=pos;node=node*2+bit;
    if(depth[out]==t+1)break;
   }
   topic.end(a,b,mix(ab)>>16);
   check(depth[out]&&node==((65536u+out)>>(16-depth[out])));
   for(int j=0;j<7;j++)paths[j].finish(r[j],out);
  }
  if(extras){
   if(pos>=512)shortWin.edit(cur[-512],depth[cur[-512]],-1);
   if(pos>=8192)longWin.edit(cur[-8192],depth[cur[-8192]],-1);
   shortWin.edit(out,depth[out],1);longWin.edit(out,depth[out],1);
  }
  if(structure){
   last1[a]=last2[near2]=pos+1;
   form=(form<<4)|kind[out];
  }
  mt.update(out,guess);*cur=out;
  if(dec){
   W id=symbol[(65536u+out)>>(16-depth[out])];
   check(fwrite(&id,2,1,stdout)==1);
  }else check(in==out);
  if((pos&4194303)==4194303)fprintf(stderr,"tokens=%u nodes=%u\n",pos+1,pool.used);
 }
 ar.finish();
}
int main(int argc,char** argv){
 try{
  check(argc==4);
  U n=stoul(argv[2]);int mode=stoi(argv[3]);
  check(n<=64000000&&mode>=0&&mode<=7);
  tables();run(argv[1][0]=='d',n,mode);
 }catch(const exception& e){fprintf(stderr,"%s\n",e.what());return 2;}
}

