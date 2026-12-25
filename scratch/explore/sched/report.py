#!/usr/bin/env python3
"""Aggregates results/*.jsonl into markdown tables (stdout). Run: python3 -I report.py > results/tables.md

Every "change vs FCFS" is  mean over seeds(policy) / mean over seeds(FCFS) - 1  on the same
arrivals (common random numbers), with a 95% bootstrap interval over the 40 seeds.
"""
import json
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import sim

NBOOT = 1000


def load(exp):
    d = {}
    path = os.path.join(HERE, 'results', exp + '.jsonl')
    if not os.path.exists(path):
        return d
    for line in open(path):
        r = json.loads(line)
        d.setdefault((r['name'], r['rho']), {}).setdefault(r['policy'], {})[r['seed']] = r
    return d


def mean(xs):
    return sum(xs) / len(xs)


def val(sc, pol, metric):
    return mean([r[metric] for r in sc[pol].values()])


def change(sc, pol, metric, base='fcfs', base_sc=None):
    """(point, lo, hi) of percentage change of metric vs base policy, paired by seed."""
    bs = (base_sc or sc)[base]
    seeds = sorted(set(sc[pol]) & set(bs))
    x = [sc[pol][s][metric] for s in seeds]
    y = [bs[s][metric] for s in seeds]
    if any(v != v for v in x + y):
        return None
    pt = sum(x) / sum(y) - 1
    rng = random.Random(12345)
    n = len(seeds)
    bt = []
    for _ in range(NBOOT):
        idx = [rng.randrange(n) for _ in range(n)]
        bt.append(sum(x[i] for i in idx) / sum(y[i] for i in idx) - 1)
    bt.sort()
    return 100 * pt, 100 * bt[int(0.025 * NBOOT)], 100 * bt[int(0.975 * NBOOT) - 1]


def fmt(c, ci=True):
    if c is None:
        return 'n/a'
    if ci:
        return '%+.1f [%+.1f, %+.1f]' % c
    return '%+.1f' % c[0]


def table(header, rows):
    print('| ' + ' | '.join(header) + ' |')
    print('|' + '---|' * len(header))
    for r in rows:
        print('| ' + ' | '.join(str(x) for x in r) + ' |')
    print()


def rho_s(r):
    return 'overload 1.2 (1500 req)' if r == 1.2 else ('%.2f' % r)


def spearman(x, y):
    def rank(v):
        o = sorted(range(len(v)), key=lambda i: v[i])
        r = [0.0] * len(v)
        i = 0
        while i < len(o):
            j = i
            while j + 1 < len(o) and v[o[j + 1]] == v[o[i]]:
                j += 1
            for k in range(i, j + 1):
                r[o[k]] = (i + j) / 2.0
            i = j + 1
        return r
    rx, ry = rank(x), rank(y)
    mx, my = mean(rx), mean(ry)
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    den = (sum((a - mx) ** 2 for a in rx) * sum((b - my) ** 2 for b in ry)) ** 0.5
    return num / den


def data_section():
    print('## 0. Request shapes used\n')
    pl = sim.pools()
    prm = sim.Params()
    rows = []
    for k, v in pl.items():
        P = sorted(p for p, t in v)
        T = sorted(t for p, t in v)
        C = [prm.cost_ms(p, t) / 1000 for p, t in v]
        rows.append([k, len(v), '%.0f' % mean(P), '%d' % sim.pct(P, .95), '%.0f' % mean(T), '%d' % sim.pct(T, .5), '%d' % sim.pct(T, .95),
                     '%.1f' % mean(C), '%.1f' % mean([p / 1500.0 for p, t in v]), '%+.2f' % spearman([p for p, t in v], [t for p, t in v]),
                     '%+.2f' % spearman([p for p, t in v], C)])
    table(['pool', 'n', 'prompt mean', 'prompt p95', 'output mean', 'output p50', 'output p95', 'server-s per request (full batch)',
           'of which prefill s', 'Spearman(prompt, output)', 'Spearman(prompt, server-s)'], rows)
    print('"Server-s per request" = prefill at 1500 tok/s + output tokens x (36.2/12 + 0.32 + 0.619 x mean context in thousands) ms: '
          'the time one request adds to a full 12-slot batch. This is the "size" a size-based scheduler should rank by.\n')
    rows = []
    for mix in (0.1, 0.3, 0.5):
        for sp in ('short:think', 'short:nothink', 'short:think-nocap'):
            w, ta = sim.make_workload(1, 6000, None, mix, 'long:full', sp)
            C = [prm.cost_ms(p, t) for p, t in zip(w.P, w.T)]
            rows.append(['%g/%g' % (100 * mix, 100 - 100 * mix), sp, '%+.2f' % spearman(w.P, C), '%+.2f' % spearman(w.T, C)])
    table(['mix long/short', 'short pool', 'Spearman(prompt length, true server-s)', 'Spearman(output length, true server-s)'], rows)


