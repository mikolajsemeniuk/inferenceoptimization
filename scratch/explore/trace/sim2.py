"""Commit-state controller: exit when pure (k commits, 1 candidate); abort to no-think when no commit by T_none
or still mixed at T_mixed. Thresholds tuned on half of the problems, evaluated on the other half (20 random splits)."""
import sys, os, itertools; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
HERE=os.path.dirname(os.path.abspath(__file__))
INF=10**9
def nt_fallback(c):
    if c['nt']: return mean([x[1] for x in c['nt']]), mean([x[2] for x in c['nt']])
    return 0.0, 0.0
def controller(c, k, T_none, T_mixed, T_p1, ans_tok):
    """returns (acc, tokens)"""
    rt=c['rt']; ev=c['ev']; cnt=collections.Counter(); okof={}
    def abort(t):
        a,tk=nt_fallback(c); return a, t+tk
    prev_t=0.0
    state='none'
    for i,(f,cand,_) in enumerate(ev):
        t=f*rt
        # time passes from prev_t to t in `state`
        if state=='none' and t>T_none: return abort(T_none)
        if state=='mixed' and t>T_mixed: return abort(max(T_mixed,prev_t))
        if state=='pure1' and t>T_p1: return okof[lead], max(T_p1,prev_t)+ans_tok
        cnt[cand]+=1; okof[cand]=c['evok'][i]
        lead=cnt.most_common(1)[0][0]
        if len(cnt)==1:
            if cnt[cand]>=k: return okof[cand], t+ans_tok
            state='pure1'
        else:
            state='mixed'
            if t>=T_mixed: return abort(t)
        prev_t=t
    # trace ended (stop or cap) -- check time-based rules up to rt
    if state=='none' and rt>T_none: return abort(T_none)
    if state=='mixed' and rt>T_mixed: return abort(max(T_mixed,prev_t))
    if state=='pure1' and rt>T_p1: return okof[lead], max(T_p1,prev_t)+ans_tok
    if c['fr']=='length':
        a,tk=nt_fallback(c); return a, rt+tk     # natural truncation -> retry without thinking (fair baseline)
    return c['score'], c['ct']
def flatcap(c, T, ans_tok):
    if c['rt']>T or c['fr']=='length':
        a,tk=nt_fallback(c); return a, min(T,c['rt'])+tk
    return c['score'], c['ct']
def agg(C, fn):
    r=[fn(c) for c in C]
    return mean([x[0] for x in r]), mean([x[1] for x in r])
for task in ['gsmsym','mmlupro']:
    C = json.load(open(f'{HERE}/cache_{task}.json'))
    ans_tok = sorted(c['ct']-c['rt'] for c in C if c['fr']=='stop')[len(C)//2]
    print('='*20, task, 'median answer tokens', ans_tok)
    full=lambda c: (c['score'], c['ct'])
    retry=lambda c: controller(c, INF, INF, INF, INF, ans_tok)
    print(' ALL DATA  full: acc %.4f tok %.0f | full+nothink-retry: acc %.4f tok %.0f' % (agg(C,full)+agg(C,retry)))
    for T in [1000,1500,2000,3000,4000,6000]:
        print('   flat cap %5d + nothink fallback: acc %.4f tok %.0f' % ((T,)+agg(C, lambda c: flatcap(c,T,ans_tok))))
    grid=[(k,tn,tm,tp) for k in [2,3,INF] for tn in [1500,2000,3000,4000,6000,INF] for tm in [1500,2000,3000,4000,6000,INF] for tp in [2000,3000,4000,INF]]
    print(' some fixed configs on ALL data (k, T_none, T_mixed, T_p1):')
    for cfg in [(2,INF,INF,INF),(3,INF,INF,INF),(2,4000,INF,INF),(2,INF,4000,INF),(2,4000,4000,INF),(2,3000,3000,INF),(2,3000,3000,3000),(2,2000,2000,2000),(3,4000,4000,4000),(3,3000,3000,3000)]:
        a,t=agg(C, lambda c: controller(c,*cfg,ans_tok)); print('   %-28s acc %.4f tok %.0f' % (str(cfg).replace(str(INF),'inf'),a,t))
    # held-out tuning
    res=[]; chosen=collections.Counter()
    probs=sorted(set(c['problem'] for c in C))
    for s in range(20):
        A,B=split_problems(probs, seed=s)
        for tr,te in [(A,B),(B,A)]:
            Ctr=[c for c in C if c['problem'] in tr]; Cte=[c for c in C if c['problem'] in te]
            base_tr=agg(Ctr,retry)
            best=None
            for cfg in grid:
                a,t=agg(Ctr, lambda c: controller(c,*cfg,ans_tok))
                if a>=base_tr[0]-0.002 and (best is None or t<best[1]): best=(cfg,t)
            cfg=best[0]; chosen[cfg]+=1
            a,t=agg(Cte, lambda c: controller(c,*cfg,ans_tok)); b=agg(Cte,retry); f=agg(Cte,full)
            # flat cap matched: the flat cap whose TEST tokens are closest to ours (generous to the baseline)
            caps=[(T,)+agg(Cte, lambda c: flatcap(c,T,ans_tok)) for T in [500,750,1000,1250,1500,2000,2500,3000,4000,6000]]
            m=min(caps, key=lambda x: abs(x[2]-t))
            res.append((a,t,b[0],b[1],f[0],f[1],m[1],m[2]))
    n=len(res)
    col=lambda i: [r[i] for r in res]
    def ms(x): 
        x=sorted(x); return '%.4f [%.4f..%.4f]' % (mean(x), x[int(.05*len(x))], x[int(.95*len(x))-1])
    print(' HELD-OUT (40 half-splits by problem; cfg tuned on train half: min tokens s.t. train acc >= retry-baseline - 0.2pt)')
    print('   controller acc', ms(col(0)), 'tok %.0f' % mean(col(1)))
    print('   full+retry acc', ms(col(2)), 'tok %.0f' % mean(col(3)))
    print('   full       acc', ms(col(4)), 'tok %.0f' % mean(col(5)))
    print('   flat cap matched-tokens acc', ms(col(6)), 'tok %.0f' % mean(col(7)))
    print('   d_acc controller - retry:', ms([r[0]-r[2] for r in res]), '| token saving vs retry: %.1f%%' % (100*(1-mean(col(1))/mean(col(3)))), '| d_acc controller - flatcap:', ms([r[0]-r[6] for r in res]))
    print('   chosen cfgs:', [(str(k).replace(str(INF),'inf'),v) for k,v in chosen.most_common(5)])
