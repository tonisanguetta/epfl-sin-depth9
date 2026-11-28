import numpy as np
ONES=np.uint64(0xFFFFFFFFFFFFFFFF)
PAT=[0xAAAAAAAAAAAAAAAA,0xCCCCCCCCCCCCCCCC,0xF0F0F0F0F0F0F0F0,0xFF00FF00FF00FF00,0xFFFF0000FFFF0000,0xFFFFFFFF00000000]
def leaf_level(tt):
    """tt: (O, W) uint64. returns lit array (O,W) int64 and table of canonical words for node ids.
       literal = 2*id+pol ; id 0 = const0 ; ids 1..6 = PIs a0..a5 ; ids >=7 = LUT nodes"""
    pol=(tt&np.uint64(1)).astype(np.int64)
    canon=np.where(pol==1,~tt,tt)
    u,inv=np.unique(canon,return_inverse=True)
    inv=inv.reshape(canon.shape)
    # map: const0 -> 0, PAT[i] -> i+1, others -> 7..
    ids=np.zeros(len(u),dtype=np.int64); nxt=7; words=[]
    special={0:0}
    for i,p in enumerate(PAT): special[p]=i+1
    for k,wv in enumerate(u):
        s=special.get(int(wv))
        if s is None: ids[k]=nxt; nxt+=1; words.append(wv)
        else: ids[k]=s
    lit=2*ids[inv]+pol
    return lit, np.array(words,dtype=np.uint64), nxt
def mux_level(lit, base):
    """lit: (O, W) literals at current level (W multiple of 4). returns (O,W/4) literals, node table (K,4) child lits, new base"""
    O,W=lit.shape
    g=lit.reshape(O,W//4,4)
    pol=(g[:,:,0]&1)
    gc=g^pol[:,:,None]
    same=(gc[:,:,0]==gc[:,:,1])&(gc[:,:,0]==gc[:,:,2])&(gc[:,:,0]==gc[:,:,3])
    flat=gc.reshape(-1,4)
    key=flat[~same.reshape(-1)]
    u,inv=np.unique(key,axis=0,return_inverse=True)
    out=np.empty(O*(W//4),dtype=np.int64)
    sm=same.reshape(-1)
    out[sm]=flat[sm,0]
    out[~sm]=2*(base+inv.reshape(-1))
    out^=pol.reshape(-1)
    return out.reshape(O,W//4), u, base+len(u)
if __name__=='__main__':
    tt=np.load('sin_tt.npy')
    lit,words,base=leaf_level(tt)
    print('level1 LUTs',len(words)); tot=len(words)
    L=2
    while lit.shape[1]>1:
        lit,tab,base=mux_level(lit,base)
        print('level',L,'nodes',len(tab),'blocks',lit.shape[1]); tot+=len(tab); L+=1
    print('total',tot)
