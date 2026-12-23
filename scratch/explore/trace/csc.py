"""Commit-state control (CSC), no tuned thresholds:
  in-flight: exit at 2nd commit while pure; abort to no-think at the first switch; natural >8192 -> no-think retry
  memory:    if a previous request of the same class (another phrasing) dithered (mixed or >8192) -> answer without thinking
Also: diff-in-diff CI (thinking gain in pure vs mixed), length-memory frontier, replication on the 16k-cap baseline."""
import sys, os, math; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
from extract import commits, gold_ok
HERE=os.path.dirname(os.path.abspath(__file__))
def st(c):
    if c['fr']=='length': return '>8192'
    nd=len(set(e[1] for e in c['ev']))
    return 'nocommit' if nd==0 else ('pure' if nd==1 else 'mixed')
ntacc=lambda c: mean([x[1] for x in c['nt']]) if c['nt'] else 0
nttok=lambda c: mean([x[2] for x in c['nt']]) if c['nt'] else 0
def base(c):
    return (c['score'], c['ct']) if c['fr']=='stop' else (ntacc(c), c['ct']+nttok(c))
def inflight(c, ans_tok, k=2, abort_switch=True, T_none=None):
    ev=c['ev']; cnt=collections.Counter()
    if T_none and c['rt']>T_none and (not ev or ev[0][0]*c['rt']>T_none): return ntacc(c), T_none+nttok(c)
    for i,(f,cand,_) in enumerate(ev):
        cnt[cand]+=1
        if len(cnt)>1:
            if abort_switch: return ntacc(c), f*c['rt']+nttok(c)
        elif k and cnt[cand]>=k: return c['evok'][i], f*c['rt']+ans_tok
    return base(c)
for task in ['gsmsym','mmlupro']:
    C=json.load(open(f'{HERE}/cache_{task}.json'))
    ans_tok=sorted(c['ct']-c['rt'] for c in C if c['fr']=='stop')[len(C)//2]
    bycls=collections.defaultdict(list)
    for c in C: bycls[c['cls']].append(c)
    print('='*20,task)
    # diff-in-diff
    per=collections.defaultdict(list)
    for c in C:
        if st(c) in ('pure','mixed'): per[c['problem']].append((st(c), c['score']-ntacc(c)))
    did=lambda it: mean([d for s,d in it if s=='pure'])-mean([d for s,d in it if s=='mixed'])
    allr=[x for v in per.values() for x in v]; lo,hi=boot_ci(per,did,B=2000)
    print(' thinking gain over no-think: pure minus mixed = %+.3f [%+.3f,%+.3f]' % (did(allr),lo,hi))
    pol={
     'think + retry (baseline)': lambda c,o: base(c),
     'A  exit at pure-2': lambda c,o: inflight(c,ans_tok,2,False),
     'B  abort to no-think at first switch': lambda c,o: inflight(c,ans_tok,None,True),
     'AB exit pure-2 + abort at first switch': lambda c,o: inflight(c,ans_tok,2,True),
     'AB + no commit by 6000 -> no-think': lambda c,o: inflight(c,ans_tok,2,True,6000),
     'AB + no commit by 4000 -> no-think': lambda c,o: inflight(c,ans_tok,2,True,4000),
     'M  memory only (sibling dithered -> no-think)': lambda c,o: (ntacc(c),nttok(c)) if st(o) in ('mixed','>8192') else base(c),
     'M + A': lambda c,o: (ntacc(c),nttok(c)) if st(o) in ('mixed','>8192') else inflight(c,ans_tok,2,False),
     'M + AB': lambda c,o: (ntacc(c),nttok(c)) if st(o) in ('mixed','>8192') else inflight(c,ans_tok,2,True),
     'no-think always': lambda c,o: (ntacc(c),nttok(c)),
    }
    for T in [1500,2000,2500,3000,4000,6000]:
        pol['length memory: sibling rt>%d -> no-think'%T]=(lambda c,o,T=T: (ntacc(c),nttok(c)) if o['rt']>T else base(c))
    res={k:collections.defaultdict(list) for k in pol}
    for g in bycls.values():
        for a in g:
            for o in g:
                if o['phrasing']==a['phrasing']: continue
                for k,f in pol.items(): res[k][a['problem']].append(f(a,o))
    b=res['think + retry (baseline)']
    ball=[x for v in b.values() for x in v]; bacc=mean([x[0] for x in ball]); btok=mean([x[1] for x in ball])
    print(' %-48s %7s %22s %7s %8s' % ('policy','acc','d_acc vs baseline CI','tokens','saved'))
    for k,per in res.items():
        allr=[x for v in per.values() for x in v]
        joint={p:[(x[0]-y[0]) for x,y in zip(per[p],b[p])] for p in per}
        lo,hi=boot_ci(joint, lambda it: mean(it), B=500)
        print(' %-48s %.4f  %+.4f [%+.4f,%+.4f] %7.0f %6.1f%%' % (k,mean([x[0] for x in allr]),mean([x[0] for x in allr])-bacc,lo,hi,mean([x[1] for x in allr]),100*(1-mean([x[1] for x in allr])/btok)))
    # paired: M+AB vs best length memory with >= same saving
    for a_,b_ in [('M  memory only (sibling dithered -> no-think)','length memory: sibling rt>3000 -> no-think'),('M  memory only (sibling dithered -> no-think)','length memory: sibling rt>4000 -> no-think')]:
        joint={p:[(x[0]-y[0]) for x,y in zip(res[a_][p],res[b_][p])] for p in res[a_]}
        lo,hi=boot_ci(joint, lambda it: mean(it), B=500)
        print('   paired acc diff [%s] - [%s]: %+.4f [%+.4f,%+.4f]' % (a_[:9],b_,mean([x for v in joint.values() for x in v]),lo,hi))
print('#### replication on baseline (cap 16384; 200 questions; think vs nothink single runs)')
for task,kind in [('gsm8k','number'),('mmlu','choice'),('mmlupro','choice')]:
    th={r['id']:r for r in loadj(f'{ROOT}/output/baseline/Q8_0/think/{task}.jsonl')}
    nt={r['id']:r for r in loadj(f'{ROOT}/output/baseline/Q8_0/nothink/{task}.jsonl')}
    by=collections.defaultdict(list)
    for i,r in th.items():
        if i not in nt: continue
        ev=commits(r['reasoning'],kind); nd=len(set(e[1] for e in ev))
        s='>cap' if r['finish_reason']=='length' else ('nocommit' if nd==0 else 'pure' if nd==1 else 'mixed')
        by[s].append((r['score'],nt[i]['score'],r['completion_tokens'],i))
    tot=sum(x[2] for v in by.values() for x in v)
    for s,v in sorted(by.items()):
        per={x[3]:[x] for x in v}
        lo,hi=boot_ci(per, lambda it: mean([x[0]-x[1] for x in it]), B=1000) if len(v)>5 else (float('nan'),float('nan'))
        print('  %-8s %-8s n=%3d think %.3f nothink %.3f diff %+.3f [%+.3f,%+.3f] share of think tokens %.3f' % (task,s,len(v),mean([x[0] for x in v]),mean([x[1] for x in v]),mean([x[0]-x[1] for x in v]),lo,hi,sum(x[2] for x in v)/tot))
