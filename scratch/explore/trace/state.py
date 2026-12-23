"""Value of continued thinking by commit-state at token checkpoints (all think runs still thinking at t)."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
HERE=os.path.dirname(os.path.abspath(__file__))
def state_at(c, t):
    f=t/c['rt']; ev=[(e,o) for e,o in zip(c['ev'],c['evok']) if e[0]<=f]
    if not ev: return 'none', None
    cnt=collections.Counter(e[1] for e,_ in ev)
    okof={e[1]:o for e,o in ev}
    lead=cnt.most_common(1)[0][0]
    last=ev[-1][0][1]
    if len(cnt)==1: return ('pure1' if len(ev)==1 else 'pure2+'), okof[lead]
    return 'mixed', okof[last]
for task in ['gsmsym','mmlupro']:
    C = json.load(open(f'{HERE}/cache_{task}.json'))
    print('='*20, task)
    print(' %5s %-7s %5s %9s %9s %9s %9s %8s %9s' % ('t','state','n','P(final)','P(leader)','P(nt0)','P(trunc)','rem_tok','gain/1k'))
    for t in [300,500,1000,1500,2000,3000,4000,6000]:
        alive=[c for c in C if c['rt']>t]
        by=collections.defaultdict(list)
        for c in alive:
            s,ok=state_at(c,t); by[s].append((c,ok))
        for s in ['none','pure1','pure2+','mixed']:
            g=by.get(s,[])
            if len(g)<15: continue
            pf=mean([c['score'] for c,_ in g]); pl=mean([(ok or 0) for _,ok in g]); ptr=mean([c['fr']=='length' for c,_ in g]); rem=mean([c['rt']-t for c,_ in g])
            pn=mean([c['nt0'][1] for c,_ in g if c['nt0']])
            print(' %5d %-7s %5d %9.3f %9.3f %9.3f %9.3f %8.0f %+9.4f' % (t,s,len(g),pf,pl,pn,ptr,rem,(pf-pl)/rem*1000))
