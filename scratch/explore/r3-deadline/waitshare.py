#!/usr/bin/env python3
"""Why the queue argument has little force: share of waiting in the latency of the cheapest static policy that keeps
accuracy within 1 point of no deadline (both halves averaged, no held-out selection). python3 -I waitshare.py [workload]"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import run as R, report
for wl in sys.argv[1:] or ['reason', 'long3k', 'longfull']:
    meta, rows = R.load_sweep(wl)
    agg = {}
    for r in rows:
        a = agg.setdefault((r['pattern'], r['rho'], r['fam'], r['spec']), [0, 0, 0, 0, 0, 0])
        for j, k in enumerate(('acc', 'mean', 'wait', 'p95', 'tok', 'occ')):
            a[j] += r[k] / 2
    print('\n%s: cheapest static policy within 1 point of no deadline' % wl)
    print('| arrivals | rho | no deadline: lat, wait | static pick | score | lat | wait | wait share | busy slots |')
    print('|---|---|---|---|---|---|---|---|---|')
    for pattern in R.PATTERNS:
        for rho in R.WORKLOADS[wl]['rhos']:
            none = agg[(pattern, rho, 'S', ('fixed', R.INF))]
            ok = [(v[1], k[3], v) for k, v in agg.items() if k[:3] == (pattern, rho, 'S') and v[0] >= none[0] - 0.01]
            lat, spec, v = min(ok, key=lambda x: x[0])
            print('| %s | %.2f | %.0f, %.0f | %s | %.3f | %.0f | %.1f | %.0f%% | %.1f |' % (
                pattern, rho, none[1], none[2], report.name(spec), v[0], v[1], v[2], 100 * v[2] / v[1], v[5]))
