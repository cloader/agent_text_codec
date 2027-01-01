"""Eight-byte Patricia nodes for the one-window predictors.

The same logical splits and counts can be kept without paying for two
independent pointers at every node. A leaf is a 16-bit code, and a pair of
internal siblings shares one address. There are no parent pointers in the
arena. Only the path that owns an edge may relocate its child.
"""
ARENA=r'''
constexpr U LEAF=1u<<30,TWINS=1u<<31,MASK=(1u<<26)-1,PL=(1u<<23)-1;
struct Branch{U edge;W rep;B n[2];};
static_assert(sizeof(Branch)==8);
struct Pool{
 Branch* p=nullptr;
 U freeptr=~0u,singles=0,duos=0,cap=0,live=0,used=0;
 ~Pool(){delete[] p;}
 void init(U n){
  cap=min(@MAX@u,n*@ROOTS@+8);
  // Two sparsely touched ranges. Only high-water singletons and allocated
  // pairs are written. Virtual reservation is distinct from resident memory.
  p=new Branch[2*cap];
 }
 Branch& operator[](U i){return p[i];}
 void release(U x){p[x].edge=freeptr;freeptr=x;}
 void give(U ptr){
  if(ptr&LEAF)return;
  release(ptr&MASK);--live;
 }
 U single(){
  if(freeptr==~0u)return singles++;
  U id=freeptr;freeptr=p[id].edge;return id;
 }
 U read(const Branch& b,U level,U bit){
  U e=b.edge;
  if(e&TWINS){
   // Both children split below the current bit. The bottom bit of
   // the representative is immaterial above the split and extends the id.
   U pair=(e&PL)|((b.rep&1u)<<23);
   return (cap+2*pair+bit)|(((e>>(23+4*bit))&15)<<26);
  }
  return bit==U(bool(b.rep&level))?LEAF|b.rep:e;
 }
} pool;
'''
PATH=r'''
struct Path{
 W cnt,rep,level,dual;
 U id,parentMask,parentBit;
 Branch *split,*parent,*pending;
 Root *root;
 void load(U ptr,U c){
  id=ptr;cnt=c;
  if(id&LEAF){rep=W(id);level=0;dual=0;}
  else{auto& b=pool[id&MASK];rep=b.rep;level=1u<<(id>>26);split=&b;dual=(U(b.n[0])<<8)+b.n[1];}
 }
 void start(Root *r){
  root=r;parent=pending=nullptr;
  if(!r||!r->count)cnt=0;
  else load(r->ptr,r->count);
 }
 // Replace the current pointer by a fork at the specified bit. "old"
 // remains the other child of the fork even if its storage moved.
 __attribute__((noinline)) Branch* fork(U shift,U& old){
  pool.used=max(pool.used,++pool.live);
  U packed=shift<<26;
  if(!parent){
   U node=pool.single();root->ptr=packed|node;return &pool[node];
  }
  auto& h=*parent;
  if(!(old&LEAF)){
   U node=old&MASK,moved=pool.single();
   pool[moved]=pool[node];old=(old&~MASK)|moved;
   if(h.edge&TWINS){
    U off=23+4*parentBit;
    h.edge=(h.edge&~(15u<<off))|(shift<<off);
   }else h.edge=packed|node;
   return &pool[node];
  }
  U other=pool.read(h,parentMask,1-parentBit);
  if(other&LEAF){
   U node=pool.single();h.rep=W(other);h.edge=packed|node;
   return &pool[node];
  }
  // Promote the two children from one leaf plus one branch to an
  // adjacent pair. The former unpaired slot goes back on the free list.
  U pair=pool.duos++,first=pool.cap+2*pair;
  pool[first+1-parentBit]=pool[other&MASK];
  pool.release(other&MASK);
  h.rep=W((h.rep&~1u)|(pair>>23));
  h.edge=TWINS|(pair&PL)|(shift<<(23+4*parentBit))|((other>>26)<<(27-4*parentBit));
  return &pool[first+parentBit];
 }
 void advance(U mask,int bit,bool update){
  if(!cnt)return;
  if(level==mask){
   auto& b=*split;auto* freq=b.n;U c=freq[bit];
   if(update&&c==255){for(int i=0;i<2;i++)freq[i]=(freq[i]+1)>>1;}
   if(update||c<3)freq[bit]++;
   parent=&b;parentMask=mask;parentBit=bit;
   load(pool.read(b,mask,bit),c);
  }else if(bool(rep&mask)!=bool(bit)){
   if(pool.used<pool.cap){
    U old=id;
    pending=fork(lg(mask),old);
    pending->edge=old;pending->n[1-bit]=cnt;pending->n[bit]=1;
   }
   level=0;cnt=0;
  }
 }
 void finish(Root *r,W code){
  if(!r)return;
  if(pending)pending->rep=code;
  else if(!r->count)r->ptr=LEAF|code;
  if(r->count<255)r->count++;
 }
};
'''
def shrink(text,cap,roots):
    if not (0<cap<=1<<25 and 8<=roots<=11):raise ValueError('arena shape')
    a=text.index('// A Patricia trie for each context.')
    b=text.index('struct Root{',a)
    c=text.index('struct Path{',b)
    d=text.index('// Window counts',c)
    arena=ARENA.replace('@MAX@',str(cap)).replace('@ROOTS@',str(roots))
    return text[:a]+arena+text[b:c]+PATH+text[d:]
