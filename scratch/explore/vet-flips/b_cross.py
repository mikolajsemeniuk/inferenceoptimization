"""Kill-test (b): greedy no-think replicates of one configuration recorded by different benchmarks (settings checked in
Makefile / logs: same model file, same prompt, temperature 0; they differ in server slots = workers and in the output cap).
Flip rate, flip vs correctness, dependence on slots, number of repeats, and the thinking gate on the 200-question sets."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import itertools, re
sys.path.insert(0, ROOT + '/scratch/explore/cross'); import lib as X     # extract(kind, text) only; nothing is written

# name: (path with {task}, slots, cap, weights)
RUNS = {
    'base(16)':   ('baseline/Q8_0/nothink/{task}.jsonl', 16, 4096, 'Q8_0'),
    'b0(12)':     ('thinkingbudget/budget-0/think/{task}.jsonl', 12, 16384, 'Q8_0'),
    'trace(8)':   ('tracecompress/none/nothink/{task}.jsonl', 8, 4096, 'Q8_0'),
    'kv(4)':      ('kvcachequant/f16/nothink/{task}.jsonl', 4, 4096, 'Q8_0'),
    'long(4)':    ('baseline/Q8_0-long/nothink/{task}.jsonl', 4, 4096, 'Q8_0'),
    # cachehint runs answer PARAPHRASES (regenerated for the n=40 runs), so only plain-1slot vs ngram-1slot share prompts
    'slot(1)':    ('cachehint/plain-1slot/nohint-nothink/nothink/{task}.jsonl', 1, 4096, 'Q8_0'),
    'ngram(1)':   ('cachehint/ngram-1slot/nohint-nothink/nothink/{task}.jsonl', 1, 4096, 'Q8_0'),
    'spec(1)':    ('specdecode/none/nothink/{task}.jsonl', 1, 512, 'Q8_0'),
    'specng(1)':  ('specdecode/ngram-simple/nothink/{task}.jsonl', 1, 512, 'Q8_0'),
    'draft06(1)': ('specdecode/draft0.6B-n8/nothink/{task}.jsonl', 1, 512, 'Q8_0'),
    'draft17(1)': ('specdecode/draft1.7B-n8/nothink/{task}.jsonl', 1, 512, 'Q8_0'),
    'q3(16)':     ('quantization/Q3_K_M/nothink/{task}.jsonl', 16, 4096, 'Q3_K_M'),
}
TASKS = ['gsm8k', 'math500', 'mmlu', 'mmlupro', 'cnndm', 'humaneval', 'longbench-hotpotqa', 'longbench-2wikimqa', 'longbench-musique']
def norm(s): return re.sub(r'\s+', ' ', s.strip().lower())
def ans(r):
    k = r.get('kind', '')
    return X.extract(k, r.get('content', '')) if k in ('number', 'choice', 'math') else norm(r.get('content', ''))
D = {}
for name, (pat, np_, cap, w) in RUNS.items():
    for t in TASKS:
        p = OUT + '/' + pat.format(task=t)
        if not os.path.exists(p): continue
        rows = {}
        for l in open(p):
            if not l.strip(): continue
            r = json.loads(l)
            if r.get('error'): continue
            rows[r['id']] = {'a': ans(r), 's': r.get('score', 0), 'c': r.get('content', ''), 'ct': r.get('completion_tokens', 0), 'pt': r.get('prompt_tokens', 0), 'fin': r.get('finish_reason', ''), 'kind': r.get('kind', '')}
        D[(name, t)] = rows
# Q3 cascade: cheap greedy + 3 samples at T=0.7 (cap 1024), 16 slots
CASC = {}
for model, short in (('Qwen3-8B-Q3_K_M', 'q3'), ('Qwen3-1.7B-Q8_0', '1.7B')):
    for t in ['gsm8k', 'mmlu', 'mmlupro']:
        p = '%s/cascade/%s/%s.jsonl' % (OUT, model, t)
        if not os.path.exists(p): continue
        for l in open(p):
            r = json.loads(l); kind = r['kind']
            def mk(x): return {'a': X.extract(kind, x.get('content', '')), 's': X.grade(kind, x.get('content', ''), r['answers'][0]), 'c': x.get('content', ''), 'ct': x.get('completion_tokens', 0), 'pt': x.get('prompt_tokens', 0), 'fin': x.get('finish_reason', ''), 'kind': kind}
            D.setdefault(('casc-%s(16)' % short, t), {})[r['id']] = mk(r['cheap'])
            for i, s in enumerate(r.get('samples') or []):
                CASC.setdefault((short, t), {}).setdefault(r['id'], []).append(mk(s))
            if r.get('strong'): CASC.setdefault((short + '/strong', t), {})[r['id']] = mk(r['strong'])
RUNS['casc-q3(16)'] = ('', 16, 1024, 'Q3_K_M'); RUNS['casc-1.7B(16)'] = ('', 16, 1024, '1.7B')

def pair(a, b, t, both_stop=False):
    A_, B_ = D.get((a, t)), D.get((b, t))
    if not A_ or not B_: return None
    ids = [i for i in A_ if i in B_]
    if not ids: return None
    cap = min(RUNS[a][2], RUNS[b][2])
    pt_same = sum(A_[i]['pt'] == B_[i]['pt'] for i in ids)
    use = [i for i in ids if A_[i]['pt'] == B_[i]['pt']]
    if both_stop: use = [i for i in use if A_[i]['fin'] == 'stop' and B_[i]['fin'] == 'stop']
    # rows where an output was cut by the smaller cap are compared on answers anyway; text equality is judged on the common prefix when a cap cut one of them
    def text_same(i):
        x, y = A_[i]['c'], B_[i]['c']
        if x == y: return True
        if A_[i]['fin'] == 'length' or B_[i]['fin'] == 'length':
            m = min(len(x), len(y)); return x[:m] == y[:m]
        return False
    return {'ids': use, 'n': len(use), 'pt_same': pt_same, 'n_all': len(ids), 'text_same': sum(text_same(i) for i in use), 'ans_diff': [A_[i]['a'] != B_[i]['a'] for i in use],
            'flip': [A_[i]['s'] != B_[i]['s'] for i in use], 'sa': [A_[i]['s'] for i in use], 'sb': [B_[i]['s'] for i in use]}
def wil(k, n):
    if n == 0: return (float('nan'),) * 2
    z = 1.96; p = k / n; d = 1 + z * z / n; c = p + z * z / (2 * n); h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (c - h) / d, (c + h) / d
def bootq(ids, f, B=2000, seed=5):
    rnd = random.Random(seed); n = len(ids); v = []
    for _ in range(B):
        x = f([rnd.randrange(n) for _ in range(n)])
        if x == x: v.append(x)
    v.sort()
    return (f(list(range(n))), v[int(.025 * len(v))], v[int(.975 * len(v))]) if v else (float('nan'),) * 3

print('== 1. greedy replicates: identical prompt, temperature 0, same weights. Name(slots). Text equality is judged up to the smaller cap.')
print('%-13s %-13s %-20s %4s %9s %13s %22s %10s %6s' % ('run a', 'run b', 'task', 'n', 'same text', 'answer differs', '95% CI (Wilson)', 'score flips', 'd acc'))
PAIRS = [('base(16)', 'b0(12)'), ('base(16)', 'trace(8)'), ('b0(12)', 'trace(8)'), ('base(16)', 'kv(4)'), ('b0(12)', 'kv(4)'), ('trace(8)', 'kv(4)'),
         ('long(4)', 'kv(4)'), ('slot(1)', 'ngram(1)'), ('slot(1)', 'spec(1)'), ('spec(1)', 'specng(1)'), ('spec(1)', 'draft06(1)'), ('spec(1)', 'draft17(1)'), ('ngram(1)', 'specng(1)'),
         ('spec(1)', 'base(16)'), ('spec(1)', 'kv(4)'), ('q3(16)', 'casc-q3(16)')]
REC = []
for a, b in PAIRS:
    for t in TASKS:
        r = pair(a, b, t)
        if not r or r['n'] < 10: continue
        k = sum(r['ans_diff']); lo, hi = wil(k, r['n'])
        num = r['sa'] and isinstance(r['sa'][0], (int, float))
        fl = sum(1 for x, y in zip(r['sa'], r['sb']) if x != y)
        print('%-13s %-13s %-20s %4d %8.1f%% %12.1f%% %22s %10d %+6.1f' % (a, b, t, r['n'], 100 * r['text_same'] / r['n'], 100 * k / r['n'], '[%.1f, %.1f]' % (100 * lo, 100 * hi), fl, 100 * (mean(r['sb']) - mean(r['sa']))))
        REC.append((a, b, t, r))

print('\n== 2. slots and flip rate (Q8_0; reasoning tasks; pairs pooled by the two slot counts)')
pool = collections.defaultdict(lambda: [0, 0, 0])
for a, b, t, r in REC:
    if RUNS[a][3] != 'Q8_0' or t not in ('gsm8k', 'math500', 'mmlu', 'mmlupro'): continue
    key = (t, tuple(sorted((RUNS[a][1], RUNS[b][1]), reverse=True)))
    pool[key][0] += r['n']; pool[key][1] += sum(r['ans_diff']); pool[key][2] += r['n'] - r['text_same']
for (t, sl) in sorted(pool):
    n, k, tx = pool[(t, sl)]; lo, hi = wil(k, n)
    print('   %-8s slots %2d vs %2d: n=%4d text differs %5.1f%%  answer differs %5.1f%% [%.1f, %.1f]' % (t, sl[0], sl[1], n, 100 * tx / n, 100 * k / n, 100 * lo, 100 * hi))

print('\n== 2b. text divergence as a per-token hazard: events = pairs whose texts split, exposure = tokens generated before the split (or the shorter output if no split)')
print('%-13s %-13s %-20s %4s %10s %12s %22s %18s %24s' % ('run a', 'run b', 'task', 'n', 'diverged', 'median split', 'splits per 1000 tokens', 'half-life (tokens)', 'answer flips | diverged'))
for a, b, t, r in REC:
    A_, B_ = D[(a, t)], D[(b, t)]; ev = 0; expo = 0.0; pos = []; fl_d = 0
    for i, dis in zip(r['ids'], r['ans_diff']):
        x, y = A_[i], B_[i]; k = first_div(x['c'], y['c']); m = min(len(x['c']), len(y['c']))
        tpc = x['ct'] / max(len(x['c']), 1)
        if k < m or (x['c'] != y['c'] and x['fin'] == 'stop' and y['fin'] == 'stop'):
            ev += 1; expo += k * tpc; pos.append(k * tpc); fl_d += dis
        else: expo += m * tpc
    if not ev: 
        print('%-13s %-13s %-20s %4d %9.1f%% %12s %22s %18s %24s' % (a, b, t, r['n'], 0, '-', '0 (exposure %.0f tok)' % expo, '-', '-')); continue
    h = ev / expo; se = h / math.sqrt(ev)
    print('%-13s %-13s %-20s %4d %9.1f%% %12.0f %22s %18.0f %24s' % (a, b, t, r['n'], 100 * ev / r['n'], median(pos), '%.2f [%.2f, %.2f]' % (1000 * h, 1000 * (h - 1.96 * se), 1000 * (h + 1.96 * se)), math.log(2) / h, '%.1f%% (%d/%d)' % (100 * fl_d / ev, fl_d, ev)))

print('\n== 3. flip vs correctness on the replicate pairs (served = run a and run b in turn; questions resampled)')
print('%-13s %-13s %-9s %4s %11s %16s %16s %22s %12s %12s' % ('run a', 'run b', 'task', 'n', 'agree share', 'acc when agree', 'acc when differ', 'AUC flip -> wrong', 'TPR', 'FPR'))
def det(sa, sb, dis, idx):
    W = ag = acc_ag = nd = acc_d = wr = wr_d = rt = rt_d = 0
    for i in idx:
        for s in (sa[i], sb[i]):
            W += 1
            if dis[i]: nd += 1; acc_d += s
            else: ag += 1; acc_ag += s
            if s: rt += 1; rt_d += dis[i]
            else: wr += 1; wr_d += dis[i]
    return W, ag, acc_ag, nd, acc_d, wr, wr_d, rt, rt_d
for a, b, t, r in REC:
    if t not in ('gsm8k', 'math500', 'mmlu', 'mmlupro') or r['n'] < 100: continue
    sa, sb, dis = r['sa'], r['sb'], r['ans_diff']
    W, ag, acc_ag, nd, acc_d, wr, wr_d, rt, rt_d = det(sa, sb, dis, range(r['n']))
    def fa(idx):
        W, ag, acc_ag, nd, acc_d, wr, wr_d, rt, rt_d = det(sa, sb, dis, idx)
        return 0.5 + 0.5 * (wr_d / wr - rt_d / rt) if wr and rt else float('nan')
    A_ = bootq(r['ids'], fa)
    print('%-13s %-13s %-9s %4d %10.1f%% %15.1f%% %15s %22s %11.1f%% %11.1f%%' % (a, b, t, r['n'], 100 * ag / W, 100 * acc_ag / ag, ('%.1f%% (n=%d)' % (100 * acc_d / nd, nd // 2)) if nd else '-', fmt(A_, 1, 3), 100 * wr_d / max(wr, 1), 100 * rt_d / max(rt, 1)))

print('\n== 4. pooled over the Q8_0 replicate sets per task: number of repeats k (all subsets of the available runs; served = first run of the subset)')
SETS = {'gsm8k': ['base(16)', 'b0(12)', 'trace(8)'], 'math500': ['base(16)', 'b0(12)', 'trace(8)'], 'mmlupro': ['base(16)', 'b0(12)', 'trace(8)'], 'mmlu': ['base(16)', 'kv(4)']}
THINK = {}
for t in ['gsm8k', 'math500', 'mmlu', 'mmlupro']:
    p = OUT + '/baseline/Q8_0/think/%s.jsonl' % t
    THINK[t] = {}
    for l in open(p):
        r = json.loads(l); THINK[t][r['id']] = {'s': r['score'], 'ct': r['completion_tokens'], 'pt': r['prompt_tokens'], 'fin': r['finish_reason']}
B128 = {}
for t in ['gsm8k', 'math500', 'mmlupro']:
    B128[t] = {}
    for l in open(OUT + '/thinkingbudget/budget-128/think/%s.jsonl' % t):
        r = json.loads(l); B128[t][r['id']] = {'a': X.extract(r['kind'], r['content']), 's': r['score'], 'ct': r['completion_tokens'], 'pt': r['prompt_tokens']}
def gc(r): return gpu_cost(r['pt'], r['ct'])
for t, names in SETS.items():
    ids = [i for i in D[(names[0], t)] if all(i in D[(n_, t)] for n_ in names) and i in THINK[t]]
    print('   %s: runs %s, n=%d common questions; one greedy run %.1f%%, full thinking (cap 16384) %.1f%%' % (t, ' '.join(names), len(ids), 100 * mean(mean(D[(n_, t)][i]['s'] for n_ in names) for i in ids), 100 * mean(THINK[t][i]['s'] for i in ids)))
    for k in range(2, len(names) + 1):
        subs = list(itertools.permutations(names, k))
        def st(idx):
            W = ag = acc_ag = wr = wr_d = rt = rt_d = pol = tk = gp = h = h_d = nh = nh_d = 0.0
            for j in idx:
                i = ids[j]; th = THINK[t][i]
                for sub in subs:
                    rs = [D[(n_, t)][i] for n_ in sub]; dis = len({r['a'] for r in rs}) > 1; s = rs[0]['s']
                    W += 1; ag += not dis; acc_ag += s * (not dis)
                    if s: rt += 1; rt_d += dis
                    else: wr += 1; wr_d += dis
                    helps = (not s) and th['s']
                    if helps: h += 1; h_d += dis
                    else: nh += 1; nh_d += dis
                    pol += th['s'] if dis else s; tk += sum(r['ct'] for r in rs) + (th['ct'] if dis else 0); gp += sum(gc(r) for r in rs) + (gc(th) if dis else 0)
            return (ag / W, acc_ag / ag if ag else float('nan'), 0.5 + 0.5 * (wr_d / wr - rt_d / rt) if wr and rt else float('nan'), wr_d / wr if wr else float('nan'),
                    0.5 + 0.5 * (h_d / h - nh_d / nh) if h and nh else float('nan'), pol / W, tk / W, gp / W)
        rnd = random.Random(3); n = len(ids); bs = []
        for _ in range(1000): bs.append(st([rnd.randrange(n) for _ in range(n)]))
        pt = st(range(n))
        def ci(j):
            v = sorted(x[j] for x in bs if x[j] == x[j]); return (pt[j], v[int(.025 * len(v))], v[int(.975 * len(v))])
        print('      k=%d: all agree %s | acc when all agree %s | AUC -> wrong %s | errors flagged %s | AUC -> "thinking helps" %s' % (k, fmt(ci(0)), fmt(ci(1)), fmt(ci(2), 1, 3), fmt(ci(3)), fmt(ci(4), 1, 3)))
        print('           policy agree -> no-think, else full thinking: acc %s, tokens %s, GPU-s %s' % (fmt(ci(5)), fmt(ci(6), 1, 0), fmt(ci(7), 1, 2)))
    # reference gates on the same questions
    if t in B128:
        ids2 = [i for i in ids if i in B128[t]]; g = D[('b0(12)', t)]
        def st2(idx):
            W = wr = wr_d = rt = rt_d = h = h_d = nh = nh_d = pol = tk = gp = ag = 0.0
            for j in idx:
                i = ids2[j]; th = THINK[t][i]; a, b = g[i], B128[t][i]; dis = a['a'] != b['a']; s = a['s']
                W += 1; ag += not dis
                if s: rt += 1; rt_d += dis
                else: wr += 1; wr_d += dis
                helps = (not s) and th['s']
                if helps: h += 1; h_d += dis
                else: nh += 1; nh_d += dis
                pol += th['s'] if dis else s; tk += a['ct'] + b['ct'] + (th['ct'] if dis else 0); gp += gc(a) + gc(b) + (gc(th) if dis else 0)
            return (ag / W, 0.5 + 0.5 * (wr_d / wr - rt_d / rt) if wr and rt else float('nan'), 0.5 + 0.5 * (h_d / h - nh_d / nh) if h and nh else float('nan'), pol / W, tk / W, gp / W)
        rnd = random.Random(3); n = len(ids2); bs = [st2([rnd.randrange(n) for _ in range(n)]) for _ in range(1000)]; pt = st2(range(n))
        def ci(j):
            v = sorted(x[j] for x in bs if x[j] == x[j]); return (pt[j], v[int(.025 * len(v))], v[int(.975 * len(v))])
        print('      reference, greedy no-think vs budget-128 run (b0 != b128): agree %s | AUC -> wrong %s | AUC -> "thinking helps" %s | policy acc %s, tokens %s, GPU-s %s' % (fmt(ci(0)), fmt(ci(1), 1, 3), fmt(ci(2), 1, 3), fmt(ci(3)), fmt(ci(4), 1, 0), fmt(ci(5), 1, 2)))
    thk = [THINK[t][i] for i in ids]
    print('      always full thinking: acc %.1f, tokens %.0f, GPU-s %.2f | one greedy run: tokens %.0f, GPU-s %.2f' % (100 * mean(x['s'] for x in thk), mean(x['ct'] for x in thk), mean(gc(x) for x in thk),
          mean(D[(names[1], t)][i]['ct'] for i in ids), mean(gc(D[(names[1], t)][i]) for i in ids)))

print('\n== 5. second model: Q3_K_M weights and Qwen3-1.7B, greedy + 3 samples at T=0.7 from the cascade benchmark (cap 1024, 16 slots); greedy replicate for Q3 = quantization run (cap 4096)')
for short in ('q3', '1.7B'):
    for t in ['gsm8k', 'mmlu', 'mmlupro']:
        S = CASC.get((short, t)); G = D.get(('casc-%s(16)' % short, t)); G2 = D.get(('q3(16)', t)) if short == 'q3' else None
        if not S: continue
        ids = [i for i in G if i in S and len(S[i]) == 3 and (G2 is None or i in G2)]
        def st(idx):
            out = []
            kinds = (['GG'] if G2 else []) + ['SS', 'GS']
            for kd in kinds:
                W = ag = acc_ag = nd = acc_d = wr = wr_d = rt = rt_d = 0.0
                for j in idx:
                    i = ids[j]
                    if kd == 'GG': os_ = [(G[i], G2[i]), (G2[i], G[i])]
                    elif kd == 'SS': os_ = list(itertools.permutations(S[i], 2))
                    else: os_ = [(G[i], s) for s in S[i]]
                    for a, b in os_:
                        w = 1 / len(os_); dis = a['a'] != b['a']; s = a['s']
                        W += w; ag += w * (not dis); acc_ag += w * s * (not dis); nd += w * dis; acc_d += w * s * dis
                        if s: rt += w; rt_d += w * dis
                        else: wr += w; wr_d += w * dis
                out += [ag / W, acc_ag / ag, acc_d / nd if nd else float('nan'), 0.5 + 0.5 * (wr_d / wr - rt_d / rt) if wr and rt else float('nan')]
            if G2: out.append(out[3] - out[7])
            return tuple(out)
        rnd = random.Random(3); n = len(ids); bs = [st([rnd.randrange(n) for _ in range(n)]) for _ in range(1000)]; pt = st(range(n))
        def ci(j):
            v = sorted(x[j] for x in bs if x[j] == x[j]); return (pt[j], v[int(.025 * len(v))], v[int(.975 * len(v))]) if v else (pt[j], float('nan'), float('nan'))
        kinds = (['GG'] if G2 else []) + ['SS', 'GS']
        for q, kd in enumerate(kinds):
            print('   %-5s %-8s n=%d %s: agree %s | acc agree %s | acc differ %s | AUC %s' % (short, t, n, {'GG': 'two greedy    ', 'SS': 'two sampled   ', 'GS': 'greedy+sample '}[kd], fmt(ci(4 * q)), fmt(ci(4 * q + 1)), fmt(ci(4 * q + 2)), fmt(ci(4 * q + 3), 1, 3)))
        if G2: print('   %-5s %-8s AUC two greedy minus two sampled: %s' % (short, t, fmt(ci(12), 1, 3, True)))
