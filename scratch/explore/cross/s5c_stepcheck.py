"""Robustness of the step-time model: per-W fits, within-run (fixed-effect) slope, balanced fit, model-size comparison."""
import sys, os, json, random; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib
from s5a_speed import runs, timeline
from s5b_stepmodel import solve
def collect(pred):
    data = []
    for s, rows, jp in runs():
        name = os.path.relpath(jp, lib.ROOT)
        if not pred(name) or 'cnndm' in name or 'longbench' in name or 'humaneval' in name: continue
        W = s['workers']; iv = timeline(rows, W)
        G = [(e - r.get('predict_s', 0), e, r['prompt_tokens'], r['completion_tokens']) for r, (st, e) in zip(rows, iv)]
        for i, (g0, g1, pt, n) in enumerate(G):
            if n < 50 or g1 <= g0: continue
            K = 12; conc = 0.0; ctx = 0.0
            for q in range(K):
                t = g0 + (g1 - g0) * (q + 0.5) / K
                for (h0, h1, p2, n2) in G:
                    if h0 <= t < h1: conc += 1; ctx += p2 + n2 * (t - h0) / (h1 - h0)
            data.append((name, (g1 - g0) / n, conc / K, ctx / K, pt + n / 2, n, W))
    return data
if __name__ == '__main__':
    Q8 = ('baseline/Q8_0/', 'thinkingbudget/budget', 'tracecompress/none', 'tracecompress/head', 'tracecompress/tail', 'tracecompress/full', 'kvcachequant/f16/nothink/gsm8k', 'kvcachequant/f16/nothink/mmlu',
          'specdecode/none', 'cachehint/plain-1slot/nohint', 'cachehint/plain/nohint', 'cachehint/plain/wrong', 'cachehint/plain/hint-qa-')
    data = collect(lambda n: n.startswith(Q8))
    print('== per-W fits  y = a + c*total_ctx  (ms, ms per 1000 tokens)')
    for W in sorted(set(d[6] for d in data)):
        D = [d for d in data if d[6] == W]
        w = solve([[1.0, d[3]] for d in D], [d[1] for d in D])
        print('  W=%2d n=%5d a=%.1f ms  c=%.3f ms/1k ctx tok | ctx range %.0f..%.0f' % (W, len(D), 1000 * w[0], 1e6 * w[1], min(d[3] for d in D), max(d[3] for d in D)))
    print('== within-run slope (run fixed effects): y - mean_run on ctx - mean_run')
    names = sorted(set(d[0] for d in data)); X = []; Y = []
    for n in names:
        D = [d for d in data if d[0] == n]; mx = lib.mean([d[3] for d in D]); my = lib.mean([d[1] for d in D])
        X += [d[3] - mx for d in D]; Y += [d[1] - my for d in D]
    sl = sum(x * y for x, y in zip(X, Y)) / sum(x * x for x in X)
    r2 = 1 - sum((y - sl * x) ** 2 for x, y in zip(X, Y)) / sum(y * y for y in Y)
    print('  c_within = %.3f ms per 1000 ctx tokens, within-run R2 = %.3f (n=%d requests, %d runs)' % (1e6 * sl, r2, len(X), len(names)))
    print('== balanced fit: every W group gets equal total weight; y = a + b*conc + c*ctx')
    wts = {W: 1.0 / sum(1 for d in data if d[6] == W) for W in set(d[6] for d in data)}
    A = [[(wts[d[6]] ** .5) * v for v in (1.0, d[2], d[3])] for d in data]; y = [(wts[d[6]] ** .5) * d[1] for d in data]
    a, b, c = solve(A, y)
    print('  a=%.1f ms  b=%.2f ms/stream  c=%.3f ms/1k ctx tok' % (1000 * a, 1000 * b, 1e6 * c))
    for W in sorted(wts):
        D = [d for d in data if d[6] == W]
        print('    W=%2d observed %.1f predicted %.1f ms/tok' % (W, 1000 * lib.mean([d[1] for d in D]), 1000 * lib.mean([a + b * d[2] + c * d[3] for d in D])))
    json.dump({'a': a, 'b': b, 'c': c}, open(os.path.join(lib.HERE, 'stepmodel.json'), 'w'))
    rnd = random.Random(5); byrun = {n: [d for d in data if d[0] == n] for n in names}; bs = []
    for _ in range(300):
        D = []
        for _ in names: D += byrun[rnd.choice(names)]
        ww = {W: 1.0 / max(sum(1 for d in D if d[6] == W), 1) for W in set(d[6] for d in D)}
        try: bs.append(solve([[(ww[d[6]] ** .5) * v for v in (1.0, d[2], d[3])] for d in D], [(ww[d[6]] ** .5) * d[1] for d in D]))
        except ZeroDivisionError: pass
    for k, lab, sc in [(0, 'a ms', 1e3), (1, 'b ms/stream', 1e3), (2, 'c ms/1k ctx', 1e6)]:
        v = sorted(x[k] * sc for x in bs); print('    %-12s 95%% CI [%.3f, %.3f]' % (lab, v[int(.025 * len(v))], v[int(.975 * len(v))]))
    print('== other weight precisions (16 slots no-think / 12 slots think): y = a + c*ctx')
    for q in ['Q6_K', 'Q4_K_M', 'Q3_K_M', 'Q2_K']:
        D = collect(lambda n: n.startswith('quantization/' + q + '/'))
        w = solve([[1.0, d[2], d[3]] for d in D], [d[1] for d in D])
        w2 = solve([[1.0, d[3]] for d in D], [d[1] for d in D])
        print('  %-7s n=%4d  a+b*conc+c*ctx: a=%.1f b=%.2f c=%.3f | a+c*ctx: a=%.1f c=%.3f' % (q, len(D), 1000 * w[0], 1000 * w[1], 1e6 * w[2], 1000 * w2[0], 1e6 * w2[1]))
    D = collect(lambda n: n.startswith('kvcachequant/') and ('gsm8k' in n or 'mmlu' in n))
    for kv in ['f16', 'q8_0', 'q4_0']:
        DD = [d for d in D if '/' + kv + '/' in d[0]]
        print('  KV %-5s n=%3d mean %.1f ms/tok at mean batch ctx %.0f' % (kv, len(DD), 1000 * lib.mean([d[1] for d in DD]), lib.mean([d[3] for d in DD])))
