import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
from extract import *
task=sys.argv[1]; which=sys.argv[2]; n=int(sys.argv[3]); seed=int(sys.argv[4])
V,R=load(task); kind='choice' if task=='mmlupro' else 'number'
T=[r for r in R if r['mode']=='think' and r['finish_reason']=='stop']
S=[]
for r in T:
    ev=commits(r['reasoning'],kind)
    if not ev: continue
    f=gold_ok(ev[0][1],r['gold'],kind)
    if which=='fix' and not f and r['score']: S.append((r,ev))
    if which=='break' and f and not r['score']: S.append((r,ev))
    if which=='same_right' and f and r['score'] and len(set(e[1] for e in ev))==1 and r['reasoning_tokens']>3000: S.append((r,ev))
random.Random(seed).shuffle(S)
for r,ev in S[:n]:
    t=r['reasoning']; print('='*90); print(r['variant'],'seed',r['seed'],'gold',r['gold'],'final',r['answer'],'rt',r['reasoning_tokens'])
    print(' commits:', [(round(p/len(t),2),c) for p,c,_ in ev][:30])
    p=ev[0][0]; print(' AROUND FIRST COMMIT: ...'+t[max(0,p-350):p+450].replace('\n',' ')+'...')
    # first switch
    for a,b in zip(ev,ev[1:]):
        if a[1]!=b[1]:
            print(' AROUND FIRST SWITCH (%s->%s): ...'%(a[1],b[1])+t[max(0,b[0]-500):b[0]+100].replace('\n',' ')+'...'); break
