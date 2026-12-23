import json, os, re, random, collections
ROOT = '/home/mikolajsemeniuk/Projects/inferenceoptimizationbench'
def load(task):
    V = {}
    for l in open(f'{ROOT}/output/votedata/{task}/variants.jsonl'):
        v = json.loads(l); V[v['id']] = v
    R = []
    for l in open(f'{ROOT}/output/votedata/{task}/runs.jsonl'):
        r = json.loads(l)
        v = V[r['variant']]
        r['problem'] = v['problem']; r['cls'] = v['class']; r['phrasing'] = v['phrasing']; r['gold'] = v['answers']; r['kind'] = v['kind']
        R.append(r)
    return V, R
def loadj(path):
    return [json.loads(l) for l in open(path)]
def toks(text):  # rough token estimate
    return int(len(text.split()) * 1.3)
def boot_ci(per_problem, stat, B=2000, seed=0):
    """per_problem: dict problem -> list of items; stat: fn(list of items)->float. Bootstrap over problems."""
    rng = random.Random(seed)
    keys = list(per_problem)
    vals = []
    for _ in range(B):
        items = []
        for _ in keys:
            items.extend(per_problem[rng.choice(keys)])
        try:
            vals.append(stat(items))
        except ZeroDivisionError:
            pass
    vals.sort()
    return vals[int(0.025*len(vals))], vals[int(0.975*len(vals))-1]
def mean(x):
    x = list(x)
    return sum(x)/len(x) if x else float('nan')
def auc(pos, neg):
    # P(pos > neg) + 0.5 ties, via rank
    allv = sorted([(v,1) for v in pos] + [(v,0) for v in neg])
    n1, n0 = len(pos), len(neg)
    if not n1 or not n0: return float('nan')
    i = 0; rsum = 0.0
    while i < len(allv):
        j = i
        while j < len(allv) and allv[j][0] == allv[i][0]: j += 1
        r = (i + j + 1) / 2.0
        for k in range(i, j):
            if allv[k][1]: rsum += r
        i = j
    return (rsum - n1*(n1+1)/2) / (n1*n0)
def split_problems(problems, seed=0):
    ps = sorted(set(problems)); random.Random(seed).shuffle(ps)
    h = len(ps)//2
    return set(ps[:h]), set(ps[h:])
