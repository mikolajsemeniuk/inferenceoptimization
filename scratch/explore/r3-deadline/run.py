#!/usr/bin/env python3
"""Offline end-to-end evaluation of thinking deadlines that depend on server load.

  python3 -I run.py sweep  [workload ...]     every policy of every family, on both halves of the questions
  python3 -I run.py select [workload ...]     pick per family on one half, re-run the picks on the other half with
                                              per-problem scores and the matched random controls

Latency comes from dsim.py (step law, prefill, 12 slots, FCFS), accuracy from the recorded answers (data.py).
Load rho is the arrival rate divided by the saturation throughput of the server WITHOUT any deadline on the same pool.
Results: results/sweep-<workload>.jsonl, results/select-<workload>.jsonl. Tables: report.py.
"""
import json
import multiprocessing
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import data
import dsim

INF = dsim.INF
OUT = os.path.join(HERE, 'results')
PRM = dsim.Params()
TH = (4, 8, 12, 13, 16, 24, 48)                 # thresholds on requests in system (12 slots: 13 = one request waiting)
TH3 = ((13, 24), (13, 48), (8, 16), (12, 24))
PATTERNS = {'poisson': None, 'burst': (2.5, 0.4, 300.0, 750.0)}       # burst: rate x2.5 for ~300 s, x0.4 for ~750 s (mean x1)
NREQ = {'poisson': 3000, 'burst': 4000}
SEEDS = tuple(range(11, 19))                    # 8 seeds per half, common random numbers across policies
WORKLOADS = {
    'reason': dict(grid=data.CUTS_REASON, ee=True, rhos=(0.5, 0.8, 0.95, 1.1, 1.5, 2.0, 3.0, 4.0),
                   targets=(0.5, 1.0, 2.0, 3.0, 5.0)),
    'long3k': dict(grid=data.CUTS_LONG, ee=False, rhos=(0.5, 0.8, 0.95, 1.1, 1.5, 2.0, 3.0),
                   targets=(0.5, 1.0, 2.0, 3.0, 5.0, 8.0)),
    'longfull': dict(grid=data.CUTS_LONG, ee=False, rhos=(0.5, 0.8, 0.95, 1.1, 1.5, 2.0, 3.0),
                     targets=(0.5, 1.0, 2.0, 3.0, 5.0, 8.0)),
}

PROFILES = {'moderate': (0.5, 0.8, 0.95, 1.1, 1.5), 'wide': (0.5, 0.8, 0.95, 1.1, 1.5, 2.0, 3.0)}

_CACHE = {}


def halves(wl):
    if wl not in _CACHE:
        recs = data.pool(wl)
        a, b = data.split(recs)
        _CACHE[wl] = (recs, a, b)
    return _CACHE[wl]


