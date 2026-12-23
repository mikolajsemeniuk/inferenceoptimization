"""Shared helpers for the vet-flips analysis. Stdlib only. Read-only on output/."""
import json, os, random, math, collections
ROOT = '/home/mikolajsemeniuk/Projects/inferenceoptimizationbench'
OUT = ROOT + '/output'
A, B, C = 0.03580123128745739, 0.000873859665233807, 1.1405401223653274e-06   # scratch/explore/cross/stepmodel.json

def gpu_cost(p, g, k=12):
    """GPU-seconds attributable to one request generating g tokens after p prompt tokens in a batch of k (cross/sim.py)."""
    return g * (A / k + B) + C * (p * g + g * (g - 1) / 2)

def mean(x):
    x = list(x); return sum(x) / len(x) if x else float('nan')
def median(x):
    s = sorted(x); n = len(s)
    return float('nan') if n == 0 else (s[n // 2] if n % 2 else (s[n // 2 - 1] + s[n // 2]) / 2)

def auc(pos, neg):
    """P(score of a positive > score of a negative) + 0.5 ties. pos/neg: lists of scores."""
    if not pos or not neg: return float('nan')
    c = collections.Counter(neg); keys = sorted(c); below = {}; run = 0
    for k in keys: below[k] = run; run += c[k]
    s = 0.0
    for p in pos:
        if p in c: s += below[p] + 0.5 * c[p]
        else:
            # count negatives below p
            lo, hi = 0, len(keys)
            while lo < hi:
                m = (lo + hi) // 2
                if keys[m] < p: lo = m + 1
                else: hi = m
            s += below[keys[lo]] if lo < len(keys) else run
    return s / (len(pos) * len(neg))

def boot(groups, stat, B=2000, seed=11):
    """Cluster bootstrap. groups: dict problem -> list of items. stat(list of items) -> float or tuple of floats.
    Returns (point, lo, hi) per component."""
    keys = sorted(groups); rnd = random.Random(seed)
    allitems = [it for k in keys for it in groups[k]]
    pt = stat(allitems); tup = isinstance(pt, tuple)
    if not tup: pt = (pt,)
    res = [[] for _ in pt]
    for _ in range(B):
        items = []
        for _ in keys: items.extend(groups[keys[rnd.randrange(len(keys))]])
        v = stat(items)
        if not tup: v = (v,)
        for i, x in enumerate(v):
            if x == x: res[i].append(x)
    out = []
    for i, p in enumerate(pt):
        r = sorted(res[i])
        out.append((p, r[int(0.025 * len(r))], r[min(len(r) - 1, int(0.975 * len(r)))]) if r else (p, float('nan'), float('nan')))
    return out if tup else out[0]

def fmt(t, scale=100, d=1, sign=False):
    f = '%+.{0}f [%+.{0}f, %+.{0}f]'.format(d) if sign else '%.{0}f [%.{0}f, %.{0}f]'.format(d)
    return f % (t[0] * scale, t[1] * scale, t[2] * scale)

def load_votedata(task):
    var = {}
    for l in open('%s/votedata/%s/variants.jsonl' % (OUT, task)):
        v = json.loads(l); var[v['id']] = v
    runs = collections.defaultdict(lambda: collections.defaultdict(list))
    for l in open('%s/votedata/%s/runs.jsonl' % (OUT, task)):
        r = json.loads(l)
        if r.get('error'): continue
        r.pop('logprobs', None)
        runs[r['variant']][r['mode']].append(r)
    for v in runs:
        for m in ('think', 'nothink'): runs[v][m].sort(key=lambda r: r['seed'])
    return var, runs

def first_div(a, b):
    m = min(len(a), len(b)); k = 0
    while k < m and a[k] == b[k]: k += 1
    return k
