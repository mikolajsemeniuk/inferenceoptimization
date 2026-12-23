"""Sweet spots visible in recorded data (in sample, seed 1, terminal = continue to 16k; all are curves, not tuned picks).
A. probe answer cap: a probe longer than the cap is cut and unusable (no answer -> cannot stop), billed at the cap.
B. depth of the first probe and number of agreeing probes.
C. slots x policy: questions per hour of a saturated server (closed batch, forward simulation with the step law; beyond 16 slots it is extrapolation)."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'cross'))
import lib, core, sim, copy
D = (250, 500, 1000, 2000, 4000)
for task in lib.TASKS:
    runs = lib.load(task)[0]
    keys = [k for k in sorted(runs) if core.full(runs[k], '16k') is not None and runs[k]['nt0']]
    prob = [runs[k]['problem'] for k in keys]
    F = [core.full(runs[k], '16k')[:3] for k in keys]; fa, ft, fg = core.agg(F)
    print('===== %s n=%d | full thinking to 16k: acc %.1f tokens %.0f GPU-s k=12 %.1f' % (task, len(keys), 100 * fa, ft, fg[2]))
    print(' A. probe answer cap (schedule 250..4000, agree2)')
    print('    cap   usable probes  acc (vs full, 95%% CI)        tokens  x less | GPU-s k=12 x less | stopped early')
    for cap in [8, 16, 32, 64, 128, 256, 512, 1024]:
        rows = []; us = []; st = 0
        for k in keys:
            R = copy.copy(runs[k]); R['probes'] = {}
            for c, p in runs[k]['probes'].items():
                q = dict(p)
                if p['L'] > cap: q['answer'] = ''; q['L'] = cap; us.append(0)
                else: us.append(1)
                R['probes'][c] = q
            x = core.run_policy(R, D, 'agree2', False, '16k'); rows.append(x[:3]); st += x[3] is not None
        a, t, g = core.agg(rows); d = lib.boot(prob, [x[0] - y[0] for x, y in zip(rows, F)])
        print('    %4d   %5.1f%%       %5.1f (%+5.1f [%+5.1f,%+5.1f])  %6.0f  x%.2f |  %5.1f     x%.2f  | %5.1f%%' % (cap, 100 * lib.mean(us), 100 * a, 100 * d[0], 100 * d[1], 100 * d[2], t, ft / t, g[2], fg[2] / g[2], 100 * st / len(keys)))
    print(' B. first probe depth x agreement count (probes at every recorded cut from the first one on)')
    print('    first  rule     acc (vs full, 95%% CI)        tokens  x less | GPU-s k=1 x less | k=12 x less | k=32 x less')
    for rule in ['agree2', 'agree3', 'first']:
        for i in range(len(D)):
            s = D[i:]
            rows = [core.run_policy(runs[k], s, rule, False, '16k')[:3] for k in keys]
            a, t, g = core.agg(rows); d = lib.boot(prob, [x[0] - y[0] for x, y in zip(rows, F)])
            print('    %5d  %-7s  %5.1f (%+5.1f [%+5.1f,%+5.1f])  %6.0f  x%.2f |      x%.2f      |   x%.2f    |   x%.2f' % (s[0], rule, 100 * a, 100 * d[0], 100 * d[1], 100 * d[2], t, ft / t, fg[0] / g[0], fg[2] / g[2], fg[3] / g[3]))
    print(' C. saturated server in steady state: questions per hour = 3600 / mean GPU-s per question (step law; beyond 16 slots it is extrapolation)')
    pol = {'no thinking': [core.nothink(runs[k])[:3] for k in keys], 'full thinking 16k': F,
           'cap 4000 + forced': [core.run_policy(runs[k], (4000,), 'first', False, '16k')[:3] for k in keys],
           'early exit agree2': [core.run_policy(runs[k], D, 'agree2', False, '16k')[:3] for k in keys],
           'early exit agree3': [core.run_policy(runs[k], D, 'agree3', False, '16k')[:3] for k in keys]}
    KK = [1, 2, 4, 8, 12, 16, 24, 32, 48, 64]
    print('    policy               ' + ' '.join('%6d' % k for k in KK) + ' |   limit | slots for 90%% of the limit | mean depth of a generated token')
    base = {}
    for name, rows in pol.items():
        T = lib.mean([r[1] for r in rows]); g1 = lib.mean([r[2][0] for r in rows]); kv = g1 - T * (lib.A + lib.B)      # c * sum of depths
        q = [3600 / (T * (lib.A / k + lib.B) + kv) for k in KK]; lim = 3600 / (T * lib.B + kv); base[name] = q
        print('    %-20s ' % name + ' '.join('%6.0f' % v for v in q) + ' | %7.0f | %5.0f | %6.0f' % (lim, 9 * T * lib.A / (T * lib.B + kv), kv / lib.C / T))
    print('    early exit agree2 / full thinking: ' + ' '.join('x%.2f' % (a / b) for a, b in zip(base['early exit agree2'], base['full thinking 16k'])))
