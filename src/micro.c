// KPA5 small-text stream. Codes are assigned in order of first appearance.
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
typedef unsigned U;
typedef uint16_t W;
typedef uint64_t Q;
typedef __uint128_t Wide;
static Q lo,hi=~0ULL,x;
static U decode;
static void need(int b){if(!b)exit(2);}
static U byte(void){int b=getchar();need(b>=0);return b;}
static U point(U n){return (U)((((Wide)(x-lo)+1)*n-1)/((Wide)hi-lo+1));}
static void code(U start,U count,U total){
 Wide range=(Wide)hi-lo+1;
 hi=lo+(Q)(range*(start+count)/total)-1;
 lo+=(Q)(range*start/total);
 need(hi>=lo);
 // Keep the interval large enough even when it straddles a byte boundary.
 while((lo^hi)<(1ULL<<56) || hi-lo<4194304){
  if((lo^hi)>=(1ULL<<56)){
   Q cut=hi&(255ULL<<56);
   if(cut-lo>hi-cut)hi=cut-1;else lo=cut;
  }
  if(decode)x=x*256+byte();else putchar(lo>>56);
  lo<<=8;hi=(hi<<8)|255;
 }
}
typedef struct{U next;W id,f;} Edge;
static Edge *edges;
static U used,stamp[65536];
static W stats[16384][2];
static U lg(U v){return 31-__builtin_clz(v|1);}
int main(int argc,char **argv){
 need(argc==5);
 decode=*argv[1]=='d';
 U n=atoi(argv[2]),m=atoi(argv[3]),order=atoi(argv[4]);
 need(n<=1500000&&m<=65535&&order>0&&order<=8);
 if(decode)for(int i=0;i<8;i++)x=x*256+byte();
 U mask=(1u<<(lg(n+1)+1))-1;
 U *tab=calloc((mask+1)*order,sizeof(U)),*tag=calloc((mask+1)*order,sizeof(U)),root=0,*paths[9]={&root};
 edges=calloc(2+n*order+m,sizeof(Edge));
 need(tab&&edges&&tag);
 W history[8]={0};
 U seen=0;
 for(U i=1;i<=n;i++){
  U target=0,h=17,top=order<i?order:i-1;
  if(!decode){target=byte();target+=byte()<<8;need(target<m);}
  for(U j=1;j<=top;j++){
   h=(h^history[j-1])*2654435761u;
   U s=(j-1)*(mask+1),k=(h^(h>>16))&mask;
   while(tab[s+k]&&tag[s+k]!=h)k=(k+1)&mask;
   tag[s+k]=h;paths[j]=tab+s+k;
  }
  U hit=0,blocked=0;
  for(int j=top;j>=0;j--){
   U sum=0,kinds=0,ones=0,low=0,found=0;
   for(U t=*paths[j];t;t=edges[t].next){
    Edge v=edges[t];
    if(stamp[v.id]==i)continue;
    if(v.id==target){low=sum;found=t;}
    sum+=2*v.f-1;kinds++;ones+=(v.f==1);
   }
   if(!sum)continue;
   U group=j*1536+lg(kinds)*96+lg(sum/kinds)*6+(ones*2/kinds)*2+blocked;
   W *a=stats[group];
   if(!a[0]){a[0]=1+15*kinds/(sum+kinds);a[1]=17-a[0];}
   U ok=1;
   if(j||seen<m){
    U total=a[0]+a[1];
    ok=decode?point(total)>=a[0]:found!=0;
    code(ok?a[0]:0,a[ok],total);
    a[ok]+=4;
    if(total>480){a[0]=(a[0]+1)/2;a[1]=(a[1]+1)/2;}
   }
   if(!ok){
    for(U t=*paths[j];t;t=edges[t].next)stamp[edges[t].id]=i;
    blocked=1;continue;
   }
   if(decode){
    U z=point(sum);low=0;found=0;
    for(U t=*paths[j];t;t=edges[t].next){
     Edge v=edges[t];
     if(stamp[v.id]==i)continue;
     if(z<low+2*v.f-1){found=t;break;}
     low+=2*v.f-1;
    }
   }
   need(found!=0);
   target=edges[found].id;
   if(kinds>1)code(low,2*edges[found].f-1,sum);
   if(sum>16384){
    for(U t=*paths[j];t;t=edges[t].next)edges[t].f=(edges[t].f+1)/2;
   }
   ++edges[found].f;hit=j+1;break;
  }
  if(!hit){need(seen<m&&(decode||target==seen));target=seen++;}
  for(U j=hit;j<=top;j++){
   edges[++used]=(Edge){*paths[j],target,1};*paths[j]=used;
  }
  for(int j=order-1;j>0;j--)history[j]=history[j-1];
  history[0]=target;
  if(decode){putchar(target&255);putchar(target>>8);}
 }
 need(seen==m&&getchar()==EOF);
 if(!decode)for(int i=0;i<8;i++){putchar(lo>>56);lo<<=8;}
 return fflush(stdout)!=0;
}
