#!/usr/bin/env python3
"""Compact tables used in findings.md. Run: python3 -I curated.py > results/curated.md
(full tables: report.py -> results/tables.md)"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from report import load, val, change, fmt, table, rho_s


def f0(c):
    return 'n/a' if c is None else '%+.1f' % c[0]


def c1():
    d = load('main')
    print('### C1. Poisson arrivals, full documents + thinking short requests: change vs FCFS, % [95% CI]\n')
    rows = []
    for mix in (0.1, 0.3, 0.5, 1.0):
        for r in (0.5, 0.7, 0.8, 0.9, 0.95, 1.2):
            sc = d[('mix%g' % mix, r)]
            w = val(sc, 'fcfs', 'all_wait_mean') / val(sc, 'fcfs', 'all_mean')
            go = change(sc, 'oracle-cost', 'all_mean')
            gs = change(sc, 'scf', 'all_mean')
            ge = change(sc, 'ecost', 'all_mean')
            cap = '%.0f%% / %.0f%%' % (100 * gs[0] / go[0], 100 * ge[0] / go[0]) if abs(go[0]) >= 2 else 'n/a'
            rows.append(['%g/%g' % (100 * mix, 100 - 100 * mix), rho_s(r), '%.1f' % val(sc, 'fcfs', 'occ'), '%.0f' % val(sc, 'fcfs', 'all_mean'),
                         '%.0f%%' % (100 * w), fmt(gs), fmt(change(sc, 'scf', 'all_p95')), fmt(go), fmt(change(sc, 'oracle-cost', 'all_p95')), cap])
    table(['mix long/short', 'load', 'busy slots (FCFS)', 'FCFS mean s', 'queue wait share', 'scf: mean', 'scf: p95',
           'oracle-cost: mean', 'oracle-cost: p95', 'share of oracle gain (scf / ecost)'], rows)


def c2():
    d = load('main')
    pols = ['scf', 'scf-age240', 'scf-age60', 'segsoft1', 'seg2', 'ecost', 'classsept', 'lcf', 'random', 'oracle-T', 'oracle-cost',
            'oracle-srpt', 'las']
    for mix in (0.3,):
        print('### C2. Who pays, mix %g/%g (change vs FCFS, %%)\n' % (100 * mix, 100 - 100 * mix))
        rows = []
        for r in (0.8, 0.9, 0.95, 1.2):
            sc = d[('mix%g' % mix, r)]
            for p in pols:
                rows.append([rho_s(r), p, fmt(change(sc, p, 'all_mean')), fmt(change(sc, p, 'all_p95')), f0(change(sc, p, 'short_mean')),
                             f0(change(sc, p, 'long_mean')), f0(change(sc, p, 'long_p95')), f0(change(sc, p, 'all_ttft_mean')),
                             f0(change(sc, p, 'all_max'))])
        table(['load', 'policy', 'mean', 'p95', 'short mean', 'long mean', 'long p95', 'TTFT mean', 'worst request'], rows)
    print('### C2b. Long-class slowdown under scf (long-class latency, scf / FCFS)\n')
    rows = []
    for mix in (0.1, 0.3, 0.5):
        for r in (0.8, 0.9, 0.95, 1.2):
            sc = d[('mix%g' % mix, r)]
            rows.append(['%g/%g' % (100 * mix, 100 - 100 * mix), rho_s(r), '%.0f -> %.0f' % (val(sc, 'fcfs', 'long_mean'), val(sc, 'scf', 'long_mean')),
                         '%.2fx' % (val(sc, 'scf', 'long_mean') / val(sc, 'fcfs', 'long_mean')),
                         '%.2fx' % (val(sc, 'scf', 'long_p95') / val(sc, 'fcfs', 'long_p95')),
                         '%.0f -> %.0f' % (val(sc, 'fcfs', 'short_mean'), val(sc, 'scf', 'short_mean')),
                         '%.2fx' % (val(sc, 'scf', 'short_mean') / val(sc, 'fcfs', 'short_mean'))])
    table(['mix', 'load', 'long mean s (FCFS -> scf)', 'long mean', 'long p95', 'short mean s (FCFS -> scf)', 'short mean'], rows)


def c3():
    d = load('sens')
    order = ['base', 'a x0.7', 'a x1.3', 'b x0.7', 'b x1.3', 'c x0.7', 'c x1.3', 'prefill rate x0.7', 'prefill rate x1.3',
             'prefill n_batch 512', '8 slots', '24 slots', 'prefill nonblocking', 'prefill none (warm cache)', 'c=0 (no context cost)',
             'c=0 and no prefill']
    for mix in (0.3, 1.0):
        print('### C3. Sensitivity, mix %g/%g: change of mean latency vs FCFS, %%\n' % (100 * mix, 100 - 100 * mix))
        rows = []
        for v in order:
            row = [v]
            for p in ('scf', 'ecost', 'lcf', 'oracle-cost'):
                for r in (0.8, 0.9, 0.95):
                    sc = d[('%s | mix%g' % (v, mix), r)]
                    row.append(fmt(change(sc, p, 'all_mean')) if (p == 'scf' and r == 0.9) else f0(change(sc, p, 'all_mean')))
            sc = d[('%s | mix%g' % (v, mix), 0.9)]
            row.append(f0(change(sc, 'scf', 'all_p95')))
            rows.append(row)
        table(['variant'] + ['%s @%s' % (p, r) for p in ('scf', 'ecost', 'lcf', 'oracle-cost') for r in ('0.80', '0.90', '0.95')] + ['scf p95 @0.90'], rows)


def c4():
    d = load('shapes')
    print('### C4. Other short-request shapes (Poisson): change vs FCFS, %\n')
    rows = []
    for sp in ('short:nothink', 'short:think-nocap'):
        for mix in (0.1, 0.3, 0.5):
            for r in (0.5, 0.7, 0.8, 0.9, 0.95):
                sc = d[('%s mix%g' % (sp, mix), r)]
                go = change(sc, 'oracle-cost', 'all_mean')
                gs = change(sc, 'scf', 'all_mean')
                rows.append([sp.split(':')[1], '%g/%g' % (100 * mix, 100 - 100 * mix), rho_s(r), '%.0f' % val(sc, 'fcfs', 'all_mean'), fmt(gs),
                             fmt(change(sc, 'scf', 'all_p95')), f0(change(sc, 'scf', 'short_mean')), f0(change(sc, 'scf', 'long_mean')),
                             f0(change(sc, 'scf', 'long_p95')), fmt(go), f0(change(sc, 'lcf', 'all_mean')),
                             '%.0f%%' % (100 * gs[0] / go[0]) if abs(go[0]) >= 2 else 'n/a'])
    table(['short requests', 'mix', 'load', 'FCFS mean s', 'scf: mean', 'scf: p95', 'scf: short mean', 'scf: long mean', 'scf: long p95',
           'oracle-cost: mean', 'lcf: mean', 'scf share of oracle'], rows)


def c5():
    d = load('compress')
    print('### C5. Compression vs scheduling at the same arrival rate (Poisson): mean / p95 latency, change vs full documents + FCFS, %\n')
    rows = []
    for mix in (0.3, 0.5, 1.0):
        for r in (0.7, 0.8, 0.9, 0.95):
            base = d[('long:full | mix%g | same rate' % mix, r)]
            row = ['%g/%g' % (100 * mix, 100 - 100 * mix), rho_s(r), '%.0f / %.0f' % (val(base, 'fcfs', 'all_mean'), val(base, 'fcfs', 'all_p95'))]
            for lp, p in (('long:full', 'scf'), ('long:full', 'oracle-cost'), ('long:embedding-0.50', 'fcfs'), ('long:embedding-b3000', 'fcfs'),
                          ('long:embedding-b3000', 'scf'), ('long:embedding-b3000', 'ecost'), ('long:embedding-b3000', 'oracle-cost')):
                sc = d[('%s | mix%g | same rate' % (lp, mix), r)]
                row.append('%s / %s' % (f0(change(sc, p, 'all_mean', base_sc=base)), f0(change(sc, p, 'all_p95', base_sc=base))))
            sc = d[('long:embedding-b3000 | mix%g | same rate' % mix, r)]
            row.append('%.2f' % val(sc, 'fcfs', 'own_rho'))
            rows.append(row)
    table(['mix', 'load (full)', 'full+FCFS mean / p95 s', 'full + scf', 'full + oracle-cost', '50% + FCFS', '3000 tok + FCFS', '3000 tok + scf',
           '3000 tok + ecost', '3000 tok + oracle-cost', 'load of the 3000-tok server'], rows)
    print('### C5b. Compressed server (3000 tokens) pushed to its own load: change of mean latency vs its own FCFS, %\n')
    rows = []
    for mix in (0.3, 0.5, 1.0):
        for r in (0.8, 0.9, 0.95):
            sc = d[('long:embedding-b3000 | mix%g | own load' % mix, r)]
            rows.append(['%g/%g' % (100 * mix, 100 - 100 * mix), rho_s(r), '%.0f' % val(sc, 'fcfs', 'all_mean')] +
                        [fmt(change(sc, p, 'all_mean')) for p in ('scf', 'lcf', 'ecost', 'oracle-T', 'oracle-cost')] +
                        [f0(change(sc, 'ecost', 'all_p95')), f0(change(sc, 'oracle-cost', 'all_p95'))])
    table(['mix', 'own load', 'FCFS mean s', 'scf', 'lcf', 'ecost', 'oracle-T', 'oracle-cost', 'ecost p95', 'oracle-cost p95'], rows)


def c6():
    d = load('bursty')
    print('### C6. Bursty arrivals (2.5x mean rate for ~10 min, 20% of the time): change vs FCFS, %\n')
    rows = []
    for sp in ('short:think', 'short:nothink'):
        for mix in (0.1, 0.3):
            for r in (0.4, 0.5, 0.6, 0.7, 0.8, 0.9):
                sc = d[('%s mix%g' % (sp, mix), r)]
                w = val(sc, 'fcfs', 'all_wait_mean') / val(sc, 'fcfs', 'all_mean')
                rows.append([sp.split(':')[1], '%g/%g' % (100 * mix, 100 - 100 * mix), '%.2f' % r, '%.0f' % val(sc, 'fcfs', 'all_mean'), '%.0f%%' % (100 * w),
                             fmt(change(sc, 'scf', 'all_mean')), fmt(change(sc, 'scf', 'all_p95')), f0(change(sc, 'scf', 'short_mean')),
                             f0(change(sc, 'scf', 'long_mean')), f0(change(sc, 'scf', 'long_p95')), f0(change(sc, 'scf-age240', 'all_mean')),
                             fmt(change(sc, 'oracle-cost', 'all_mean')), f0(change(sc, 'oracle-cost', 'all_p95'))])
    table(['short requests', 'mix', 'mean load', 'FCFS mean s', 'queue wait share', 'scf: mean', 'scf: p95', 'scf: short mean', 'scf: long mean',
           'scf: long p95', 'scf-age240: mean', 'oracle-cost: mean', 'oracle-cost: p95'], rows)
    d = load('burstcomp')
    print('### C6b. Bursty arrivals + compression to 3000 tokens, same arrival times: mean / p95, change vs full documents + FCFS, %\n')
    rows = []
    for mix in (0.3, 0.5):
        for r in (0.5, 0.7, 0.9):
            base = d[('long:full | mix%g' % mix, r)]
            row = ['%g/%g' % (100 * mix, 100 - 100 * mix), '%.2f' % r, '%.0f / %.0f' % (val(base, 'fcfs', 'all_mean'), val(base, 'fcfs', 'all_p95'))]
            for lp, p in (('long:full', 'scf'), ('long:full', 'oracle-cost'), ('long:embedding-b3000', 'fcfs'), ('long:embedding-b3000', 'scf'),
                          ('long:embedding-b3000', 'ecost'), ('long:embedding-b3000', 'oracle-cost')):
                sc = d[('%s | mix%g' % (lp, mix), r)]
                row.append('%s / %s' % (f0(change(sc, p, 'all_mean', base_sc=base)), f0(change(sc, p, 'all_p95', base_sc=base))))
            rows.append(row)
    table(['mix', 'mean load (full)', 'full+FCFS mean / p95 s', 'full + scf', 'full + oracle-cost', '3000 tok + FCFS', '3000 tok + scf',
           '3000 tok + ecost', '3000 tok + oracle-cost'], rows)


def c7():
    d = load('batch')
    print('### C7. All 1500 requests queued at t=0: throughput (req/s) and steps, change vs FCFS, %\n')
    rows = []
    for mix in (0.1, 0.3, 0.5, 1.0):
        sc = d[('mix%g' % mix, float('inf'))]
        row = ['%g/%g' % (100 * mix, 100 - 100 * mix), '%.4f' % val(sc, 'fcfs', 'thr')]
        for p in ('scf', 'lcf', 'ecost', 'oracle-cost', 'seg2', 'cap8'):
            row.append('%s / %s' % (f0(change(sc, p, 'thr')), f0(change(sc, p, 'steps'))))
        rows.append(row)
    table(['mix', 'FCFS req/s'] + ['%s thr / steps' % p for p in ('scf', 'lcf', 'ecost', 'oracle-cost', 'seg2', 'cap8')], rows)


if __name__ == '__main__':
    c1(); c2(); c3(); c4(); c5(); c6(); c7()
