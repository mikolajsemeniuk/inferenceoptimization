#!/usr/bin/env python3
"""Tables from results/sweep-*.jsonl and results/select-*.jsonl. Run: python3 -I report.py [workload ...] > results/tables.md

Families: S = static (fixed deadline, early exit, any random mixture of two of them), L1 = mode chosen at admission
from the number of requests in the system, L2 = deadline re-read from the load while the request runs.
A policy is picked on one half of the problems (cheapest with accuracy >= no-deadline accuracy - target) and scored on
the other half; both directions are averaged. Intervals: 95%, bootstrap over seeds (latency) and over problems (accuracy).
"""
import json
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import run as R

INF = R.INF
B = 1000


def name(spec):
    if spec is None:
        return '-'
    k = spec[0]
    d = lambda D: 'inf' if D >= INF else str(D)
    lv = lambda L: d(L[0]) + ''.join(' | n>=%d: %s' % (n, d(D)) for n, D in L[1:])
    if k == 'fixed':
        return 'no deadline' if spec[1] >= INF else ('no thinking' if spec[1] == 0 else 'fixed %s' % d(spec[1]))
    if k == 'ee':
        s = 'early exit'
        if spec[3] < INF:
            s += ' cap %s' % d(spec[3])
        if spec[1]:
            s += ' + deadline(%s)' % lv(spec[1])
        return s
    if k == 'mix2':
        return 'mix %.0f%% [%s] / [%s]' % (100 * spec[3], name(spec[1]), name(spec[2]))
    if k == 'switch':
        return 'switch [%s] -> [%s] at n>=%d' % (name(spec[1]), name(spec[2]), spec[3])
    if k == 'state':
        return 'deadline(%s)' % lv(spec[1])
    if k == 'matched':
        return 'random cuts ' + ' '.join('%s:%.0f%%' % (c, 100 * p) for c, p in spec[1])
    return k


def acc_of(runs):
    s = n = 0.0
    for r in runs:
        for v in r['by'].values():
            s += v[0]
            n += v[1]
    return s / n


def by_problem(runs):
    d = {}
    for r in runs:
        for p, v in r['by'].items():
            x = d.setdefault(p, [0.0, 0])
            x[0] += v[0]
            x[1] += v[1]
    return d


def ci(xs):
    xs = sorted(xs)
    return xs[int(0.025 * (len(xs) - 1))], xs[int(0.975 * (len(xs) - 1))]


def compare(pairs, metric='mean'):
    """pairs: list over folds of (runs_a, runs_b). Returns latency ratio a/b with CI, accuracy difference a-b (points)
    with CI, and the absolute numbers averaged over folds."""
    rng = random.Random(5)
    K = len(pairs[0][0])
    m = lambda runs, idx, key: sum(runs[i][key] for i in idx) / len(idx)
    ratio = lambda idx: sum(m(a, idx, metric) for a, _ in pairs) / sum(m(b, idx, metric) for _, b in pairs)
    full = list(range(K))
    rs = [ratio([rng.randrange(K) for _ in range(K)]) for _ in range(B)]
    bp = [(by_problem(a), by_problem(b)) for a, b in pairs]

    def dacc(samples):
        out = 0.0
        for (da, db), keys in zip(bp, samples):
            sa = sum(da[k][0] for k in keys) / sum(da[k][1] for k in keys)
            sb = sum(db[k][0] for k in keys) / sum(db[k][1] for k in keys)
            out += sa - sb
        return 100 * out / len(bp)
    keys = [sorted(set(da) & set(db)) for da, db in bp]
    ds = [dacc([[ks[rng.randrange(len(ks))] for _ in ks] for ks in keys]) for _ in range(B)]
    return dict(ratio=ratio(full), ratio_ci=ci(rs), dacc=dacc(keys), dacc_ci=ci(ds),
                a_acc=sum(acc_of(a) for a, _ in pairs) / len(pairs), b_acc=sum(acc_of(b) for _, b in pairs) / len(pairs),
                a_lat=sum(m(a, full, metric) for a, _ in pairs) / len(pairs),
                b_lat=sum(m(b, full, metric) for _, b in pairs) / len(pairs),
                a_p95=sum(m(a, full, 'p95') for a, _ in pairs) / len(pairs),
                b_p95=sum(m(b, full, 'p95') for _, b in pairs) / len(pairs))


