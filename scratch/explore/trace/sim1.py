"""Simulate online stopping rules driven by in-trace commitments. All think runs (incl. truncated)."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
HERE=os.path.dirname(os.path.abspath(__file__))
def run_policy(c, pol, arg=None):
    """returns (stop_frac, cand or None=use recorded)"""
    ev=c['ev']; cnt=collections.Counter()
    if pol=='full': return 1.0, None
    if pol=='first':
        if ev: return ev[0][0], 0
        return 1.0, None
    if pol=='kth':   # same candidate committed k times in total
        for i,(p,cand,_) in enumerate(ev):
            cnt[cand]+=1
            if cnt[cand]>=arg: return p, i
        return 1.0, None
    if pol=='lead':  # leader ahead of runner-up by m commits
        for i,(p,cand,_) in enumerate(ev):
            cnt[cand]+=1
            top=cnt.most_common(2)
            lead=top[0][1]-(top[1][1] if len(top)>1 else 0)
            if lead>=arg and top[0][0]==cand: return p, i
        return 1.0, None
    if pol=='consec':  # k consecutive commits to the same candidate
        run=0; prev=None
        for i,(p,cand,_) in enumerate(ev):
            run = run+1 if cand==prev else 1; prev=cand
            if run>=arg: return p, i
        return 1.0, None
    if pol=='tail':  # first commit + N tokens, answer = last commit so far
        if not ev: return 1.0, None
        lim = ev[0][0] + arg/max(c['rt'],1)
        if lim>=1.0: return 1.0, None
        last=0
        for i,(p,cand,_) in enumerate(ev):
            if p<=lim: last=i
        return lim, last
def evaluate(C, pol, arg=None):
    acc=[]; tok=[]
    for c in C:
        f,i = run_policy(c,pol,arg)
        if i is None:
            acc.append(c['score']); tok.append(c['rt'])
        else:
            acc.append(c['evok'][i]); tok.append(f*c['rt'])
    return acc, tok
for task in ['gsmsym','mmlupro']:
    C = json.load(open(f'{HERE}/cache_{task}.json'))
    base_acc, base_tok = evaluate(C,'full')
    print('='*20, task, 'n runs', len(C), 'problems', len(set(c['problem'] for c in C)))
    print('%-12s %7s %9s %9s %22s %8s' % ('policy','acc','d_acc','think_tok','d_acc 95%CI(problems)','tok_saved'))
    pols=[('full',None),('first',None),('kth',2),('kth',3),('kth',4),('consec',2),('consec',3),('lead',2),('lead',3),('lead',4),('tail',200),('tail',500),('tail',1000),('tail',2000)]
    for pol,arg in pols:
        acc,tok = evaluate(C,pol,arg)
        per=collections.defaultdict(list)
        for c,a,t,b,bt in zip(C,acc,tok,base_acc,base_tok): per[c['problem']].append((a,b,t,bt))
        lo,hi = boot_ci(per, lambda it: mean([x[0]-x[1] for x in it]), B=1000)
        slo,shi = boot_ci(per, lambda it: 1-sum(x[2] for x in it)/sum(x[3] for x in it), B=1000)
        print('%-12s %7.4f %+9.4f %9.0f   [%+.4f, %+.4f]   %5.1f%% [%4.1f,%4.1f]' % (pol+(str(arg) if arg else ''), mean(acc), mean(acc)-mean(base_acc), mean(tok), lo,hi, 100*(1-sum(tok)/sum(base_tok)), 100*slo,100*shi))
