"""F2 use case: 'trace-certified' voting. One thinking trace; if it is PURE (finished, single committed candidate) serve it,
otherwise draw 2 more thinking votes and take the majority. vs always-1 and always-3. Also combined instability predictor (held-out)."""
import sys, os, itertools, math; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
HERE=os.path.dirname(os.path.abspath(__file__))
def maj(rs, first):
    cnt=collections.Counter(r['answer'] for r in rs if r['fr']=='stop' and r['answer'])
    if not cnt: return 0
    top=cnt.most_common(); best=[a for a,n in top if n==top[0][1]]
    if len(best)>1 and first['fr']=='stop' and first['answer'] in best: a=first['answer']
    else: a=best[0]
    return next(r['score'] for r in rs if r['answer']==a)
for task in ['gsmsym','mmlupro']:
    C=json.load(open(f'{HERE}/cache_{task}.json'))
    byv=collections.defaultdict(list)
    for c in C: byv[c['variant']].append(c)
    print('='*20,task)
    for crit_name,crit in [('pure (1 candidate, finished)', lambda c: c['fr']=='stop' and len(set(e[1] for e in c['ev']))<=1),
                           ('pure AND rt<2000', lambda c: c['fr']=='stop' and len(set(e[1] for e in c['ev']))<=1 and c['rt']<2000),
                           ('rt<2000 only (length baseline)', lambda c: c['fr']=='stop' and c['rt']<2000),
                           ('rt<median only', None)]:
        if crit is None:
            med=sorted(c['rt'] for c in C)[len(C)//2]; crit=lambda c,med=med: c['fr']=='stop' and c['rt']<med
        per=collections.defaultdict(list)
        for v,rs in byv.items():
            for i,first in enumerate(rs):
                others=[r for j,r in enumerate(rs) if j!=i]
                for pair in itertools.combinations(others,2):
                    trio=[first]+list(pair)
                    m3=maj(trio,first); t3=sum(r['ct'] for r in trio)
                    if crit(first): a,t,calls=first['score'],first['ct'],1
                    else: a,t,calls=m3,t3,3
                    per[first['problem']].append((first['score'],first['ct'],m3,t3,a,t,calls))
        allr=[x for v in per.values() for x in v]
        m=lambda i: mean([x[i] for x in allr])
        lo,hi=boot_ci(per, lambda it: mean([x[4]-x[2] for x in it]), B=500)
        lo2,hi2=boot_ci(per, lambda it: mean([x[4]-x[0] for x in it]), B=500)
        print(' certify by %-32s: single acc %.4f tok %.0f | maj3 acc %.4f tok %.0f | certified acc %.4f tok %.0f calls %.2f | cert-maj3 %+.4f [%+.4f,%+.4f] cert-single %+.4f [%+.4f,%+.4f] | share of maj3 gain kept %.0f%% at %.0f%% of maj3 tokens' % (
            crit_name, m(0),m(1),m(2),m(3),m(4),m(5),m(6), m(4)-m(2),lo,hi, m(4)-m(0),lo2,hi2, 100*(m(4)-m(0))/max(m(2)-m(0),1e-9), 100*m(5)/m(3)))
    # combined instability predictor: logistic regression on [log rt, mixed, log(1+switches), nocommit], held-out by problem
    F=[]
    for v,rs in byv.items():
        for a in rs:
            if a['fr']!='stop': continue
            others=[r for r in rs if r is not a]
            y=int(any(o['answer']!=a['answer'] for o in others))  # includes >8192 others (empty answer) as disagreement
            ev=a['ev']; nd=len(set(e[1] for e in ev)); sw=sum(1 for x,z in zip(ev,ev[1:]) if x[1]!=z[1])
            F.append((a['problem'], [1.0, math.log(a['rt'])-7, float(nd>=2), math.log(1+sw), float(nd==0)], y, 1-a['score']))
    def fit(X,Y,it=300,lr=0.5,l2=1e-3):
        w=[0.0]*len(X[0])
        for _ in range(it):
            g=[0.0]*len(w)
            for x,y in zip(X,Y):
                p=1/(1+math.exp(-sum(a*b for a,b in zip(w,x))))
                for k in range(len(w)): g[k]+=(p-y)*x[k]
            w=[a-lr*(b/len(X)+l2*a) for a,b in zip(w,g)]
        return w
    probs=sorted(set(f[0] for f in F))
    for tgt,ti in [('unstable(any other seed differs or >8192)',2),('wrong',3)]:
        res=collections.defaultdict(list)
        for s in range(5):
            A,B=split_problems(probs,seed=s)
            for tr,te in [(A,B),(B,A)]:
                Ftr=[f for f in F if f[0] in tr]; Fte=[f for f in F if f[0] in te]
                w=fit([f[1] for f in Ftr],[f[ti] for f in Ftr])
                sc=[sum(a*b for a,b in zip(w,f[1])) for f in Fte]
                pos=[s_ for s_,f in zip(sc,Fte) if f[ti]]; neg=[s_ for s_,f in zip(sc,Fte) if not f[ti]]
                res['combined'].append(auc(pos,neg))
                for nm,k in [('length',1),('mixed',2),('switches',3)]:
                    res[nm].append(auc([f[1][k] for f in Fte if f[ti]],[f[1][k] for f in Fte if not f[ti]]))
        print(' held-out AUC for %s: ' % tgt + ' | '.join('%s %.3f (min %.3f max %.3f)' % (k,mean(v),min(v),max(v)) for k,v in res.items()), ' base rate %.3f n=%d' % (mean([f[ti] for f in F]),len(F)))
