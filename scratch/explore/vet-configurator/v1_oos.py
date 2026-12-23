"""Kill-test (a): out-of-sample validation of the step law  t_step = a + b*k + c*(context tokens in the k active slots).
Part A: fit on half of the recorded Q8_0 runs, predict the other half (random halves by run, and structured splits).
Part B: runs that were never used for fitting (output/explore: window full / w2048 / w1024, deep, votedata at 40 workers).
Run: python3 -I v1_oos.py      (needs slim.json from v0_extract.py; builds feat.json on first run)"""
import sys, os, json, random
HERE = os.path.dirname(os.path.abspath(__file__)); CROSS = os.path.join(HERE, '..', 'cross'); sys.path.insert(0, CROSS); sys.path.insert(0, HERE)
import lib, sim, vsim
from s5a_speed import runs, timeline
m = lib.mean
def solve(A, y):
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
FEAT = os.path.join(HERE, 'feat.json')
def build():
    R = {}
    for s, rows, jp in runs():
        name = os.path.relpath(jp, lib.ROOT).replace('.jsonl', '')
        if not name.startswith(KEEP) or 'cnndm' in name or 'longbench' in name: continue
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
            data.append(((g1 - g0) / n, conc / K, ctx / K, n))
        R[name] = dict(W=W, wall=s['wall_s'], think=bool(s.get('think')), reqs=[(r['prompt_tokens'], r['completion_tokens']) for r in rows],
                       tps=[r['tokens_per_s'] for r in rows if r.get('tokens_per_s')], data=data)
    json.dump(R, open(FEAT, 'w')); return R
R = json.load(open(FEAT)) if os.path.exists(FEAT) else build()
names = sorted(R)
BAL = True   # balanced = every slot-count group gets equal total weight (this is how cross/stepmodel.json was fitted)
def fit(ns, bal=None):
    bal = BAL if bal is None else bal
    D = [(d, R[n]['W']) for n in ns for d in R[n]['data']]
    cnt = {}
    for d, W in D: cnt[W] = cnt.get(W, 0) + 1
    wt = lambda W: (1.0 / cnt[W]) ** .5 if bal else 1.0
    return solve([[wt(W) * v for v in (1.0, d[1], d[2])] for d, W in D], [wt(W) * d[0] for d, W in D])
def test(ns, w):
    """per test run: signed error of simulated wall, signed error of mean per-stream ms/token (law on recorded occupancy)."""
    a, b, c = w; out = []
    for n in ns:
        r = R[n]; wall = sim.fifo([tuple(x) for x in r['reqs']], r['W'], a=a, b=b, c=c)[0]
        obs = m([d[0] for d in r['data']]); pred = m([a + b * d[1] + c * d[2] for d in r['data']])
        out.append((n, (wall - r['wall']) / r['wall'], (pred - obs) / obs))
    return out
def summ(res):
    ew = [abs(x[1]) for x in res]; es = [abs(x[2]) for x in res]
    return m(ew), max(ew), m([x[1] for x in res]), m(es), max(es), m([x[2] for x in res])
