"""Non-monotonic / paradoxical effects; the model's own budget estimate vs what it really used."""
import sys, os, json, re; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib, sim
from collections import Counter
d = lib.load()
def gc(r): return sim.gpu_cost(r['pt'], r['ct'], k=12)
print('== (a) cost table: accuracy, tokens (mean / median / p90), depth-aware GPU-s per question (batch of 12), truncated')
for t in ['gsm8k', 'math500', 'mmlupro']:
    print('--', t)
    for c in ['b0', 'b128', 'b256', 'b512', 'b1024', 'b2048', 'estimate', 'route', 'think', 'think4096', 'Q4_K_M/nothink', 'Q3_K_M/nothink', 'trace-tail-150', 'trace-full']:
        R = list(d[c].get(t, {}).values())
        if not R: continue
        ct = sorted(r['ct'] for r in R)
        print('  %-16s n=%3d acc %5.1f | tok mean %5.0f median %5.0f p90 %5.0f | GPU-s %5.1f | GPU-s per 1k tok %4.1f | trunc %2d' % (c, len(R), 100 * lib.mean([r['score'] for r in R]), lib.mean(ct), lib.median(ct), ct[int(.9 * len(ct))],
              lib.mean([gc(r) for r in R]), 1000 * sum(gc(r) for r in R) / sum(ct), sum(r['fin'] == 'length' for r in R)))
print('\n== (b) does more thinking fix or break? paired flips (McNemar counts) and paired accuracy difference with bootstrap CI')
def flips(a, b, t, ids=None):
    A, B = d[a][t], d[b][t]; ids = ids or [i for i in A if i in B]
    fix = sum(A[i]['score'] == 0 and B[i]['score'] == 1 for i in ids); brk = sum(A[i]['score'] == 1 and B[i]['score'] == 0 for i in ids)
    ci = lib.boot_ci([B[i]['score'] - A[i]['score'] for i in ids])
    return len(ids), fix, brk, ci
for t in ['gsm8k', 'math500', 'mmlupro']:
    for a, b in [('b0', 'b128'), ('b128', 'b512'), ('b512', 'b2048'), ('b2048', 'think'), ('b128', 'think'), ('b0', 'think'), ('think', 'think4096')]:
        n, fix, brk, ci = flips(a, b, t)
        print('  %-8s %-6s -> %-9s n=%3d fixed %2d broken %2d  diff %+.3f [%+.3f, %+.3f]' % (t, a, b, n, fix, brk, ci[0], ci[1], ci[2]))
    ids = [i for i in d['b0'][t] if d['b0'][t][i]['ans'] == d['b128'][t][i]['ans'] and d['b0'][t][i]['ans'] != '']
    n, fix, brk, ci = flips('b0', 'think', t, ids)
    tk = lib.mean([d['think'][t][i]['ct'] for i in ids]); share = sum(d['think'][t][i]['ct'] for i in ids) / sum(r['ct'] for r in d['think'][t].values())
    print('  %-8s WHERE b0 and b128 agree (n=%d, %.1f%% of questions): full thinking fixes %d, breaks %d, diff %+.3f [%+.3f, %+.3f]; it spends %.0f tok/question there = %.0f%% of all full-thinking tokens' % (t, n, n / 2, fix, brk, ci[0], ci[1], ci[2], tk, 100 * share))
    ids2 = [i for i in d['b0'][t] if i not in set(ids)]
    n, fix, brk, ci = flips('b0', 'think', t, ids2)
    print('  %-8s WHERE they disagree (n=%d): full thinking fixes %d, breaks %d, diff %+.3f [%+.3f, %+.3f]' % (t, n, fix, brk, ci[0], ci[1], ci[2]))
