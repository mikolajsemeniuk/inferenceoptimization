"""What separates long-correct from long-wrong finished traces? + switch direction (fix/break) vs time since first commit."""
import sys, os, math; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
from extract import normnum
HERE=os.path.dirname(os.path.abspath(__file__))
for task in ['gsmsym','mmlupro']:
    kind='choice' if task=='mmlupro' else 'number'
    norm=(lambda a: a) if kind=='choice' else (lambda a: normnum(a) if a else None)
    C=json.load(open(f'{HERE}/cache_{task}.json'))
    print('='*20,task)
    L=[c for c in C if c['fr']=='stop' and c['rt']>=3000 and c['ev']]
    F=[]
    for c in L:
        ev=c['ev']; cnt=collections.Counter(e[1] for e in ev); nd=len(cnt)
        sw=[i for i in range(1,len(ev)) if ev[i][1]!=ev[i-1][1]]
        run=1
        for i in range(len(ev)-1,0,-1):
            if ev[i-1][1]==ev[i][1]: run+=1
            else: break
        F.append(dict(problem=c['problem'], wrong=1-c['score'], rt=c['rt'], first_tok=ev[0][0]*c['rt'], first_frac=ev[0][0], nd=nd, sw=len(sw),
            impurity=1-cnt.get(c['answer'],0)/len(ev), last_switch=(ev[sw[-1]][0] if sw else 0.0), neg_final_run=-run, neg_ncommit=-len(ev),
            nt_disagree=int(bool(c['nt0']) and norm(c['nt0'][0])!=c['answer']), nt_frac_dis=mean([norm(a)!=c['answer'] for a,_,_ in c['nt']]) if c['nt'] else 0.5,
            first_ne_final=int(ev[0][1]!=c['answer']), commit_rate=-len(ev)/c['rt']))
    per=collections.defaultdict(list)
    for f in F: per[f['problem']].append(f)
    print(' finished traces with rt>=3000 and a commit: n=%d, wrong=%d (%.3f), problems=%d' % (len(F),sum(f['wrong'] for f in F),mean([f['wrong'] for f in F]),len(per)))
    for k in ['rt','first_tok','first_frac','nd','sw','impurity','last_switch','neg_final_run','neg_ncommit','commit_rate','first_ne_final','nt_disagree','nt_frac_dis']:
        a=auc([f[k] for f in F if f['wrong']],[f[k] for f in F if not f['wrong']])
        lo,hi=boot_ci(per, lambda it: auc([f[k] for f in it if f['wrong']],[f[k] for f in it if not f['wrong']]), B=300)
        print('   %-15s AUC(wrong) %.3f [%.3f,%.3f]' % (k,a,lo,hi))
    for nm,g in [('nothink0 agrees with final',[f for f in F if not f['nt_disagree']]),('nothink0 disagrees',[f for f in F if f['nt_disagree']])]:
        print('   %s: n=%d acc %.3f' % (nm,len(g),1-mean([f['wrong'] for f in g])))
    for nm,g in [('all 3 no-think samples agree with final',[f for f in F if f['nt_frac_dis']==0]),('some disagree',[f for f in F if 0<f['nt_frac_dis']<1]),('all disagree',[f for f in F if f['nt_frac_dis']==1])]:
        print('   %s: n=%d acc %.3f' % (nm,len(g),1-mean([f['wrong'] for f in g]) if g else float('nan')))
    # switches: direction vs tokens since first commit
    S=[c for c in C if c['fr']=='stop' and c['ev']]
    bins=[(0,300),(300,1000),(1000,2000),(2000,9000)]
    print(' switch events (candidate a -> b) by tokens since first commit: n, fix (W->R), break (R->W), W->W')
    tot=collections.Counter()
    for lo_,hi_ in bins:
        n=fx=br=ww=0
        for c in S:
            ev=c['ev']; t0=ev[0][0]*c['rt']
            for i in range(1,len(ev)):
                if ev[i][1]!=ev[i-1][1]:
                    dt=ev[i][0]*c['rt']-t0
                    if lo_<=dt<hi_:
                        n+=1; a,b=c['evok'][i-1],c['evok'][i]
                        fx+=(not a and b); br+=(a and not b); ww+=(not a and not b)
        print('   [%d,%d): n=%d fix %.3f break %.3f W->W %.3f  net %+.3f' % (lo_,hi_,n,fx/max(n,1),br/max(n,1),ww/max(n,1),(fx-br)/max(n,1)))
    # ordinal switch number
    print(' by ordinal number of the switch within the trace:')
    for k in [1,2,3,4,(5,8),(9,100)]:
        n=fx=br=0
        for c in S:
            ev=c['ev']; j=0
            for i in range(1,len(ev)):
                if ev[i][1]!=ev[i-1][1]:
                    j+=1
                    ok = (j==k) if isinstance(k,int) else (k[0]<=j<=k[1])
                    if ok:
                        n+=1; a,b=c['evok'][i-1],c['evok'][i]; fx+=(not a and b); br+=(a and not b)
        print('   switch #%s: n=%d fix %.3f break %.3f net %+.3f' % (k,n,fx/max(n,1),br/max(n,1),(fx-br)/max(n,1)))
