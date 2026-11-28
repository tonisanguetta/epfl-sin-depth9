import numpy as np, sys, collections, time
from dag import leaf_level, mux_level, PAT
T0=time.time()
DEPTH=int(sys.argv[1]) if len(sys.argv)>1 else 9
OUT=sys.argv[2] if len(sys.argv)>2 else 'sin_depth9.blif'
TT=sys.argv[3] if len(sys.argv)>3 else 'sin_tt.npy'    # truth table: (outputs, 2^18) uint64, bit k of word w = f(x=64w+k)
NAME=sys.argv[4] if len(sys.argv)>4 else 'sin'       # model / output base name
tt=np.load(TT, allow_pickle=False)
if tt.ndim != 2 or tt.shape[1] != (1 << 18) or tt.shape[0] < 1 or tt.dtype != np.uint64:
    raise ValueError("Expected one or more 24-input truth tables of 262144 uint64 words each")
if DEPTH < 1:
    raise ValueError("Depth must be positive")
O=tt.shape[0]
lit1,words,base1=leaf_level(tt)
lit2,tab2,base2=mux_level(lit1,base1)
lit3,tab3,base3=mux_level(lit2,base2)
lit4,tab4,base4=mux_level(lit3,base3)
tabs={2:(tab2,base1),3:(tab3,base2),4:(tab4,base3)}
# levels of lower nodes
lvl=np.zeros(base4,dtype=np.int8); lvl[7:base1]=1
for k in (2,3,4):
    tab,b=tabs[k]
    lvl[b:b+len(tab)]=1+lvl[tab>>1].max(axis=1)
def nm(i):
    return 'a[%d]'%(i-1) if i<=6 else 'n%d'%i
# ---------- top network ----------
top=[]   # (name, fanin names, cubes, level)
nid=[base4]
def newnode(fanins,cubes,level,name=None):
    if name is None:
        name='n%d'%nid[0]; nid[0]+=1
    top.append((name,fanins,cubes,level)); return name
dec={}
def decoder(hi,nb,val):
    """AND of literals of bits hi..hi-nb+1 equal to val (nb bits). returns (name, pol, level)"""
    if nb==1: return ('a[%d]'%hi, 0 if val else 1, 0)
    k=(hi,nb,val)
    if k not in dec:
        f=['a[%d]'%(hi-i) for i in range(nb)]
        cube=''.join('1' if (val>>(nb-1-i))&1 else '0' for i in range(nb))
        dec[k]=(newnode(f,[cube],1),0,1)
    return dec[k]
gates={}
def gate(P,ln):
    """indicator of top ln bits == P ; returns (name,pol,level)"""
    k=(P,ln)
    if k in gates: return gates[k]
    parts=[]; hi=23; rem=ln
    while rem>0:
        nb=min(6,rem); val=(P>>(rem-nb))&((1<<nb)-1)
        if nb<=2 and rem<ln:   # short tail: feed raw literals
            for i in range(nb): parts.append(('a[%d]'%(hi-i), 0 if (val>>(nb-1-i))&1 else 1, 0))
        else: parts.append(decoder(hi,nb,val))
        hi-=nb; rem-=nb
    if len(parts)==1: g=parts[0]
    else:
        assert len(parts)<=6
        g=(newnode([p[0] for p in parts],[''.join('0' if p[1] else '1' for p in parts)],1+max(p[2] for p in parts)),0,1+max(p[2] for p in parts))
    gates[k]=g; return g
