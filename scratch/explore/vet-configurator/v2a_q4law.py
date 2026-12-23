"""Step law per weight precision. The quantization runs exist only at 16 slots (no-think) and 12 slots (thinking), so the
fixed part a and the per-stream part b cannot be separated: b is held at the Q8_0 value and (a, c) are fitted; a second
variant also holds c at the Q8_0 value. Check: simulated vs recorded wall of the same runs, recorded speed ratio vs Q8_0.
Run: python3 -I v2a_q4law.py   (writes laws.json)"""
import sys, os, json
HERE = os.path.dirname(os.path.abspath(__file__)); CROSS = os.path.join(HERE, '..', 'cross'); sys.path.insert(0, CROSS); sys.path.insert(0, HERE)
import lib, vsim
from s5a_speed import runs, timeline
m = lib.mean
def feats(pred):
    out = {}
    for s, rows, jp in runs():
        name = os.path.relpath(jp, lib.ROOT).replace('.jsonl', '')
        if not pred(name) or 'cnndm' in name or 'longbench' in name: continue
        W = s['workers']; iv = timeline(rows, W)
        G = [(e - r.get('predict_s', 0), e, r['prompt_tokens'], r['completion_tokens']) for r, (st, e) in zip(rows, iv)]
        data = []
        for i, (g0, g1, pt, n) in enumerate(G):
            if n < 50 or g1 <= g0: continue
            K = 12; conc = 0.0; ctx = 0.0
            for q in range(K):
                t = g0 + (g1 - g0) * (q + 0.5) / K
                for (h0, h1, p2, n2) in G:
                    if h0 <= t < h1: conc += 1; ctx += p2 + n2 * (t - h0) / (h1 - h0)
            data.append(((g1 - g0) / n, conc / K, ctx / K))
        out[name] = dict(W=W, wall=s['wall_s'], reqs=[(r['prompt_tokens'], r['completion_tokens']) for r in rows], data=data,
                         tps={r['id']: r['tokens_per_s'] for r in rows if r.get('tokens_per_s')})
    return out
B8, C8 = vsim.B, vsim.C
laws = {'Q8_0': {'a': vsim.A, 'b': vsim.B, 'c': vsim.C}}
Q8 = feats(lambda n: n.startswith('baseline/Q8_0/'))
print('weights   n_req  | b fixed 0.87: a (ms)   c (ms/1000) | b, c fixed: a (ms) | wall error of the same runs (mean abs, signed) | median per-stream speed vs Q8_0 (same questions): no-think / thinking')
for q, gb in [('Q6_K', 6.7), ('Q4_K_M', 5.0), ('Q3_K_M', 4.1), ('Q2_K', 3.3)]:
    R = feats(lambda n: n.startswith('quantization/%s/' % q))
    D = [d for r in R.values() for d in r['data']]
    # y - b*conc = a + c*ctx
    y = [d[0] - B8 * d[1] for d in D]; x = [d[2] for d in D]; mx, my = m(x), m(y)
    c = sum((u - mx) * (v - my) for u, v in zip(x, y)) / sum((u - mx) ** 2 for u in x); a = my - c * mx
    a2 = m([d[0] - B8 * d[1] - C8 * d[2] for d in D])
    laws[q] = {'a': a, 'b': B8, 'c': c, 'a_cfixed': a2}
    errs = []
    for n, r in R.items():
        w = vsim.run([vsim.plain(p, g) for p, g in r['reqs']], r['W'], a=a, b=B8, c=c)['wall']; errs.append((w - r['wall']) / r['wall'])
    rat = {}
    for n, r in R.items():
        base = Q8.get(n.replace('quantization/%s/' % q, 'baseline/Q8_0/'))
        if not base: continue
        v = sorted(r['tps'][i] / base['tps'][i] for i in r['tps'] if i in base['tps'])
        rat.setdefault('think' if '/think/' in n else 'nothink', []).append(v[len(v) // 2])
    print('%-8s %6d  |               %5.1f   %5.2f       |        %5.1f       | %4.1f%%  %+5.1f%% (%d runs)                         | %.2fx / %.2fx' % (
        q, len(D), 1000 * a, 1e6 * c, 1000 * a2, 100 * m([abs(e) for e in errs]), 100 * m(errs), len(errs), m(rat.get('nothink', [float('nan')])), m(rat.get('think', [float('nan')]))))
print('Q8_0 reference: a %.1f ms, b %.2f ms, c %.2f ms/1000; weight file sizes Q8_0 8.7 GB, Q6_K 6.7, Q4_K_M 5.0, Q3_K_M 4.1, Q2_K 3.3' % (1000 * vsim.A, 1000 * B8, 1e6 * C8))
print('if the fixed part were pure weight reading at constant bandwidth, a would be: ' + ', '.join('%s %.1f ms' % (q, 1000 * vsim.A * gb / 8.7) for q, gb in [('Q6_K', 6.7), ('Q4_K_M', 5.0), ('Q3_K_M', 4.1), ('Q2_K', 3.3)]))
json.dump(laws, open(os.path.join(HERE, 'laws.json'), 'w'), indent=1)
a4 = laws['Q4_K_M']['a']; c4 = laws['Q4_K_M']['c']
print('\npredicted Q4_K_M / Q8_0 speed-up (same requests) as a function of slots k and token-weighted depth L:  (a8/k + b + c8*L) / (a4/k + b + c4*L)')
for L in [250, 1000, 2000, 4000, 8000]:
    print('  L=%5d: ' % L + '  '.join('k=%-2d %.2fx' % (k, (vsim.A / k + B8 + C8 * L) / (a4 / k + B8 + c4 * L)) for k in [1, 4, 8, 12, 16, 32, 64]))
