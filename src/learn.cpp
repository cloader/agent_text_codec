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
bool seam(U x){
 return x==0x201c||x==0x201d||x==0x300c||x==0x300d||x==0xff1a||x==0xff0c||x==0x3002||x==0x3001||x==0xff01||x==0xff1f;
}
bool digit(U x){return x>=48&&x<=57;}
bool ascii(U x){return 33<=x&&x<=126;}
bool date(U x){
 return x==0x5e74||x==0x65e5||x==0x6708||x==0x7b2c||x==0x5206||x==0x79d2||x==0xff05||x==0x6b72;
}
int main(int argc,char **argv){
 if(argc!=6)return 2;
 U n=stoul(argv[1]),budget=stoul(argv[2]),rounds=stoul(argv[3]),rule=stoul(argv[4]),cut=stoul(argv[5]);
 vector<U> src(n);
 if(fread(src.data(),4,n,stdin)!=n)return 3;
 vector<Pair> grammar;
 U pattern=(rule>>4)&15;bool keepLines=rule&256;rule&=15;
 for(U pass=0;pass<rounds&&budget&&src.size()>100;++pass){
  vector<U> cnt(LIMIT+grammar.size());
  for(U x:src)++cnt[x];
  vector<U> order;
  for(U j=0;j<cnt.size();++j)if(cnt[j]>=cut&&(word(j)||((rule==3||rule==6||rule==7)&&ascii(j))||((rule==5||rule==7)&&seam(j))))order.push_back(j);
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
  // Learn compound names from nearby speech verbs and from sentence starts.
  // Count each occurrence at most once. Sparse book-specific evidence, including
  // repeated names inside quoted text, competes with the usual collocations.
  vector<unsigned char> speech;
  if(rule==9||rule==10){
   speech.resize(m*m);
   for(size_t i=1;i<src.size();i++){
    U a=rank[src[i-1]],b=rank[src[i]];
    if(a>=m||b>=m)continue;
    bool boundary=i==1||seam(src[i-2])||src[i-2]==10||src[i-2]==0x3000;
    bool attribution=false;
    for(size_t j=i+1;j<src.size()&&j<=i+4;j++){
     U v=src[j];
     if(v==U'道'||v==U'說'||v==U'说'||v==U'问'||v==U'問'||v==U'答'||v==U'曰'||v==U'笑'||v==U'叫'||v==U'喝'||v==U'叹'||v==U'嘆'){attribution=true;break;}
     if(seam(v)||v<=32)break;
    }
    if(!attribution&&(!boundary||rule==10))continue;
    auto &v=speech[a*m+b];v=min(255u,v+(attribution?4u:1u));
   }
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
   if(rule>=5){
    // Reward pairs that are reusable as a whole, without forcing one parse.
    // The position-dependent bonus competes with neighboring mergers in the DP.
    score=pow(double(z),.62)*pow(min(p,q),.78)*max(p,q);
    if(rule==5){
     if(seam(a)&&seam(b))score*=4.;
     else if(seam(a)||seam(b))score*=.72;
    }
    if(rule==6){
     if((digit(a)&&date(b))||(date(a)&&digit(b)))score*=3.5;
     else if(ascii(a)&&ascii(b))score*=digit(a)&&digit(b)?.62:2.2;
     else if(word(a)!=word(b))score*=.08;
    }
    if(rule==7&&((word(a)&&ascii(b))||(ascii(a)&&word(b))))score*=.45;
    if(rule==8)score=pow(double(z),.58)*sqrt(p*q)*max(p,q);
    if(rule==9||rule==10){
     double strength=min(2.0,speech[key]/(8.+sqrt(double(z))));
     score=sqrt(double(z))*p*q*(1+(rule==10?.65:1.4)*strength);
    }
   }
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
  // Maximum scoring set of non-overlapping neighboring pairs. Only one choice bit per position.
  U low=LIMIT+grammar.size()-limit;
  vector<unsigned char> take(src.size());
  double right=0,after=0;
  for(int i=int(src.size())-2;i>=0;--i){
   U a=rank[src[i]],b=rank[src[i+1]];
   double best=right;
   if(a<m&&b<m&&freq[a*m+b]){
    U pos=freq[a*m+b]-low;
    double value=1+double(limit-pos)/limit;
    if(rule>=5)value+=.22*log2(1+scores[pos].value);
    if(value+after>=best){best=value+after;take[i]=1;}
   }
   after=right;right=best;
  }
  size_t k=0;
  for(size_t i=0;i<src.size();i++){
   U x=src[i];
   if(take[i]){
    U a=rank[x],b=rank[src[i+1]];
    if(a<m&&b<m&&freq[a*m+b]){x=freq[a*m+b];i++;}
   }
   src[k++]=x;
  }
  src.resize(k);
 }
 // Tokenize formatting and punctuation only when the corpus pays for a new
 // symbol through repeated occurrences. These rules are expanded in the leaf
 // table, so no hard-coded replacements are needed by the reconstructed program.
 if(pattern){
  auto fuse=[&](U first,U second){
   if(first==~0u||second==~0u)return ~0u;
   U count=0;
   for(size_t i=0;i+1<src.size();i++)if(src[i]==first&&src[i+1]==second){count++;++i;}
   if(count<max(12u,n/380000))return ~0u;
   U sym=LIMIT+grammar.size();
   grammar.push_back({first,second});
   size_t k=0;
   for(size_t i=0;i<src.size();i++){
    U s=src[i];
    if(s==first&&i+1<src.size()&&src[i+1]==second){s=sym;++i;}
    src[k++]=s;
   }
   src.resize(k);return sym;
  };
  if(pattern==1||pattern==2||pattern==4||pattern==7){
   U blank=fuse(0x3000,0x3000);
   U sp=fuse(32,32);
   if(!keepLines){
    U e=fuse(13,10);if(e==~0u)e=10;
    if(pattern==2||pattern==7){
     U gap=fuse(e,e);
     fuse(gap,blank);fuse(e,blank);fuse(e,sp);fuse(sp,sp);
    }
   }
  }
  if(pattern==3||pattern==4||pattern==7){
   for(U open:{U'「',U'“',U'『',U'‘'})fuse(U'：',open);
   for(U close:{U'」',U'”',U'』',U'’'})
    for(U mark:{U'。',U'．',U'？',U'！'})fuse(mark,close);
  }
  if(pattern==5){
   for(U ch:{U'○',U'〇',U'零',U'十',U'廿'})fuse(ch,U'年');
   for(U ch:{U'一',U'二',U'三',U'四',U'五',U'六',U'七',U'八',U'九'})fuse(ch,U'月');
  }
  if(pattern==6){
   for(U ch:{U'，',U'。',U'？',U'！',U'」',U'”'})fuse(ch,32);
   for(U ch:{U'.',U':',U',',U')',U'%',U']'})fuse(ch,32);
   for(U ch:{U'(',U'[',U'-',U'/'})fuse(32,ch);
  }
 }
 U count=grammar.size();
 fwrite(&count,4,1,stdout);fwrite(grammar.data(),8,count,stdout);fwrite(src.data(),4,src.size(),stdout);
 return fflush(stdout)!=0;
}