def compare_profile(pairs, rhos):
    """Like compare(), for one configuration used over a load profile: pairs over folds of (a, b) with
    a[j][seed] = run at rhos[j]. Equal time at each rho, so every per-request quantity is weighted by rho."""
    rng = random.Random(6)
    K = len(pairs[0][0][0])
    W = sum(rhos)

    def lat(x, idx, key='mean'):
        return sum(w * sum(x[j][i][key] for i in idx) / len(idx) for j, w in enumerate(rhos)) / W

    def bp(x):
        d = {}
        for j, w in enumerate(rhos):
            for p, v in by_problem(x[j]).items():
                e = d.setdefault(p, [0.0, 0.0])
                e[0] += w * v[0]
                e[1] += w * v[1]
        return d
    full = list(range(K))
    ratio = lambda idx: sum(lat(a, idx) for a, _ in pairs) / sum(lat(b, idx) for _, b in pairs)
    rs = [ratio([rng.randrange(K) for _ in range(K)]) for _ in range(B)]
    bps = [(bp(a), bp(b)) for a, b in pairs]
    acc = lambda d, keys: sum(d[k][0] for k in keys) / sum(d[k][1] for k in keys)
    keys = [sorted(set(da) & set(db)) for da, db in bps]
    dacc = lambda samples: 100 * sum(acc(da, ks) - acc(db, ks) for (da, db), ks in zip(bps, samples)) / len(bps)
    ds = [dacc([[ks[rng.randrange(len(ks))] for _ in ks] for ks in keys]) for _ in range(B)]
    return dict(ratio=ratio(full), ratio_ci=ci(rs), dacc=dacc(keys), dacc_ci=ci(ds),
                a_acc=sum(acc(da, ks) for (da, _), ks in zip(bps, keys)) / len(bps),
                b_acc=sum(acc(db, ks) for (_, db), ks in zip(bps, keys)) / len(bps),
                a_lat=sum(lat(a, full) for a, _ in pairs) / len(pairs), b_lat=sum(lat(b, full) for _, b in pairs) / len(pairs),
                a_p95=sum(lat(a, full, 'p95') for a, _ in pairs) / len(pairs),
                b_p95=sum(lat(b, full, 'p95') for _, b in pairs) / len(pairs),
                a_by=[[sum(r['acc'] for r in a[j]) / K for j in range(len(rhos))] for a, _ in pairs],
                a_latby=[[sum(r['mean'] for r in a[j]) / K for j in range(len(rhos))] for a, _ in pairs],
                b_latby=[[sum(r['mean'] for r in b[j]) / K for j in range(len(rhos))] for _, b in pairs])


def frontier(rows):
    """Static frontier: sorted (acc, latency) with latency minimal for accuracy >= acc."""
    return rows


