"""(L) Is the verification tail question-driven or seed noise? Cross-seed correlation of pre-commit vs tail tokens.
(N4) lexical divergence point between seeds. Salvage combos for >8192 runs."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import math
HERE=os.path.dirname(os.path.abspath(__file__))
def pearson(x,y):
    mx,my=mean(x),mean(y); sx=math.sqrt(sum((a-mx)**2 for a in x)); sy=math.sqrt(sum((b-my)**2 for b in y))
    return sum((a-mx)*(b-my) for a,b in zip(x,y))/(sx*sy) if sx and sy else float('nan')
def rank(x):
    idx=sorted(range(len(x)), key=lambda i:x[i]); r=[0]*len(x)
    i=0
    while i<len(idx):
        j=i
        while j<len(idx) and x[idx[j]]==x[idx[i]]: j+=1
        for k in range(i,j): r[idx[k]]=(i+j-1)/2
        i=j
    return r
def spearman(x,y): return pearson(rank(x),rank(y))
for task in ['gsmsym','mmlupro']:
    C=json.load(open(f'{HERE}/cache_{task}.json'))
    byv=collections.defaultdict(list)
    for c in C: byv[c['variant']].append(c)
    print('='*20,task)
    pairs=collections.defaultdict(list)
    for v,rs in byv.items():
        rs=[r for r in rs if r['fr']=='stop' and r['ev']]
        for i in range(len(rs)):
            for j in range(len(rs)):
                if i==j: continue
                a,b=rs[i],rs[j]
                pairs[a['problem']].append((a['ev'][0][0]*a['rt'], b['ev'][0][0]*b['rt'], (1-a['ev'][0][0])*a['rt'], (1-b['ev'][0][0])*b['rt'], a['rt'], b['rt'], a['ev'][0][0], b['ev'][0][0]))
    allp=[x for v in pairs.values() for x in v]
    for name,i,j in [('pre-commit tokens',0,1),('tail tokens',2,3),('total',4,5),('first-commit fraction',6,7)]:
        f=lambda it: spearman([x[i] for x in it],[x[j] for x in it])
        lo,hi=boot_ci(pairs,f,B=300)
        print(' cross-seed Spearman %-22s %.3f [%.3f,%.3f]  (pearson log %.3f) n_pairs=%d' % (name,f(allp),lo,hi,pearson([math.log(1+x[i]) for x in allp],[math.log(1+x[j]) for x in allp]),len(allp)))
    # variance decomposition: share of variance of log tokens explained by variant (between) for pre vs tail
    for name,fn in [('pre',lambda r:r['ev'][0][0]*r['rt']),('tail',lambda r:(1-r['ev'][0][0])*r['rt']),('total',lambda r:r['rt'])]:
        groups=[[math.log(1+fn(r)) for r in rs if r['fr']=='stop' and r['ev']] for rs in byv.values()]
        groups=[g for g in groups if len(g)>=2]
        allv=[x for g in groups for x in g]; gm=mean(allv)
        ssb=sum(len(g)*(mean(g)-gm)**2 for g in groups); sst=sum((x-gm)**2 for x in allv)
        print('   %-5s share of log-token variance between variants (eta^2): %.3f ; mean %.0f tokens' % (name, ssb/sst, mean([math.exp(x)-1 for x in allv])))
    # salvage for >8192 runs
    Tr=[c for c in C if c['fr']=='length']
    def mode(c):
        cnt=collections.Counter(e[1] for e in c['ev']); m=cnt.most_common(1)[0][0]
        return {e[1]:o for e,o in zip(c['ev'],c['evok'])}[m]
    ntacc=lambda c: mean([x[1] for x in c['nt']]) if c['nt'] else 0
    nttok=lambda c: mean([x[2] for x in c['nt']]) if c['nt'] else 0
    wc=[c for c in Tr if c['ev']]; nc=[c for c in Tr if not c['ev']]
    print(' runs >8192: n=%d (problems %d); with a commit %d' % (len(Tr), len(set(c['problem'] for c in Tr)), len(wc)))
    per=collections.defaultdict(list)
    for c in Tr:
        s_mode = mode(c) if c['ev'] else 0
        s_last = c['evok'][-1] if c['ev'] else 0
        per[c['problem']].append(dict(salv=s_mode, last=s_last, nt=ntacc(c), combo=(s_mode if c['ev'] else ntacc(c)), nttok=nttok(c), has=int(bool(c['ev']))))
    allr=[x for v in per.values() for x in v]
    for k in ['salv','last','nt','combo']:
        lo,hi=boot_ci(per, lambda it: mean([x[k] for x in it]), B=1000)
        print('   %-6s acc %.3f [%.3f,%.3f]' % (k, mean([x[k] for x in allr]),lo,hi))
    print('   among those WITH a commit: mode-salvage %.3f vs no-think %.3f (n=%d); without commit: no-think %.3f (n=%d); extra tokens of a no-think retry: %.0f; of combo: %.0f' % (
        mean([mode(c) for c in wc]), mean([ntacc(c) for c in wc]), len(wc), mean([ntacc(c) for c in nc]) if nc else float('nan'), len(nc), mean([x['nttok'] for x in allr]), mean([x['nttok']*(1-x['has']) for x in allr])))
