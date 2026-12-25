#!/usr/bin/env python3
"""Sub-families of L2 (deadline re-read while running), picked on one half and read on the other half of the sweep
(no per-problem bootstrap): held-out mean latency relative to the static pick, median over stable cells.
python3 -I subsets.py [workload]"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import run as R
for wl in sys.argv[1:] or ['reason']:
    meta, rows = R.load_sweep(wl)
    idx = {}
    for r in rows:
        idx.setdefault((r['pattern'], r['rho'], r['half']), {})[(r['fam'], r['spec'])] = r
    subs = {'L1 admission switch': lambda f, s: f == 'L1',
            'L2 two levels': lambda f, s: f == 'L2' and s[0] == 'state' and len(s[1]) == 2,
            'L2 three levels': lambda f, s: f == 'L2' and s[0] == 'state' and len(s[1]) == 3,
            'L2 early exit + deadline': lambda f, s: f == 'L2' and s[0] == 'ee'}
    print('\n%s' % wl)
    for pattern in R.PATTERNS:
        out = {k: [] for k in subs}
        for rho in R.WORKLOADS[wl]['rhos']:
            for target in R.WORKLOADS[wl]['targets']:
                res = {}
                for h in (0, 1):
                    tr, te = idx[(pattern, rho, h)], idx[(pattern, rho, 1 - h)]
                    floor = tr[('S', ('fixed', R.INF))]['acc'] - target / 100
                    def best(pred):
                        ok = [(v['mean'], k) for k, v in tr.items() if pred(*k) and v['acc'] >= floor]
                        return te[min(ok)[1]] if ok else None
                    s = best(lambda f, sp: f == 'S')
                    for name, pred in subs.items():
                        b = best(pred)
                        if s and b:
                            e = res.setdefault(name, [0.0, 0.0, 0.0, 0])
                            e[0] += b['mean']; e[1] += s['mean']; e[2] += b['acc'] - s['acc']; e[3] += 1
                for name, e in res.items():
                    if e[3] == 2 and e[1] / 2 < 600:
                        out[name].append((e[0] / e[1], 50 * e[2]))
        for name, xs in out.items():
            if xs:
                rs = sorted(x[0] for x in xs); ds = sorted(x[1] for x in xs)
                print('  %-8s %-26s cells %2d  latency ratio vs static: median %.2f, best %.2f; below 0.85 in %d; score diff median %+.1f' % (
                    pattern, name, len(xs), rs[len(rs) // 2], rs[0], sum(1 for r in rs if r <= 0.85), ds[len(ds) // 2]))
