#!/usr/bin/env python3
"""Checks of dsim.py. Run: python3 -I test_dsim.py
1. With a static policy (no deadline) dsim gives the same completion times as scratch/explore/sched/sim.py (FCFS).
2. state() with a constant deadline == fixed(); matched() with p=1 at D == fixed(D).
3. Accuracy of fixed deadlines in the simulation == accuracy computed directly from the records.
"""
import os
import sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(1, os.path.join(HERE, '..', 'sched'))
import data
import dsim
import sim

INF = dsim.INF
pool = data.pool('reason') + data.pool('longfull')
prm = dsim.Params()
ok = True
for seed, lam in ((1, None), (2, 0.05), (3, 0.12)):
    n = 400
    recs = dsim.draw(seed, n, pool)
    arr = dsim.arrivals(seed, n, lam)
    res = dsim.simulate(arr, recs, dsim.fixed(INF), prm)
    w = sim.Workload(arr, [r.P for r in recs], [r.T + r.nat[0] for r in recs])
    ref = sim.simulate(w, sim.Policy('fcfs', key=w.arr), sim.Params())
    d = max(abs(ref['t_done'][i] / 1000.0 - arr[i] / 1000.0 - res['lat'][i]) for i in range(n))
    print('seed %d lam %s: max |latency difference| vs sched/sim.py = %.6f s, makespan %.1f vs %.1f' % (
        seed, lam, d, res['makespan'], ref['makespan'] / 1000.0))
    ok &= d < 1e-3
    for D in (0, 500, 2000):
        r1 = dsim.simulate(arr, recs, dsim.fixed(D), prm)
        acc = sum(r1['score']) / n
        direct = []
        for r in recs:
            if D == 0:
                direct.append(r.nt[1]); continue
            c = [x for x in r.cuts if x[0] >= D]
            direct.append(c[0][2] if c else r.nat[1])
        ok &= abs(acc - sum(direct) / n) < 1e-12
        if D:
            r2 = dsim.simulate(arr, recs, dsim.state((D,)), prm)
            ok &= max(abs(x - y) for x, y in zip(r1['lat'], r2['lat'])) < 1e-6
    # matched with p=1 at 1000 (reason grid) / 1000 (long grid): everyone reaching 1000 is cut there
    r3 = dsim.simulate(arr, recs, dsim.matched({1000: 1.0}), prm)
    r4 = dsim.simulate(arr, recs, dsim.fixed(1000), prm)
    ok &= max(abs(x - y) for x, y in zip(r3['lat'], r4['lat'])) < 1e-6
print('ALL OK' if ok else 'FAILED')
