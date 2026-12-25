"""First look (no tuning, whole pool): saturation rates and a few policies per load."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import data, dsim
INF = dsim.INF
prm = dsim.Params()
def run(pool, spec, lam, seed, n=2000, burst=None):
    recs = dsim.draw(seed, n, pool); arr = dsim.arrivals(seed, n, lam, burst)
    res = dsim.simulate(arr, recs, dsim.build(spec), prm, useed=seed)
    lo = n // 10
    lat = sorted(res['lat'][lo:]); m = len(lat)
    return dict(acc=sum(res['score'][lo:]) / m, mean=sum(lat) / m, p95=lat[int(0.95 * (m - 1))], wait=sum(res['wait'][lo:]) / m,
                thr=n / res['makespan'], occ=res['occ'], tok=sum(res['tok'][lo:]) / m)
for name in sys.argv[1:] or ['reason', 'long3k', 'longfull']:
    pool = data.pool(name)
    t0 = time.time()
    sat = sum(run(pool, ('fixed', INF), None, s, 1500)['thr'] for s in (1, 2, 3)) / 3
    print('%s: saturation throughput (no deadline) %.4f req/s  [%.1fs per run]' % (name, sat, (time.time() - t0) / 3))
    grid = data.CUTS_LONG if name.startswith('long') else data.CUTS_REASON
    specs = [('fixed', INF)] + [('fixed', D) for D in [0] + grid]
    lo, mid = grid[1], grid[3]
    specs += [('state', (INF, (13, mid)), 'sys'), ('state', (INF, (13, lo)), 'sys'), ('state', (INF, (13, mid), (24, lo)), 'sys'),
              ('state', (mid, (13, lo)), 'sys'), ('adm', (INF, (13, 0)), 'sys'), ('adm', (INF, (13, lo)), 'sys'), ('oracle',), ('oracle_keep',)]
    if name == 'reason':
        specs += [('ee', None, 'sys', INF), ('ee', None, 'sys', 2000), ('ee', (INF, (13, 500)), 'sys', INF)]
    for rho in (0.5, 0.8, 0.95, 1.1):
        print(' rho %.2f' % rho)
        for spec in specs:
            rs = [run(pool, spec, rho * sat, s) for s in (1, 2, 3)]
            f = lambda k: sum(r[k] for r in rs) / len(rs)
            print('   %-46s acc %.3f  mean %7.1f  p95 %7.1f  wait %7.1f  occ %4.1f  tok %5.0f' % (str(spec).replace(str(INF), 'inf'), f('acc'), f('mean'), f('p95'), f('wait'), f('occ'), f('tok')))
