// Compact PPM-D-style adaptive context coder for 16-bit tokens.
// Original byte restoration is handled by the generated token dictionary.
#include <cstdint>
#include <vector>
#include <array>
#include <unordered_map>
#include <iostream>
#include <fstream>
#include <stdexcept>
#include <algorithm>
#include <string>
using namespace std;
struct BitOut{
 vector<uint8_t> v; unsigned used=0;uint8_t b=0;
 void put(unsigned x){b=(b<<1)|x;if(++used==8){v.push_back(b);used=0;b=0;}}
 void end(){if(used){v.push_back(b<<(8-used));used=0;}}
};
struct BitIn{
 const vector<uint8_t>&v;size_t pos=0;unsigned bit=0;unsigned extra=0;
 unsigned get(){if(pos>=v.size()){if(++extra>40)throw runtime_error("truncated bits");return 0;}unsigned x=(v[pos]>>(7-bit))&1;if(++bit==8){bit=0;pos++;}return x;}
};
constexpr uint32_t HALF=0x80000000U,Q1=0x40000000U,Q3=0xc0000000U;
struct Enc{
 BitOut &out;uint32_t lo=0,hi=0xffffffffU;uint64_t pending=0;
 void emit(unsigned x){out.put(x);while(pending){out.put(x^1);--pending;}}
 void step(uint32_t a,uint32_t b,uint32_t t){
  if(!(a<b&&b<=t))throw runtime_error("bad probability");
  uint64_t r=uint64_t(hi)-lo+1;hi=lo+uint32_t(r*b/t-1);lo+=uint32_t(r*a/t);
  while(true){if(hi<HALF)emit(0);else if(lo>=HALF){emit(1);lo-=HALF;hi-=HALF;}else if(lo>=Q1&&hi<Q3){pending++;lo-=Q1;hi-=Q1;}else break;lo<<=1;hi=(hi<<1)|1;}
 }
 void end(){pending++;emit(lo<Q1?0:1);out.end();}
};
struct Dec{
 BitIn &in;uint32_t lo=0,hi=0xffffffffU,code=0;
 Dec(BitIn &in):in(in){for(int i=0;i<32;i++)code=(code<<1)|in.get();}
 uint32_t at(uint32_t t){uint64_t r=uint64_t(hi)-lo+1;return uint32_t(((uint64_t(code-lo)+1)*t-1)/r);}
 void step(uint32_t a,uint32_t b,uint32_t t){
  if(!(a<b&&b<=t))throw runtime_error("bad probability");
  uint64_t r=uint64_t(hi)-lo+1;hi=lo+uint32_t(r*b/t-1);lo+=uint32_t(r*a/t);
  while(true){if(hi<HALF){}else if(lo>=HALF){lo-=HALF;hi-=HALF;code-=HALF;}else if(lo>=Q1&&hi<Q3){lo-=Q1;hi-=Q1;code-=Q1;}else break;lo<<=1;hi=(hi<<1)|1;code=(code<<1)|in.get();}
 }
};
struct Entry{uint16_t s,c;};
struct Node{
 vector<Entry> e;uint32_t total=0;
 void update(uint16_t s){
  for(size_t i=0;i<e.size();++i)if(e[i].s==s){e[i].c++;if(i>0&&e[i].c>e[i-1].c)swap(e[i],e[i-1]);total++;rescale();return;}
  e.push_back({s,1});total++;rescale();
 }
 void rescale(){if(total<16000)return;total=0;for(auto &x:e){x.c=(x.c+1)/2;total+=x.c;}}
};
struct Model{
 unsigned order,alphabet,variant;size_t seen=0;uint64_t hist=0;uint32_t epoch=0;
 vector<uint32_t> excluded;vector<uint16_t> root;uint32_t rtotal=0;
 array<unordered_map<uint64_t,Node>,5> ctx;
 struct Prob{uint16_t hit=0,miss=0;};
 unordered_map<uint32_t,Prob> see;
 Model(unsigned o,unsigned a,size_t n,unsigned v):order(o),alphabet(a),variant(v),excluded(a,0),root(a,0){
  if(o>4||a<1||a>65535)throw runtime_error("invalid parameters");
  for(unsigned i=1;i<=o;i++)ctx[i].reserve(min<size_t>(n,i==1?a:i==2?300000:i==3?1500000:3500000));
 }
 uint64_t key(unsigned o){return o==4?hist:hist&((uint64_t(1)<<(o*16))-1);}
 unsigned depth(){return min<size_t>(order,seen);}
 bool avail(unsigned s){return excluded[s]!=epoch;}
 void update(uint16_t s,unsigned from=0){
  for(unsigned i=max(1u,from);i<=depth();i++)ctx[i][key(i)].update(s);
  if(from==0){root[s]++;if(++rtotal>=16000){rtotal=0;for(auto &c:root){c=(c+1)/2;rtotal+=c;}}}
  hist=(hist<<16)|s;seen++;
 }
 // Learn escape probability for contexts with comparable statistics.
 static unsigned lg(unsigned x){unsigned b=0;while(x>1){++b;x>>=1;}return b;}
 Prob &prob(unsigned depth,unsigned sum,unsigned kinds,unsigned singles,unsigned all){
   // Context frequency, diversity, singleton fraction and exclusions.
   unsigned d=lg(kinds), c=lg(sum/kinds), frac=singles*4/kinds;
   uint32_t k=(depth<<20)|(min(d,15u)<<16)|(min(c,15u)<<12)|(frac<<8)|((kinds<all)?1:0);
   auto &p=see[k];
   if(!p.hit){p.hit=uint16_t(max(1u,min(31u,(32*sum)/(sum+kinds))));p.miss=32-p.hit;}
   return p;
 }
 void learn(Prob &p,bool hit){if(hit)p.hit+=2;else p.miss+=2;if(p.hit+p.miss>=1024){p.hit=(p.hit+1)/2;p.miss=(p.miss+1)/2;}}
 bool encode_node(Enc &e,const vector<Entry>&vs,uint16_t x,unsigned depth){
  unsigned sum=0,esc=0,low=0,f=0,singles=0;
  for(auto p:vs)if(avail(p.s)){unsigned z=variant==2?2*p.c:2*p.c-1;if(p.s==x){low=sum;f=z;}sum+=z;esc++;singles+=p.c==1;}
  if(!sum)return false;
  if(variant==1 && depth>0){
    auto &p=prob(depth,sum,esc,singles,vs.size());
    if(f){e.step(0,p.hit,p.hit+p.miss);learn(p,true);if(f<sum)e.step(low,low+f,sum);return true;}
    e.step(p.hit,p.hit+p.miss,p.hit+p.miss);learn(p,false);
  }else{
    if(f){e.step(low,low+f,sum+esc);return true;}
    e.step(sum,sum+esc,sum+esc);
  }
  for(auto p:vs)excluded[p.s]=epoch;return false;
 }
 int decode_node(Dec &d,const vector<Entry>&vs,unsigned depth){
  unsigned sum=0,esc=0,singles=0;for(auto p:vs)if(avail(p.s)){sum+=variant==2?2*p.c:2*p.c-1;esc++;singles+=p.c==1;}
  if(!sum)return -1;
  unsigned v,t;
  if(variant==1 && depth>0){
    auto &p=prob(depth,sum,esc,singles,vs.size());
    v=d.at(p.hit+p.miss);
    if(v>=p.hit){d.step(p.hit,p.hit+p.miss,p.hit+p.miss);learn(p,false);for(auto q:vs)excluded[q.s]=epoch;return -1;}
    d.step(0,p.hit,p.hit+p.miss);learn(p,true);t=sum;v=esc==1?0:d.at(t);
  }else{
    t=sum+esc;v=d.at(t);
    if(v>=sum){d.step(sum,t,t);for(auto p:vs)excluded[p.s]=epoch;return -1;}
  }
  unsigned low=0;for(auto p:vs)if(avail(p.s)){unsigned z=variant==2?2*p.c:2*p.c-1;if(v<low+z){if(z<t)d.step(low,low+z,t);return p.s;}low+=z;}
  throw runtime_error("decode node");
 }
 vector<Entry> root_node(){vector<Entry> r;r.reserve(alphabet);for(unsigned i=0;i<alphabet;i++)if(root[i])r.push_back({uint16_t(i),root[i]});return r;}
 void encode(Enc &e,uint16_t x){
  ++epoch;
  for(int i=depth();i>=1;i--){auto p=ctx[i].find(key(i));if(p!=ctx[i].end()&&encode_node(e,p->second.e,x,i)){update(x,i);return;}}
  if(encode_node(e,root_node(),x,0)){update(x);return;}
  unsigned low=0,n=0;for(unsigned j=0;j<alphabet;j++)if(avail(j)){if(j==x)low=n;n++;}
  if(!avail(x)||!n)throw runtime_error("bad uniform");
  e.step(low,low+1,n);update(x);
 }
 uint16_t decode(Dec &d){
  ++epoch;
  for(int i=depth();i>=1;i--){auto p=ctx[i].find(key(i));if(p!=ctx[i].end()){int x=decode_node(d,p->second.e,i);if(x>=0){update(x,i);return x;}}}
  int x=decode_node(d,root_node(),0);if(x>=0){update(x);return x;}
  unsigned n=0;for(unsigned i=0;i<alphabet;i++)if(avail(i))n++;
  if(!n)throw runtime_error("bad uniform");
  unsigned v=d.at(n),j=0;for(unsigned i=0;i<alphabet;i++)if(avail(i)){if(j==v){d.step(j,j+1,n);update(i);return i;}j++;}
  throw runtime_error("uniform decode");
 }
};
vector<uint8_t> read_file(const string&p){ifstream f(p,ios::binary);if(!f)throw runtime_error("open input");return vector<uint8_t>((istreambuf_iterator<char>(f)),{});}
void write_file(const string&p,const vector<uint8_t>&b){ofstream f(p,ios::binary);if(!f)throw runtime_error("open output");f.write((const char*)b.data(),b.size());if(!f)throw runtime_error("write output");}
int main(int argc,char**argv){
 try{
  if(argc!=8)throw runtime_error("ppm e|d input output alphabet order tokens variant");
  string mode=argv[1];unsigned a=stoul(argv[4]),o=stoul(argv[5]);size_t n=stoull(argv[6]);
  if(n>64000000)throw runtime_error("too many tokens");
  auto b=read_file(argv[2]);unsigned v=stoul(argv[7]);if(v>2)throw runtime_error("invalid variant");Model m(o,a,n,v);
  if(mode=="e"){
   if(b.size()!=n*2)throw runtime_error("length mismatch");BitOut bo;Enc enc{bo};
   for(size_t i=0;i<n;i++){unsigned x=b[i*2]|(unsigned(b[i*2+1])<<8);if(x>=a)throw runtime_error("bad token");m.encode(enc,x);}enc.end();write_file(argv[3],bo.v);
  }else if(mode=="d"){
   BitIn bi{b};Dec dec(bi);vector<uint8_t> out;out.reserve(n*2);
   for(size_t i=0;i<n;i++){unsigned x=m.decode(dec);out.push_back(x&255);out.push_back(x>>8);}write_file(argv[3],out);
  }else throw runtime_error("bad mode");
 }catch(const exception&e){cerr<<e.what()<<"\n";return 2;}
}
