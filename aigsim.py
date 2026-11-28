import numpy as np, sys
def read_aig(path):
    with open(path,'rb') as f: data=f.read()
    nl=data.index(b'\n'); hdr=data[:nl].split(); M,I,L,O,A=map(int,hdr[1:6]); pos=nl+1
    outs=[]
    for _ in range(O):
        e=data.index(b'\n',pos); outs.append(int(data[pos:e])); pos=e+1
    ands=np.zeros((A,2),dtype=np.int64)
    def rd():
        nonlocal pos
        x=0;s=0
        while True:
            b=data[pos]; pos+=1
            x|=(b&0x7f)<<s
            if not b&0x80: return x
            s+=7
    for i in range(A):
        lhs=2*(I+1+i); d0=rd(); d1=rd(); r0=lhs-d0; r1=r0-d1
        ands[i]=(r0,r1)
    return I,outs,ands
def simulate_all(path):
    I,outs,ands=read_aig(path)
    W=1<<(I-6)
    ONES=np.uint64(0xFFFFFFFFFFFFFFFF)
    pat=[0xAAAAAAAAAAAAAAAA,0xCCCCCCCCCCCCCCCC,0xF0F0F0F0F0F0F0F0,0xFF00FF00FF00FF00,0xFFFF0000FFFF0000,0xFFFFFFFF00000000]
    idx=np.arange(W,dtype=np.uint64)
    def pi(i):
        if i<6: return np.full(W,pat[i],dtype=np.uint64)
        return np.where((idx>>np.uint64(i-6))&np.uint64(1)==1,ONES,np.uint64(0))
    A=len(ands)
    ref=np.zeros(I+1+A,dtype=np.int64)
    for r0,r1 in ands: ref[r0>>1]+=1; ref[r1>>1]+=1
    for o in outs: ref[o>>1]+=1
    val={}
    def get(l):
        v=l>>1
        if v==0: a=np.zeros(W,dtype=np.uint64)
        elif v<=I:
            a=pi(v-1)
        else: a=val[v]
        return ~a if l&1 else a
    def rel(l):
        v=l>>1
        if v>I:
            ref[v]-=1
            if ref[v]==0: del val[v]
    for i in range(A):
        r0,r1=int(ands[i,0]),int(ands[i,1])
        val[I+1+i]=get(r0)&get(r1)
        rel(r0); rel(r1)
    res=[get(o).copy() for o in outs]
    return I,np.array(res)
if __name__=='__main__':
    import time; t=time.time()
    I,tt=simulate_all(sys.argv[1]); print(I,tt.shape,time.time()-t)
    np.save(sys.argv[2],tt)
