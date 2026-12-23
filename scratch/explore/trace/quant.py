"""(M) Where does extra thinking go under quantization: before or after first commit? + replication of anatomy on baseline (16k cap)."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
from extract import *
def anat(rows, kind):
    out=[]
    for r in rows:
        txt=r['reasoning']; rt=r['reasoning_tokens']; ev=commits(txt,kind); L=max(len(txt),1)
        d=dict(id=r['id'], rt=rt, score=r['score'], fr=r['finish_reason'], n=len(ev))
        if ev:
            f=ev[0][0]/L; d['pre']=f*rt; d['tail']=(1-f)*rt
            d['first_ok']=gold_ok(ev[0][1], r['answers'], kind); d['nd']=len(set(e[1] for e in ev))
            d['sw']=sum(1 for a,b in zip(ev,ev[1:]) if a[1]!=b[1])
            # commit positions in tokens
            d['evt']=[(p/L*rt, c, gold_ok(c, r['answers'], kind)) for p,c,_ in ev]
        out.append(d)
    return out
print('#### quantization (think, same 100 questions per task)')
for task,kind in [('gsm8k','number'),('mmlupro','choice')]:
    base={r['id']:r for r in loadj(f'{ROOT}/output/baseline/Q8_0/think/{task}.jsonl')}
    ids=None; A={}
    for q in ['Q8_0','Q6_K','Q4_K_M','Q3_K_M','Q2_K']:
        rows = list(base.values()) if q=='Q8_0' else loadj(f'{ROOT}/output/quantization/{q}/think/{task}.jsonl')
        A[q]={d['id']:d for d in anat(rows,kind)}
        ids = set(A[q]) if ids is None else ids & set(A[q])
    print(task,'common ids',len(ids))
    print('  %-7s %5s %6s %7s %7s %7s %7s %8s %8s %7s %6s' % ('quant','n','acc','rt','pre','tail','tail%','first_ok','mixed%','switch','len%'))
    for q in A:
        D=[A[q][i] for i in sorted(ids)]
        W=[d for d in D if 'pre' in d]
        print('  %-7s %5d %6.3f %7.0f %7.0f %7.0f %7.3f %8.3f %8.3f %7.2f %6.3f   (with commit n=%d)' % (q,len(D),mean([d['score'] for d in D]),mean([d['rt'] for d in D]),
            mean([d['pre'] for d in W]),mean([d['tail'] for d in W]),sum(d['tail'] for d in W)/sum(d['rt'] for d in W),mean([d['first_ok'] for d in W]),mean([d['nd']>=2 for d in W]),mean([d['sw'] for d in W]),mean([d['fr']=='length' for d in D]),len(W)))
    # paired: ids where both Q8 and Q2 have commits
    for q in ['Q4_K_M','Q3_K_M','Q2_K']:
        P=[i for i in ids if 'pre' in A['Q8_0'][i] and 'pre' in A[q][i]]
        dpre=[A[q][i]['pre']-A['Q8_0'][i]['pre'] for i in P]; dtail=[A[q][i]['tail']-A['Q8_0'][i]['tail'] for i in P]
        per={i:[(a,b)] for i,a,b in zip(P,dpre,dtail)}
        l1,h1=boot_ci(per, lambda it: mean([x[0] for x in it])); l2,h2=boot_ci(per, lambda it: mean([x[1] for x in it]))
        print('   paired %s - Q8_0 (n=%d): d_pre %+.0f [%+.0f,%+.0f]  d_tail %+.0f [%+.0f,%+.0f]' % (q,len(P),mean(dpre),l1,h1,mean(dtail),l2,h2))
print('#### replication on baseline Q8_0 think (cap 16384, 200 questions, 1 run)')
for task,kind in [('gsm8k','number'),('mmlu','choice'),('mmlupro','choice')]:
    rows=loadj(f'{ROOT}/output/baseline/Q8_0/think/{task}.jsonl')
    D=anat(rows,kind); S=[d for d in D if d['fr']=='stop']; W=[d for d in S if 'pre' in d]
    print(task,'n',len(D),'stop',len(S),'with commit',len(W),'| acc %.3f | first-commit acc %.3f vs final %.3f (on W) | tail share %.3f | mixed %.3f' % (mean([d['score'] for d in D]),mean([d['first_ok'] for d in W]),mean([d['score'] for d in W]),sum(d['tail'] for d in W)/sum(d['rt'] for d in W),mean([d['nd']>=2 for d in W])))
    big=[d for d in D if d['rt']>8192]
    print('   runs with rt>8192: n=%d, finished %d, acc %.3f ; had no commit by 8192: %d' % (len(big), sum(d['fr']=='stop' for d in big), mean([d['score'] for d in big]) if big else float('nan'), sum(1 for d in big if not [e for e in d.get('evt',[]) if e[0]<=8192])))
    for t in [2000,3000,4000]:
        al=[d for d in D if d['rt']>t]
        nc=[d for d in al if not [e for e in d.get('evt',[]) if e[0]<=t]]; hc=[d for d in al if [e for e in d.get('evt',[]) if e[0]<=t]]
        f=lambda g: (len(g), mean([d['rt']>8192 for d in g]) if g else float('nan'), mean([d['score'] for d in g]) if g else float('nan'), mean([d['rt']-t for d in g]) if g else float('nan'))
        print('   t=%d alive %d | no commit yet: n=%d P(rt>8192)=%.3f acc=%.3f rem=%.0f | >=1 commit: n=%d P(rt>8192)=%.3f acc=%.3f rem=%.0f' % ((t,len(al))+f(nc)+f(hc)))
    # pure2 exit
    ex=[]; 
    for d in D:
        cnt=collections.Counter(); done=False
        for tp,c,ok in d.get('evt',[]):
            cnt[c]+=1
            if len(cnt)==1 and cnt[c]>=2: ex.append((ok,tp,d['score'],d['rt'])); done=True; break
            if len(cnt)>1: break
        if not done: ex.append((d['score'],d['rt'],d['score'],d['rt']))
    print('   pure-2 exit: acc %.3f vs full %.3f ; thinking tokens %.0f vs %.0f (%.1f%% saved)' % (mean([e[0] for e in ex]),mean([e[2] for e in ex]),mean([e[1] for e in ex]),mean([e[3] for e in ex]),100*(1-sum(e[1] for e in ex)/sum(e[3] for e in ex))))
