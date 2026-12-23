"""Kill-test (d): the score-flip noise floor of a single run, per task, and which comparisons recorded in this repo fall inside it.
Rerun band: if two runs of ONE configuration flip f0 of n scores (direction random), the accuracy difference between two single runs
has a standard deviation of sqrt(f0)/n from serving nondeterminism alone (question sampling error comes on top)."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import itertools
sys.path.insert(0, ROOT + '/scratch/explore/cross'); import lib as X
d = X.load()       # reads scratch/explore/cross/cache.json (slim rows); nothing is written
TASKS = ['gsm8k', 'math500', 'mmlu', 'mmlupro']
def cmp(a, b, t):
    A_, B_ = d.get(a, {}).get(t), d.get(b, {}).get(t)
    if not A_ or not B_: return None
    ids = [i for i in A_ if i in B_ and A_[i]['pt'] == B_[i]['pt']]
    if len(ids) < 30: return None
    bw = sum(1 for i in ids if A_[i]['score'] > B_[i]['score']); cw = sum(1 for i in ids if A_[i]['score'] < B_[i]['score'])
    return {'n': len(ids), 'b': bw, 'c': cw, 'f': bw + cw, 'd': 100 * (cw - bw) / len(ids), 'ansdiff': sum(1 for i in ids if A_[i]['ans'] != B_[i]['ans'])}
def mcnemar(b, c):
    n = b + c
    if n == 0: return 1.0
    k = min(b, c); p = sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n
    return min(1.0, 2 * p)

print('== 1. rerun noise floor, greedy no-think Q8_0 (same prompt, same weights; runs differ in slots 16/12/8/4)')
REP = [('nothink', 'b0'), ('nothink', 'trace-none'), ('b0', 'trace-none'), ('nothink', 'kv-f16'), ('b0', 'kv-f16'), ('trace-none', 'kv-f16')]
floor = collections.defaultdict(list)
for a, b in REP:
    for t in TASKS:
        r = cmp(a, b, t)
        if r:
            floor[t].append(r)
            print('   %-12s %-12s %-8s n=%3d answers differ %2d, score flips %2d (%.1f%%), accuracy difference %+.1f' % (a, b, t, r['n'], r['ansdiff'], r['f'], 100 * r['f'] / r['n'], r['d']))
print('\n   %-8s %-18s %-26s %-28s %-40s' % ('task', 'flip rate (pooled)', 'flips per 200 questions', 'sd of a 2-run difference', '95% band for |accuracy A - accuracy B|, n=200'))
F0 = {}
for t in TASKS:
    k = sum(r['f'] for r in floor[t]); n = sum(r['n'] for r in floor[t]); rate = k / n; F0[t] = rate
    sd = 100 * math.sqrt(rate * 200) / 200
    print('   %-8s %-18s %-26s %-28s %-40s' % (t, '%.1f%% (%d/%d)' % (100 * rate, k, n), '%.1f (range %s)' % (200 * rate, '-'.join(str(round(200 * r['f'] / r['n'])) for r in sorted(floor[t], key=lambda r: r['f'] / r['n'])[::max(1, len(floor[t]) - 1)])), '%.2f points' % sd, '+-%.1f points' % (1.96 * sd)))

print('\n== 2. thinking runs with a fixed seed (T=0.6, cap 4096) are not repeatable either: baseline think-cap4096 vs the strong model of the cascade benchmark (same request)')
# the cascade benchmark stored the strong answers of an EARLIER baseline thinking run (cap 4096, seed 0); think4096 is a later run of the same request
TH = [('think4096', 'casc-Q3/strong')]
tfloor = collections.defaultdict(list)
for a, b in TH:
    for t in TASKS:
        A_, B_ = d.get(a, {}).get(t), d.get(b, {}).get(t)
        if not A_ or not B_: continue
        ids = [i for i in A_ if i in B_ and A_[i]['pt'] == B_[i]['pt']]
        if len(ids) < 30: continue
        dis = [A_[i]['ans'] != B_[i]['ans'] for i in ids]; fl = sum(A_[i]['score'] != B_[i]['score'] for i in ids)
        ag = [i for i, x in zip(ids, dis) if not x]; df = [i for i, x in zip(ids, dis) if x]
        acc = lambda idx: 100 * mean((A_[i]['score'] + B_[i]['score']) / 2 for i in idx) if idx else float('nan')
        tr = sum(A_[i]['fin'] == 'length' or B_[i]['fin'] == 'length' for i in df)
        tfloor[t].append((fl, len(ids)))
        print('   %-16s %-18s %-8s n=%3d answers differ %2d (%.1f%%), score flips %2d; accuracy when equal %.1f, when different %.1f (%d of the differing pairs contain a truncated run)' % (
            a, b, t, len(ids), sum(dis), 100 * sum(dis) / len(ids), fl, acc(ag), acc(df), tr))
TF0 = {t: sum(f for f, _ in v) / sum(n for _, n in v) for t, v in tfloor.items()}
# seed-to-seed flips of thinking (stage-B data, different seeds)
for task in ('gsmsym', 'mmlupro'):
    var, runs = load_votedata(task); fl = n = 0
    for v, R in runs.items():
        th = R['think']
        for a, b in itertools.combinations(th, 2): fl += a['score'] != b['score']; n += 1
    print('   different seeds, stage-B %s (cap 8192): score flips between two thinking runs %.1f%% (%d pairs)' % (task, 100 * fl / n, n))
    TF0['seed-' + task] = fl / n
SEEDF = {'gsm8k': TF0['seed-gsmsym'], 'mmlupro': TF0['seed-mmlupro']}

print('\n== 3. comparisons recorded in this repo against the rerun band (band = 1.96*sqrt(f0*n)/n with the task flip rate f0 from 1.; "excess flips" = flips beyond what a rerun gives)')
print('%-26s %-26s %-8s %4s %14s %8s %12s %14s %12s %s' % ('config A', 'config B', 'task', 'n', 'flips (A>B/B>A)', 'd acc', 'rerun band', 'rerun flips', 'McNemar p', 'verdict'))
COMP = [('nothink', 'Q6_K/nothink'), ('nothink', 'Q4_K_M/nothink'), ('nothink', 'Q3_K_M/nothink'), ('nothink', 'Q2_K/nothink'), ('Q6_K/nothink', 'Q4_K_M/nothink'), ('Q4_K_M/nothink', 'Q3_K_M/nothink'), ('Q3_K_M/nothink', 'Q2_K/nothink'),
        ('kv-f16', 'kv-q8_0'), ('kv-f16', 'kv-q4_0'), ('kv-q8_0', 'kv-q4_0')]
tally = collections.Counter(); rows = []
for a, b in COMP:
    for t in TASKS:
        r = cmp(a, b, t)
        if not r: continue
        f0 = F0[t]; band = 100 * 1.96 * math.sqrt(f0 * r['n']) / r['n']; exp = f0 * r['n']
        p = mcnemar(r['b'], r['c'])
        inside = abs(r['d']) <= band
        # is the flip count itself above a rerun? Poisson upper 97.5% bound of the rerun count
        up = exp + 1.96 * math.sqrt(exp) + 1
        v = ('INSIDE the rerun band' if inside else 'outside') + ('; flips no more than a rerun' if r['f'] <= up else '; more flips than a rerun')
        tally[('nothink', inside)] += 1; tally[('nothink-flips', r['f'] <= up)] += 1
        if p < 0.05: tally[('nothink-sig', inside)] += 1
        print('%-26s %-26s %-8s %4d %14s %+8.1f %12s %14s %12.3f %s' % (a, b, t, r['n'], '%d (%d/%d)' % (r['f'], r['b'], r['c']), r['d'], '+-%.1f' % band, '%.1f' % exp, p, v))
print('   no-think comparisons: %d of %d have an accuracy difference inside the rerun band; %d of %d have no more score flips than a rerun' % (
    tally[('nothink', True)], tally[('nothink', True)] + tally[('nothink', False)], tally[('nothink-flips', True)], tally[('nothink-flips', True)] + tally[('nothink-flips', False)]))

print('\n   thinking comparisons (band from the seed-to-seed flip rate of stage B: GSM-Symbolic for GSM8K, MMLU-Pro for MMLU-Pro; MATH-500 and MMLU have no thinking replicate, the MMLU-Pro rate is used and marked *)')
TC = [('b128', 'b256'), ('b256', 'b512'), ('b512', 'b1024'), ('b1024', 'b2048'), ('b2048', 'think'), ('b128', 'think'), ('b512', 'think'), ('estimate', 'think'), ('route', 'think'),
      ('think', 'Q6_K/think'), ('think', 'Q4_K_M/think'), ('think', 'Q3_K_M/think'), ('think', 'Q2_K/think'), ('think4096', 'think')]
for a, b in TC:
    for t in TASKS:
        r = cmp(a, b, t)
        if not r: continue
        f0 = SEEDF.get(t, SEEDF['mmlupro']); star = '' if t in SEEDF else '*'
        band = 100 * 1.96 * math.sqrt(f0 * r['n']) / r['n']; exp = f0 * r['n']; p = mcnemar(r['b'], r['c']); inside = abs(r['d']) <= band
        up = exp + 1.96 * math.sqrt(exp) + 1
        v = ('INSIDE the rerun band' if inside else 'outside') + ('; flips no more than a rerun' if r['f'] <= up else '; more flips than a rerun')
        tally[('think', inside)] += 1
        print('%-26s %-26s %-8s %4d %14s %+8.1f %12s %14s %12.3f %s' % (a, b, t, r['n'], '%d (%d/%d)' % (r['f'], r['b'], r['c']), r['d'], '+-%.1f%s' % (band, star), '%.1f' % exp, p, v))
print('   thinking comparisons: %d of %d inside the rerun band' % (tally[('think', True)], tally[('think', True)] + tally[('think', False)]))

print('\n== 4. what n makes the rerun band smaller than a difference worth reporting? band(n) = 1.96*sqrt(f0/n); and with r runs per configuration averaged: band/sqrt(r)')
for t in TASKS:
    f0 = F0[t]
    print('   %-8s f0=%.1f%%: n=200 +-%.1f | n=500 +-%.1f | n=1000 +-%.1f | n=2000 +-%.1f points;  n=200 with 3 runs each +-%.1f, 5 runs each +-%.1f' % (
        t, 100 * f0, *(100 * 1.96 * math.sqrt(f0 / n) for n in (200, 500, 1000, 2000)), 100 * 1.96 * math.sqrt(f0 / 200 / 3), 100 * 1.96 * math.sqrt(f0 / 200 / 5)))
    print('            binomial question-sampling error of a paired difference with the same flip rate is of the same form; for reference the unpaired 95%% half-width of one accuracy of 75%% at n=200 is +-%.1f' % (100 * 1.96 * math.sqrt(.75 * .25 / 200)))
