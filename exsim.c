// Exhaustive equivalence check of two BLIF netlists with 24 inputs a[0..23]:
// simulates both on all 2^24 input patterns and compares every output bit.
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <omp.h>
#define NPI 24
#define LOWV 12
#define NW 64            /* 2^12 low patterns = 64 words */
typedef uint64_t u64;
typedef struct { int nfan; int *fan; int ncube; unsigned short *care,*val; int offset; int high; int slot; } Node;
typedef struct { Node *nd; int n, cap; char **names; int *ht; int hcap; int nout; int *outs; char **outnames; int *order; int nlow,nhigh; u64 *lowvals; } Net;
static unsigned hstr(const char*s){unsigned h=2166136261u;while(*s){h^=(unsigned char)*s++;h*=16777619u;}return h;}
static int lookup(Net*N,const char*s,int create){
  unsigned h=hstr(s)&(N->hcap-1);
  while(N->ht[h]>=0){ if(!strcmp(N->names[N->ht[h]],s)) return N->ht[h]; h=(h+1)&(N->hcap-1);} 
  if(!create) return -1;
  if(N->n==N->cap){fprintf(stderr,"too many signals\n");exit(1);} 
  int id=N->n++; N->names[id]=strdup(s); N->ht[h]=id; N->nd[id].nfan=-1; return id; }
static char *readline_cont(FILE*f){ // handles '\' continuation
  static char *buf=NULL; static size_t cap=0; size_t len=0; 
  if(!buf){cap=1<<16;buf=malloc(cap);} 
  for(;;){ if(len+65536>cap){cap*=2;buf=realloc(buf,cap);} 
    if(!fgets(buf+len,cap-len,f)){ if(len==0) return NULL; break; }
    len+=strlen(buf+len); while(len>0&&(buf[len-1]=='\n'||buf[len-1]=='\r')) buf[--len]=0;
    if(len>0&&buf[len-1]=='\\'){ buf[len-1]=' '; continue; } break; }
  return buf; }
