"""Inside MIXED traces (>=2 committed candidates): which selection rule is best? Gold recall among candidates. No-think relation (T7)."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
from extract import gold_ok, normnum
HERE=os.path.dirname(os.path.abspath(__file__))
for task in ['gsmsym','mmlupro']:
    kind='choice' if task=='mmlupro' else 'number'
    C = json.load(open(f'{HERE}/cache_{task}.json'))
    def ntans(c):
        if not c['nt0']: return None
        a=c['nt0'][0]
        return a if kind=='choice' else (normnum(a) if a else None)
    print('='*20, task)
    S=[c for c in C if c['fr']=='stop' and c['ev']]
    wrong=[c for c in S if not c['score']]
    print(' finished wrong runs n=%d: gold was a committed candidate somewhere in the trace: %.3f' % (len(wrong), mean([any(c['evok']) for c in wrong])))
    Tr=[c for c in C if c['fr']=='length']
    print(' truncated runs n=%d: gold committed somewhere: %.3f ; any commit: %.3f' % (len(Tr), mean([any(c['evok']) for c in Tr]), mean([len(c['ev'])>0 for c in Tr])))
    M=[c for c in S if len(set(e[1] for e in c['ev']))>=2]
    per=collections.defaultdict(list)
    for c in M:
        ev=c['ev']; cnt=collections.Counter(e[1] for e in ev)
        okof={e[1]:o for e,o in zip(ev,c['evok'])}
        first=ev[0][1]; mode=cnt.most_common(1)[0][0]
        # mode excluding the last 10% of the trace (so the wrap-up does not inflate the final)
        nt=ntans(c); cands=set(cnt)
        nt_in = nt in cands if nt is not None else False
        pick_nt = nt if nt_in else c['answer']
        row=dict(final=c['score'], first=okof[first], mode=okof[mode], oracle=int(any(c['evok'])),
                 nt_in=int(nt_in), pick_nt=(okof[nt] if nt_in else c['score']), nt_ok=(c['nt0'][1] if c['nt0'] else 0),
                 nt_eq_final=int(nt==c['answer']), nt_eq_first=int(nt==first), rt=c['rt'])
        per[c['problem']].append(row)
    allr=[x for v in per.values() for x in v]
    print(' MIXED finished traces n=%d (problems %d), mean rt %.0f' % (len(allr), len(per), mean([x['rt'] for x in allr])))
    for k in ['final','first','mode','pick_nt','nt_ok','oracle','nt_in','nt_eq_final','nt_eq_first']:
        lo,hi=boot_ci(per, lambda it: mean([x[k] for x in it]), B=1000)
        print('   %-12s %.3f [%.3f,%.3f]' % (k, mean([x[k] for x in allr]), lo,hi))
    lo,hi=boot_ci(per, lambda it: mean([x['pick_nt']-x['final'] for x in it]), B=1000)
    print('   pick_nt - final: %+.3f [%+.3f,%+.3f]' % (mean([x['pick_nt']-x['final'] for x in allr]), lo,hi))
    # T7 across all finished runs with nt0
    A=[c for c in S if c['nt0'] and c['nt0'][3]=='stop']
    def cl(c):
        nt=ntans(c); cands=[e[1] for e in c['ev']]
        return nt==c['answer'], nt in cands, c['nt0'][1], c['score'], (nt==cands[0])
    rows=[cl(c) for c in A]
    print(' T7 finished think runs with a finished greedy no-think answer: n=%d' % len(rows))
    print('   nothink == think final: %.3f ; nothink answer appears as committed candidate: %.3f ; nothink == first commit: %.3f' % (mean([r[0] for r in rows]), mean([r[1] for r in rows]), mean([r[4] for r in rows])))
    ov=[r for r in rows if not r[0]]
    print('   thinking overturns no-think: n=%d: think right %.3f, nothink right %.3f, both wrong %.3f ; nothink answer was considered (committed) in trace: %.3f' % (len(ov), mean([r[3] for r in ov]), mean([r[2] for r in ov]), mean([(not r[2]) and (not r[3]) for r in ov]), mean([r[1] for r in ov])))
    hurts=[r for r in ov if r[2] and not r[3]]; helps=[r for r in ov if r[3] and not r[2]]
    print('   thinking-hurts n=%d: correct no-think answer was a committed candidate in the trace %.3f, was the FIRST commit %.3f | thinking-helps n=%d: wrong no-think answer was committed %.3f, first %.3f' % (len(hurts), mean([r[1] for r in hurts]), mean([r[4] for r in hurts]), len(helps), mean([r[1] for r in helps]), mean([r[4] for r in helps])))
    ag=[r for r in rows if r[0]]
    print('   agree n=%d: acc %.3f' % (len(ag), mean([r[3] for r in ag])))
    # first commit == nothink0 : accuracy of first commit, and how often the tail then changes it
    fa=[c for c in A if ntans(c)==c['ev'][0][1]]; fd=[c for c in A if ntans(c)!=c['ev'][0][1]]
    for name,g in [('first commit == nothink',fa),('first commit != nothink',fd)]:
        print('   %s: n=%d first-commit acc %.3f, final acc %.3f, tail changes answer %.3f, mean tail tokens %.0f, mean rt %.0f' % (name,len(g),mean([c['evok'][0] for c in g]),mean([c['score'] for c in g]),mean([c['ev'][0][1]!=c['answer'] for c in g]),mean([(1-c['ev'][0][0])*c['rt'] for c in g]),mean([c['rt'] for c in g])))