print('runs %d, requests %d; slots: %s' % (len(names), sum(len(R[n]['data']) for n in names), sorted(set(R[n]['W'] for n in names))))
w_all = fit(names); w_un = fit(names, bal=False)
print('fit on all, balanced over slot groups: a=%.2f ms  b=%.3f ms/stream  c=%.3f ms/1000 ctx tokens' % (1000 * w_all[0], 1000 * w_all[1], 1e6 * w_all[2]))
print('fit on all, unweighted (every request equal): a=%.2f ms  b=%.3f ms/stream  c=%.3f ms/1000 ctx tokens   <- a and b trade off; only a + b*k near k=8..12 and c are pinned' % (1000 * w_un[0], 1000 * w_un[1], 1e6 * w_un[2]))
print('requests per slot group: ' + ', '.join('%d slots: %d runs / %d requests' % (k, sum(1 for n in names if R[n]['W'] == k), sum(len(R[n]['data']) for n in names if R[n]['W'] == k)) for k in sorted(set(R[n]['W'] for n in names))))
print('\n== A1. random halves by run (200 splits): fit on one half, predict the other')
rnd = random.Random(11); agg = []; coefs = []
for _ in range(200):
    s = names[:]; rnd.shuffle(s); tr, te = s[:len(s) // 2], s[len(s) // 2:]
    w = fit(tr); coefs.append(w); agg.append(summ(test(te, w)))
def qs(v): v = sorted(v); return v[len(v) // 2], v[int(.025 * len(v))], v[int(.975 * len(v))]
print('  coefficients across halves (median [2.5%%, 97.5%%]): a %.1f [%.1f, %.1f] ms | b %.2f [%.2f, %.2f] ms | c %.2f [%.2f, %.2f] ms/1000' % (
    *[1000 * x for x in qs([c[0] for c in coefs])], *[1000 * x for x in qs([c[1] for c in coefs])], *[1e6 * x for x in qs([c[2] for c in coefs])]))
print('  held-out wall time: mean abs error %.1f%% [%.1f, %.1f], worst run %.1f%% (median over splits), signed %.1f%%' % (*[100 * x for x in qs([a[0] for a in agg])], 100 * qs([a[1] for a in agg])[0], 100 * qs([a[2] for a in agg])[0]))
print('  held-out per-stream ms/token: mean abs error %.1f%% [%.1f, %.1f], worst run %.1f%%, signed %.1f%%' % (*[100 * x for x in qs([a[3] for a in agg])], 100 * qs([a[4] for a in agg])[0], 100 * qs([a[5] for a in agg])[0]))
print('\n== A2. structured splits (train -> test)')
def split(label, tr, te):
    if not tr or not te: print('  %-46s (empty)' % label); return
    try: w = fit(tr)
    except ZeroDivisionError: print('  %-46s singular' % label); return
    s = summ(test(te, w))
    print('  %-46s train %2d test %2d | a %.1f b %.2f c %.2f | wall: mean abs %.1f%% worst %.1f%% signed %+.1f%% | ms/token: mean abs %.1f%% worst %.1f%% signed %+.1f%%' % (
        label, len(tr), len(te), 1000 * w[0], 1000 * w[1], 1e6 * w[2], *[100 * x for x in s]))
    return w
W = lambda n: R[n]['W']
split('slots <= 8  ->  slots 12, 16', [n for n in names if W(n) <= 8], [n for n in names if W(n) >= 12])
split('slots 12  ->  slots 1, 4, 8, 16', [n for n in names if W(n) == 12], [n for n in names if W(n) != 12])
split('slots 1, 12  ->  slots 4, 8, 16', [n for n in names if W(n) in (1, 12)], [n for n in names if W(n) in (4, 8, 16)])
split('slots <= 12  ->  slots 16 (extrapolate up)', [n for n in names if W(n) <= 12], [n for n in names if W(n) == 16])
split('no-think  ->  thinking (shallow -> deep)', [n for n in names if not R[n]['think']], [n for n in names if R[n]['think']])
split('thinking  ->  no-think (deep -> shallow)', [n for n in names if R[n]['think']], [n for n in names if not R[n]['think']])
fam = lambda n: n.split('/')[0]
for f in sorted(set(fam(n) for n in names)):
    split('leave out family %s' % f, [n for n in names if fam(n) != f], [n for n in names if fam(n) == f])
tk = lambda n: n.split('/')[-1]
for t in sorted(set(tk(n) for n in names)):
    split('leave out task %s' % t, [n for n in names if tk(n) != t], [n for n in names if tk(n) == t])
print('\n== A3. where it fails: per-run errors with the all-data fit, worst 12 by wall error; and error by slots')
res = test(names, w_all)
for n, ew, es in sorted(res, key=lambda x: -abs(x[1]))[:12]:
    print('  %-52s W=%2d wall %+6.1f%%  ms/token %+6.1f%%' % (n[:52], W(n), 100 * ew, 100 * es))
for k in sorted(set(W(n) for n in names)):
    rr = [x for x in res if W(x[0]) == k]
    print('  slots %2d: %2d runs, wall signed %+5.1f%% mean abs %4.1f%% | ms/token signed %+5.1f%% mean abs %4.1f%%' % (k, len(rr), 100 * m([x[1] for x in rr]), 100 * m([abs(x[1]) for x in rr]), 100 * m([x[2] for x in rr]), 100 * m([abs(x[2]) for x in rr])))
# residual structure: per-request residual vs concurrency within full runs
print('  per-request residual (observed - predicted ms/token) by average total context in the batch (all-data fit):')
D = [(d, n) for n in names for d in R[n]['data']]
for lo, hi in [(0, 2000), (2000, 8000), (8000, 20000), (20000, 40000), (40000, 80000), (80000, 10**9)]:
    x = [(d[0] - (w_all[0] + w_all[1] * d[1] + w_all[2] * d[2])) * 1000 for d, n in D if lo <= d[2] < hi]
    y = [d[0] * 1000 for d, n in D if lo <= d[2] < hi]
    if x: print('    context %6d-%-7s n=%5d  observed %.1f ms/token, residual %+.2f ms (%.1f%%)' % (lo, hi if hi < 10**9 else 'inf', len(x), m(y), m(x), 100 * m(x) / m(y)))

print('\n== B. runs never used for fitting (published law, law_q8.json: a %.1f b %.2f c %.2f)' % (1000 * vsim.A, 1000 * vsim.B, 1e6 * vsim.C))
S = json.load(open(os.path.join(HERE, 'slim.json')))
def order(task, rows_by_variant):
    """request order = order of the recorded think seed-1 runs (the window step keeps it)."""
    return [rows_by_variant[r['variant']] for r in S[task]['runs'] if r['mode'] == 'think' and r['seed'] == 1 and r['variant'] in rows_by_variant]
LOGGED = {('gsmsym', 'full'): 2868, ('mmlupro', 'full'): 4007, ('gsmsym', 'w2048'): 2911, ('mmlupro', 'w2048'): 3020, ('gsmsym', 'w1024'): 3049, ('mmlupro', 'w1024'): 4101}
print('  window step, 16 slots, cap 16384 (wall from logs/explore.log); "stream" = mean over requests of tokens/s')
for (task, name), wall in LOGGED.items():
    by = {r['variant']: r for r in S[task]['window'] if r['name'] == name}
    rows = order(task, by); reqs = [(r['prompt_tokens'], r['completion_tokens']) for r in rows]
    if name == 'full':
        o = vsim.run([vsim.plain(p, g) for p, g in reqs], 16); sw = o['wall']
        ps = m([g / (e - s0) for (p, g), s0, e in zip(reqs, o['start'], o['end']) if g >= 20]); os_ = m([r['tokens_per_s'] for r in rows if r['completion_tokens'] >= 20])
        print('    %-7s %-5s n=%3d wall %5d s, simulated %5.0f s (%+5.1f%%) | stream %.2f tok/s, simulated %.2f (%+5.1f%%) | KV share %.0f%%' % (task, name, len(reqs), wall, sw, 100 * (sw - wall) / wall, os_, ps, 100 * (ps - os_) / os_, 100 * o['kv'] / (o['kv'] + o['fx'])))
    else:
        for label, win in [('sim window=W', int(name[1:])), ('sim window=0.75W', int(0.75 * int(name[1:])))]:
            sw = sim.fifo(reqs, 16, a=vsim.A, b=vsim.B, c=vsim.C, window=win)[0]
            print('    %-7s %-5s n=%3d wall %5d s, simulated %5.0f s (%+5.1f%%)  [%s; context shift re-evaluates nothing in the simulator]' % (task, name, len(reqs), wall, sw, 100 * (sw - wall) / wall, label))
print('  votedata, 40 workers (server slots not logged; time to first token 0.2-0.8 s, so no slot queueing => >= 40 slots), thinking cap 8192')
for task in ['gsmsym', 'mmlupro']:
    for mode, seeds in [('think', [3, 4, 5]), ('nothink', [1, 2, 3])]:
        for seed in seeds:
            rows = [r for r in S[task]['runs'] if r['mode'] == mode and r['seed'] == seed]
            reqs = [(r['prompt_tokens'], r['completion_tokens']) for r in rows]
            o = vsim.run([vsim.plain(p, g) for p, g in reqs], 40)
            obs_w = sum(r['latency_s'] for r in rows) / 40; sim_w = sum(e - s0 for s0, e in zip(o['start'], o['end'])) / 40
            os_ = m([r['tokens_per_s'] for r in rows if r['completion_tokens'] >= 20]); ps = m([g / (e - s0) for (p, g), s0, e in zip(reqs, o['start'], o['end']) if g >= 20])
            print('    %-7s %-7s seed %d n=%3d  sum(latency)/40 %6.0f s, simulated %6.0f (%+5.1f%%) | stream %.2f tok/s, simulated %.2f (%+5.1f%%) | KV share of step %.0f%%' % (
                task, mode, seed, len(rows), obs_w, sim_w, 100 * (sim_w - obs_w) / obs_w, os_, ps, 100 * (ps - os_) / os_, 100 * o['kv'] / (o['kv'] + o['fx'])))
print('  direct probes of the law (single measurements, from changelog.md / output/explore/scale.jsonl / slots.jsonl)')
A, B, C = vsim.A, vsim.B, vsim.C
def sp(k, tot): return 1 / (A + B * k + C * tot)
for label, obs, pred in [
    ('deep: 12 streams x 8.5k context (f16 KV), contiguous', 6.32, sp(12, 12 * 8500)),
    ('deep: 4 streams x 8.5k, scattered slots (default KV)', 5.20, sp(4, 4 * 8500)),
    ('pollute: 11 shallow (350 ctx)', 20.2, sp(11, 11 * 350)),
    ('pollute: 2 shallow adjacent', 23.5, sp(2, 2 * 350)),
    ('pollute: 2 shallow scattered (default KV)', 11.9, sp(2, 2 * 350)),
    ('pollute: 1 deep alone (8.4k)', 20.4, sp(1, 8400)),
    ('pollute: 11 shallow + 1 deep, shallow streams', 16.1, sp(12, 11 * 350 + 8600)),
    ('1 slot, no-think GSM8K (specdecode/none)', 27.9, sp(1, 250))]:
    print('    %-56s observed %5.2f tok/s per stream, law %5.2f (%+5.1f%%)' % (label, obs, pred, 100 * (pred - obs) / obs))
print('  slots.jsonl (second server on a shared GPU: only ratios are meaningful), per-stream speed relative to "2 adjacent":')
SL = [json.loads(l) for l in open(lib.ROOT + '/explore/slots.jsonl')]
for lab in ['default', 'kv-unified']:
    ph = {}
    for r in SL:
        if r['label'] == lab and r['shallow_tok_s']: ph.setdefault(r['phase'], []).append(r['shallow_tok_s'])
    base = m(ph['2 adjacent (1,2)'])
    for p, k in [('2 scattered (1,11)', 2), ('4 adjacent (0-3)', 4), ('4 scattered (0,3,6,9)', 4), ('6 adjacent (0-5)', 6), ('6 scattered (0,2,4,6,8,10)', 6), ('12 all', 12)]:
        print('    %-10s %-28s observed %.2f, law %.2f' % (lab, p, m(ph[p]) / base, sp(k, k * 350) / sp(2, 2 * 350)))

print('\n== A4. "fit from a few minutes of traffic": calibration set = one 1-slot run + one multi-slot no-think run + one multi-slot thinking run (300 random draws), test on the other 59 runs')
one = [n for n in names if W(n) == 1]; shallow = [n for n in names if W(n) > 1 and not R[n]['think']]; deepr = [n for n in names if W(n) > 1 and R[n]['think']]
rnd = random.Random(21); agg = []; cf = []; dur = []
for _ in range(300):
    tr = [rnd.choice(one), rnd.choice(shallow), rnd.choice(deepr)]
    try: w = fit(tr)
    except ZeroDivisionError: continue
    te = [n for n in names if n not in tr]; s = summ(test(te, w)); agg.append(s); cf.append(w); dur.append(sum(R[n]['wall'] for n in tr) / 60)
print('  calibration traffic: median %.0f min of wall time [%.0f, %.0f]' % qs(dur))
print('  coefficients (median [2.5%%, 97.5%%]): a %.1f [%.1f, %.1f] ms | b %.2f [%.2f, %.2f] ms | c %.2f [%.2f, %.2f] ms/1000' % (*[1000 * x for x in qs([c[0] for c in cf])], *[1000 * x for x in qs([c[1] for c in cf])], *[1e6 * x for x in qs([c[2] for c in cf])]))
print('  held-out wall time: mean abs error %.1f%% [%.1f, %.1f]; share of draws with mean abs error under 10%%: %.0f%%' % (*[100 * x for x in qs([a[0] for a in agg])], 100 * sum(1 for a in agg if a[0] < 0.10) / len(agg)))
print('  same with multi-slot runs only (no 1-slot run): ', end='')
agg = []; cf = []
for _ in range(300):
    tr = [rnd.choice(shallow), rnd.choice(deepr), rnd.choice(shallow + deepr)]
    try: w = fit(tr)
    except ZeroDivisionError: continue
    te = [n for n in names if n not in tr]; agg.append(summ(test(te, w))); cf.append(w)
print('a %.1f [%.1f, %.1f] ms, b %.2f [%.2f, %.2f] ms; held-out wall mean abs error %.1f%% [%.1f, %.1f]' % (*[1000 * x for x in qs([c[0] for c in cf])], *[1000 * x for x in qs([c[1] for c in cf])], *[100 * x for x in qs([a[0] for a in agg])]))
