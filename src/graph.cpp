// A document is a list of locally learned word ids. Build a sparse similarity graph.
#include <algorithm>
#include <cstdio>
#include <cstdlib>
#include <cmath>
#include <vector>
#include <numeric>
#include <stdint.h>
using namespace std;
using U=uint32_t;
using W=uint16_t;
U hash32(U a){a^=a>>16;a*=0x7feb352d;a^=a>>15;a*=0x846ca68b;return a^(a>>16);}

struct Edge{U to;float sim;};
struct Candidate{U key; float score;};
int main(int argc,char**argv){
 U n;
 if(fread(&n,4,1,stdin)!=1||n>390000||n<2)return 1;
 vector<U> off(n+1);
 for(U i=0;i<n;i++){
  U v;if(fread(&v,4,1,stdin)!=1||v>64000000-off[i])return 2;
  off[i+1]=off[i]+v;
 }
 vector<W> text(off[n]);if(fread(text.data(),2,text.size(),stdin)!=text.size())return 3;
 U K=48,cap=n>100000?110:n>5000?180:70,budget=n>100000?260:576;
 U feat=argc>1?atoi(argv[1]):7;
 int power=argc>2?atoi(argv[2]):50,em=argc>3?atoi(argv[3]):0;
 constexpr U M=1u<<24;
 vector<U> count(M),last(M);
 vector<float> wt(65536),norm(n);
 vector<U> freq(65536);
 for(U k=1;k<65536;k++)wt[k]=powf(k,-power/100.f);
 for(U k:text)freq[k]++;
 vector<U> raw;
 auto collect=[&](U i){
  raw.clear();
  auto add=[&](U h){if(last[h]!=i){last[h]=i;raw.push_back(h);}};
  for(U j=off[i];j<off[i+1];j++){
   U x=text[j];
   if((feat&1)&&freq[x]<=cap*8)add(x);
   if(j>off[i]){
    U y=x+(U(text[j-1])<<16);
    if(feat&2)add(65536+hash32(y)%(M-65536));
    if(j>off[i]+1){
     U z=(y*2654435761u)^text[j-2];
     if(feat&4)add(65536+hash32(z)%(M-65536));
     if(j>off[i]+2&&(feat&8))add(65536+hash32(z*85769+text[j-3])%(M-65536));
    }
   }
  }
 };
 fill(last.begin(),last.end(),~0u);
 for(U i=0;i<n;i++){collect(i);for(U h:raw)count[h]++;}
 fill(last.begin(),last.end(),~0u);
 vector<vector<U>> sets(n);
 vector<Candidate> keys;
 vector<U> begin(M+1);
 for(U i=0;i<n;i++){
  collect(i);keys.clear();
  for(U h:raw)if(count[h]>=2&&count[h]<=cap){
   float priority=hash32(h);
   if(em)priority*=powf(count[h],em/100.f);
   keys.push_back({h,priority});
  }
  if(keys.size()>budget){
   nth_element(keys.begin(),keys.begin()+budget,keys.end(),[](auto a,auto b){return a.score!=b.score?a.score<b.score:a.key<b.key;});
   keys.resize(budget);
  }
  float total=0;sets[i].reserve(keys.size());
  for(auto &x:keys){
   U h=x.key;sets[i].push_back(h);begin[h+1]++;total+=wt[count[h]];
  }
  norm[i]=1.f/sqrt(12.f+total);
 }
 partial_sum(begin.begin(),begin.end(),begin.begin());
 vector<U> ids(begin.back());
 fill(last.begin(),last.end(),0);
 for(U i=0;i<n;i++)for(U h:sets[i])ids[begin[h]+last[h]++]=i;
 vector<float> sim(n);
 vector<Edge> edges;
 vector<U> hits;
 fwrite(&n,4,1,stdout);fwrite(&K,4,1,stdout);
 for(U i=0;i<n;i++){
  edges.clear();hits.clear();
  for(U h:sets[i]){
   float w=wt[count[h]];
   for(U j=begin[h];j<begin[h+1];j++){
    U v=ids[j];if(!sim[v])hits.push_back(v);
    sim[v]+=w;
   }
  }
  for(U v:hits){
   if(v!=i)edges.push_back({v,sim[v]*norm[i]*norm[v]});
   sim[v]=0;
  }
  partial_sort(edges.begin(),edges.begin()+min<size_t>(K,edges.size()),edges.end(),
   [](auto a,auto b){return a.sim!=b.sim?a.sim>b.sim:a.to<b.to;});
  edges.resize(K,{n,0});
  fwrite(edges.data(),sizeof(Edge),K,stdout);
 }
 return fflush(stdout)!=0;
}
