#!/usr/bin/env python3
"""Checks of the simulator. Run: python3 -I test_sim.py

1. closed-form stepping == per-step brute force (same completion times);
2. the identity: decode time = a*steps + b*tokens + c*sum_i T_i*meanctx_i, and the
   context term does not depend on the schedule (no-prefill world);
3. closed-loop replay of the recorded LongBench runs (12 workers) vs recorded wall time.
"""
import glob
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sim


def brute(w, prm):
    """FCFS, per-step loop, interleaved or none prefill. Returns t_done list."""
    arr, P, T = w.arr, w.P, w.T
    N = w.n
    pre = [0] * N if prm.prefill == 'none' else list(P)
    gen = [0] * N
    td = [0.0] * N
    active, queue = [], []
    t, nxt, done = 0.0, 0, 0
    c = prm.c / 1000.0
    while done < N:
        while nxt < N and arr[nxt] <= t:
            queue.append(nxt)
            nxt += 1
        while queue and len(active) < prm.nslot:
            active.append(queue.pop(0))
        if not active:
            t = arr[nxt]
            continue
        pr = [i for i in active if pre[i] > 0]
        if pr:
            gens = [i for i in active if pre[i] == 0]
            budget = prm.n_batch
            for i in pr:
                take = min(pre[i], budget)
                pre[i] -= take
                budget -= take
                if pre[i] == 0:
                    gens.append(i)
                if budget == 0:
                    break
            t += (prm.n_batch - budget) / prm.rate[len(active)] * 1000.0
        else:
            gens = active
            k = len(gens)
            t += prm.a + prm.b * k + c * sum(P[i] + gen[i] for i in gens)
        for i in gens:
            gen[i] += 1
            if gen[i] >= T[i]:
                td[i] = t
                done += 1
        active = [i for i in active if gen[i] < T[i]]
    return td


def test_closed_form():
    for mode in ('interleaved', 'none'):
        prm = sim.Params(prefill=mode)
        for lam in (0.02, 0.08, None):
            w, ta = sim.make_workload(5, 300, lam, 0.3)
            r = sim.simulate(w, sim.Policy('fcfs', key=w.arr), prm)
            bd = brute(w, prm)
            err = max(abs(x - y) for x, y in zip(r['t_done'], bd))
            print('closed form vs brute force  prefill=%-11s lam=%-5s max |diff| = %.6f ms over %d requests' % (mode, lam, err, w.n))
            assert err < 1e-3, err


def test_identity():
    prm = sim.Params(prefill='none')
    print('\nidentity (no prefill, 1500 requests at t=0, mix 30/70):')
    print('%-14s %12s %9s %14s %14s %9s' % ('policy', 'decode_s', 'steps', 'ctx_term_s', 'a*steps_s', 'resid_ms'))
    w, ta = sim.make_workload(7, 1500, None, 0.3)
    pols = sim.build_policies(w, prm, 7)
    ref = None
    for name in ('fcfs', 'scf', 'lcf', 'seg2', 'oracle-cost', 'oracle-srpt', 'las'):
        r = sim.simulate(w, pols[name], prm)
        ctx_req = sum(w.T[i] * (w.P[i] + (w.T[i] - 1) / 2.0) for i in range(w.n))
        assert abs(r['ctx_decode'] - ctx_req) < 1e-6 * ctx_req, (r['ctx_decode'], ctx_req)
        pred = prm.a * r['steps'] + prm.b * r['tok_decode'] + prm.c * ctx_req / 1000.0
        print('%-14s %12.1f %9d %14.1f %14.1f %9.3f' % (name, r['t_decode'] / 1000, r['steps'], prm.c * ctx_req / 1e6,
                                                     prm.a * r['steps'] / 1000, r['t_decode'] - pred))
        assert abs(r['t_decode'] - pred) < 1e-6 * pred
        assert r['tok_decode'] == sum(w.T)
    print('context term identical for all schedules; only a*steps differs.')


def test_replay():
    """Closed loop with 12 workers == all requests queued at t=0 under FCFS."""
    print('\nreplay of recorded 12-worker runs (wall seconds, recorded vs simulated):')
    print('%-18s %-20s %9s %9s %9s %9s | %8s %8s | %8s %8s' % ('tag', 'task', 'recorded', 'interl.', 'nonblock', 'none', 'lat rec', 'lat sim', 'ttft rec', 'ttft sim'))
    tot = {}
    for tag in ('full', 'embedding-0.50', 'embedding-b3000', 'embedding-0.25', 'embedding-0.10'):
        for f in sorted(glob.glob(os.path.join(sim.ROOT, 'explore/reread/%s/think/longbench-*.jsonl' % tag))):
            if f.endswith('summary.json'):
                continue
            rows = [json.loads(l) for l in open(f)]
            summ = json.load(open(f.replace('.jsonl', '.summary.json')))
            P = [r['prompt_tokens'] for r in rows]
            T = [max(1, r['completion_tokens']) for r in rows]
            w = sim.Workload([0.0] * len(P), P, T)
            out = {}
            for mode in ('interleaved', 'nonblocking', 'none'):
                prm = sim.Params(prefill=mode)
                r = sim.simulate(w, sim.Policy('fcfs', key=list(range(len(P)))), prm)
                out[mode] = r
            r = out['interleaved']
            lat = sum(r['t_done'][i] - r['t_adm'][i] for i in range(len(P))) / len(P) / 1000
            ttft = sum(r['t_first'][i] - r['t_adm'][i] for i in range(len(P))) / len(P) / 1000
            rec_lat = sum(x['latency_s'] for x in rows) / len(rows)
            rec_ttft = sum(x['ttft_s'] for x in rows) / len(rows)
            print('%-18s %-20s %9.0f %9.0f %9.0f %9.0f | %8.1f %8.1f | %8.1f %8.1f' % (
                tag, summ['task'], summ['wall_s'], out['interleaved']['makespan'] / 1000, out['nonblocking']['makespan'] / 1000,
                out['none']['makespan'] / 1000, rec_lat, lat, rec_ttft, ttft))
            for kk, v in (('rec', summ['wall_s']), ('int', out['interleaved']['makespan'] / 1000), ('nb', out['nonblocking']['makespan'] / 1000)):
                tot[(tag, kk)] = tot.get((tag, kk), 0) + v
    print()
    for tag in ('full', 'embedding-0.50', 'embedding-b3000', 'embedding-0.25', 'embedding-0.10'):
        print('%-18s total recorded %6.0f s, simulated interleaved %6.0f s (%+.0f%%), nonblocking %6.0f s (%+.0f%%)' % (
            tag, tot[(tag, 'rec')], tot[(tag, 'int')], 100 * (tot[(tag, 'int')] / tot[(tag, 'rec')] - 1),
            tot[(tag, 'nb')], 100 * (tot[(tag, 'nb')] / tot[(tag, 'rec')] - 1)))


if __name__ == '__main__':
    test_closed_form()
    test_identity()
    test_replay()
