"""Bootstrap CIs (over problems) for headline numbers."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
HERE=os.path.dirname(os.path.abspath(__file__))
for task in ['gsmsym','mmlupro']:
    C=json.load(open(f'{HERE}/cache_{task}.json'))
    print('='*20,task)
    # 1. no-commit clock
    for t in [2000,3000]:
        per=collections.defaultdict(list)
        for c in C:
            if c['rt']<=t: continue
            nc=not [e for e in c['ev'] if e[0]*c['rt']<=t]
            per[c['problem']].append((nc, c['fr']=='length'))
        allr=[x for v in per.values() for x in v]
        a=lambda it: mean([x[1] for x in it if x[0]]); b=lambda it: mean([x[1] for x in it if not x[0]])
        lo,hi=boot_ci(per,a,B=1000); lo2,hi2=boot_ci(per,b,B=1000)
        print(' t=%d: P(>8192 | no commit) %.3f [%.3f,%.3f] n=%d ; P(>8192 | committed) %.3f [%.3f,%.3f] n=%d ; problems with alive runs %d' % (t,a(allr),lo,hi,sum(x[0] for x in allr),b(allr),lo2,hi2,sum(not x[0] for x in allr),len(per)))
    # 2. pure2+ state at checkpoint: leader vs final
    for t in [2000,3000,4000]:
        per=collections.defaultdict(list)
        for c in C:
            if c['rt']<=t: continue
            ev=[(e,o) for e,o in zip(c['ev'],c['evok']) if e[0]*c['rt']<=t]
            if len(ev)>=2 and len(set(e[1] for e,_ in ev))==1:
                per[c['problem']].append((ev[0][1], c['score'], c['rt']-t))
        allr=[x for v in per.values() for x in v]
        lo,hi=boot_ci(per, lambda it: mean([x[0]-x[1] for x in it]), B=1000)
        print(' t=%d pure>=2 state n=%d (problems %d): stop-now acc %.3f vs continue %.3f, diff %+.3f [%+.3f,%+.3f]; mean remaining tokens %.0f' % (t,len(allr),len(per),mean([x[0] for x in allr]),mean([x[1] for x in allr]),mean([x[0]-x[1] for x in allr]),lo,hi,mean([x[2] for x in allr])))
    # 3. first vs second candidate in two-candidate finished traces
    per=collections.defaultdict(list)
    for c in C:
        if c['fr']!='stop': continue
        cs=[]; 
        for e,o in zip(c['ev'],c['evok']):
            if e[1] not in [x[0] for x in cs]: cs.append((e[1],o))
        if len(cs)==2: per[c['problem']].append((cs[0][1],cs[1][1],int(c['answer']==cs[0][0]),c['score']))
    allr=[x for v in per.values() for x in v]
    for nm,f in [('first cand right',lambda it: mean([x[0] for x in it])),('second cand right',lambda it: mean([x[1] for x in it])),('first-second',lambda it: mean([x[0]-x[1] for x in it])),('returns to first',lambda it: mean([x[2] for x in it])),('final right',lambda it: mean([x[3] for x in it]))]:
        lo,hi=boot_ci(per,f,B=1000); print('   two-candidate traces (n=%d, problems %d) %-18s %.3f [%.3f,%.3f]' % (len(allr),len(per),nm,f(allr),lo,hi))
    # 4. first commit == final ; tail token share ; tail fix/break
    per=collections.defaultdict(list)
    for c in C:
        if c['fr']=='stop' and c['ev']: per[c['problem']].append((c['ev'][0][1]==c['answer'], (1-c['ev'][0][0])*c['rt'], c['rt'], c['evok'][0], c['score']))
    allr=[x for v in per.values() for x in v]
    for nm,f in [('first commit == final',lambda it: mean([x[0] for x in it])),('tail token share',lambda it: sum(x[1] for x in it)/sum(x[2] for x in it)),('acc final - acc first commit',lambda it: mean([x[4]-x[3] for x in it]))]:
        lo,hi=boot_ci(per,f,B=1000); print('   finished+commit (n=%d) %-28s %.4f [%.4f,%.4f]' % (len(allr),nm,f(allr),lo,hi))
    # 5. gold among candidates in wrong finished runs
    per=collections.defaultdict(list)
    for c in C:
        if c['fr']=='stop' and c['ev'] and not c['score']: per[c['problem']].append(int(any(c['evok'])))
    allr=[x for v in per.values() for x in v]; lo,hi=boot_ci(per, lambda it: mean(it), B=1000)
    print('   wrong finished runs n=%d (problems %d): gold was committed in-trace %.3f [%.3f,%.3f]' % (len(allr),len(per),mean(allr),lo,hi))
    # 6. token saving of pure-2 exit incl. answer tokens; thinking-only
    per=collections.defaultdict(list)
    for c in C:
        cnt=collections.Counter(); t=c['rt']
        for f,cand,_ in c['ev']:
            cnt[cand]+=1
            if len(cnt)>1: break
            if cnt[cand]>=2: t=f*c['rt']; break
        per[c['problem']].append((t,c['rt']))
    allr=[x for v in per.values() for x in v]; f=lambda it: 1-sum(x[0] for x in it)/sum(x[1] for x in it)
    lo,hi=boot_ci(per,f,B=1000); print('   pure-2 exit: thinking tokens saved %.3f [%.3f,%.3f]; runs that exit early %.3f' % (f(allr),lo,hi,mean([x[0]<x[1] for x in allr])))
    print('   content (answer-phase) tokens share of all generated tokens: %.3f ; median content tokens %d' % (sum(c['ct']-c['rt'] for c in C)/sum(c['ct'] for c in C), sorted(c['ct']-c['rt'] for c in C if c['fr']=='stop')[len(C)//2]))