def main_section():
    d = load('main')
    if not d:
        return
    print('## 1. Main grid: full documents + short-prompt thinking requests (cap 4096)\n')
    for mix in (0.1, 0.3, 0.5, 1.0):
        name = 'mix%g' % mix
        print('### Mix %g%% long / %g%% short\n' % (100 * mix, 100 - 100 * mix))
        rhos = sorted(r for (n, r) in d if n == name)
        rows = []
        for r in rhos:
            sc = d[(name, r)]
            rows.append([rho_s(r), '%.4f' % val(sc, 'fcfs', 'lam'), '%.1f' % val(sc, 'fcfs', 'occ'), '%.0f' % val(sc, 'fcfs', 'all_mean'),
                         '%.0f' % val(sc, 'fcfs', 'all_p50'), '%.0f' % val(sc, 'fcfs', 'all_p95'),
                         '%.0f' % val(sc, 'fcfs', 'short_mean'), '%.0f' % val(sc, 'fcfs', 'long_mean'),
                         '%.1f' % val(sc, 'fcfs', 'all_wait_mean'), '%.1f' % val(sc, 'fcfs', 'all_ttft_mean')])
        print('FCFS baseline (seconds):\n')
        table(['load', 'req/s', 'busy slots', 'mean', 'p50', 'p95', 'short mean', 'long mean', 'queue wait mean', 'TTFT mean'], rows)
        for metric, label in (('all_mean', 'mean latency'), ('all_p95', 'p95 latency')):
            pols = ['scf', 'scf-age60', 'ecost', 'segsoft4', 'seg4', 'cap8', 'oracle-cost', 'oracle-srpt']
            rows = []
            for r in rhos:
                sc = d[(name, r)]
                rows.append([rho_s(r)] + [fmt(change(sc, p, metric)) for p in pols])
            print('Change of %s vs FCFS, %% [95%% CI]:\n' % label)
            table(['load'] + pols, rows)
        # detail at the loads where anything happens
        for r in (0.8, 0.9, 0.95, 1.2):
            sc = d[(name, r)]
            pols = [p for p in sc if p != 'fcfs']
            go = change(sc, 'oracle-cost', 'all_mean')
            rows = []
            for p in pols:
                cm = change(sc, p, 'all_mean')
                cap = '%.0f%%' % (100 * cm[0] / go[0]) if go and abs(go[0]) > 1.0 else 'n/a'
                rows.append([p, fmt(cm), fmt(change(sc, p, 'all_p95')), fmt(change(sc, p, 'short_mean'), False),
                             fmt(change(sc, p, 'long_mean'), False), fmt(change(sc, p, 'long_p95'), False),
                             fmt(change(sc, p, 'all_ttft_mean'), False), fmt(change(sc, p, 'all_max'), False), cap])
            print('Detail at load %s (change vs FCFS, %%):\n' % rho_s(r))
            table(['policy', 'mean', 'p95', 'short mean', 'long mean', 'long p95', 'TTFT mean', 'worst request', 'share of oracle-cost mean gain'], rows)


def shapes_section():
    d = load('shapes')
    if not d:
        return
    print('## 2. Other short-request shapes\n')
    for sp in ('short:nothink', 'short:think-nocap'):
        for mix in (0.1, 0.3, 0.5):
            name = '%s mix%g' % (sp, mix)
            rhos = sorted(r for (n, r) in d if n == name)
            pols = ['scf', 'scf-age60', 'ecost', 'lcf', 'oracle-T', 'oracle-cost', 'oracle-srpt']
            print('### %s, mix %g%% long\n' % (sp, 100 * mix))
            rows = []
            for r in rhos:
                sc = d[(name, r)]
                rows.append([rho_s(r), '%.0f' % val(sc, 'fcfs', 'all_mean'), '%.0f' % val(sc, 'fcfs', 'all_p95')] +
                            [fmt(change(sc, p, 'all_mean')) for p in pols])
            print('Change of mean latency vs FCFS, % [95% CI]:\n')
            table(['load', 'FCFS mean s', 'FCFS p95 s'] + pols, rows)
            rows = []
            for r in rhos:
                sc = d[(name, r)]
                rows.append([rho_s(r)] + [fmt(change(sc, p, 'all_p95')) for p in pols] +
                            [fmt(change(sc, 'scf', 'short_mean'), False), fmt(change(sc, 'scf', 'long_mean'), False)])
            print('Change of p95 latency vs FCFS, % [95% CI]; last two columns: scf effect on class means:\n')
            table(['load'] + pols + ['scf: short mean', 'scf: long mean'], rows)


