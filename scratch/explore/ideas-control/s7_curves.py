"""Sweet-spot curves that recorded data already gives.
(1) C2 'cache as stopping evidence': verification depth d (the first probe of the new request, compared with the cached answer) and
    the share phi of false hits let through by the gate. classic = serve the cached answer; verify(d) = exit at the first probe >= d if
    it equals the cached answer, else two-agree from there; verify-nt = no-think answer equals the cached answer.
(2) exit configuration (known family, baseline for everything): first probe depth f x hard cap D, chosen on half of the problems
    (highest accuracy at GPU-s <= the untuned baseline f=250, cap 8192), reported on the other half, 40 splits.
(3) C8 precision: cluster-free bootstrap over questions of the GPU-s-per-correct ratio vs Q8_0, with the fixed step part A_p rescaled
    so that Q8_0 equals the fitted 35.8 ms (sensitivity to the rough A_p estimate)."""
import os, sys, random, collections; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib
from lib import mean, CUTS
from s1_stop import rule
from s2_cache import served, eq
import s4_price as s4, s6_quant as s6

for task in lib.TASKS:
    runs, var = lib.load(task); RS = [r for r in runs.values() if r['nt0']]
    byc = collections.defaultdict(list)
    for r in RS: byc[r['cls']].append(r)
    true = [(u, v) for rs in byc.values() for u in rs for v in rs if u is not v]
    rnd = random.Random(1); false = []
    for v in RS:
        for _ in range(3):
            u = rnd.choice(RS)
            if u['problem'] != v['problem']: false.append((u, v))
    def run(name, u, v):
        au, su, eu = served(u)
        if name == 'base': s, a, _ = rule(v); return s, a.gpu
        if name == 'classic': return (su if u['cls'] == v['cls'] else int(au in var[v['variant']]['answers'])), 0.0
        if name == 'verify-nt':
            n = v['nt0'][0]; g = lib.seg(v['pt'], n['ct'])
            if eq(n['answer'], au): return n['score'], g
            s, a, _ = rule(v); return s, a.gpu + g
        d = int(name.split('@')[1]); s, a, _ = rule(v, sched=[c for c in CUTS if c >= d], zero=au); return s, a.gpu
    names = ['base', 'classic', 'verify@250', 'verify@500', 'verify@1000', 'verify-nt']
    T = {n: [run(n, u, v) for u, v in true] for n in names}; F = {n: [run(n, u, v) for u, v in false] for n in names}
    print('=====', task, '(1) cache as stopping evidence: accuracy / GPU-s per hit, by share of false hits phi  (true pairs n=%d, false pairs n=%d)' % (len(true), len(false)))
    print('  %-12s' % 'policy' + ''.join('   phi=%4.0f%%     ' % (100 * p) for p in [0, .01, .02, .05, .1, .2]))
    for n in names:
        line = '  %-12s' % n
        for phi in [0, .01, .02, .05, .1, .2]:
            acc = (1 - phi) * mean(s for s, _ in T[n]) + phi * mean(s for s, _ in F[n]); g = (1 - phi) * mean(g for _, g in T[n]) + phi * mean(g for _, g in F[n])
            line += '  %5.1f / %5.2f  ' % (100 * acc, g)
        print(line)
    P = [v['problem'] for u, v in true]
    for n in names[2:]:
        dm, lo, hi = lib.boot(P, [a[0] - b[0] for a, b in zip(T[n], T['base'])])
        rt = lib.boot_stat(P, [(a[1], b[1]) for a, b in zip(T[n], T['base'])], lambda S: sum(x for x, _ in S) / sum(y for _, y in S), n=500)
        print('     %-12s true hits: d acc vs two-agree %+5.1f [%+5.1f, %+5.1f]   GPU-s ratio %.2f [%.2f, %.2f]' % (n, 100 * dm, 100 * lo, 100 * hi, rt[0], rt[1], rt[2]))
    # (2) exit configuration held out
    P2 = [r['problem'] for r in RS]; grid = [(f, D) for f in [250, 500, 1000] for D in [1000, 2000, 4000, 8192, '8192f'] if not (isinstance(D, int) and D <= f)]
    pre = {g: [s4.exit_(r, g[0], g[1]) for r in RS] for g in grid}
    cost = {g: [s4.price(r, e, 12) for r, (_, e) in zip(RS, pre[g])] for g in grid}; b = (250, 8192)
    res = []; picks = collections.Counter()
    for s in range(40):
        tune, test = lib.halves(P2, seed=s); tu = [i for i, r in enumerate(RS) if r['problem'] in tune]; te = [i for i, r in enumerate(RS) if r['problem'] in test]
        lim = mean(cost[b][i] for i in tu) * 1.001
        ok = [g for g in grid if mean(cost[g][i] for i in tu) <= lim]
        best = max(ok, key=lambda g: (mean(pre[g][i][0] for i in tu), -mean(cost[g][i] for i in tu))); picks[best] += 1
        res.append((mean(pre[best][i][0] for i in te) - mean(pre[b][i][0] for i in te), mean(cost[best][i] for i in te) / mean(cost[b][i] for i in te)))
    q = lambda v, f: sorted(v)[int(f * (len(v) - 1))]
    print('  (2) exit config picked on half (best accuracy at GPU-s <= baseline), TEST half, 40 splits: d acc %+.1f pt (5%%..95%%: %+.1f..%+.1f); GPU-s ratio %.2f (%.2f..%.2f); picks %s' % (
        100 * mean(r[0] for r in res), 100 * q([r[0] for r in res], .05), 100 * q([r[0] for r in res], .95), mean(r[1] for r in res), q([r[1] for r in res], .05), q([r[1] for r in res], .95), picks.most_common(3)))
    for g in [(250, 2000), (250, 4000), (500, 2000), (500, 4000), (1000, 4000)]:
        dm, lo, hi = lib.boot(P2, [a[0] - c[0] for a, c in zip(pre[g], pre[b])])
        rt = lib.boot_stat(P2, list(zip(cost[g], cost[b])), lambda S: sum(x for x, _ in S) / sum(y for _, y in S), n=500)
        print('      fixed f=%d cap=%s: d acc vs baseline %+5.1f [%+5.1f, %+5.1f]  GPU-s ratio %.2f [%.2f, %.2f]' % (g[0], g[1], 100 * dm, 100 * lo, 100 * hi, rt[0], rt[1], rt[2]))

