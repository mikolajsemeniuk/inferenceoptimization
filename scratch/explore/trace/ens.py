"""T1: does one trace's candidate set predict other seeds' final answers?  T5: agreement at first commit vs final.
   Single-trace confidence features vs correctness / instability."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
HERE=os.path.dirname(os.path.abspath(__file__))
for task in ['gsmsym','mmlupro']:
    C = json.load(open(f'{HERE}/cache_{task}.json'))
    byv=collections.defaultdict(list)
    for c in C: byv[c['variant']].append(c)
    print('='*20, task)
    # --- T5 pairwise disagreement among seeds: first commit vs final (pairs where both stop & have commits)
    d_first=d_final=d_mode=n=0
    perp=collections.defaultdict(list)
    for v,rs in byv.items():
        rs=[r for r in rs if r['fr']=='stop' and r['ev']]
        for i in range(len(rs)):
            for j in range(i+1,len(rs)):
                a,b=rs[i],rs[j]
                x=(a['ev'][0][1]!=b['ev'][0][1], a['answer']!=b['answer'])
                perp[a['problem']].append(x)
    allp=[x for v in perp.values() for x in v]
    print(' seed pairs (both finished, both have a commit): n=%d ; disagree at FIRST commit %.4f ; disagree at FINAL %.4f' % (len(allp), mean([x[0] for x in allp]), mean([x[1] for x in allp])))
    lo,hi=boot_ci(perp, lambda it: mean([x[0] for x in it])-mean([x[1] for x in it]), B=1000)
    print('   diff first-final %.4f CI [%.4f,%.4f]' % (mean([x[0] for x in allp])-mean([x[1] for x in allp]), lo,hi))
    # --- T1: when seed j's final differs from seed i's final, is j's final among i's in-trace candidates?
    hit=tot=0; base=[]; perp=collections.defaultdict(list)
    for v,rs in byv.items():
        rs=[r for r in rs if r['fr']=='stop' and r['ev'] and r['answer']]
        for a in rs:
            ca=set(e[1] for e in a['ev'])
            for b in rs:
                if a is b or a['answer']==b['answer']: continue
                h = b['answer'] in ca
                perp[a['problem']].append((h, len(ca-{a['answer']})))
    allp=[x for v in perp.values() for x in v]
    if allp:
        lo,hi=boot_ci(perp, lambda it: mean([x[0] for x in it]), B=1000)
        print(' T1: ordered seed pairs with different finals n=%d: other seed\'s final answer appears as a committed candidate inside this trace: %.3f CI[%.3f,%.3f]; mean #alt candidates in trace %.2f (chance for 10 options ~ alt/9 = %.3f)' % (len(allp), mean([x[0] for x in allp]), lo,hi, mean([x[1] for x in allp]), mean([x[1] for x in allp])/9))
    # reverse: if this trace has an alternative candidate, does some other seed end on it?
    n=h=0; perp=collections.defaultdict(list)
    for v,rs in byv.items():
        fin=[r['answer'] for r in rs if r['fr']=='stop' and r['answer']]
        for a in rs:
            if a['fr']!='stop' or not a['ev']: continue
            alts=set(e[1] for e in a['ev'])-{a['answer']}
            others=[r['answer'] for r in rs if r is not a and r['fr']=='stop' and r['answer']]
            if not others: continue
            unstable = any(o!=a['answer'] for o in others)
            perp[a['problem']].append((len(alts)>0, unstable, a['score']))
    allp=[x for v in perp.values() for x in v]
    pure=[x for x in allp if not x[0]]; mixed=[x for x in allp if x[0]]
    print(' single trace PURE (1 candidate) n=%d: P(another seed disagrees) %.3f, acc %.3f | MIXED (>=2 candidates) n=%d: P(another seed disagrees) %.3f, acc %.3f' % (len(pure), mean([x[1] for x in pure]), mean([x[2] for x in pure]), len(mixed), mean([x[1] for x in mixed]), mean([x[2] for x in mixed])))
    # --- AUCs: predict this run wrong / variant unstable from single-trace features (finished runs)
    F=[]
    for v,rs in byv.items():
        for a in rs:
            if a['fr']!='stop': continue
            others=[r for r in rs if r is not a]
            unstable = any((o['answer']!=a['answer']) for o in others)   # truncated others count as disagreement
            unstable2 = any((o['answer']!=a['answer']) for o in others if o['fr']=='stop')
            ev=a['ev']; cnt=collections.Counter(e[1] for e in ev)
            nd=len(cnt); sw=sum(1 for x,y in zip(ev,ev[1:]) if x[1]!=y[1])
            purity = (cnt.get(a['answer'],0)/len(ev)) if ev else 1.0
            F.append(dict(problem=a['problem'], wrong=1-a['score'], unstable=unstable2, rt=a['rt'], nd=nd, sw=sw, imp=1-purity, ncom=len(ev),
                          tailtok=(1-ev[0][0])*a['rt'] if ev else 0, firsttok=ev[0][0]*a['rt'] if ev else a['rt']))
    print(' AUC (finished runs n=%d; wrong=%d, unstable=%d):' % (len(F), sum(f['wrong'] for f in F), sum(f['unstable'] for f in F)))
    for feat in ['rt','nd','sw','imp','ncom','tailtok','firsttok']:
        row=[]
        for tgt in ['wrong','unstable']:
            a=auc([f[feat] for f in F if f[tgt]],[f[feat] for f in F if not f[tgt]])
            per=collections.defaultdict(list)
            for f in F: per[f['problem']].append(f)
            lo,hi=boot_ci(per, lambda it: auc([f[feat] for f in it if f[tgt]],[f[feat] for f in it if not f[tgt]]), B=300)
            row.append('%s AUC %.3f [%.3f,%.3f]' % (tgt,a,lo,hi))
        print('   %-9s' % feat, ' | '.join(row))
