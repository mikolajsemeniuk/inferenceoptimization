#!/usr/bin/env python3
"""Experiment driver. Run: nice -n 19 python3 -I run.py [exp ...]   (default: all)

Writes results/<exp>.jsonl, one row per (scenario, seed, policy).
Experiments:
  main     mixes x loads, long=full documents, short=thinking (cap 4096)
  shapes   other short-request shapes (no thinking = short outputs; uncapped thinking)
  sens     +-30% on step-law coefficients, prefill models, and the "no context cost" counterfactuals
  compress full documents vs documents compressed to ~3000 tokens at the same arrival rate
  bursty   two-phase (bursty) arrivals instead of plain Poisson
  burstcomp bursty arrivals, full vs compressed documents at the same arrival rate
  batch    everything queued at t=0 (throughput / makespan)
"""
import json
import multiprocessing as mp
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import sim

SEEDS = list(range(1, 41))
N = 3000
RHOS = [0.3, 0.5, 0.7, 0.8, 0.9, 0.95]
SUBSET = ['fcfs', 'random', 'scf', 'lcf', 'scf-age15', 'scf-age60', 'scf-age240', 'seg2', 'seg4', 'segsoft2',
          'segsoft4', 'ecost', 'ecost-age4', 'classsept', 'oracle-T', 'oracle-cost', 'oracle-cost-age4',
          'oracle-srpt', 'cap8']

_SAT = {}


def sat(mix, pk, long_pool, short_pool):
    key = (mix, tuple(sorted(pk.items())), long_pool, short_pool)
    if key not in _SAT:
        _SAT[key] = sim.saturation_rate(mix, sim.Params(**pk), long_pool, short_pool)
    return _SAT[key]


def scenarios(exp):
    out = []
    if exp == 'main':
        for mix in (0.1, 0.3, 0.5, 1.0):
            ls = sat(mix, {}, 'long:full', 'short:think')
            for rho in RHOS:
                out.append(dict(exp=exp, name='mix%g' % mix, mix=mix, rho=rho, lam=ls * rho, n=N, warm=0.1))
            # finite overload: 1500 requests arriving 20% faster than the server can serve
            out.append(dict(exp=exp, name='mix%g' % mix, mix=mix, rho=1.2, lam=ls * 1.2, n=1500, warm=0.0))
    elif exp == 'shapes':
        for sp in ('short:nothink', 'short:think-nocap'):
            for mix in (0.1, 0.3, 0.5):
                ls = sat(mix, {}, 'long:full', sp)
                for rho in (0.5, 0.7, 0.8, 0.9, 0.95):
                    out.append(dict(exp=exp, name='%s mix%g' % (sp, mix), mix=mix, rho=rho, lam=ls * rho, n=N, warm=0.1,
                                    short_pool=sp))
    elif exp == 'sens':
        variants = [('base', {}),
                    ('a x0.7', dict(a=36.2 * 0.7)), ('a x1.3', dict(a=36.2 * 1.3)),
                    ('b x0.7', dict(b=0.32 * 0.7)), ('b x1.3', dict(b=0.32 * 1.3)),
                    ('c x0.7', dict(c=0.619 * 0.7)), ('c x1.3', dict(c=0.619 * 1.3)),
                    ('prefill rate x0.7', dict(rate_scale=0.7)), ('prefill rate x1.3', dict(rate_scale=1.3)),
                    ('prefill n_batch 512', dict(n_batch=512)),
                    ('prefill nonblocking', dict(prefill='nonblocking')),
                    ('prefill none (warm cache)', dict(prefill='none')),
                    ('c=0 (no context cost)', dict(c=0.0)),
                    ('c=0 and no prefill', dict(c=0.0, prefill='none')),
                    ('8 slots', dict(nslot=8)), ('24 slots', dict(nslot=24))]
        for vname, pk in variants:
            for mix in (0.3, 1.0):
                ls = sat(mix, pk, 'long:full', 'short:think')
                for rho in (0.8, 0.9, 0.95):
                    out.append(dict(exp=exp, name='%s | mix%g' % (vname, mix), variant=vname, mix=mix, rho=rho, lam=ls * rho,
                                    n=N, warm=0.1, params=pk, policies=SUBSET))
    elif exp == 'compress':
        for mix in (0.3, 0.5, 1.0):
            ls_full = sat(mix, {}, 'long:full', 'short:think')
            for lp, delay in (('long:full', 0.0), ('long:embedding-0.50', 1560.0), ('long:embedding-b3000', 1560.0)):
                ls_own = sat(mix, {}, lp, 'short:think')
                # same absolute arrival rate as the full-document system at load rho
                for rho in (0.5, 0.7, 0.8, 0.9, 0.95):
                    out.append(dict(exp=exp, name='%s | mix%g | same rate' % (lp, mix), mix=mix, rho=rho, lam=ls_full * rho,
                                    n=N, warm=0.1, long_pool=lp, long_delay=delay, policies=SUBSET, basis='full',
                                    own_rho=ls_full * rho / ls_own))
                if lp != 'long:full':
                    # load relative to the compressed system's own capacity
                    for rho in (0.8, 0.9, 0.95):
                        out.append(dict(exp=exp, name='%s | mix%g | own load' % (lp, mix), mix=mix, rho=rho, lam=ls_own * rho,
                                        n=N, warm=0.1, long_pool=lp, long_delay=delay, policies=SUBSET, basis='own',
                                        own_rho=rho))
    elif exp == 'bursty':
        # two-phase Poisson: 2.5x the mean rate for ~10 min (20% of the time), 0.625x for ~40 min
        b = (2.5, 0.625, 600.0, 2400.0)
        for sp in ('short:think', 'short:nothink'):
            for mix in (0.1, 0.3):
                ls = sat(mix, {}, 'long:full', sp)
                for rho in (0.4, 0.5, 0.6, 0.7, 0.8, 0.9):
                    out.append(dict(exp=exp, name='%s mix%g' % (sp, mix), mix=mix, rho=rho, lam=ls * rho, n=N, warm=0.1,
                                    short_pool=sp, burst=b, policies=SUBSET))
    elif exp == 'burstcomp':
        # bursty arrivals + compression, same absolute arrival rate as the full-document server
        b = (2.5, 0.625, 600.0, 2400.0)
        for mix in (0.3, 0.5):
            ls_full = sat(mix, {}, 'long:full', 'short:think')
            for lp, delay in (('long:full', 0.0), ('long:embedding-b3000', 1560.0)):
                ls_own = sat(mix, {}, lp, 'short:think')
                for rho in (0.5, 0.7, 0.9):
                    out.append(dict(exp=exp, name='%s | mix%g' % (lp, mix), mix=mix, rho=rho, lam=ls_full * rho, n=N, warm=0.1,
                                    long_pool=lp, long_delay=delay, burst=b, policies=SUBSET, own_rho=ls_full * rho / ls_own))
    elif exp == 'batch':
        for mix in (0.1, 0.3, 0.5, 1.0):
            out.append(dict(exp=exp, name='mix%g' % mix, mix=mix, rho=float('inf'), lam=None, n=1500, warm=0.0))
    return out