print('\n== (c) the cap that makes the output longer: share of questions where total tokens under a cap exceed uncapped full thinking')
for t in ['gsm8k', 'math500', 'mmlupro']:
    F = d['think'][t]
    print('  %-8s ' % t + '  '.join('%s: %4.1f%% longer than full (%4.1f%% longer than 1.5x)' % (b, 100 * lib.mean([d[b][t][i]['ct'] > F[i]['ct'] for i in F]), 100 * lib.mean([d[b][t][i]['ct'] > 1.5 * F[i]['ct'] for i in F])) for b in ['b128', 'b512', 'b2048']))
    # per question total-token-minimizing budget among configs that answer correctly
    lad = ['b0', 'b128', 'b256', 'b512', 'b1024', 'b2048', 'think']
    best = Counter(); tot = []
    for i in F:
        ok = [(d[c][t][i]['ct'], c) for c in lad if d[c][t][i]['score'] == 1]
        if ok: best[min(ok)[1]] += 1; tot.append(min(ok)[0])
    print('           cheapest correct config per question:', dict(best), '| mean tokens of that oracle %.0f (covers %d/200)' % (lib.mean(tot), len(tot)))
    # is total roughly constant across budgets per question? spread within question vs across questions (log tokens)
    import math
    within = []; means = []
    for i in F:
        v = [math.log(d[c][t][i]['ct']) for c in ['b128', 'b256', 'b512', 'b1024', 'b2048', 'think']]
        m = lib.mean(v); within.append(lib.mean([(x - m) ** 2 for x in v])); means.append(m)
    mm = lib.mean(means); between = lib.mean([(x - mm) ** 2 for x in means])
    print('           log-total-tokens variance: within question across 6 thinking budgets %.2f vs between questions %.2f (ICC %.2f)' % (lib.mean(within), between, between / (between + lib.mean(within))))
    print('           spearman of total tokens across budgets: ' + '  '.join('%s~%s %.2f' % (a, b, lib.spearman([d[a][t][i]['ct'] for i in F], [d[b][t][i]['ct'] for i in F])) for a, b in [('b0', 'b128'), ('b128', 'b512'), ('b512', 'think'), ('b0', 'think'), ('b128', 'think')]))
print('\n== (d) the model\'s own budget estimate (estimate run note) vs thinking tokens the full run used')
for t in ['gsm8k', 'math500', 'mmlupro']:
    Es, F, R = d['estimate'][t], d['think'][t], d['route'][t]
    est = {i: int(re.search(r'budget=(-?\d+)', Es[i]['note']).group(1)) for i in Es}
    vals = Counter(est.values())
    ids = [i for i in Es if F[i]['fin'] == 'stop']
    ratio = sorted(F[i]['rt'] / max(est[i], 1) for i in ids)
    print('  %-8s distinct estimates: %s' % (t, ', '.join('%d:%d' % kv for kv in sorted(vals.items()))))
    print('           spearman(estimate, real thinking tokens)=%.2f | real/estimate ratio: median %.1f, p10 %.1f, p90 %.1f | estimate < real in %.0f%% of questions' % (
        lib.spearman([est[i] for i in ids], [F[i]['rt'] for i in ids]), lib.median(ratio), ratio[len(ratio) // 10], ratio[9 * len(ratio) // 10], 100 * lib.mean([est[i] < F[i]['rt'] for i in ids])))
    print('           AUC of estimate for: full-thinking wrong %.2f | no-think wrong %.2f | thinking helps (b0 wrong, full right) %.2f | long full run (>median) %.2f' % (
        lib.auc([est[i] for i in Es if F[i]['score'] == 0], [est[i] for i in Es if F[i]['score'] == 1]), lib.auc([est[i] for i in Es if d['b0'][t][i]['score'] == 0], [est[i] for i in Es if d['b0'][t][i]['score'] == 1]),
        lib.auc([est[i] for i in Es if d['b0'][t][i]['score'] == 0 and F[i]['score'] == 1], [est[i] for i in Es if not (d['b0'][t][i]['score'] == 0 and F[i]['score'] == 1)]),
        lib.auc([est[i] for i in Es if F[i]['ct'] > lib.median([F[j]['ct'] for j in F])], [est[i] for i in Es if F[i]['ct'] <= lib.median([F[j]['ct'] for j in F])])))
    for lo, hi in [(0, 150), (150, 350), (350, 700), (700, 5000)]:
        I = [i for i in Es if lo <= est[i] < hi]
        if I: print('           estimate in [%4d,%4d): n=%3d  acc: b0 %5.1f  estimate-run %5.1f  full %5.1f | real thinking median %5.0f | estimate-run total tok %5.0f vs full %5.0f' % (lo, hi, len(I), 100 * lib.mean([d['b0'][t][i]['score'] for i in I]),
              100 * lib.mean([Es[i]['score'] for i in I]), 100 * lib.mean([F[i]['score'] for i in I]), lib.median([F[i]['rt'] for i in I]), lib.mean([Es[i]['ct'] for i in I]), lib.mean([F[i]['ct'] for i in I])))
    off = sum('think=false' in R[i]['note'] for i in R)
    print('           router switched thinking off for %d/200 questions; accuracy there: route %.1f, full %.1f' % (off, 100 * lib.mean([R[i]['score'] for i in R if 'think=false' in R[i]['note']] or [0]), 100 * lib.mean([F[i]['score'] for i in R if 'think=false' in R[i]['note']] or [0])))
