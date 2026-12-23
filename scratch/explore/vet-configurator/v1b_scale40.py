"""Kill-test (a), second part: does the law extrapolate in the number of slots? Run-level view.
For every run: T = sum(predict_s) / sum(tokens) (average step time seen by a stream), k = average number of busy slots,
L = token-weighted depth = sum(p*g + g^2/2) / sum(g), D = k*L (context held by the batch).
Runs: the 62 Q8_0 runs used for the law (1-16 slots), the two window "full" runs (16 slots), and 12 votedata runs with
40 concurrent requests (thinking seeds 3-5, sampled no-think seeds 1-3; time to first token 0.2-0.8 s, so nothing queued).
Run: python3 -I v1b_scale40.py"""
import sys, os, json
HERE = os.path.dirname(os.path.abspath(__file__)); CROSS = os.path.join(HERE, '..', 'cross'); sys.path.insert(0, CROSS); sys.path.insert(0, HERE)
import lib, vsim
from s5a_speed import runs
m = lib.mean
KEEP = ('baseline/Q8_0/', 'thinkingbudget/budget', 'tracecompress/none', 'tracecompress/head', 'tracecompress/tail', 'tracecompress/full', 'kvcachequant/f16/nothink/gsm8k', 'kvcachequant/f16/nothink/mmlu',
        'specdecode/none', 'cachehint/plain-1slot/nohint', 'cachehint/plain/nohint', 'cachehint/plain/wrong', 'cachehint/plain/hint-qa-')
def point(name, grp, rows, wall, W):
    G = sum(r['completion_tokens'] for r in rows); ps = sum(r['predict_s'] for r in rows)
    L = sum(r['prompt_tokens'] * r['completion_tokens'] + r['completion_tokens'] ** 2 / 2.0 for r in rows) / G
    k = min(W, ps / wall)
    return dict(name=name, grp=grp, W=W, k=k, L=L, D=k * L, T=ps / G)
P = []
for s, rows, jp in runs():
    name = os.path.relpath(jp, lib.ROOT).replace('.jsonl', '')
    if not name.startswith(KEEP) or 'cnndm' in name or 'longbench' in name: continue
    P.append(point(name, 'fit', [r for r in rows if r.get('predict_s')], s['wall_s'], s['workers']))
S = json.load(open(os.path.join(HERE, 'slim.json')))
for task, wall in [('gsmsym', 2868), ('mmlupro', 4007)]:
    P.append(point('window-full/' + task, 'new16', [r for r in S[task]['window'] if r['name'] == 'full'], wall, 16))
for task in S:
    for mode, seeds in [('think', [3, 4, 5]), ('nothink', [1, 2, 3])]:
        for sd in seeds:
            rows = [r for r in S[task]['runs'] if r['mode'] == mode and r['seed'] == sd]
            P.append(point('votedata/%s/%s/seed%d' % (task, mode, sd), 'new40', rows, sum(r['latency_s'] for r in rows) / 40.0, 40))
def solve(A, y):
    k = len(A[0]); M = [[sum(r[i] * r[j] for r in A) for j in range(k)] + [sum(r[i] * v for r, v in zip(A, y))] for i in range(k)]
    for i in range(k):
        p = max(range(i, k), key=lambda r: abs(M[r][i])); M[i], M[p] = M[p], M[i]
        for r in range(k):
            if r != i:
                f = M[r][i] / M[i][i]
                for c in range(i, k + 1): M[r][c] -= f * M[i][c]
    return [M[i][k] / M[i][i] for i in range(k)]
def fit(pts, cols, bal=True):
    cnt = {}
    for p in pts: cnt[p['W']] = cnt.get(p['W'], 0) + 1
    w = lambda p: (1.0 / cnt[p['W']]) ** .5 if bal else 1.0
    return solve([[w(p) * f(p) for f in cols] for p in pts], [w(p) * p['T'] for p in pts])
