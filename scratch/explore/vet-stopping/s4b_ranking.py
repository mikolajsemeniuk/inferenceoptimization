"""Kill-test (c), model part: do two policies swap order between tokens and depth-weighted GPU-seconds (step law, k = 1, 4, 12, 32)?
A swap counts as robust when, in >= 95% of bootstrap resamples over problems, policy A has fewer tokens AND more GPU-seconds than B.
Part 1: policies simulated on the recorded seed-1 trajectories (GSM-Sym, MMLU-Pro; terminal = continue to 16k).
Part 2: recorded budget runs (gsm8k, math500, mmlupro; 200 questions, law-based GPU-seconds per request)."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib, core, random, itertools, collections
KS = core.KS
def swaps(names, rows, prob, title, B=1000):
    """rows[name] = list of (score, tokens, [gpu per k]); prob = cluster id per row."""
    plist = sorted(set(prob)); idx = collections.defaultdict(list)
    for i, p in enumerate(prob): idx[p].append(i)
    S = {n: {p: [sum(rows[n][i][0] for i in ix), sum(rows[n][i][1] for i in ix)] + [sum(rows[n][i][2][j] for i in ix) for j in range(4)] for p, ix in idx.items()} for n in names}
    tot = {n: [sum(S[n][p][c] for p in plist) / len(prob) for c in range(6)] for n in names}
    full = tot['full']
    print(' %s (n=%d, clusters=%d)' % (title, len(prob), len(plist)))
    print('   policy                               acc   tokens  x less | GPU-s k=1 x less | k=12  x less | k=32  x less | rank tok / k=1 / k=12 / k=32')
    rk = {c: {n: r for r, n in enumerate(sorted(names, key=lambda n: tot[n][c]), 1)} for c in (1, 2, 4, 5)}
    for n in sorted(names, key=lambda n: tot[n][1]):
        t = tot[n]
        print('   %-36s %5.1f  %6.0f  x%5.2f | %7.1f  x%5.2f | %5.1f x%5.2f | %5.1f x%5.2f |  %2d / %2d / %2d / %2d' % (n, 100 * t[0] / 1, t[1], full[1] / t[1], t[2], full[2] / t[2], t[4], full[4] / t[4], t[5], full[5] / t[5], rk[1][n], rk[2][n], rk[4][n], rk[5][n]))
    rnd = random.Random(5); samples = [[plist[rnd.randrange(len(plist))] for _ in plist] for _ in range(B)]
    BS = {n: [[sum(S[n][p][c] for p in s) for c in (1, 2, 4, 5)] for s in samples] for n in names}
    for ci, k in [(1, 1), (2, 12), (3, 32)]:
        out = []; nsw = 0
        for a, b in itertools.combinations(names, 2):
            ta, tb = tot[a][1], tot[b][1]; ga, gb = tot[a][[2, 4, 5][ci - 1]], tot[b][[2, 4, 5][ci - 1]]
            if (ta - tb) * (ga - gb) >= 0: continue
            nsw += 1
            if ta > tb: a, b, ta, tb, ga, gb = b, a, tb, ta, gb, ga      # a = fewer tokens, more GPU-s
            f = sum(1 for x, y in zip(BS[a], BS[b]) if x[0] < y[0] and x[ci] > y[ci]) / B
            out.append((f, a, b, ta, tb, ga, gb))
        rob = [o for o in out if o[0] >= .95]
        print('   k=%-2d: pairs out of order %d of %d; robust (>=95%% of resamples) %d' % (k, nsw, len(names) * (len(names) - 1) // 2, len(rob)))
        for f, a, b, ta, tb, ga, gb in sorted(out, key=lambda o: -o[0])[:6]:
            print('        %-34s has %4.1f%% fewer tokens but %4.1f%% more GPU-s than %-34s (in %3.0f%% of resamples) acc %.1f vs %.1f' % (a, 100 * (1 - ta / tb), 100 * (ga / gb - 1), b, 100 * f, 100 * tot[a][0], 100 * tot[b][0]))
D = '250-500-1000-2000-4000'
for task in lib.TASKS:
    runs = lib.load(task)[0]
    keys, tab = core.table(runs, '16k')
    prob = [runs[k]['problem'] for k in keys]
    P = {'full': tab['full'], 'nothink': tab['nothink']}
    for c in [500, 1000, 2000, 4000]: P['cap %d + forced answer' % c] = tab['%d|first' % c]
    P['cap 8192 + forced answer'] = [core.full(runs[k], '8k-force')[:3] for k in keys]
    P['cap 8192 + no-think fallback'] = [core.full(runs[k], '8k-nothink')[:3] for k in keys]
    P['early exit agree2 (5 probes)'] = tab[D + '|agree2']; P['early exit agree2 + zero probe'] = tab[D + '|agree2+z']
    P['early exit agree3 (5 probes)'] = tab[D + '|agree3']; P['early exit conf>=.99'] = tab[D + '|conf.99']
    P['early exit agree2 (1000,2000,4000)'] = tab['1000-2000-4000|agree2']; P['early exit agree2 (250,1000,4000)'] = tab['250-1000-4000|agree2']
    # no-think routing by agreement: greedy no-think and one sampled no-think agree -> serve, else full thinking
    gate = []; gate_ee = []; c4n = []
    for k, f, ee, n in zip(keys, tab['full'], tab[D + '|agree2'], tab['nothink']):
        r = runs[k]; s = r['nts'][0] if r['nts'] else None; n0 = r['nt0'][0]
        extra = (s['ct'], [lib.seg(s['pt'], s['ct'], kk) for kk in KS]) if s else (0, [0] * 4)
        base = (n[1] + extra[0], [a + b for a, b in zip(n[2], extra[1])])
        if s and s['answer'] and s['answer'] == n0['answer'] and n0['fin'] == 'stop':
            gate.append((n[0], base[0], base[1])); gate_ee.append((n[0], base[0], base[1]))
        else:
            gate.append((f[0], base[0] + f[1], [a + b for a, b in zip(base[1], f[2])])); gate_ee.append((ee[0], base[0] + ee[1], [a + b for a, b in zip(base[1], ee[2])]))
        # cap 4000 + no-think fallback
        if r['T'] > 4000:
            pt = r['pt']; c4n.append((n[0], 4000 + n[1], [lib.seg(pt, 4000, kk) + g for kk, g in zip(KS, n[2])]))
        else: c4n.append(f)
    P['2 no-think agree, else full'] = gate; P['2 no-think agree, else early exit'] = gate_ee; P['cap 4000 + no-think fallback'] = c4n
    swaps(list(P), P, prob, '===== %s: simulated policies' % task)
for task in ['gsm8k', 'math500', 'mmlupro']:
    P = {}; ids = None
    for name, path in [('full', 'baseline/Q8_0/think'), ('budget-0', 'thinkingbudget/budget-0/think')] + [(b, 'thinkingbudget/%s/think' % b) for b in ['budget-128', 'budget-256', 'budget-512', 'budget-1024', 'budget-2048', 'estimate', 'route']]:
        R = {r['id']: r for r in lib.jl(f'{lib.ROOT}/{path}/{task}.jsonl')}
        ids = sorted(R) if ids is None else [i for i in ids if i in R]
        P[name] = R
    rows = {n: [(R[i]['score'], R[i]['completion_tokens'] + R[i].get('overhead_tokens', 0), [lib.seg(R[i]['prompt_tokens'], R[i]['completion_tokens'], k) + lib.seg(60, R[i].get('overhead_tokens', 0), k) for k in KS]) for i in ids] for n, R in P.items()}
    F = P['full']; B0 = P['budget-0']
    for N in [4096, 8192, 12000]:
        rr = []
        for i in ids:
            f = F[i]; b = B0[i]
            if f['completion_tokens'] <= N: rr.append((f['score'], f['completion_tokens'], [lib.seg(f['prompt_tokens'], f['completion_tokens'], k) for k in KS]))
            else:
                c2 = min(b['completion_tokens'], 2048); ok = b['completion_tokens'] <= 2048
                rr.append((b['score'] if ok else 0, N + c2, [lib.seg(f['prompt_tokens'], N, k) + lib.seg(b['prompt_tokens'], c2, k) for k in KS]))
        rows['cap %d + no-think fallback' % N] = rr
    swaps(list(rows), rows, ids, '===== %s: recorded budget runs, law-based GPU-s' % task)
