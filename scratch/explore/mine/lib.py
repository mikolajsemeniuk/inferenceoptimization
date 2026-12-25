# Shared code for the "mine" study: loads every thinking arm of the grid, the cost model of route/common.py,
# and the evaluation standard of route/route.py (gain over the upper convex hull of fixed arms at equal server
# cost, bootstrap over questions, split-half selection). Offline only.
import sys, json, glob, re, random, math
sys.path.insert(0, "/home/mikolajsemeniuk/Projects/inferenceoptimizationbench/scratch/explore/route")
from common import ROOT, load, step, decode, prefill, PRE, EMBED_S, f1, norm, auc, mean

RATIO = ["embedding-0.50", "embedding-0.25", "embedding-0.10", "embedding-0.05", "bm25-0.25"]
BUDGET = ["embedding-b4500", "embedding-b3000", "embedding-b2000", "embedding-b1000"]
ARMS = ["full"] + RATIO + BUDGET                    # all fixed thinking arms, all go into the hull
SHORT = lambda t: t.replace("embedding-", "")
# the word held on the command line switches to the fresh questions (output/explore/held); arms that are not
# finished there (fewer than 200 rows) are dropped, so only scripts that cope with missing arms run (s9b)
BASE = "held" if "held" in sys.argv else "reread"
T = {t: load(t, "think", BASE) for t in ARMS}
T = {t: d for t, d in T.items() if len(d) >= 200}
ARMS = [t for t in ARMS if t in T]
N = {t: load(t, "nothink", BASE) for t in ["full"] + RATIO}
N = {t: d for t, d in N.items() if len(d) >= 200 and set(d) >= set.intersection(*[set(x) for x in T.values()])}
IDS = sorted(set.intersection(*[set(d) for d in T.values()]))
TASK = {i: T["full"][i]["task"].replace("longbench-", "") for i in IDS}
GOLD = {i: T["full"][i]["answers"] for i in IDS}
KS = [1, 4, 12]

def questions():
    q = {}
    for name in ("hotpotqa", "2wikimqa", "musique"):
        for l in open(f"/home/mikolajsemeniuk/Projects/inferenceoptimizationbench/datasets/zai-org/LongBench/data/{name}.jsonl"):
            r = json.loads(l); q[f"longbench-{name}-{r['_id']}"] = r
    return q

def run_cost(t, i, k, embed=True, mode="think"):
    """cold server seconds of one run of arm t on question i with k busy slots"""
    r = (T if mode == "think" else N)[t][i]
    return (EMBED_S if (embed and t != "full") else 0) + prefill(r["prompt_tokens"], k) + decode(r["prompt_tokens"], r["completion_tokens"], k)

def fixed_points(k, sample, arms=ARMS):
    return [(mean([run_cost(t, i, k) for i in sample]), mean([T[t][i]["score"] for i in sample])) for t in arms]

def hull(points):
    pts = sorted(points); h = []
    for p in pts:
        while len(h) >= 2 and (h[-1][0]-h[-2][0])*(p[1]-h[-2][1]) - (h[-1][1]-h[-2][1])*(p[0]-h[-2][0]) >= 0: h.pop()
        h.append(p)
    top = max(h, key=lambda p: p[1]); h = [p for p in h if p[0] <= top[0]]
    def at(c):
        if c <= h[0][0]: return h[0][1]
        if c >= h[-1][0]: return h[-1][1]
        for a, b in zip(h, h[1:]):
            if a[0] <= c <= b[0]: return a[1] + (b[1]-a[1]) * (c-a[0]) / (b[0]-a[0])
    return at

# A policy is a dict question -> (cost at k, score). Costs are precomputed per k: pol[k][i] = (cost, f1).
KS_ALL = [1, 2, 4, 12]   # fixed-arm costs are precomputed for these; KS is what report() prints
_FX = {k: {t: {i: (run_cost(t, i, k), T[t][i]["score"]) for i in IDS} for t in ARMS} for k in KS_ALL}
# strict hull: the no-thinking arms are fixed arms too; they extend the hull to the cheap end. Off by default
# (route.py standard = thinking arms only); scripts whose policies live below the cheapest thinking arm switch it on.
_NX = {k: {t: {i: (run_cost(t, i, k, mode="nothink"), N[t][i]["score"]) for i in IDS} for t in N} for k in KS_ALL}
STRICT = ["strict" in sys.argv]   # pass the word strict on the command line of any script
def hull_on(k, sample):
    pts = [(mean([_FX[k][t][i][0] for i in sample]), mean([_FX[k][t][i][1] for i in sample])) for t in ARMS]
    if STRICT[0]: pts += [(mean([_NX[k][t][i][0] for i in sample]), mean([_NX[k][t][i][1] for i in sample])) for t in N]
    return hull(pts)