def work(args):
    sc, seed = args
    prm = sim.Params(**sc.get('params', {}))
    w, ta = sim.make_workload(seed, sc['n'], sc['lam'], sc['mix'], sc.get('long_pool', 'long:full'),
                              sc.get('short_pool', 'short:think'), sc.get('long_delay', 0.0), sc.get('burst'))
    pols = sim.build_policies(w, prm, seed, sc.get('policies'))
    rows = []
    for name, pol in pols.items():
        r = sim.simulate(w, pol, prm)
        m = sim.metrics(w, ta, r, sc['warm'])
        m.update(name=sc['name'], mix=sc['mix'], rho=sc['rho'], seed=seed, policy=name)
        for k in ('variant', 'basis', 'own_rho', 'long_pool', 'short_pool'):
            if k in sc:
                m[k] = sc[k]
        m['lam'] = sc['lam']
        rows.append(m)
    return rows


def main():
    exps = sys.argv[1:] or ['main', 'shapes', 'sens', 'compress', 'bursty', 'burstcomp', 'batch']
    os.makedirs(os.path.join(HERE, 'results'), exist_ok=True)
    sim.pools()
    for exp in exps:
        t0 = time.time()
        scs = scenarios(exp)
        tasks = [(sc, s) for sc in scs for s in SEEDS]
        tasks.sort(key=lambda x: -x[0]['rho'] if x[0]['rho'] != float('inf') else -9)
        with mp.Pool(12) as pool, open(os.path.join(HERE, 'results', exp + '.jsonl'), 'w') as fh:
            nrow = 0
            for rows in pool.imap_unordered(work, tasks, chunksize=4):
                for r in rows:
                    fh.write(json.dumps(r) + '\n')
                    nrow += 1
        print('%s: %d scenarios x %d seeds, %d rows, %.0f s' % (exp, len(scs), len(SEEDS), nrow, time.time() - t0), flush=True)


if __name__ == '__main__':
    main()