def sens_section():
    d = load('sens')
    if not d:
        return
    print('## 3. Sensitivity (each variant re-calibrated to the same relative load)\n')
    variants = []
    for (n, r) in d:
        v = n.split(' | ')[0]
        if v not in variants:
            variants.append(v)
    order = ['base', 'a x0.7', 'a x1.3', 'b x0.7', 'b x1.3', 'c x0.7', 'c x1.3', 'prefill rate x0.7', 'prefill rate x1.3',
             'prefill n_batch 512', 'prefill nonblocking', 'prefill none (warm cache)', 'c=0 (no context cost)', 'c=0 and no prefill',
             '8 slots', '24 slots']
    variants = [v for v in order if v in variants]
    pols = ['scf', 'scf-age60', 'ecost', 'lcf', 'oracle-T', 'oracle-cost', 'oracle-srpt']
    for mix in (0.3, 1.0):
        for metric, label in (('all_mean', 'mean'), ('all_p95', 'p95')):
            print('### Mix %g%% long, change of %s latency vs FCFS, %% [95%% CI]\n' % (100 * mix, label))
            rows = []
            for v in variants:
                for r in (0.8, 0.9, 0.95):
                    sc = d.get(('%s | mix%g' % (v, mix), r))
                    if not sc:
                        continue
                    rows.append([v, rho_s(r), '%.0f' % val(sc, 'fcfs', metric)] + [fmt(change(sc, p, metric)) for p in pols])
            table(['variant', 'load', 'FCFS s'] + pols, rows)


def compress_section():
    d = load('compress')
    if not d:
        return
    print('## 4. Compression of long documents (same questions, same arrival times)\n')
    for mix in (0.3, 0.5, 1.0):
        print('### Mix %g%% long, same absolute arrival rate (load is relative to the FULL-document server)\n' % (100 * mix))
        rows = []
        for r in (0.5, 0.7, 0.8, 0.9, 0.95):
            base = d[('long:full | mix%g | same rate' % mix, r)]
            for lp in ('long:full', 'long:embedding-0.50', 'long:embedding-b3000'):
                sc = d[('%s | mix%g | same rate' % (lp, mix), r)]
                own = val(sc, 'fcfs', 'own_rho')
                for p in ('fcfs', 'scf', 'scf-age60', 'oracle-cost'):
                    if lp == 'long:full' and p == 'fcfs':
                        cm, cp = 'baseline', 'baseline'
                    else:
                        cm = fmt(change(sc, p, 'all_mean', base_sc=base))
                        cp = fmt(change(sc, p, 'all_p95', base_sc=base))
                    rows.append([rho_s(r), lp.split(':')[1], '%.2f' % own, p, '%.0f' % val(sc, p, 'all_mean'), '%.0f' % val(sc, p, 'all_p95'),
                                 '%.0f' % val(sc, p, 'short_mean'), '%.0f' % val(sc, p, 'long_mean'), cm, cp])
        table(['load (full)', 'documents', 'own load', 'policy', 'mean s', 'p95 s', 'short mean s', 'long mean s',
               'mean vs full+FCFS %', 'p95 vs full+FCFS %'], rows)
        print('### Mix %g%% long, compressed server pushed to its own high load: what scheduling still adds\n' % (100 * mix))
        rows = []
        pols = ['scf', 'scf-age60', 'ecost', 'lcf', 'oracle-cost', 'oracle-srpt']
        for lp in ('long:embedding-0.50', 'long:embedding-b3000'):
            for r in (0.8, 0.9, 0.95):
                sc = d[('%s | mix%g | own load' % (lp, mix), r)]
                rows.append([lp.split(':')[1], rho_s(r), '%.0f' % val(sc, 'fcfs', 'all_mean')] + [fmt(change(sc, p, 'all_mean')) for p in pols] +
                            [fmt(change(sc, 'scf', 'all_p95')), fmt(change(sc, 'oracle-cost', 'all_p95'))])
        table(['documents', 'own load', 'FCFS mean s'] + ['mean: ' + p for p in pols] + ['p95: scf', 'p95: oracle-cost'], rows)


