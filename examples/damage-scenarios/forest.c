/* Build: gcc -O3 -march=native -shared -fPIC forest.c -o libforest.so */
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
typedef int32_t i32; typedef int64_t i64;
/* One scenario at a time on a fixed spanning forest: only failed tree links cut pieces off,
   pieces are rejoined through surviving non-tree links.
   Nodes are numbered in DFS preorder from a virtual root 0 (the sources' parent).
   child[e]=preorder id of the lower node if e is a tree link, else -1.
   nt: non-tree links (nu,nv,ne). diff: difference array. */
void forest(i64 N,i64 links,const i32*child,const i32*end,i64 m,const i32*nu,const i32*nv,const i32*ne,
            i64 n,const uint8_t*failed,i64*diff){
  uint16_t*lab=calloc(N+64,2); i32*cuts=malloc(N*4+64),*par=malloc(N*4+64),*up=malloc(N*4+64);
  uint8_t*mark=calloc(N+64,1); uint8_t*dead=malloc(N*1+64); uint16_t*pa=malloc(2*m+64),*pb=malloc(2*m+64);
  for(i64 s=0;s<n;s++){const uint8_t*row=failed+s*links; i64 k=0,e=0;
    for(;e+8<=links;e+=8){uint64_t w; memcpy(&w,row+e,8);
      while(w){int b=__builtin_ctzll(w)>>3; w&=~(0xFFull<<(8*b)); i32 c=child[e+b]; if(c>=0)cuts[k++]=c;}}
    for(;e<links;e++)if(row[e]&&child[e]>=0)cuts[k++]=child[e];
    if(!k)continue;
    /* sort by preorder: insertion for small k, mark scan for large */
    if(k<24){for(i64 i=1;i<k;i++){i32 x=cuts[i];i64 j=i;while(j&&cuts[j-1]>x){cuts[j]=cuts[j-1];j--;}cuts[j]=x;}}
    else{for(i64 i=0;i<k;i++)mark[cuts[i]]=1; i64 q=0;
      for(i64 x=0;x<N;x+=8){uint64_t w;memcpy(&w,mark+x,8);if(w){memset(mark+x,0,8);while(w){int b=__builtin_ctzll(w)>>3;w&=w-1;cuts[q++]=x+b;}}}}
    /* label pieces; outer before inner so inner overwrites */
    par[0]=0; for(i64 i=0;i<k;i++){i32 c=cuts[i]; up[i+1]=lab[c]; par[i+1]=i+1;
      uint16_t l=i+1; uint16_t*p=lab+c,*q=lab+end[c]; while(p<q)*p++=l;}
    i64 g=k;
    i64 c=0; for(i64 j=0;j<m;j++){ uint16_t a=lab[nu[j]],b=lab[nv[j]]; pa[c]=a;pb[c]=b; c+=(a!=b)&(row[ne[j]]==0); }
    for(i64 j=0;j<c;j++){ i32 a=pa[j],b=pb[j];
      while(par[a]!=a){par[a]=par[par[a]];a=par[a];} while(par[b]!=b){par[b]=par[par[b]];b=par[b];}
      if(a!=b){ if(a<b)par[b]=a; else par[a]=b; if(--g==0)break; } }
    if(g){ dead[0]=0; for(i64 i=1;i<=k;i++){ /* root is always smaller: one pass flattens */
        i32 r=par[i]; dead[i]= r==i?1:dead[r]; int d=(int)dead[i]-(int)dead[up[i]];
        diff[cuts[i-1]]+=d; diff[end[cuts[i-1]]]-=d; } }
    for(i64 i=0;i<k;i++)if(!up[i+1])memset(lab+cuts[i],0,2*(size_t)(end[cuts[i]]-cuts[i]));
  }
  free(lab);free(cuts);free(par);free(up);free(mark);free(dead);free(pa);free(pb);}
