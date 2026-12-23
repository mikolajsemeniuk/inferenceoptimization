"""Kill-test 3: configuration law. (A) does the weight-quantization speedup shrink with slots x context depth as the step law says
(per-precision fits and binned observed ratios on recorded runs)? (B) how many slots are useful for no-think / early-exit / full-thinking traffic
(k_half = a / (b + c*depth)), closed-batch simulation on recorded requests; (C) open system: latency versus the slot limit NP.
Nothing is imported from cross/. Results beyond 16 slots are extrapolation (the law is 9-21% off at 40 slots)."""
import sys, os; HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from common import *
from speedfit import collect, solve
from policy import plan
import random
def partA():
    print('== A. step-law fit per weight precision (y = a + b*streams + c*batch context), thinking + no-think runs of gsm8k/math500/mmlu/mmlupro')
    sets = {'Q8_0': collect(lambda n: n.startswith('baseline/Q8_0/'))}
    for q in ['Q6_K', 'Q4_K_M', 'Q3_K_M', 'Q2_K']: sets[q] = collect(lambda n: n.startswith('quantization/' + q + '/'))
    W = {}
    for q, D in sets.items():
        Ws = sorted(set(d[6] for d in D)); w = solve([[1.0, d[2], d[3]] for d in D], [d[1] for d in D])
        w2 = solve([[1.0, d[3]] for d in D], [d[1] - B * d[2] for d in D]); W[q] = (w2[0], B, w2[1])
        print(f'  {q:7} n={len(D):5} slots {Ws}  free fit: a={1000*w[0]:5.1f} ms b={1000*w[1]:5.2f} c={1e6*w[2]:5.2f} ms/1k ctx | b fixed 0.87: a={1000*w2[0]:5.1f} ms c={1e6*w2[1]:5.2f}')
    print('  observed seconds per token by batch context held (all active slots), Q8_0 vs Q4_K_M; "predicted" = ratio of the two fits (b fixed):')
    print(f'  {"batch ctx tokens":>18} {"Q8 n":>6} {"Q8 ms":>7} {"Q4 n":>6} {"Q4 ms":>7} {"observed x":>10} {"predicted x":>11}')
    for lo, hi in [(0, 4000), (4000, 8000), (8000, 16000), (16000, 32000), (32000, 64000), (64000, 200000)]:
        a8 = [d for d in sets['Q8_0'] if lo <= d[3] < hi]; a4 = [d for d in sets['Q4_K_M'] if lo <= d[3] < hi]
        if len(a8) < 15 or len(a4) < 15: continue
        m8 = mean([d[1] for d in a8]); m4 = mean([d[1] for d in a4]); k = mean([d[2] for d in a4]); ctx = mean([d[3] for d in a4])
        pr = (W['Q8_0'][0] + B * k + W['Q8_0'][2] * ctx) / (W['Q4_K_M'][0] + B * k + W['Q4_K_M'][2] * ctx)
        print(f'  {lo:>8}-{hi:<9} {len(a8):6} {1000*m8:7.1f} {len(a4):6} {1000*m4:7.1f} {m8/m4:10.2f} {pr:11.2f}')
    # paired by question: same question id in the Q8 and Q4 thinking runs
    by8 = {}; by4 = {}
    for d in sets['Q8_0']:
        if '/think/' in d[0]: by8[(d[0].split('/')[-1], d[7])] = d
    for d in sets['Q4_K_M']:
        if '/think/' in d[0]: by4[(d[0].split('/')[-1], d[7])] = d
    pairs = [(by8[k], by4[k]) for k in by8 if k in by4]
    print(f'  paired by question (thinking runs, n={len(pairs)}): speedup of Q4_K_M by the request\'s own mean context depth')
    for lo, hi in [(0, 500), (500, 1000), (1000, 2000), (2000, 4000), (4000, 99999)]:
        ps = [(a, b) for a, b in pairs if lo <= a[4] < hi]
        if len(ps) < 8: continue
        r = sorted(a[1] / b[1] for a, b in ps); k8 = mean([a[2] for a, b in ps]); k4 = mean([b[2] for a, b in ps])
        print(f'    own depth {lo:>5}-{hi:<6} n={len(ps):4}  median speedup {r[len(r)//2]:.2f}  mean {mean(r):.2f}   (active streams Q8 {k8:.1f}, Q4 {k4:.1f}; batch ctx Q8 {mean([a[3] for a,b in ps]):.0f}, Q4 {mean([b[3] for a,b in ps]):.0f})')
    a8, _, c8 = W['Q8_0']; a4, _, c4 = W['Q4_K_M']
    print('  predicted Q4_K_M speedup over Q8_0 from the two fits (rows: busy slots, columns: context tokens per slot; rows k>16 are extrapolation):')
    cols = [200, 1000, 2000, 4000, 8000]
    print('  ' + ' ' * 8 + ''.join(f'{c:>8}' for c in cols))
    for k in [1, 4, 12, 16, 32]:
        print(f'  k={k:<5} ' + ''.join(f'{(a8 + B*k + c8*k*c)/(a4 + B*k + c4*k*c):8.2f}' for c in cols))
