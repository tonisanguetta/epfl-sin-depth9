# Reproducible stress case: one pseudo-random 24-input function.
# Writes the truth table and an independent reference netlist (plain leaf LUTs + binary mux tree, no sharing).
import numpy as np, sys
seed=int(sys.argv[1]) if len(sys.argv)>1 else 2026
tt=np.random.default_rng(seed).integers(0,2**64,size=(1,1<<18),dtype=np.uint64)
np.save('rand_tt.npy',tt)
MT=[''.join('1' if (k>>i)&1 else '0' for i in range(6)) for k in range(64)]
with open('rand_ref.blif','w') as f:
    f.write('.model rnd\n.inputs '+' '.join('a[%d]'%i for i in range(24))+'\n.outputs rnd[0]\n')
    for w in range(1<<18):
        v=int(tt[0,w])
        f.write('.names a[0] a[1] a[2] a[3] a[4] a[5] t0_%d\n'%w+''.join(MT[k]+' 1\n' for k in range(64) if (v>>k)&1))
    n=1<<18
    for lev in range(18):
        n//=2
        for i in range(n):
            out='rnd[0]' if n==1 else 't%d_%d'%(lev+1,i)
            f.write('.names t%d_%d t%d_%d a[%d] %s\n1-0 1\n-11 1\n'%(lev,2*i,lev,2*i+1,6+lev,out))
    f.write('.end\n')
print('written rand_tt.npy, rand_ref.blif (seed %d)'%seed)
