"""Finding: where the first commitment sits, what the tail does."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
HERE=os.path.dirname(os.path.abspath(__file__))
def pct(x, q):
    x=sorted(x); return x[min(len(x)-1,int(q*len(x)))] if x else float('nan')
for task in ['gsmsym','mmlupro']:
    C = json.load(open(f'{HERE}/cache_{task}.json'))
    S = [c for c in C if c['fr']=='stop']
    W = [c for c in S if c['ev']]
    print('='*30, task, 'think runs', len(C), 'stop', len(S), 'with>=1 commit', len(W))
    ff = [c['ev'][0][0] for c in W]; ft=[c['ev'][0][0]*c['rt'] for c in W]
    print(' first commit position frac: mean %.3f median %.3f p25 %.3f p75 %.3f' % (mean(ff), pct(ff,.5), pct(ff,.25), pct(ff,.75)))
    print(' first commit position tokens: mean %.0f median %.0f ; total rt mean %.0f median %.0f' % (mean(ft), pct(ft,.5), mean([c['rt'] for c in W]), pct([c['rt'] for c in W],.5)))
    tot = sum(c['rt'] for c in W); tail = sum((1-c['ev'][0][0])*c['rt'] for c in W)
    print(' token-weighted share of thinking AFTER first commit: %.3f (of %d tokens)' % (tail/tot, tot))
    if task=='gsmsym':
        G=[c for c in S if c['first_app'] is not None and not c['ans_in_q']]
        fa=[c['first_app'] for c in G]
        tot2=sum(c['rt'] for c in G); tail2=sum((1-c['first_app'])*c['rt'] for c in G)
        print(' [numeric] final value first appears (answer not in question, n=%d): mean frac %.3f median %.3f; token-weighted tail share %.3f' % (len(G), mean(fa), pct(fa,.5), tail2/tot2))
        Gr=[c for c in G if c['score']==1]; Gw=[c for c in G if c['score']==0]
        print('   right n=%d median frac %.3f | wrong n=%d median frac %.3f' % (len(Gr), pct([c['first_app'] for c in Gr],.5), len(Gw), pct([c['first_app'] for c in Gw],.5)))
    # first == final
    same = [c for c in W if c['ev'][0][1]==c['answer']]
    print(' first commit == final answer: %d/%d = %.3f' % (len(same), len(W), len(same)/len(W)))
    tab = collections.Counter((c['evok'][0], c['score']) for c in W)
    print(' (first_ok, final_ok):', dict(tab))
    rr,rw,wr,ww = tab[(1,1)],tab[(1,0)],tab[(0,1)],tab[(0,0)]
    print(' acc first commit %.4f vs final %.4f ; tail fixes (W->R) %d, tail breaks (R->W) %d, W->W changed %d' % ((rr+rw)/len(W), (rr+wr)/len(W), wr, rw, sum(1 for c in W if not c['evok'][0] and not c['score'] and c['ev'][0][1]!=c['answer'])))
    # distinct candidates / switches / returns
    for name, grp in [('right',[c for c in W if c['score']==1]),('wrong',[c for c in W if c['score']==0])]:
        nd=[len(set(e[1] for e in c['ev'])) for c in grp]
        sw=[sum(1 for a,b in zip(c['ev'],c['ev'][1:]) if a[1]!=b[1]) for c in grp]
        print('  %s n=%d distinct cands mean %.2f, share>=2: %.3f ; switches mean %.2f share>=2: %.3f' % (name,len(grp),mean(nd),mean([x>=2 for x in nd]),mean(sw),mean([x>=2 for x in sw])))
    # by number of distinct candidates
    print(' accuracy by #distinct candidates:')
    by=collections.defaultdict(list)
    for c in W: by[min(len(set(e[1] for e in c['ev'])),4)].append(c)
    for k in sorted(by): print('   k=%d n=%d acc %.3f mean rt %.0f  first-commit acc %.3f' % (k,len(by[k]),mean([c['score'] for c in by[k]]),mean([c['rt'] for c in by[k]]), mean([c['evok'][0] for c in by[k]])))
    # by length bin: tail share, first=final, accs
    print(' by reasoning-token bin: n, acc_final, acc_first, first==final, tail share')
    for lo,hi in [(0,500),(500,1000),(1000,2000),(2000,4000),(4000,9000)]:
        g=[c for c in W if lo<=c['rt']<hi]
        if g: print('   [%d,%d) n=%d final %.3f first %.3f same %.3f tail %.3f' % (lo,hi,len(g),mean([c['score'] for c in g]),mean([c['evok'][0] for c in g]),mean([c['ev'][0][1]==c['answer'] for c in g]), sum((1-c['ev'][0][0])*c['rt'] for c in g)/sum(c['rt'] for c in g)))
    # truncated runs: salvage
    Tr=[c for c in C if c['fr']=='length']
    wc=[c for c in Tr if c['ev']]
    def mode(c):
        cnt=collections.Counter(e[1] for e in c['ev']); return cnt.most_common(1)[0][0]
    from extract import gold_ok
    kind='choice' if task=='mmlupro' else 'number'
    print(' TRUNCATED n=%d, with commit %d; last-commit acc %.3f, first-commit acc %.3f, mode-commit acc %.3f (over all truncated, no-commit=0); nothink0 acc on same %.3f; nothink(T=.7) acc %.3f' % (
        len(Tr), len(wc), sum(c['evok'][-1] for c in wc)/len(Tr), sum(c['evok'][0] for c in wc)/len(Tr), sum(gold_ok(mode(c),c['gold'],kind) for c in wc)/len(Tr),
        mean([c['nt0'][1] for c in Tr if c['nt0']]), mean([mean([x[1] for x in c['nt']]) for c in Tr if c['nt']])))