def one(recs, spec, lam, seed, pattern, detail=False):
    n = NREQ[pattern]
    rq = dsim.draw(seed, n, recs)
    arr = dsim.arrivals(seed, n, lam, PATTERNS[pattern])
    res = dsim.simulate(arr, rq, dsim.build(spec), PRM, useed=seed)
    lo = n // 10
    lat = sorted(res['lat'][lo:])
    m = len(lat)
    out = dict(acc=sum(res['score'][lo:]) / m, mean=sum(lat) / m, p50=lat[m // 2], p95=lat[int(0.95 * (m - 1))],
               p99=lat[int(0.99 * (m - 1))], wait=sum(res['wait'][lo:]) / m, tok=sum(res['tok'][lo:]) / m,
               occ=res['occ'], stat={str(k): v for k, v in res['stat'].items()})
    if detail:
        by = {}
        for i in range(lo, n):
            d = by.setdefault(rq[i].problem, [0.0, 0, 0.0])
            d[0] += res['score'][i]
            d[1] += 1
            d[2] += res['lat'][i]
        out['by'] = by
    return out


def saturation(wl):
    recs = halves(wl)[0]
    thr = []
    for s in (1, 2, 3):
        rq = dsim.draw(s, 1500, recs)
        res = dsim.simulate([0.0] * 1500, rq, dsim.fixed(INF), PRM)
        thr.append(1500 / res['makespan'])
    return sum(thr) / len(thr)


def families(wl):
    """name -> list of specs. S = static (load-independent), L1 = mode chosen at admission from load,
    L2 = deadline re-read from load while the request runs."""
    cfg = WORKLOADS[wl]
    grid = list(cfg['grid'])
    base = [('fixed', D) for D in [0] + grid + [INF]]
    if cfg['ee']:
        base += [('ee', None, 'sys', cap) for cap in (INF, 4000, 2000, 1000)]
    # cost order of the base policies (mean tokens on the whole pool)
    recs = halves(wl)[0]
    tok = {}
    for b in base:
        rq = recs
        res = dsim.simulate([0.0] * len(rq), rq, dsim.build(b), PRM)
        tok[b] = sum(res['tok']) / len(rq)
    S = list(base)
    L1 = []
    for i, A in enumerate(base):
        for B in base[i + 1:]:
            for p in (0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9):
                S.append(('mix2', A, B, p))
            hi, lo = (A, B) if tok[A] > tok[B] else (B, A)
            for n1 in TH:
                L1.append(('switch', hi, lo, n1, 'sys'))
    L2 = []
    top = grid + [INF]
    for i, D1 in enumerate(top):
        for D0 in top[i + 1:]:
            for n1 in TH:
                L2.append(('state', (D0, (n1, D1)), 'sys'))
                if cfg['ee']:
                    L2.append(('ee', (D0, (n1, D1)), 'sys', INF))
    for D0 in top[-3:]:
        lower = [d for d in grid if d < D0]
        for i, D2 in enumerate(lower):
            for D1 in lower[i + 1:]:
                for n1, n2 in TH3:
                    L2.append(('state', (D0, (n1, D1), (n2, D2)), 'sys'))
    O = [('oracle',), ('oracle_keep',)]
    return dict(S=S, L1=L1, L2=L2, O=O)


def _sweep_task(args):
    wl, pattern, rho, lam, half, fam, specs = args
    recs = halves(wl)[1 + half]
    rows = []
    for spec in specs:
        rs = [one(recs, spec, lam, s, pattern) for s in SEEDS]
        k = len(rs)
        rows.append(dict(wl=wl, pattern=pattern, rho=rho, half=half, fam=fam, spec=spec,
                         acc=sum(r['acc'] for r in rs) / k, mean=sum(r['mean'] for r in rs) / k,
                         p95=sum(r['p95'] for r in rs) / k, p99=sum(r['p99'] for r in rs) / k,
                         wait=sum(r['wait'] for r in rs) / k, tok=sum(r['tok'] for r in rs) / k,
                         occ=sum(r['occ'] for r in rs) / k,
                         means=[round(r['mean'], 3) for r in rs], p95s=[round(r['p95'], 3) for r in rs],
                         accs=[round(r['acc'], 5) for r in rs]))
    return rows


def sweep(wl, pool):
    cfg = WORKLOADS[wl]
    sat = saturation(wl)
    fams = families(wl)
    print('%s: saturation %.4f req/s; policies: %s' % (wl, sat, {k: len(v) for k, v in fams.items()}), flush=True)
    tasks = []
    for pattern in PATTERNS:
        for rho in cfg['rhos']:
            for half in (0, 1):
                for fam, specs in fams.items():
                    for j in range(0, len(specs), 40):
                        tasks.append((wl, pattern, rho, rho * sat, half, fam, specs[j:j + 40]))
    t0 = time.time()
    path = os.path.join(OUT, 'sweep-%s.jsonl' % wl)
    with open(path, 'w') as f:
        f.write(json.dumps(dict(meta=True, wl=wl, sat=sat, seeds=SEEDS, nreq=NREQ, patterns=PATTERNS)) + '\n')
        for k, rows in enumerate(pool.imap_unordered(_sweep_task, tasks)):
            for r in rows:
                f.write(json.dumps(r) + '\n')
            if k % 200 == 0:
                print('  %d / %d tasks, %.0f s' % (k, len(tasks), time.time() - t0), flush=True)
    print('  done in %.0f s -> %s' % (time.time() - t0, path), flush=True)


# ----------------------------------------------------------------------------- selection + held-out half

def tup(x):
    return tuple(tup(y) for y in x) if isinstance(x, list) else x


def load_sweep(wl):
    rows, meta = [], None
    with open(os.path.join(OUT, 'sweep-%s.jsonl' % wl)) as f:
        for line in f:
            r = json.loads(line)
            if r.get('meta'):
                meta = r
                continue
            r['spec'] = tup(r['spec'])
            rows.append(r)
    return meta, rows


def pick(rows, floor, metric):
    ok = [r for r in rows if r['acc'] >= floor]
    return min(ok, key=lambda r: r[metric]) if ok else None


def _detail_task(args):
    wl, pattern, lam, half, spec = args
    recs = halves(wl)[1 + half]
    return [one(recs, spec, lam, s, pattern, detail=True) for s in SEEDS]


def control_of(spec, runs):
    """Load-independent control with the same cut frequencies as a load-dependent policy (measured on these runs)."""
    if spec[0] == 'switch':
        a = sum(r['stat']['switch'][0] for r in runs)
        b = sum(r['stat']['switch'][1] for r in runs)
        return ('mix2', spec[1], spec[2], 1.0 - b / max(a, 1))
    if spec[0] == 'state':
        probs = {}
        for r in runs:
            for c, (reach, cut) in r['stat'].items():
                d = probs.setdefault(int(c), [0, 0])
                d[0] += reach
                d[1] += cut
        return ('matched', tuple(sorted((c, v[1] / max(v[0], 1)) for c, v in probs.items())))
    return None


def select(wl, pool):
    cfg = WORKLOADS[wl]
    meta, rows = load_sweep(wl)
    sat = meta['sat']
    idx = {}
    for r in rows:
        idx.setdefault((r['pattern'], r['rho'], r['half']), []).append(r)
    picks = []          # (pattern, rho, train half, target, metric, family, spec)
    for (pattern, rho, half), rs in sorted(idx.items()):
        none = [r for r in rs if r['spec'] == ('fixed', INF)][0]
        for target in cfg['targets']:
            floor = none['acc'] - target / 100.0
            for metric in ('mean', 'p95'):
                for fam in ('S', 'L1', 'L2'):
                    p = pick([r for r in rs if r['fam'] == fam], floor, metric)
                    if p:
                        picks.append((pattern, rho, half, target, metric, fam, p['spec']))
    # one configuration for a whole load profile (equal time at each rho, so requests are weighted by rho)
    prof_picks = []     # (pattern, profile name, train half, target, family, spec)
    for pattern in PATTERNS:
        for pname, prhos in PROFILES.items():
            prhos = [r for r in prhos if r in cfg['rhos']]
            for half in (0, 1):
                agg = {}
                for rho in prhos:
                    for r in idx[(pattern, rho, half)]:
                        a = agg.setdefault((r['fam'], r['spec']), [0.0, 0.0, 0.0])
                        a[0] += rho * r['acc']
                        a[1] += rho * r['mean']
                        a[2] += rho
                none = agg[('S', ('fixed', INF))]
                for target in cfg['targets']:
                    floor = none[0] / none[2] - target / 100.0
                    for fam in ('S', 'L1', 'L2'):
                        ok = [(v[1] / v[2], k[1]) for k, v in agg.items() if k[0] == fam and v[0] / v[2] >= floor]
                        if ok:
                            prof_picks.append((pattern, pname, half, target, fam, min(ok, key=lambda x: x[0])[1]))
    need = set((p[0], p[1], 1 - p[2], p[6]) for p in picks)
    for pattern, pname, half, target, fam, spec in prof_picks:
        for rho in PROFILES[pname]:
            if rho in cfg['rhos']:
                need.add((pattern, rho, 1 - half, spec))
    need = sorted(need, key=str)
    print('%s: %d picks, %d distinct runs on the other half' % (wl, len(picks), len(need)), flush=True)
    res = dict(zip(need, pool.imap(_detail_task, [(wl, n[0], n[1] * sat, n[2], n[3]) for n in need], chunksize=4)))
    ctrl = {}
    for n in need:
        c = control_of(n[3], res[n])
        if c:
            ctrl[n] = c
    cres = dict(zip(ctrl, pool.imap(_detail_task, [(wl, n[0], n[1] * sat, n[2], ctrl[n]) for n in ctrl], chunksize=4)))
    path = os.path.join(OUT, 'select-%s.jsonl' % wl)
    with open(path, 'w') as f:
        for pattern, rho, half, target, metric, fam, spec in picks:
            key = (pattern, rho, 1 - half, spec)
            row = dict(wl=wl, pattern=pattern, rho=rho, train=half, test=1 - half, target=target, metric=metric, fam=fam,
                       spec=spec, runs=res[key])
            if key in ctrl:
                row['control'] = ctrl[key]
                row['control_runs'] = cres[key]
            f.write(json.dumps(row) + '\n')
    path2 = os.path.join(OUT, 'profile-%s.jsonl' % wl)
    with open(path2, 'w') as f:
        for pattern, pname, half, target, fam, spec in prof_picks:
            rhos = [r for r in PROFILES[pname] if r in cfg['rhos']]
            f.write(json.dumps(dict(wl=wl, pattern=pattern, profile=pname, rhos=rhos, train=half, test=1 - half,
                                    target=target, fam=fam, spec=spec,
                                    runs=[res[(pattern, rho, 1 - half, spec)] for rho in rhos])) + '\n')
    print('  -> %s, %s' % (path, path2), flush=True)


if __name__ == '__main__':
    os.makedirs(OUT, exist_ok=True)
    cmd = sys.argv[1]
    wls = sys.argv[2:] or ['reason', 'long3k', 'longfull']
    os.nice(10)
    with multiprocessing.Pool(int(os.environ.get('NPROC', '8'))) as pool:
        for wl in wls:
            (sweep if cmd == 'sweep' else select)(wl, pool)
