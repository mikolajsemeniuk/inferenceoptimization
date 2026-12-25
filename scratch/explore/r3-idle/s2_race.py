# Direction (b): race n continuations of ONE request on idle slots and serve the first to finish (First Finish
# Search), costed in server seconds with the step law. Two data sets:
#   A. short prompt, long thinking: 5 thinking seeds per question (output/votedata, GSM-Symbolic and MMLU-Pro, cap 8192).
#      This is the real "same prompt, n seeds" case that llama-server serves with one request and `n_cmpl` = n:
#      the prompt is read once, every stream then pays its own context in every step.
#   B. LongBench: no seeds were recorded. Proxy = pairs of arms with the same prompt size but different passages
#      (b3000, embedding 25%, BM25 25%); the diversity of two seeds is smaller, so a second estimate shrinks the
#      step saving to the seed-to-seed level measured in A.
# c = questions in service; a race raises the generating slots to c*n. usage: python3 -I s2_race.py
import json, sys, random, itertools, math
sys.path.insert(0, "/home/mikolajsemeniuk/Projects/inferenceoptimizationbench/scratch/explore/route")
from common import ROOT, load, mean, PRE
REPO = "/home/mikolajsemeniuk/Projects/inferenceoptimizationbench/"
F, TAU, KAPPA = 36.2, 0.32, 0.619
step = lambda k, C: (F + k * (TAU + KAPPA * C)) / 1000          # seconds, C in thousands of tokens
def pre_rate(k):
    ks = sorted(PRE)
    if k in PRE: return PRE[k]
    if k > ks[-1]: return PRE[ks[-1]]
    lo = max(x for x in ks if x < k); hi = min(x for x in ks if x > k)
    return PRE[lo] + (PRE[hi] - PRE[lo]) * (k - lo) / (hi - lo)
def single(P, T, c):                                             # server seconds of one run with c busy slots
    return P / pre_rate(c) + T * step(c, (P + T / 2) / 1000) / c
def race(P, Ts, c, shared=True):                                 # n streams, all stopped when the shortest ends
    n = len(Ts); k = c * n; t = min(Ts)
    return (1 if shared else n) * P / pre_rate(k if not shared else c) + n * t * step(k, (P + t / 2) / 1000) / k
def ci(f, units, n=1000, seed=3):
    rnd = random.Random(seed); v = sorted(f(rnd.choices(units, k=len(units))) for _ in range(n))
    return v[int(0.025 * n)], v[int(0.975 * n) - 1]

print("A. n thinking seeds of the same prompt, first to finish wins (5 seeds recorded, all subsets of size n)")
for task in ("gsmsym", "mmlupro"):
    prob = {}
    for l in open(REPO + f"output/votedata/{task}/variants.jsonl"):
        v = json.loads(l); prob[v["id"]] = v["problem"]
    runs = {}
    for l in open(REPO + f"output/votedata/{task}/runs.jsonl"):
        r = json.loads(l)
        if r["mode"] == "think": runs.setdefault(r["variant"], {})[r["seed"]] = r
    V = [v for v, d in runs.items() if len(d) >= 5 and v in prob]
    seeds = sorted(runs[V[0]])[:5]
    byp = {}
    for v in V: byp.setdefault(prob[v], []).append(v)
    P = list(byp)
    T = lambda v, s: runs[v][s]["completion_tokens"]
    cut = mean([runs[v][s]["finish_reason"] == "length" for v in V for s in seeds])
    # seed-to-seed spread of the thinking length
    lg = [[math.log(max(T(v, s), 1)) for s in seeds] for v in V]
    def corr(a, b):
        ma, mb = mean(a), mean(b); return sum((x - ma) * (y - mb) for x, y in zip(a, b)) / math.sqrt(sum((x - ma) ** 2 for x in a) * sum((y - mb) ** 2 for y in b))
    cs = [corr([x[i] for x in lg], [x[j] for x in lg]) for i, j in itertools.combinations(range(5), 2)]
    print(f"\n== {task}: {len(V)} questions in {len(P)} problems, prompt {mean([runs[v][seeds[0]]['prompt_tokens'] for v in V]):.0f} tokens, output {mean([T(v, s) for v in V for s in seeds]):.0f} tokens, "
          f"cut at the cap {100*cut:.1f}% of runs, correlation of log length between seeds {mean(cs):.2f} ==")
    base_acc = mean([runs[v][s]["score"] for v in V for s in seeds])
    for n in (2, 3, 5):
        subs = list(itertools.combinations(seeds, n))
        def stats(ps, c):
            vs = [v for p in ps for v in byp[p]]
            acc = mean([runs[v][min(S, key=lambda s: T(v, s))]["score"] for v in vs for S in subs])
            ref = mean([runs[v][s]["score"] for v in vs for s in seeds])
            rc = mean([race(runs[v][S[0]]["prompt_tokens"], [T(v, s) for s in S], c) for v in vs for S in subs])
            sc = mean([single(runs[v][s]["prompt_tokens"], T(v, s), c) for v in vs for s in seeds])
            steps = mean([min(T(v, s) for s in S) for v in vs for S in subs]) / mean([T(v, s) for v in vs for s in seeds])
            return acc - ref, rc / sc, steps
        row = f"  first of {n}:"
        d, _, st = stats(P, 1); lo, hi = ci(lambda u: stats(u, 1)[0], P, 400)
        row += f" accuracy {100*(base_acc+d):.1f} vs {100*base_acc:.1f} single ({100*d:+.1f} [{100*lo:+.1f}, {100*hi:+.1f}]); steps to finish {st:.2f}x; server seconds vs one run:"
        for c in (1, 2, 4, 6, 12):
            if c * n > 12 and c != 12: continue
            _, r, _ = stats(P, c); lo, hi = ci(lambda u: stats(u, c)[1], P, 200)
            row += f" c={c}: {r:.2f}x [{lo:.2f}, {hi:.2f}]{'*' if c*n > 12 else ''}"
        print(row)
    # the same without questions where any seed hit the cap: is the gain only avoided truncation?
    clean = [v for v in V if all(runs[v][s]["finish_reason"] != "length" for s in seeds)]
    for n in (2, 5):
        subs = list(itertools.combinations(seeds, n))
        acc = mean([runs[v][min(S, key=lambda s: T(v, s))]["score"] for v in clean for S in subs]); ref = mean([runs[v][s]["score"] for v in clean for s in seeds])
        st = mean([min(T(v, s) for s in S) for v in clean for S in subs]) / mean([T(v, s) for v in clean for s in seeds])
        print(f"  no run at the cap ({len(clean)} questions), first of {n}: accuracy {100*acc:.1f} vs {100*ref:.1f}; steps {st:.2f}x")
