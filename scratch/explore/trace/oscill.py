"""Oscillation: tokens spent after the N-th switch; stop-at-Nth-switch policies; A/B decomposition of two-candidate traces."""
import sys, os, math; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
from extract import normnum
HERE=os.path.dirname(os.path.abspath(__file__))
for task in ['gsmsym','mmlupro']:
    kind='choice' if task=='mmlupro' else 'number'
    norm=(lambda a: a) if kind=='choice' else (lambda a: normnum(a) if a else None)
    C=json.load(open(f'{HERE}/cache_{task}.json'))
    print('='*20,task)
    tot=sum(c['rt'] for c in C)
    S=[c for c in C if c['fr']=='stop' and c['ev']]
    # two-candidate finished traces
    two=[c for c in S if len(set(e[1] for e in c['ev']))==2]
    A=[c for c in two if c['answer']==c['ev'][0][1]]; B=[c for c in two if c['answer']!=c['ev'][0][1]]
    print(' finished traces with exactly 2 candidates n=%d: returns to FIRST candidate %.3f (acc %.3f, n=%d) ; ends on SECOND %.3f (acc %.3f, n=%d); first cand right %.3f, second right %.3f' % (
        len(two), len(A)/len(two), mean([c['score'] for c in A]), len(A), len(B)/len(two), mean([c['score'] for c in B]), len(B),
        mean([c['evok'][0] for c in two]), mean([next(o for e,o in zip(c['ev'],c['evok']) if e[1]!=c['ev'][0][1]) for c in two])))
    def swpos(c):
        ev=c['ev']; return [i for i in range(1,len(ev)) if ev[i][1]!=ev[i-1][1]]
    print(' N | runs with >=N switches (all think runs incl. >8192) | share of ALL thinking tokens after N-th switch | on those runs: acc final(>8192=0) / final+nothink-retry / current cand at switch / previous cand / mode so far / first cand / nothink')
    ntacc=lambda c: mean([x[1] for x in c['nt']]) if c['nt'] else 0
    for N in [1,2,3,4,5,6,8]:
        G=[]; 
        for c in C:
            sw=swpos(c)
            if len(sw)>=N: G.append((c,sw[N-1]))
        if len(G)<20: continue
        after=sum((1-c['ev'][i][0])*c['rt'] for c,i in G)
        def modeok(c,i):
            cnt=collections.Counter(e[1] for e in c['ev'][:i+1]); m=cnt.most_common(1)[0][0]
            return {e[1]:o for e,o in zip(c['ev'],c['evok'])}[m]
        per=collections.defaultdict(list)
        for c,i in G:
            per[c['problem']].append(dict(final=c['score'], retry=(c['score'] if c['fr']=='stop' else ntacc(c)), cur=c['evok'][i], prev=c['evok'][i-1], mode=modeok(c,i), first=c['evok'][0], nt=ntacc(c)))
        allr=[x for v in per.values() for x in v]
        s=' %d | n=%4d (problems %3d) | %.3f |' % (N,len(G),len(per),after/tot)
        for k in ['final','retry','cur','prev','mode','first','nt']:
            s+=' %s %.3f' % (k,mean([x[k] for x in allr]))
        lo,hi=boot_ci(per, lambda it: mean([x['prev']-x['retry'] for x in it]), B=500)
        lo2,hi2=boot_ci(per, lambda it: mean([x['nt']-x['retry'] for x in it]), B=500)
        s+=' | prev-retry %+.3f [%+.3f,%+.3f] nt-retry %+.3f [%+.3f,%+.3f]' % (mean([x['prev']-x['retry'] for x in allr]),lo,hi,mean([x['nt']-x['retry'] for x in allr]),lo2,hi2)
        print(s)