used=np.zeros(base4,dtype=bool)
stats=collections.Counter()
def build_output(j):
    # terms: list of (data literal or None, cube)
    L4=lit4[j]
    tb4,b4=tabs[4]
    def terms_for(nsplit_set):
        terms=[]; ones=set()
        for P in range(4096):
            L=int(L4[P])
            if L==0: continue
            if L==1: ones.add((P,12)); continue
            i=L>>1
            if P in nsplit_set and i>=b4:
                ch=tb4[i-b4]^(L&1)
                for k in range(4):
                    c=int(ch[k])
                    if c==0: continue
                    if c==1: ones.add((4*P+k,14)); continue
                    terms.append((c,(4*P+k,14)))
            else: terms.append((L,(P,12)))
        # merge const-1 cubes
        changed=True
        while changed:
            changed=False
            for (P,ln) in sorted(ones,key=lambda t:-t[1]):
                if (P,ln) in ones and (P^1,ln) in ones and ln>1:
                    ones.discard((P,ln)); ones.discard((P^1,ln)); ones.add((P>>1,ln-1)); changed=True
        return terms,ones
    def pack(terms,ones,emit):
        if not terms and not ones:
            if emit:
                newnode([], [], 0, name='%s[%d]' % (NAME, j))
            return True
        # items: (ready_level, kind, payload) ; kind 2 = pair(dataname,datapol,gatename,gatepol) ; kind 1 = single (name,pol)
        byl=collections.defaultdict(list)
        for (L,cube) in terms:
            g=gate(*cube) if emit else (None,0,2 if cube[1]>6 else (1 if cube[1]>1 else 0))
            dl=int(lvl[L>>1])
            byl[max(dl,g[2])].append((2,(nm(L>>1),L&1,g[0],g[1])))
        for cube in ones:
            g=gate(*cube) if emit else (None,0,2 if cube[1]>6 else (1 if cube[1]>1 else 0))
            byl[g[2]].append((1,(g[0],g[1])))
        carry=[]
        for lev in range(1,DEPTH+1):
            avail=carry+[it for l in range(0,lev) for it in byl.pop(l,[])]
            carry=[]
            if not avail: continue
            remaining_later=any(byl[l] for l in byl)
            if len(avail)==1 and avail[0][0]==1 and remaining_later:
                carry=avail; continue
            # pack pairs first then singles, 6 slots per LUT
            avail.sort(key=lambda it:-it[0])
            luts=[]; cur=[]; slots=0
            for it in avail:
                if slots+it[0]>6:
                    luts.append(cur); cur=[]; slots=0
                cur.append(it); slots+=it[0]
            if cur: luts.append(cur)
            # try to fill single free slots of pair-LUTs: (simple, skip)
            new=[]
            last = (not remaining_later) and len(luts)==1
            for cur in luts:
                if len(cur)==1 and cur[0][0]==1 and not last:
                    new.append(cur[0]); continue
                if emit:
                    cols=[]; cubes=[]
                    def col(n):
                        if n not in cols: cols.append(n)
                        return cols.index(n)
                    for it in cur:
                        if it[0]==2:
                            dn,dp,gn,gp=it[1]; col(dn); col(gn)
                        else: col(it[1][0])
                    for it in cur:
                        c=['-']*len(cols)
                        if it[0]==2:
                            dn,dp,gn,gp=it[1]; c[cols.index(dn)]='0' if dp else '1'; c[cols.index(gn)]='0' if gp else '1'
                        else: c[cols.index(it[1][0])]='0' if it[1][1] else '1'
                        cubes.append(''.join(c))
                    name=newnode(cols,cubes,lev,name=('%s[%d]'%(NAME,j) if last else None))
                else: name=None
                new.append((1,(name,0)))
                stats['top']+= 1 if emit else 0
            carry=new
            if last: return True
        return False
    # choose number of splits
    cand=[P for P in range(4096) if (int(L4[P])>>1)>=b4]
    # prefer nodes used once overall
    cand.sort(key=lambda P: usecount4[(int(L4[P])>>1)-b4])
    ns=0
    while True:
        S=set(cand[:ns]); terms,ones=terms_for(S)
        ok=pack_check(terms,ones)
        if ok: break
        ns+=32
        if ns>len(cand)+32: raise RuntimeError('cannot fit output %d'%j)
    if not pack(terms,ones,True):
        raise RuntimeError('failed to emit output %d within depth %d' % (j, DEPTH))
    for (L,cube) in terms: used[L>>1]=True
    stats['terms']+=len(terms); stats['ones']+=len(ones); stats['splits']+=ns
    return ns,len(terms),len(ones)