def bursty_section():
    d = load('bursty')
    if not d:
        return
    print('## 6. Bursty arrivals (2.5x the mean rate for ~10 min, 20% of the time; 0.625x otherwise)\n')
    pols = ['scf', 'scf-age60', 'scf-age240', 'ecost', 'oracle-cost', 'oracle-srpt']
    for sp in ('short:think', 'short:nothink'):
        for mix in (0.1, 0.3):
            name = '%s mix%g' % (sp, mix)
            rhos = sorted(r for (n, r) in d if n == name)
            print('### %s, mix %g%% long\n' % (sp, 100 * mix))
            rows = []
            for r in rhos:
                sc = d[(name, r)]
                rows.append(['%.2f' % r, '%.0f' % val(sc, 'fcfs', 'all_mean'), '%.0f' % val(sc, 'fcfs', 'all_p95'),
                             '%.0f' % val(sc, 'fcfs', 'all_wait_mean')] + [fmt(change(sc, p, 'all_mean')) for p in pols])
            print('Change of mean latency vs FCFS, % [95% CI]:\n')
            table(['mean load', 'FCFS mean s', 'FCFS p95 s', 'FCFS queue wait s'] + pols, rows)
            rows = []
            for r in rhos:
                sc = d[(name, r)]
                rows.append(['%.2f' % r] + [fmt(change(sc, p, 'all_p95')) for p in pols] +
                            [fmt(change(sc, 'scf', 'short_mean'), False), fmt(change(sc, 'scf', 'long_mean'), False),
                             fmt(change(sc, 'scf', 'long_p95'), False), fmt(change(sc, 'scf', 'all_max'), False)])
            print('Change of p95 latency vs FCFS, % [95% CI]; then what scf does to each class:\n')
            table(['mean load'] + pols + ['scf: short mean', 'scf: long mean', 'scf: long p95', 'scf: worst request'], rows)


def burstcomp_section():
    d = load('burstcomp')
    if not d:
        return
    print('## 7. Bursty arrivals + compression (same arrival times; load relative to the full-document server)\n')
    for mix in (0.3, 0.5):
        rows = []
        for r in (0.5, 0.7, 0.9):
            base = d[('long:full | mix%g' % mix, r)]
            for lp in ('long:full', 'long:embedding-b3000'):
                sc = d[('%s | mix%g' % (lp, mix), r)]
                for p in ('fcfs', 'scf', 'ecost', 'oracle-cost'):
                    first = lp == 'long:full' and p == 'fcfs'
                    rows.append(['%.2f' % r, lp.split(':')[1], '%.2f' % val(sc, 'fcfs', 'own_rho'), p, '%.0f' % val(sc, p, 'all_mean'),
                                 '%.0f' % val(sc, p, 'all_p95'), '%.0f' % val(sc, p, 'short_mean'), '%.0f' % val(sc, p, 'long_mean'),
                                 'baseline' if first else fmt(change(sc, p, 'all_mean', base_sc=base)),
                                 'baseline' if first else fmt(change(sc, p, 'all_p95', base_sc=base)),
                                 '-' if p == 'fcfs' else fmt(change(sc, p, 'all_mean'), False)])
        print('### Mix %g%% long\n' % (100 * mix))
        table(['mean load (full)', 'documents', 'own load', 'policy', 'mean s', 'p95 s', 'short mean s', 'long mean s',
               'mean vs full+FCFS %', 'p95 vs full+FCFS %', 'mean vs FCFS on the same documents %'], rows)


def batch_section():
    d = load('batch')
    if not d:
        return
    print('## 5. Everything queued at t=0 (1500 requests): throughput and number of steps\n')
    for mix in (0.1, 0.3, 0.5, 1.0):
        sc = d[('mix%g' % mix, float('inf'))]
        rows = []
        for p in ('fcfs', 'scf', 'lcf', 'seg2', 'seg4', 'segsoft4', 'ecost', 'oracle-T', 'oracle-cost', 'cap8', 'las'):
            rows.append([p, '%.4f' % val(sc, p, 'thr'), fmt(change(sc, p, 'thr')), fmt(change(sc, p, 'steps'), False),
                         fmt(change(sc, p, 'all_mean')), fmt(change(sc, p, 'all_p95'), False)])
        print('### Mix %g%% long\n' % (100 * mix))
        table(['policy', 'throughput req/s', 'throughput vs FCFS %', 'steps vs FCFS %', 'mean completion time vs FCFS %', 'p95 vs FCFS %'], rows)


if __name__ == '__main__':
    print('# Tables generated by report.py\n')
    data_section()
    main_section()
    shapes_section()
    sens_section()
    compress_section()
    batch_section()
    bursty_section()
    burstcomp_section()