def gain(pol_k, k, sample, h=None):
    """policy F1 minus the hull of the fixed arms at the policy's mean cost, both on `sample`"""
    c = mean([pol_k[i][0] for i in sample]); f = mean([pol_k[i][1] for i in sample])
    return f - (h or hull_on(k, sample))(c), c, f

def boot(pol_k, k, n=1000, seed=7):
    rnd = random.Random(seed)
    g = sorted(gain(pol_k, k, rnd.choices(IDS, k=len(IDS)))[0] for _ in range(n))
    return g[int(0.025 * n)], g[int(0.975 * n) - 1]

def split_half(configs, k, splits=20, seed=3, stratify=True):
    """configs: list of (name, pol) with pol[k][i] = (cost, f1). Choose the best config by gain on one half,
    score it on the other half. Returns mean, min, max of held-out gain and how often each config was chosen."""
    rnd = random.Random(seed); out = []; chosen = {}
    for _ in range(splits):
        if stratify:
            a, b = [], []
            for task in sorted(set(TASK.values())):
                s = [i for i in IDS if TASK[i] == task]; rnd.shuffle(s); a += s[:len(s)//2]; b += s[len(s)//2:]
        else:
            s = IDS[:]; rnd.shuffle(s); a, b = s[:len(s)//2], s[len(s)//2:]
        for tr, te in ((a, b), (b, a)):
            h = hull_on(k, tr)
            name, pol = max(configs, key=lambda c: gain(c[1][k], k, tr, h)[0])
            chosen[name] = chosen.get(name, 0) + 1
            out.append(gain(pol[k], k, te)[0])
    return mean(out), min(out), max(out), sorted(chosen.items(), key=lambda x: -x[1])

def report(title, configs, top=5, splits=20):
    """in-sample best configs with bootstrap interval, then split-half over the whole config family"""
    print(f"\n### {title}  ({len(configs)} configurations)")
    res = {}
    for k in KS:
        fx = sorted((round(_FX_mean(k, t)[0], 2), round(_FX_mean(k, t)[1], 3), SHORT(t)) for t in ARMS)
        h = hull_on(k, IDS)
        ranked = sorted(configs, key=lambda c: -gain(c[1][k], k, IDS, h)[0])
        print(f"  k={k}:")
        for name, pol in ranked[:top]:
            g, c, f = gain(pol[k], k, IDS); lo, hi = boot(pol[k], k, 600)
            print(f"    {name:58} cost {c:6.2f}s F1 {f:.3f}  gain {100*g:+5.1f} [{100*lo:+5.1f},{100*hi:+5.1f}]")
        m, lo2, hi2, ch = split_half(configs, k, splits)
        print(f"    split-half (choose on half, score on other, {2*splits} evaluations): {100*m:+5.1f} pts (min {100*lo2:+5.1f}, max {100*hi2:+5.1f}); most chosen: {ch[0][0]} x{ch[0][1]}")
        name, pol = ranked[0]; g, c, f = gain(pol[k], k, IDS); lo, hi = boot(pol[k], k, 600)
        res[k] = (name, g, lo, hi, m, lo2, hi2, c, f)
    return res

def _FX_mean(k, t):
    return mean([_FX[k][t][i][0] for i in IDS]), mean([_FX[k][t][i][1] for i in IDS])

def score_of(ans, i):
    return max(f1(ans, g) for g in GOLD[i])

# answer agreement between two final answers
def toks(s): return norm(s).split()
def agree(a, b, mode="f1", thr=0.5):
    if mode == "f1": return f1(a, b) >= thr
    ta, tb = toks(a), toks(b)
    if not ta or not tb: return ta == tb
    common = sum(min(ta.count(w), tb.count(w)) for w in set(ta))
    if mode == "overlap": return common / min(len(ta), len(tb)) >= thr      # shorter answer contained in longer
    if mode == "exact": return ta == tb
    raise ValueError(mode)