def pack_check(terms,ones):
    # slot simulation without emitting
    cnt=collections.Counter()   # ready level -> slots
    for (L,cube) in terms:
        gl=2 if cube[1]>6 else (1 if cube[1]>1 else 0)
        cnt[max(int(lvl[L>>1]),gl),2]+=1
    for cube in ones:
        gl=2 if cube[1]>6 else (1 if cube[1]>1 else 0)
        cnt[gl,1]+=1
    carry=0
    for lev in range(1,DEPTH+1):
        pairs=sum(cnt.pop((l,2),0) for l in range(lev)); singles=carry+sum(cnt.pop((l,1),0) for l in range(lev))
        if pairs==0 and singles<=1:
            carry=singles; continue
        nl=pairs//3; rp=pairs%3
        slots_free=0
        if rp: nl+=1; slots_free=6-2*rp
        s=max(0,singles-slots_free)
        nl+=(s+5)//6
        carry=nl
    rest=sum(cnt.values())
    return rest==0 and carry<=1
tb4,b4=tabs[4]
ids=(lit4>>1).reshape(-1); usecount4=np.bincount(ids[ids>=b4]-b4,minlength=len(tb4))
for j in range(O):
    r=build_output(j)
    print('out',j,'splits,terms,ones',r,flush=True)
# mark & sweep lower nodes
for k in (4,3,2):
    tab,b=tabs[k]
    u=np.nonzero(used[b:b+len(tab)])[0]
    ch=(tab[u]>>1).reshape(-1); used[ch]=True
nleaf=int(used[7:base1].sum()); n2=int(used[base1:base2].sum()); n3=int(used[base2:base3].sum()); n4=int(used[base3:base4].sum())
print('lower used: leaf',nleaf,'L2',n2,'L3',n3,'L4',n4,' top nodes',len(top),' TOTAL',nleaf+n2+n3+n4+len(top))
print('top level hist',sorted(collections.Counter(t[3] for t in top).items()),stats)
# ---------- write BLIF ----------
MT=[''.join('1' if (k>>i)&1 else '0' for i in range(6)) for k in range(64)]
with open(OUT,'w', encoding='ascii', newline='\n') as f:
    f.write('.model '+NAME+'\n.inputs '+' '.join('a[%d]'%i for i in range(24))+'\n.outputs '+' '.join('%s[%d]'%(NAME,j) for j in range(O))+'\n')
    hdr='.names a[0] a[1] a[2] a[3] a[4] a[5] n%d\n'
    buf=[]
    for i in np.nonzero(used[7:base1])[0]:
        w=int(words[i]); on=[k for k in range(64) if (w>>k)&1]
        if len(on)<=32: buf.append(hdr%(i+7)+''.join(MT[k]+' 1\n' for k in on))
        else: buf.append(hdr%(i+7)+''.join(MT[k]+' 0\n' for k in range(64) if not (w>>k)&1))
    f.write(''.join(buf)); buf=[]
    for k in (2,3,4):
        tab,b=tabs[k]; sA='a[%d]'%(2*k+2); sB='a[%d]'%(2*k+3)
        for u in np.nonzero(used[b:b+len(tab)])[0]:
            ch=[int(c) for c in tab[u]]
            cols=[]
            for c in ch:
                if c>1 and (c>>1) not in cols: cols.append(c>>1)
            cubes=[]
            for q,c in enumerate(ch):
                if c==0: continue
                cu=['-']*len(cols)
                if c>1: cu[cols.index(c>>1)]='0' if c&1 else '1'
                cubes.append(''.join(cu)+('1' if q&1 else '0')+('1' if q&2 else '0')+' 1\n')
            buf.append('.names '+' '.join(nm(c) for c in cols)+' '+sA+' '+sB+' n%d\n'%(b+u)+''.join(cubes))
        f.write(''.join(buf)); buf=[]
    for (name,fan,cubes,lev) in top:
        f.write('.names '+' '.join(fan)+' '+name+'\n'+''.join(c+' 1\n' for c in cubes))
    f.write('.end\n')
print('written',OUT,'time',time.time()-T0)