# (3) precision
print('===== (3) weight precision: GPU-s per correct answer relative to Q8_0 (same rule, same load); >1 = cheaper than Q8_0. Bootstrap over questions; A_p rescaled to Q8 = 35.8 ms')
for task in ['gsm8k', 'mmlupro']:
    data = {tag: s6.rows(f'{lib.ROOT}/{path}/think/{task}.jsonl') for tag, path in s6.PREC}
    ids = sorted(set.intersection(*[set(d) for d in data.values()])); Ap = {}
    for tag, d in data.items():
        allr = list(d.values()); tk = sum(r['completion_tokens'] for r in allr); sec = sum(r['predict_s'] for r in allr)
        dbar = sum(r['completion_tokens'] * (r['prompt_tokens'] + r['completion_tokens'] / 2) for r in allr) / tk
        Ap[tag] = sec / tk - 12 * lib.B - 12 * lib.C * dbar
    sc = lib.A / Ap['Q8_0']; Ap = {t: a * sc for t, a in Ap.items()}
    print(' ', task, 'n =', len(ids), '| A_p (ms):', {t: round(1000 * a, 1) for t, a in Ap.items()})
    def per(tag, rn, k):
        out = []
        for i in ids:
            r = data[tag][i]; e = s6.exit2(r, 2) if rn == 'exit' else None
            if e: s, t, _ = e; segs = [(0, t)]
            else: s = r['score'] if r['finish_reason'] != 'length' else 0; segs = [(0, r['completion_tokens'])]
            out.append((s, s6.price(r['prompt_tokens'], segs, Ap[tag], k)))
        return out
    for rn in ['full', 'exit']:
        for k in [1, 4, 12, 32]:
            ref = per('Q8_0', rn, k); line = '    %-5s k=%-2d ' % (rn, k)
            for tag in ['Q6_K', 'Q4_K_M', 'Q3_K_M', 'Q2_K']:
                x = per(tag, rn, k); rr = random.Random(3); bs = []
                stat = lambda idx: (sum(ref[i][1] for i in idx) / max(sum(ref[i][0] for i in idx), 1e-9)) / (sum(x[i][1] for i in idx) / max(sum(x[i][0] for i in idx), 1e-9))
                for _ in range(1000): bs.append(stat([rr.randrange(len(ids)) for _ in ids]))
                bs.sort(); line += '%s %.2f [%.2f, %.2f]  ' % (tag, stat(range(len(ids))), bs[25], bs[974])
            print(line)
