"""Two-view agreement gate: a cheap second opinion (no-think answer, or a cached answer of a paraphrase) lets the
thinking run stop at its FIRST commitment when they agree. No tuned thresholds."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
from extract import normnum
HERE=os.path.dirname(os.path.abspath(__file__))
for task in ['gsmsym','mmlupro']:
    kind='choice' if task=='mmlupro' else 'number'
    C=json.load(open(f'{HERE}/cache_{task}.json'))
    norm=(lambda a: a) if kind=='choice' else (lambda a: normnum(a) if a else None)
    bycls=collections.defaultdict(list)
    for c in C: bycls[c['cls']].append(c)
    ans_tok=sorted(c['ct']-c['rt'] for c in C if c['fr']=='stop')[len(C)//2]
    def ntfb(c): return (mean([x[1] for x in c['nt']]), mean([x[2] for x in c['nt']])) if c['nt'] else (0.0,0.0)
    def base(c):
        if c['fr']=='length':
            a,t=ntfb(c); return a, c['rt']+t
        return c['score'], c['ct']
    def cont(c, votes):
        """continue with pure-2 rule (votes = prior counter); else natural end / retry"""
        return None
    def policy(c, view, view_cost, rule):
        ev=c['ev']; cnt=collections.Counter()
        for i,(f,cand,_) in enumerate(ev):
            cnt[cand]+=1
            if view is not None and i==0 and cand==view: return c['evok'][0], f*c['rt']+ans_tok+view_cost
            if rule=='pure2' and len(cnt)==1 and cnt[cand]>=2: return c['evok'][i], f*c['rt']+ans_tok+view_cost
        a,t=base(c); return a, t+view_cost
    random.seed(0)
    rows=collections.defaultdict(lambda: collections.defaultdict(list))
    stats=collections.Counter()
    for c in C:
        p=c['problem']
        rows['full+retry'][p].append(base(c))
        rows['pure2 (no view)'][p].append(policy(c,None,0,'pure2'))
        # view A: greedy no-think of the same text (pay its tokens)
        if c['nt0']:
            v=norm(c['nt0'][0]); rows['gate nothink0 (paid) -> else full'][p].append(policy(c,v,c['nt0'][2],'none'))
            rows['gate nothink0 (paid) -> else pure2'][p].append(policy(c,v,c['nt0'][2],'pure2'))
            rows['gate nothink0 (free, e.g. cached) -> else pure2'][p].append(policy(c,v,0,'pure2'))
        # view B: one T=0.7 no-think sample (average over the 3)
        for a,s,t in c['nt']:
            rows['gate nothink T0.7 (paid) -> else pure2'][p].append(policy(c,norm(a),t,'pure2'))
        # view C: cached THINK answer of another phrasing in the same class (free): average over all such runs
        oth=[o for o in bycls[c['cls']] if o['phrasing']!=c['phrasing'] and o['fr']=='stop']
        for o in oth:
            rows['gate cached think answer of a paraphrase (free) -> else pure2'][p].append(policy(c,o['answer'],0,'pure2'))
            rows['  [ref] serve the cached paraphrase answer directly'][p].append((o['score'],0))
            if c['ev']:
                stats['n']+=1; ag=(c['ev'][0][1]==o['answer']); stats['agree']+=ag
                if ag: stats['agree_firstok']+=c['evok'][0]; stats['agree_cacheok']+=o['score']
                else: stats['dis_finalok']+=c['score']; stats['dis_cacheok']+=o['score']
    print('='*20, task)
    b=rows['full+retry']
    ball=[x for v in b.values() for x in v]
    for name,per in rows.items():
        allr=[x for v in per.values() for x in v]
        lo,hi=boot_ci(per, lambda it: mean([x[0] for x in it]), B=500)
        print(' %-66s acc %.4f [%.4f,%.4f] tok %5.0f (%+5.1f%% vs full+retry) n=%d' % (name, mean([x[0] for x in allr]),lo,hi, mean([x[1] for x in allr]), 100*(mean([x[1] for x in allr])/mean([x[1] for x in ball])-1), len(allr)))
    n=stats['n']; a=stats['agree']
    print(' cache view: first commit agrees with cached paraphrase answer in %.3f of %d; when agree: first-commit acc %.3f; when disagree (%d): this run final acc %.3f, cached acc %.3f' % (a/n,n,stats['agree_firstok']/a, n-a, stats['dis_finalok']/(n-a), stats['dis_cacheok']/(n-a)))
