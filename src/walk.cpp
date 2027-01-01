// Reversible sparse-graph walk. Compare path binding and decayed similarity.
#include <vector>
#include <algorithm>
#include <numeric>
#include <cmath>
#include <cstdio>
#include <cstdlib>
using namespace std;
using U=unsigned;
struct Edge{U to;float sim;};
struct Link{U a,b;float weight;};
struct Parts{
 vector<U> parent;
 Parts(int n):parent(n){iota(parent.begin(),parent.end(),0);}
 U root(U i){while(i!=parent[i]){parent[i]=parent[parent[i]];i=parent[i];}return i;}
};
int main(int argc,char** argv){
 U n,k;if(fread(&n,4,1,stdin)!=1||fread(&k,4,1,stdin)!=1||n<2||n>390000||k>256)return 1;
 vector<Edge> table(n*k);if(fread(table.data(),8,n*k,stdin)!=n*k)return 2;
 const float decay=atof(argv[1]),threshold=atof(argv[2]);
 const int limit=atoi(argv[3]);
 float power=atof(argv[4]);
 vector<U> path,deg(n),prev(n,n),next(n,n),recent,act,stack;
 vector<char> seen(n);
 vector<float> value(n);
 if(threshold<1){
  vector<Link> links;Parts d(n);
  for(U i=0;i<n;i++)for(U j=i*k;j<(i+1)*k;j++){
   auto e=table[j];if(e.to==n||e.sim<threshold)break;
   links.push_back({i,e.to,e.sim});
  }
  sort(links.begin(),links.end(),[](auto x,auto y){return x.weight!=y.weight?x.weight>y.weight:(x.a!=y.a?x.a<y.a:x.b<y.b);});
  for(auto e:links){
   if(deg[e.a]>=2||deg[e.b]>=2||d.root(e.a)==d.root(e.b))continue;
   d.parent[d.root(e.a)]=d.root(e.b);
   (deg[e.a]++?next:prev)[e.a]=e.b;(deg[e.b]++?next:prev)[e.b]=e.a;
  }
 }
 if(power!=1.f)for(auto &e:table)e.sim=powf(e.sim,power);
 U start=0,i=0;
 while(path.size()<n){
  while(i<n&&!seen[i]){
   seen[i]=1;path.push_back(i);stack.push_back(i);
   i=(prev[i]<n&&!seen[prev[i]])?prev[i]:next[i];
  }
  if(path.size()==n)break;
  U best=n;float mx=0;
  float w=1;
  for(int d=0;d<limit&&d<path.size()&&w>0.0005f;d++,w*=decay){
   U x=path[path.size()-1-d];
   for(U j=x*k;j<(x+1)*k;j++){
    auto e=table[j];
    if(e.to==n)break;
    if(seen[e.to]||deg[e.to]==2)continue;
    if(!value[e.to])act.push_back(e.to);
    value[e.to]+=w*e.sim;
   }
  }
  for(U t:act){if(value[t]>mx){mx=value[t];best=t;}value[t]=0;}
  act.clear();
  while(best==n&&!stack.empty()){
   U x=stack.back();stack.pop_back();
   for(U j=x*k;j<(x+1)*k;j++){
    U y=table[j].to;
    if(y<n&&!seen[y]&&deg[y]<2){best=y;stack.push_back(x);break;}
   }
  }
  if(best==n){
   while(start<n&&(seen[start]||deg[start]==2))start++;
   if(start>=n)return 4;
   best=start;
  }
  i=best;
 }
 return fwrite(path.data(),4,n,stdout)!=n;
}