M1 = [lambda p: 1.0, lambda p: p['k'], lambda p: p['D']]
M2 = M1 + [lambda p: p['k'] * p['D']]
def pred(w, cols, p): return sum(a * f(p) for a, f in zip(w, cols))
def err(w, cols, pts): return [(pred(w, cols, p) - p['T']) / p['T'] for p in pts]
law = (vsim.A, vsim.B, vsim.C)
print('== 1. observed step time at 16 and 40 slots vs the published law (a %.1f ms, b %.2f ms, c %.2f ms/1000)' % (1e3 * law[0], 1e3 * law[1], 1e6 * law[2]))
for p in P:
    if p['grp'] != 'fit':
        print('   %-34s slots %2d busy %4.1f  L %5.0f  batch context %5.0fk  step %6.1f ms  law %6.1f ms (%+5.1f%%)' % (p['name'], p['W'], p['k'], p['L'], p['D'] / 1000, 1e3 * p['T'], 1e3 * pred(law, M1, p), 100 * (pred(law, M1, p) - p['T']) / p['T']))
new40 = [p for p in P if p['grp'] == 'new40']
x = [p['D'] for p in new40]; y = [p['T'] for p in new40]; mx, my = m(x), m(y)
c40 = sum((u - mx) * (v - my) for u, v in zip(x, y)) / sum((u - mx) ** 2 for u in x); a40 = my - c40 * mx
print('   line through the 12 runs at 40 slots: step = %.1f ms + %.2f ms per 1000 context tokens;  law at 40 slots: %.1f ms + %.2f' % (1e3 * a40, 1e6 * c40, 1e3 * (law[0] + 40 * law[1]), 1e6 * law[2]))
print('   => at 40 slots the per-stream part is %.2f ms per stream (law %.2f, %+.0f%%) and the context slope %.2f (law %.2f, %+.0f%%)' % (1e3 * (a40 - law[0]) / 40, 1e3 * law[1], 100 * ((a40 - law[0]) / 40 / law[1] - 1), 1e6 * c40, 1e6 * law[2], 100 * (c40 / law[2] - 1)))
print('\n== 2. run-level fits (each slot-count group weighted equally)')
old = [p for p in P if p['grp'] == 'fit']
for label, tr in [('fit on the 62 runs (1-16 slots)', old), ('fit on all 76 runs (1-40 slots)', P)]:
    for nm, cols in [('a + b*k + c*D', M1), ('a + b*k + c*D + d*k*D', M2)]:
        w = fit(tr, cols)
        line = '   %-32s %-22s coef: a %.1f ms, b %.2f ms, c %.2f ms/1000' % (label, nm, 1e3 * w[0], 1e3 * w[1], 1e6 * w[2]) + (', d %.4f ms/1000 per slot' % (1e6 * w[3]) if len(w) > 3 else '')
        print(line)
        for g in ['fit', 'new16', 'new40']:
            e = err(w, cols, [p for p in P if p['grp'] == g])
            print('        %-6s n=%2d  step-time error: mean abs %4.1f%%, signed %+5.1f%%, worst %+5.1f%%' % (g, len(e), 100 * m([abs(v) for v in e]), 100 * m(e), 100 * max(e, key=abs)))
print('\n== 3. what this does to the rules (inside the measured range only): tokens/s at 16 and 40 slots and the largest slot count with >= 10 tokens/s per stream')
wall_ = fit(P, M1); w2 = fit(P, M2)
def k10(f, L):
    k = 1
    while k < 64 and f(k + 1, (k + 1) * L) <= 0.1: k += 1
    return k
laws = [('published law (fit on 1-16 slots)', lambda k, D: law[0] + law[1] * k + law[2] * D),
        ('linear law refit on 1-40 slots', lambda k, D: wall_[0] + wall_[1] * k + wall_[2] * D),
        ('refit with k*D term, 1-40 slots', lambda k, D: w2[0] + w2[1] * k + w2[2] * D + w2[3] * k * D)]
for L, lab in [(241, 'no-think GSM8K'), (802, 'GSM-Sym early exit'), (1952, 'GSM-Sym thinking 16k'), (2079, 'MMLU-Pro early exit'), (3708, 'MMLU-Pro thinking 16k'), (3973, 'MATH-500 thinking 16k')]:
    print('   L=%4d (%s)' % (L, lab))
    for nm, f in laws:
        thr = lambda k: k / f(k, k * L)
        print('      %-34s tokens/s at 16 / 40 slots %4.0f / %4.0f (gain %.2fx) | 10 tok/s per stream up to %2d slots' % (nm, thr(16), thr(40), thr(40) / thr(16), k10(f, L)))