print("  * = more than 12 generating slots, outside the range the step law was fitted on")

print("\nB. LongBench proxy: two runs with the same prompt size (different passages), first to finish wins")
T = {t: load(t, "think") for t in ("embedding-b3000", "embedding-0.25", "bm25-0.25", "full", "embedding-b4500")}
IDS = sorted(set.intersection(*[set(d) for d in T.values()]))
def pair(a, b, shared, shrink=1.0):
    """shrink < 1 moves the shorter run toward the mean of the two (seed-like diversity); F1 is then unknown"""
    def stats(ids, c):
        rc = sc = 0; f = fr = 0
        for i in ids:
            ra, rb = T[a][i], T[b][i]; Pm = (ra["prompt_tokens"] + rb["prompt_tokens"]) / 2
            ta, tb = ra["completion_tokens"], rb["completion_tokens"]; m = (ta + tb) / 2; lo = m - shrink * (m - min(ta, tb))
            rc += race(Pm, [lo, lo], c, shared); sc += (single(ra["prompt_tokens"], ta, c) + single(rb["prompt_tokens"], tb, c)) / 2
            w = ra if ta <= tb else rb; f += w["score"]; fr += (ra["score"] + rb["score"]) / 2
        return rc / sc, (f - fr) / len(ids)
    return stats
for a, b in (("embedding-b3000", "embedding-0.25"), ("embedding-b3000", "bm25-0.25"), ("embedding-0.25", "bm25-0.25"), ("embedding-b3000", "embedding-b4500")):
    print(f"\n== {a.replace('embedding-','')} + {b.replace('embedding-','')} ==")
    for lab, shared, shrink in (("prompt read once (n_cmpl), diversity as between these two arms", True, 1.0), ("prompt read twice (two requests), same diversity", False, 1.0), ("prompt read once, step saving shrunk to seed level (x0.55)", True, 0.55)):
        st = pair(a, b, shared, shrink); row = f"  {lab}: server seconds vs one run"
        for c in (1, 2, 4, 6):
            r, _ = st(IDS, c); lo, hi = ci(lambda u: st(u, c)[0], IDS, 300); row += f" c={c}: {r:.2f}x [{lo:.2f}, {hi:.2f}]"
        print(row)
    st = pair(a, b, True); d = st(IDS, 1)[1]; lo, hi = ci(lambda u: st(u, 1)[1], IDS, 1000)
    mn = mean([min(T[a][i]["completion_tokens"], T[b][i]["completion_tokens"]) for i in IDS]) / mean([(T[a][i]["completion_tokens"] + T[b][i]["completion_tokens"]) / 2 for i in IDS])
    print(f"  F1 of the first finisher minus the mean of the two arms: {100*d:+.1f} [{100*lo:+.1f}, {100*hi:+.1f}]; steps {mn:.2f}x")

print("\nC. closed form: a race of n streams costs less server time than one run while c*(0.32 + 0.619*C) < 36.2*(1-r)/(n*r-1), r = steps of the race / steps of one run")
for r in (0.75, 0.80, 0.86, 0.90):
    row = f"  n=2, r={r:.2f}: "
    for C in (1.0, 3.6, 12.9):
        lim = F * (1 - r) / (2 * r - 1) / (TAU + KAPPA * C); row += f"context {C:4.1f}k -> pays while c < {lim:4.1f};  "
    print(row)