def closed(reqs, k):
    """closed batch of stream pieces (start depth, tokens), k slots, FIFO; returns (wall, tokens, share of time reading KV)"""
    t = 0.0; kv = 0.0; act = []; i = 0; n = len(reqs)
    while i < n or act:
        while i < n and len(act) < k: act.append([reqs[i][1], reqs[i][0]]); i += 1
        m = min(x[0] for x in act); kk = len(act); D = sum(x[1] for x in act)
        kvs = C * (D * m + kk * m * (m - 1) / 2); t += m * (A + B * kk) + kvs; kv += kvs
        for x in act: x[0] -= m; x[1] += m
        act = [x for x in act if x[0] > 0]
    return t, sum(g for _, g in reqs), kv / t
def partB():
    print('\n== B. useful slot count by traffic type (closed batch of recorded requests, Q8_0 law; columns beyond 16 slots are EXTRAPOLATION)')
    for t in ['gsmsym', 'mmlupro']:
        U = usable(load(t)); ids = sorted(U); ks = [1, 2, 4, 8, 12, 16, 24, 32, 48]
        print(f'  {t}: requests/s by slot count')
        print('  ' + f'{"traffic":28}' + ''.join(f'{k:>7}' for k in ks) + '   mean depth  k_half=a/(b+c*depth)  asymptote req/s   KV share of step time at 12')
        for nm, rule in [('no-think', ('nothink',)), ('early exit (2 agree)', ('ee', 2, CUTS)), ('early exit, 20-token probes', ('ee', 2, CUTS, 20)), ('full thinking', ('full', True))]:
            reqs = []
            for i in ids:
                for kd, d, n in plan(U[i], rule)[0]:
                    if n > 0: reqs.append((d, n))
            rnd = random.Random(0); rr = reqs[:]; rnd.shuffle(rr); row = []; kv12 = 0
            for k in ks:
                wall, tok, kvs = closed(rr, k); row.append(len(ids) / wall)
                if k == 12: kv12 = kvs
            tokens = sum(n for _, n in reqs); depth = sum(n * (d + n / 2) for d, n in reqs) / tokens
            print('  ' + f'{nm:28}' + ''.join(f'{x:7.3f}' for x in row) + f'   {depth:8.0f}  {A / (B + C * depth):8.1f}             {len(ids) / (tokens * (B + C * depth)):.3f}             {100*kv12:.0f}%')
        print()
def partC():
    print('== C. open system (Poisson arrivals): mean / p95 latency in seconds versus the slot limit NP (NP > 16 is extrapolation)')
    from kt1_probes import sim
    for t, rates in [('gsmsym', [0.05, 0.15, 0.25]), ('mmlupro', [0.03, 0.09, 0.14])]:
        U = usable(load(t))
        for arm, f in [('ee2-inslot', 1.0), ('full', 0.4)]:
            print(f'  {t} {arm}')
            print('  ' + f'{"rate":>6}' + ''.join(f'{"NP=" + str(k):>15}' for k in [4, 8, 12, 16, 24, 32]))
            for rate in rates:
                row = []
                for NP in [4, 8, 12, 16, 24, 32]:
                    rs = [sim(U, arm, rate * f, NP, n=2000, seed=s, warm=200) for s in range(2)]
                    row.append(f'{mean([r["lat"] for r in rs]):6.0f}/{mean([r["p95"] for r in rs]):<6.0f}')
                print('  ' + f'{rate * f:6.3f}' + ''.join(f'{x:>15}' for x in row))
if __name__ == '__main__':
    partA(); partB(); partC()