def main(wl):
    meta, sweep = R.load_sweep(wl)
    cfg = R.WORKLOADS[wl]
    print('\n# Workload %s\n' % wl)
    print('Saturation throughput without a deadline: %.4f req/s. rho = arrival rate / that.\n' % meta['sat'])
    idx = {}
    for r in sweep:
        idx.setdefault((r['pattern'], r['rho']), {}).setdefault(r['spec'], []).append(r)

    # ---- A. landmarks: both halves averaged, no selection
    print('## A. Landmark policies (both halves averaged, no selection): score / mean latency s / p95 s\n')
    grid = list(cfg['grid'])
    marks = [('fixed', INF)] + [('fixed', D) for D in reversed(grid)] + [('fixed', 0)]
    if cfg['ee']:
        marks += [('ee', None, 'sys', INF), ('ee', None, 'sys', 2000)]
    marks += [('oracle_keep',), ('oracle',)]
    for pattern in R.PATTERNS:
        print('%s arrivals\n' % pattern)
        print('| policy | ' + ' | '.join('rho %.2f' % r for r in cfg['rhos']) + ' |')
        print('|---|' + '---|' * len(cfg['rhos']))
        for spec in marks:
            cells = []
            for rho in cfg['rhos']:
                rs = idx[(pattern, rho)][spec]
                f = lambda k: sum(r[k] for r in rs) / len(rs)
                cells.append('%.3f / %.0f / %.0f' % (f('acc'), f('mean'), f('p95')))
            print('| %s | %s |' % (name(spec), ' | '.join(cells)))
        print()

    # ---- B. picked on one half, scored on the other
    sel = {}
    with open(os.path.join(R.OUT, 'select-%s.jsonl' % wl)) as f:
        for line in f:
            r = json.loads(line)
            r['spec'] = R.tup(r['spec'])
            sel.setdefault((r['pattern'], r['rho'], r['target'], r['metric']), {}).setdefault(r['fam'], {})[r['train']] = r
    verdicts = []
    for metric in ('mean', 'p95'):
        print('## B (%s latency). Picked on one half, scored on the other (two directions averaged)\n' % metric)
        print('Columns: target = allowed loss vs no deadline on the tuning half (points). Per family: held-out score, '
              '%s latency (s). ratio = load-dependent / static latency [95%% interval]; d = score difference in points '
              '[95%% interval]. ctrl = the same load-dependent policy against random cuts of the same frequency '
              '(same expected score by construction).\n' % metric)
        for pattern in R.PATTERNS:
            print('%s arrivals\n' % pattern)
            print('| rho | target | static: score, lat | L1 at admission: score, lat | L1/S ratio | L1-S d | L1/ctrl | '
                  'L2 while running: score, lat | L2/S ratio | L2-S d | L2/ctrl |')
            print('|---|---|---|---|---|---|---|---|---|---|---|')
            for rho in cfg['rhos']:
                for target in cfg['targets']:
                    g = sel.get((pattern, rho, target, metric))
                    if not g or 'S' not in g or len(g['S']) < 2:
                        continue
                    cells = ['%.2f' % rho, '%.1f' % target]
                    first = True
                    for fam in ('L1', 'L2'):
                        if fam not in g or len(g[fam]) < 2:
                            cells += ['-', '-', '-', '-']
                            continue
                        c = compare([(g[fam][h]['runs'], g['S'][h]['runs']) for h in (0, 1)], metric)
                        if first:
                            cells.append('%.3f, %.0f' % (c['b_acc'], c['b_lat']))
                            first = False
                        cells.append('%.3f, %.0f' % (c['a_acc'], c['a_lat']))
                        cells.append('%.2f [%.2f, %.2f]' % (c['ratio'], c['ratio_ci'][0], c['ratio_ci'][1]))
                        cells.append('%+.1f [%+.1f, %+.1f]' % (c['dacc'], c['dacc_ci'][0], c['dacc_ci'][1]))
                        if all('control_runs' in g[fam][h] for h in (0, 1)):
                            k = compare([(g[fam][h]['runs'], g[fam][h]['control_runs']) for h in (0, 1)], metric)
                            cells.append('%.2f [%.2f, %.2f]' % (k['ratio'], k['ratio_ci'][0], k['ratio_ci'][1]))
                        else:
                            k = None
                            cells.append('-')
                        verdicts.append(dict(wl=wl, pattern=pattern, rho=rho, target=target, metric=metric, fam=fam,
                                             ratio=c['ratio'], lo=c['ratio_ci'][0], hi=c['ratio_ci'][1], dacc=c['dacc'],
                                             dlo=c['dacc_ci'][0], dhi=c['dacc_ci'][1], s_lat=c['b_lat'], l_lat=c['a_lat'],
                                             s_acc=c['b_acc'], l_acc=c['a_acc'],
                                             ctrl=k['ratio'] if k else None, ctrl_hi=k['ratio_ci'][1] if k else None,
                                             picks=[name(g[fam][h]['spec']) for h in (0, 1)],
                                             spicks=[name(g['S'][h]['spec']) for h in (0, 1)]))
                    print('| ' + ' | '.join(cells) + ' |')
            print()

    # ---- C. what was picked
    print('## C. Policies picked (mean latency), tuning half 0 / tuning half 1\n')
    for pattern in R.PATTERNS:
        print('%s arrivals\n' % pattern)
        print('| rho | target | static | L1 | L2 |')
        print('|---|---|---|---|---|')
        for rho in cfg['rhos']:
            for target in cfg['targets']:
                g = sel.get((pattern, rho, target, 'mean'))
                if not g:
                    continue
                print('| %.2f | %.1f | %s |' % (rho, target, ' | '.join(
                    ' // '.join(name(g[fam][h]['spec']) if fam in g and h in g[fam] else '-' for h in (0, 1))
                    for fam in ('S', 'L1', 'L2'))))
        print()

    # ---- D. verdict lines
    print('## D. Cells where a load-dependent family beats static by a clear margin\n')
    print('Rule: latency ratio <= 0.85 with the interval below 1, and score difference interval not entirely below 0.\n')
    win = [v for v in verdicts if v['ratio'] <= 0.85 and v['hi'] < 1.0 and v['dhi'] >= 0.0]
    lose = [v for v in verdicts if v['ratio'] >= 1.0 / 0.85 and v['lo'] > 1.0]
    print('%d of %d cells win, %d lose by the mirrored rule (workload %s).\n' % (len(win), len(verdicts), len(lose), wl))
    for pattern in R.PATTERNS:
        for fam in ('L1', 'L2'):
            for metric in ('mean', 'p95'):
                vs = [v for v in verdicts if v['pattern'] == pattern and v['fam'] == fam and v['metric'] == metric]
                st = [v for v in vs if v['s_lat'] < 600]
                rs = sorted(v['ratio'] for v in st)
                cs = sorted(v['ctrl'] for v in st if v['ctrl'])
                if rs:
                    print('* %s, %s, %s latency: %d cells with static latency < 600 s; ratio median %.2f (min %.2f, max %.2f); '
                          'win %d, lose %d; vs random cuts median %s' % (
                              pattern, fam, metric, len(st), rs[len(rs) // 2], rs[0], rs[-1],
                              sum(1 for v in st if v in win), sum(1 for v in st if v in lose),
                              '%.2f (min %.2f, n=%d)' % (cs[len(cs) // 2], cs[0], len(cs)) if cs else '-'))
    print()
    if win:
        print('| metric | arrivals | rho | target | family | static lat | load-dep lat | ratio | score diff | vs random cuts | picks |')
        print('|---|---|---|---|---|---|---|---|---|---|---|')
        for v in win:
            print('| %s | %s | %.2f | %.1f | %s | %.0f | %.0f | %.2f [%.2f, %.2f] | %+.1f [%+.1f, %+.1f] | %s | %s |' % (
                v['metric'], v['pattern'], v['rho'], v['target'], v['fam'], v['s_lat'], v['l_lat'], v['ratio'], v['lo'],
                v['hi'], v['dacc'], v['dlo'], v['dhi'], '%.2f' % v['ctrl'] if v['ctrl'] else '-', ' // '.join(v['picks'])))
        print()
    # ---- E. one configuration for a whole load profile
    prof = {}
    path = os.path.join(R.OUT, 'profile-%s.jsonl' % wl)
    if os.path.exists(path):
        with open(path) as f:
            for line in f:
                r = json.loads(line)
                r['spec'] = R.tup(r['spec'])
                prof.setdefault((r['pattern'], r['profile'], r['target']), {}).setdefault(r['fam'], {})[r['train']] = r
        print('## E. One configuration for a whole load profile (equal time at each rho; requests weighted by rho)\n')
        print('The static family cannot follow the load, the load-dependent ones can. Picked on one half for the whole '
              'profile, scored on the other half. Latency = request-weighted mean (s).\n')
        print('| arrivals | profile | target | static: score, lat, p95 | family | score, lat, p95 | lat ratio | score diff | '
              'latency by rho: static -> load-dep | picks (static // load-dep, half 0) |')
        print('|---|---|---|---|---|---|---|---|---|---|')
        for (pattern, pname, target), g in sorted(prof.items()):
            if 'S' not in g or len(g['S']) < 2:
                continue
            rhos = g['S'][0]['rhos']
            for fam in ('L1', 'L2'):
                if fam not in g or len(g[fam]) < 2:
                    continue
                c = compare_profile([(g[fam][h]['runs'], g['S'][h]['runs']) for h in (0, 1)], rhos)
                byrho = ' '.join('%.0f->%.0f' % ((c['b_latby'][0][j] + c['b_latby'][1][j]) / 2,
                                                 (c['a_latby'][0][j] + c['a_latby'][1][j]) / 2) for j in range(len(rhos)))
                print('| %s | %s | %.1f | %.3f, %.0f, %.0f | %s | %.3f, %.0f, %.0f | %.2f [%.2f, %.2f] | %+.1f [%+.1f, %+.1f] | %s | %s // %s |' % (
                    pattern, pname, target, c['b_acc'], c['b_lat'], c['b_p95'], fam, c['a_acc'], c['a_lat'], c['a_p95'],
                    c['ratio'], c['ratio_ci'][0], c['ratio_ci'][1], c['dacc'], c['dacc_ci'][0], c['dacc_ci'][1], byrho,
                    name(g['S'][0]['spec']), name(g[fam][0]['spec'])))
        print()
    with open(os.path.join(R.OUT, 'verdicts-%s.json' % wl), 'w') as f:
        json.dump(verdicts, f)


if __name__ == '__main__':
    for wl in sys.argv[1:] or ['reason', 'long3k', 'longfull']:
        main(wl)
