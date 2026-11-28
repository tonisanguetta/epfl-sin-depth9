import sys, collections
def parse(path):
    ins=[];outs=[];nodes={}  # out -> (fanins, cover lines)
    cur=None
    with open(path) as f:
        buf=''
        for line in f:
            line=line.rstrip('\n')
            if line.endswith('\\'):
                buf+=line[:-1]+' '; continue
            line=buf+line; buf=''
            if not line or line[0]=='#': continue
            if line[0]=='.':
                t=line.split()
                if t[0]=='.inputs': ins+=t[1:]; cur=None
                elif t[0]=='.outputs': outs+=t[1:]; cur=None
                elif t[0]=='.names':
                    cur=[]; nodes[t[-1]]=(t[1:-1],cur)
                else: cur=None
            elif cur is not None: cur.append(line)
    return ins,outs,nodes
if __name__=='__main__':
    ins,outs,nodes=parse(sys.argv[1])
    print('PI',len(ins),'PO',len(outs),'nodes',len(nodes))
    lev={i:0 for i in ins}
    sys.setrecursionlimit(10000)
    order=[]
    # iterative topo
    for o in nodes:
        if o in lev: continue
        st=[o]
        while st:
            n=st[-1]
            if n in lev: st.pop(); continue
            fi=nodes[n][0]
            pend=[x for x in fi if x not in lev]
            if pend: st.extend(pend)
            else:
                lev[n]=(1+max(lev[x] for x in fi)) if fi else 0
                st.pop()
    h=collections.Counter(lev[n] for n in nodes)
    fan=collections.Counter(len(nodes[n][0]) for n in nodes)
    print('levels hist',sorted(h.items()))
    print('fanin hist',sorted(fan.items()))
    print('PO levels',collections.Counter(lev[o] for o in outs))
    # how many PI fanins at each level
    pis=set(ins)
    pc=collections.defaultdict(collections.Counter)
    for n,(fi,_) in nodes.items():
        pc[lev[n]][sum(1 for x in fi if x in pis)]+=1
    for l in sorted(pc): print('lev',l,'#PI-fanins hist',sorted(pc[l].items()))