static void parse(Net*N,const char*path){
  N->cap=3000000; N->hcap=1<<23; N->nd=calloc(N->cap,sizeof(Node)); N->names=calloc(N->cap,sizeof(char*)); N->ht=malloc(N->hcap*sizeof(int)); memset(N->ht,-1,N->hcap*sizeof(int)); N->n=0;
  char nm[32]; for(int i=0;i<NPI;i++){ sprintf(nm,"a[%d]",i); int id=lookup(N,nm,1); N->nd[id].nfan=-2; }
  N->outs=malloc(64*sizeof(int)); N->outnames=malloc(64*sizeof(char*)); N->nout=0;
  FILE*f=fopen(path,"r"); if(!f){perror(path);exit(1);} char*line; int cur=-1; int ccap=0;
  while((line=readline_cont(f))){
    if(line[0]=='#'||line[0]==0) continue;
    if(line[0]=='.'){
      cur=-1;
      if(!strncmp(line,".names",6)){
        int ids[64],k=0; char*tok=strtok(line+6," \t"); while(tok){ if(k>=64){fprintf(stderr,"fanin too large\n");exit(1);} ids[k++]=lookup(N,tok,1); tok=strtok(NULL," \t"); }
        cur=ids[k-1]; Node*d=&N->nd[cur]; if(d->nfan!=-1){fprintf(stderr,"redefined %s\n",N->names[cur]);exit(1);} 
        d->nfan=k-1; d->fan=malloc((k-1)*sizeof(int)+1); memcpy(d->fan,ids,(k-1)*sizeof(int)); d->ncube=0; ccap=0; d->care=d->val=NULL; d->offset=0;
        if(d->nfan>16){fprintf(stderr,"nfan>16\n");exit(1);} 
      } else if(!strncmp(line,".outputs",8)){
        char*tok=strtok(line+8," \t"); while(tok){ N->outnames[N->nout]=strdup(tok); N->outs[N->nout++]=lookup(N,tok,1); tok=strtok(NULL," \t"); }
      } else if(!strncmp(line,".inputs",7)){
        char*tok=strtok(line+7," \t"); while(tok){ int id=lookup(N,tok,0); if(id<0||id>=NPI){fprintf(stderr,"unexpected input %s\n",tok);exit(1);} tok=strtok(NULL," \t"); }
      }
      continue; }
    if(cur<0) continue;
    Node*d=&N->nd[cur]; char*in=line,*out;
    if(d->nfan==0){ out=line; } else { out=strchr(line,' '); if(!out){fprintf(stderr,"bad cube\n");exit(1);} *out++=0; while(*out==' ')out++; }
    if(d->ncube==ccap){ ccap=ccap?ccap*2:4; d->care=realloc(d->care,ccap*sizeof(short)); d->val=realloc(d->val,ccap*sizeof(short)); }
    unsigned short care=0,val=0; if(d->nfan){ if((int)strlen(in)!=d->nfan){fprintf(stderr,"cube width mismatch at %s\n",N->names[cur]);exit(1);} for(int i=0;i<d->nfan;i++){ if(in[i]=='1'){care|=1<<i;val|=1<<i;} else if(in[i]=='0'){care|=1<<i;} else if(in[i]!='-'){fprintf(stderr,"bad char\n");exit(1);} } }
    int ov=(out[0]=='1'); if(d->ncube==0) d->offset=!ov; else if(d->offset==ov){fprintf(stderr,"mixed cover\n");exit(1);} 
    d->care[d->ncube]=care; d->val[d->ncube]=val; d->ncube++;
  }
  fclose(f);
  // topo order + high flag
  int n=N->n; N->order=malloc(n*sizeof(int)); int no=0; char*state=calloc(n,1); int*stack=malloc(n*sizeof(int)); 
  for(int i=0;i<NPI;i++){ state[i]=2; N->nd[i].high=(i>=LOWV); }
  for(int r=0;r<n;r++){ if(state[r]) continue; int sp=0; stack[sp++]=r;
    while(sp){ int v=stack[sp-1]; Node*d=&N->nd[v]; if(state[v]==2){sp--;continue;} if(d->nfan==-1){fprintf(stderr,"undriven signal %s\n",N->names[v]);exit(1);} 
      int pend=0; for(int i=0;i<d->nfan;i++){ int u=d->fan[i]; if(state[u]==0){ stack[sp++]=u; pend=1; } else if(state[u]==1){fprintf(stderr,"combinational loop\n");exit(1);} }
      if(pend){ state[v]=1; continue; }
      // all fanins done
      d->high=0; for(int i=0;i<d->nfan;i++) d->high|=N->nd[d->fan[i]].high; state[v]=2; N->order[no++]=v; sp--; }
    }
  // note: state 1 used both as "on stack"; loops would be mis-detected only if revisiting; fine for DAGs
  N->nlow=N->nhigh=0; for(int k=0;k<no;k++){ Node*d=&N->nd[N->order[k]]; d->slot = d->high? N->nhigh++ : N->nlow++; }
  free(state); free(stack);
  fprintf(stderr,"%s: %d nodes (%d low-only, %d high), %d outputs\n",path,no,N->nlow,N->nhigh,N->nout);
}
static u64 LOWPI[LOWV][NW], ZERO[NW], ONES[NW];
static inline const u64* sigval(Net*N,int s,const u64*hv,unsigned P){
  Node*d=&N->nd[s];
  if(s<NPI) return s<LOWV? LOWPI[s] : (((P>>(s-LOWV))&1)? ONES: ZERO);
  return d->high? hv+(size_t)d->slot*NW : N->lowvals+(size_t)d->slot*NW; }
