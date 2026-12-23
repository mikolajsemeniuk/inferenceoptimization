"""Step-time model: seconds per generated token = a + b*(active streams) + c*(total context tokens in all active slots).
Fitted by OLS on per-request (predict_s / completion_tokens) using the reconstructed timeline. Q8_0 runs, short prompts."""
import sys, os, json, random; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib
from s5a_speed import runs, timeline
def solve(A, y):
    """OLS via normal equations, Gaussian elimination."""
    k = len(A[0]); M = [[sum(r[i] * r[j] for r in A) for j in range(k)] + [sum(r[i] * v for r, v in zip(A, y))] for i in range(k)]
    for i in range(k):
        p = max(range(i, k), key=lambda r: abs(M[r][i])); M[i], M[p] = M[p], M[i]
        for r in range(k):
            if r != i:
                f = M[r][i] / M[i][i]
                for c in range(i, k + 1): M[r][c] -= f * M[i][c]
    return [M[i][k] / M[i][i] for i in range(k)]
KEEP = ('baseline/Q8_0/', 'thinkingbudget/budget', 'tracecompress/none', 'tracecompress/head', 'tracecompress/tail', 'tracecompress/full', 'kvcachequant/f16/nothink/gsm8k', 'kvcachequant/f16/nothink/mmlu',
        'specdecode/none', 'cachehint/plain-1slot/nohint', 'cachehint/plain/nohint', 'cachehint/plain/wrong', 'cachehint/plain/hint-qa-')
data = []   # (run, y, conc, ctx, own_ctx, n)
for s, rows, jp in runs():
    name = os.path.relpath(jp, lib.ROOT)
    if not name.startswith(KEEP) or 'cnndm' in name or 'longbench' in name: continue
    W = s['workers']; iv = timeline(rows, W)
    # generation window of request i: [end - predict_s, end]
    G = [(e - r.get('predict_s', 0), e, r['prompt_tokens'], r['completion_tokens']) for r, (st, e) in zip(rows, iv)]
    for i, (g0, g1, pt, n) in enumerate(G):
        if n < 50 or g1 <= g0: continue
        K = 12; conc = 0.0; ctx = 0.0
        for q in range(K):
            t = g0 + (g1 - g0) * (q + 0.5) / K
            for (h0, h1, p2, n2) in G:
                if h0 <= t < h1:
                    conc += 1; ctx += p2 + n2 * (t - h0) / (h1 - h0)
        data.append((name, (g1 - g0) / n, conc / K, ctx / K, pt + n / 2, n, W))
print('requests', len(data), 'runs', len(set(d[0] for d in data)))
def fit(D, cols):
    A = [[1.0] + [d[c] for c in cols] for d in D]; y = [d[1] for d in D]
    w = solve(A, y); pred = [sum(a * b for a, b in zip(r, w)) for r in A]
    my = lib.mean(y); r2 = 1 - sum((p - v) ** 2 for p, v in zip(pred, y)) / sum((v - my) ** 2 for v in y)
    return w, r2
for nm, cols in [('a + b*conc', [2]), ('a + b*conc + c*total_ctx', [2, 3]), ('a + b*conc + c*own_ctx', [2, 4]), ('a + b*conc + c*total_ctx + d*own_ctx', [2, 3, 4])]:
    w, r2 = fit(data, cols)
    print('%-40s coef(ms): %s  R2=%.3f' % (nm, ' '.join('%.4f' % (1000 * x) for x in w), r2))
# cluster bootstrap by run for the main model
names = sorted(set(d[0] for d in data)); byrun = {n: [d for d in data if d[0] == n] for n in names}
rnd = random.Random(3); bs = []
for _ in range(300):
    D = []
    for _ in names: D += byrun[rnd.choice(names)]
    try: bs.append(fit(D, [2, 3])[0])
    except ZeroDivisionError: pass
for k, lab in enumerate(['a fixed ms/step', 'b ms per active stream', 'c ms per 1000 context tokens in batch']):
    v = sorted(x[k] * 1000 * (1000 if k == 2 else 1) for x in bs)
    print('  %-38s %.3f  [%.3f, %.3f] (cluster bootstrap over %d runs)' % (lab, fit(data, [2, 3])[0][k] * 1000 * (1000 if k == 2 else 1), v[int(.025 * len(v))], v[int(.975 * len(v))], len(names)))
a, b, c = fit(data, [2, 3])[0]
json.dump({'a': a, 'b': b, 'c': c}, open(os.path.join(lib.HERE, 'stepmodel.json'), 'w'))
print('\nimplied aggregate throughput (tok/s) for k streams, each at context L:')
for L in [250, 1000, 4000, 16000]:
    print('  L=%5d: ' % L + '  '.join('k=%d: %.0f' % (k, k / (a + b * k + c * k * L)) for k in [1, 4, 8, 12, 16, 32, 64]))
print('\nmarginal GPU time of generating N tokens after a 100-token prompt, in a busy batch (b*N + c*sum of depths), relative to tokens:')
for N in [250, 500, 1000, 2000, 5000, 8000, 16384]:
    cost = b * N + c * (100 * N + N * N / 2)
    print('  N=%5d: %.1f s  = %.2f ms/token  (x%.2f vs a 250-token answer)' % (N, cost, 1000 * cost / N, (cost / N) / (b + c * (100 + 125))))
# residual check per W and by own length
for W in sorted(set(d[6] for d in data)):
    D = [d for d in data if d[6] == W]; pred = [a + b * d[2] + c * d[3] for d in D]
    print('  W=%2d n=%4d mean observed %.1f ms/tok, predicted %.1f ms/tok' % (W, len(D), 1000 * lib.mean([d[1] for d in D]), 1000 * lib.mean(pred)))
