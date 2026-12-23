"""Kill-test C5/C6: joint stop rule (agreement + probe confidence + textual commit) and the probe schedule, against the untuned
baseline 'two consecutive probes agree'. Probe cost = its answer tokens at its depth; GPU-seconds from the cost law (12 streams).
Tuning on half of the problems, reporting on the other half (40 random splits), plus cluster-bootstrap CIs for fixed rules."""
import os, sys, itertools, random; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib
from lib import mean, CUTS

def rule(R, sched=CUTS, agree=True, theta=None, commit=False, cap=None, dmin=0, zero=None, need=1):
    """returns (score, Acct, exit_depth or None).
    agree: exit when the probe equals the previous probe (need = number of consecutive equal pairs, 1 = two probes).
    theta: exit when the probe's own confidence >= theta (single probe) and depth >= dmin.
    commit: exit when the probe equals the last answer the thinking text has stated so far.
    cap: probes are cut after `cap` answer tokens; a longer probe returns no answer and costs `cap` tokens."""
    a = lib.Acct(R); prev = zero; streak = 0
    for d, p in lib.traj(R)[:-1]:
        if d not in sched: continue
        if cap is not None and p['L'] > cap:
            a.probe(d, cap); prev = None; streak = 0; continue
        a.probe(d, p['L']); ans = p['answer']
        if not ans: prev = None; streak = 0; continue
        if agree and prev is not None and ans == prev:
            streak += 1
            if streak >= need: return p['score'], a, d
        else: streak = 0
        if theta is not None and d >= dmin and p['conf'] is not None and p['conf'] >= theta: return p['score'], a, d
        if commit:
            cs = [c for pos, c in R['commits'] if pos <= d]
            if cs and (cs[-1] == ans or lib._ex.numeq(cs[-1], ans)): return p['score'], a, d
        prev = ans
    return a.finish(), a, None

def ev(RS, **kw):
    o = [rule(r, **kw) for r in RS]
    return mean(s for s, _, _ in o), mean(a.tok for _, a, _ in o), mean(a.gpu for _, a, _ in o)

GRID = []
for sched in [CUTS, CUTS[1:], CUTS[2:], [250, 1000, 4000], [500, 2000], [250, 500, 1000], [500, 1000, 2000, 4000][:3]]:
    for agree in [True, False]:
        for theta in [None, 0.9, 0.99, 0.999, 0.9999]:
            for commit in [False, True]:
                for cap in [None, 16]:
                    for dmin in [0, 500]:
                        if theta is None and dmin: continue
                        if not agree and theta is None and not commit: continue
                        GRID.append(dict(sched=tuple(sched), agree=agree, theta=theta, commit=commit, cap=cap, dmin=dmin))

if __name__ == '__main__':
    for task in lib.TASKS:
        runs, var = lib.load(task); RS = list(runs.values()); P = [r['problem'] for r in RS]
        print('=====', task, 'n runs', len(RS), 'problems', len(set(P)))
        base = [rule(r) for r in RS]
        fixed = [('full thinking', None), ('two-agree (baseline)', {}), ('three-agree', dict(need=2)),
                 ('agree OR conf>=.99', dict(theta=.99)), ('agree OR conf>=.999', dict(theta=.999)), ('agree OR conf>=.9999', dict(theta=.9999)),
                 ('conf>=.999 only (no agreement)', dict(agree=False, theta=.999)), ('conf>=.9999 only', dict(agree=False, theta=.9999)),
                 ('agree OR commit-confirm', dict(commit=True)), ('commit-confirm only', dict(agree=False, commit=True)),
                 ('agree OR conf>=.999 OR commit', dict(theta=.999, commit=True)),
                 ('agree, probes capped at 16 tokens', dict(cap=16)), ('agree OR conf>=.99, cap 16', dict(cap=16, theta=.99)),
                 ('conf>=.99 only, cap 16', dict(cap=16, theta=.99, agree=False)),
                 ('agree, first probe at 500', dict(sched=CUTS[1:])), ('agree, first probe at 1000', dict(sched=CUTS[2:])),
                 ('agree, probes 250/1000/4000', dict(sched=[250, 1000, 4000])), ('agree OR conf>=.999, first probe 500', dict(sched=CUTS[1:], theta=.999))]
        print('  %-38s  acc    tokens  GPU-s | vs two-agree: d acc [95%% CI]          GPU-s ratio [95%% CI]   exits' % 'rule (not tuned)')
        for name, kw in fixed:
            if kw is None:
                o = []
                for r in RS:
                    a = lib.Acct(r); o.append((a.finish(), a, None))
            else: o = [rule(r, **kw) for r in RS]
            d = [x[0] - b[0] for x, b in zip(o, base)]; m, lo, hi = lib.boot(P, d)
            rt = lib.boot_stat(P, list(zip([x[1].gpu for x in o], [b[1].gpu for b in base])), lambda S: sum(x for x, _ in S) / sum(y for _, y in S))
            print('  %-38s %5.1f  %6.0f  %5.2f |  %+5.1f [%+5.1f, %+5.1f]      %.2f [%.2f, %.2f]      %4.1f%%' % (
                name, 100 * mean(x[0] for x in o), mean(x[1].tok for x in o), mean(x[1].gpu for x in o), 100 * m, 100 * lo, 100 * hi, rt[0], rt[1], rt[2],
                100 * mean(x[2] is not None for x in o)))
        # held-out tuning: cheapest rule on the tune half whose accuracy is within tol of two-agree on the tune half
        pre = {}
        for i, g in enumerate(GRID):
            pre[i] = [rule(r, **g) for r in RS]
        idx = {r['variant']: i for i, r in enumerate(RS)}
        for tol in [0.0, 0.01]:
            res = []; picks = []
            for s in range(40):
                tune, test = lib.halves(P, seed=s)
                tu = [i for i, r in enumerate(RS) if r['problem'] in tune]; te = [i for i, r in enumerate(RS) if r['problem'] in test]
                bacc = mean(base[i][0] for i in tu); best = None
                for gi in pre:
                    acc = mean(pre[gi][i][0] for i in tu)
                    if acc + 1e-9 < bacc - tol: continue
                    g = mean(pre[gi][i][1].gpu for i in tu)
                    if best is None or g < best[0]: best = (g, gi)
                gi = best[1]; picks.append(gi)
                res.append((mean(pre[gi][i][0] for i in te) - mean(base[i][0] for i in te), mean(pre[gi][i][1].gpu for i in te) / mean(base[i][1].gpu for i in te),
                            mean(pre[gi][i][1].tok for i in te) / mean(base[i][1].tok for i in te)))
            q = lambda v, f: sorted(v)[int(f * (len(v) - 1))]
            da = [r[0] for r in res]; gr = [r[1] for r in res]; tr = [r[2] for r in res]
            print('  TUNED on half (tolerance %.0f pt on the tune half), TEST half, 40 splits: d acc mean %+.1f pt (5%%..95%%: %+.1f..%+.1f); GPU-s ratio %.2f (%.2f..%.2f); tokens ratio %.2f (%.2f..%.2f)' % (
                100 * tol, 100 * mean(da), 100 * q(da, .05), 100 * q(da, .95), mean(gr), q(gr, .05), q(gr, .95), mean(tr), q(tr, .05), q(tr, .95)))
            import collections
            for gi, n in collections.Counter(picks).most_common(3): print('     picked %2dx: %s' % (n, GRID[gi]))