static void evalnode(Net*N,int v,u64*out,const u64*hv,unsigned P){
  Node*d=&N->nd[v]; const u64*in[16]; for(int i=0;i<d->nfan;i++) in[i]=sigval(N,d->fan[i],hv,P);
  for(int w=0;w<NW;w++) out[w]=0;
  for(int c=0;c<d->ncube;c++){ u64 t[NW]; for(int w=0;w<NW;w++) t[w]=~0ULL; unsigned care=d->care[c],val=d->val[c];
    for(int i=0;i<d->nfan;i++) if(care>>i&1){ const u64*x=in[i]; if(val>>i&1){ for(int w=0;w<NW;w++) t[w]&=x[w]; } else { for(int w=0;w<NW;w++) t[w]&=~x[w]; } }
    for(int w=0;w<NW;w++) out[w]|=t[w]; }
  if(d->offset) for(int w=0;w<NW;w++) out[w]=~out[w];
}
static void evallow(Net*N){ N->lowvals=malloc((size_t)(N->nlow+1)*NW*sizeof(u64)); int no=N->nlow+N->nhigh; for(int k=0;k<no;k++){ int v=N->order[k]; Node*d=&N->nd[v]; if(!d->high) evalnode(N,v,N->lowvals+(size_t)d->slot*NW,NULL,0); } }
int main(int argc,char**argv){
  if(argc<3){fprintf(stderr,"usage: exsim A.blif B.blif\n");return 1;}
  static const u64 pat[6]={0xAAAAAAAAAAAAAAAAULL,0xCCCCCCCCCCCCCCCCULL,0xF0F0F0F0F0F0F0F0ULL,0xFF00FF00FF00FF00ULL,0xFFFF0000FFFF0000ULL,0xFFFFFFFF00000000ULL};
  for(int w=0;w<NW;w++){ ZERO[w]=0; ONES[w]=~0ULL; for(int i=0;i<LOWV;i++) LOWPI[i][w]= i<6? pat[i] : (((w>>(i-6))&1)?~0ULL:0); }
  Net A={0},B={0}; parse(&A,argv[1]); parse(&B,argv[2]);
  if(A.nout!=B.nout){fprintf(stderr,"different number of outputs\n");return 1;}
  int *bmap=malloc(A.nout*sizeof(int)); for(int i=0;i<A.nout;i++){ bmap[i]=-1; for(int j=0;j<B.nout;j++) if(!strcmp(A.outnames[i],B.outnames[j])) bmap[i]=B.outs[j]; if(bmap[i]<0){fprintf(stderr,"output %s missing\n",A.outnames[i]);return 1;} }
  evallow(&A); evallow(&B);
  long long mism=0; long long ones[64]={0}; unsigned long long chk=0;
  #pragma omp parallel reduction(+:mism) reduction(^:chk)
  { u64*ha=malloc((size_t)(A.nhigh+1)*NW*sizeof(u64)),*hb=malloc((size_t)(B.nhigh+1)*NW*sizeof(u64)); long long lones[64]={0};
    #pragma omp for schedule(dynamic,8)
    for(int P=0;P<(1<<(NPI-LOWV));P++){
      int na=A.nlow+A.nhigh; for(int k=0;k<na;k++){ int v=A.order[k]; Node*d=&A.nd[v]; if(d->high) evalnode(&A,v,ha+(size_t)d->slot*NW,ha,P); }
      int nb=B.nlow+B.nhigh; for(int k=0;k<nb;k++){ int v=B.order[k]; Node*d=&B.nd[v]; if(d->high) evalnode(&B,v,hb+(size_t)d->slot*NW,hb,P); }
      for(int o=0;o<A.nout;o++){ const u64*x=sigval(&A,A.outs[o],ha,P),*y=sigval(&B,bmap[o],hb,P);
        for(int w=0;w<NW;w++){ mism+=__builtin_popcountll(x[w]^y[w]); lones[o]+=__builtin_popcountll(x[w]); chk^=(x[w]*0x9E3779B97F4A7C15ULL)^((u64)P<<20|(u64)o<<8|w)*0xC2B2AE3D27D4EB4FULL; } }
    }
    #pragma omp critical
    for(int o=0;o<A.nout;o++) ones[o]+=lones[o];
    free(ha); free(hb); }
  printf("patterns simulated: %lld  outputs: %d\n",1LL<<NPI,A.nout);
  printf("ones per output (netlist A):"); for(int o=0;o<A.nout;o++) printf(" %lld",ones[o]); printf("\n");
  printf("truth-table checksum A: %016llx\n",chk);
  printf("mismatching output bits: %lld\n",mism);
  printf(mism==0? "RESULT: EQUIVALENT on all 2^24 input patterns\n":"RESULT: NOT EQUIVALENT\n");
  return mism!=0; }
