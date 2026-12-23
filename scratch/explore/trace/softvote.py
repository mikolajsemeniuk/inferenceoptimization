"""Soft voting: each trace votes with its in-trace commit distribution instead of only its final answer.
Compare plain majority of k traces vs soft votes, k=1,2,3,5 (same variant, different seeds)."""
import sys, os, math, itertools; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
HERE=os.path.dirname(os.path.abspath(__file__))
def okmap(rs):
    m={}
    for r in rs:
        for e,o in zip(r['ev'],r['evok']): m[e[1]]=o
        if r['fr']=='stop' and r['answer']: m[r['answer']]=r['score']
    return m
def plain(rs):
    w=collections.Counter()
    for i,r in enumerate(rs):
        if r['fr']=='stop' and r['answer']: w[r['answer']]+=1+1e-6*(len(rs)-i)
    return w
def soft(rs, alpha):
    """final answer gets weight alpha, the remaining (1-alpha) is spread by commit shares; unfinished traces: all weight by commit shares, scaled by beta"""
    w=collections.Counter()
    for i,r in enumerate(rs):
        cnt=collections.Counter(e[1] for e in r['ev']); n=sum(cnt.values())
        if r['fr']=='stop' and r['answer']:
            w[r['answer']]+=alpha+1e-6*(len(rs)-i)
            for c,k in cnt.items(): w[c]+=(1-alpha)*k/n
            if not n: w[r['answer']]+=(1-alpha)
        elif n:
            for c,k in cnt.items(): w[c]+=0.5*k/n
    return w
def plain_salv(rs, wt=1.0):
    w=plain(rs)
    for r in rs:
        if not (r['fr']=='stop' and r['answer']) and r['ev']:
            cnt=collections.Counter(e[1] for e in r['ev']); w[cnt.most_common(1)[0][0]]+=wt
    return w
def purity_nosalv(rs):
    w=collections.Counter()
    for i,r in enumerate(rs):
        nd=len(set(e[1] for e in r['ev']))
        if r['fr']=='stop' and r['answer']: w[r['answer']]+=(1.0 if nd<=1 else 0.5)+1e-6*(len(rs)-i)
    return w
def purity_w(rs):
    w=collections.Counter()
    for i,r in enumerate(rs):
        nd=len(set(e[1] for e in r['ev']))
        if r['fr']=='stop' and r['answer']: w[r['answer']]+=(1.0 if nd<=1 else 0.5)+1e-6*(len(rs)-i)
        elif r['ev']:
            cnt=collections.Counter(e[1] for e in r['ev']); w[cnt.most_common(1)[0][0]]+=0.25
    return w
for task in ['gsmsym','mmlupro']:
    C=json.load(open(f'{HERE}/cache_{task}.json'))
    byv=collections.defaultdict(list)
    for c in C: byv[c['variant']].append(c)
    print('='*20,task)
    schemes={'plain majority':plain,'plain+salvage(w=1)':plain_salv,'plain+salvage(w=.25)':lambda rs: plain_salv(rs,0.25),'purity-w, no salvage':purity_nosalv,'purity-w + salvage':purity_w,'soft a=0.5':lambda rs: soft(rs,0.5)}
    for k in [1,2,3,5]:
        per={s:collections.defaultdict(list) for s in schemes}
        for v,rs in byv.items():
            if len(rs)<k: continue
            om=okmap(rs)
            for combo in itertools.permutations(rs,k) if k<=2 else itertools.combinations(rs,k):
                for s,f in schemes.items():
                    w=f(list(combo))
                    a=w.most_common(1)[0][0] if w else None
                    per[s][rs[0]['problem']].append(om.get(a,0) if a is not None else 0)
        base=per['plain majority']
        out=' k=%d ' % k
        for s in schemes:
            allr=[x for v in per[s].values() for x in v]
            joint={p:[a-b for a,b in zip(per[s][p],base[p])] for p in per[s]}
            lo,hi=boot_ci(joint, lambda it: mean(it), B=500)
            out+='| %s %.4f (%+.4f [%+.4f,%+.4f]) ' % (s,mean(allr),mean(allr)-mean([x for v in base.values() for x in v]),lo,hi)
        print(out)
