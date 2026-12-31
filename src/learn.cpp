// Encoder-only collocation grammar. Values >= LIMIT index previously learned rules.
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <string>
#include <cstdint>
#include <vector>
#include <numeric>
using namespace std;
using U=uint32_t;
const U LIMIT=0x110000;
struct Score { double value; U key; };
struct Pair { U a,b; };
bool word(U x){
 return (x>=0x3400&&x<0xa000)||(x>=0x20000&&x<0x32400)||x>=LIMIT;
}
int main(int argc,char **argv){
 if(argc!=6)return 2;
 U n=stoul(argv[1]),budget=stoul(argv[2]),rounds=stoul(argv[3]),rule=stoul(argv[4]),cut=stoul(argv[5]);
 vector<U> src(n);
 if(fread(src.data(),4,n,stdin)!=n)return 3;
 vector<Pair> grammar;
 for(U pass=0;pass<rounds&&budget&&src.size()>100;++pass){
  vector<U> cnt(LIMIT+grammar.size());
  for(U x:src)++cnt[x];
  vector<U> order;
  for(U j=0;j<cnt.size();++j)if(cnt[j]>=cut&&(word(j)||(rule==3&&j>=33&&j<127)))order.push_back(j);
  sort(order.begin(),order.end(),[&](U a,U b){return cnt[a]!=cnt[b]?cnt[a]>cnt[b]:a<b;});
  U m=min<U>(order.size(),6400);
  if(!m)break;
  vector<U> rank(cnt.size(),m);
  for(U i=0;i<m;i++)rank[order[i]]=i;
  vector<U> freq(m*m);
  for(size_t i=1;i<src.size();i++){
   U a=rank[src[i-1]],b=rank[src[i]];
   if(a<m&&b<m)freq[a*m+b]++;
  }
  vector<Score> scores;
  for(U key=0;key<m*m;key++){
   U z=freq[key]; if(z<cut)continue;
   U a=order[key/m],b=order[key%m];
   if(rule==3&&word(a)!=word(b))continue;
   double p=double(z)/cnt[a],q=double(z)/cnt[b];
   double score=sqrt(double(z))*p*q;
   if(rule==1)score=z*p*q;
   if(rule==2)score=sqrt(double(z))*max(p,q)*sqrt(min(p,q));
   if(rule==4)score=z*log2(1+z*double(src.size())/(double(cnt[a])*cnt[b]));
   scores.push_back({score,key});
  }
  if(scores.empty())break;
  U limit=min<U>(scores.size(),pass==0?budget:budget/(pass+1));
  partial_sort(scores.begin(),scores.begin()+limit,scores.end(),[](const Score& a,const Score& b){
   return a.value!=b.value?a.value>b.value:a.key<b.key;});
  fill(freq.begin(),freq.end(),0);
  for(U i=0;i<limit;i++){
   U key=scores[i].key;
   freq[key]=LIMIT+grammar.size();grammar.push_back({order[key/m],order[key%m]});
  }
  size_t k=0;
  for(size_t i=0;i<src.size();i++){
   U x=src[i];
   if(i+1<src.size()){
    U a=rank[x],b=rank[src[i+1]];
    if(a<m&&b<m&&freq[a*m+b]){x=freq[a*m+b];i++;}
   }
   src[k++]=x;
  }
  src.resize(k);
 }
 U count=grammar.size();
 fwrite(&count,4,1,stdout);fwrite(grammar.data(),8,count,stdout);fwrite(src.data(),4,src.size(),stdout);
 return fflush(stdout)!=0;
}

