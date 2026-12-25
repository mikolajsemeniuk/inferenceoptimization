# Direction (c): parallel runs that are merged, not raced. Majority vote over 3 thinking seeds of the same prompt
# (self-consistency) costed in server seconds with the step law: streams leave the batch as they finish.
# Data: output/votedata (5 seeds, cap 8192). c = questions in service. usage: python3 -I s3_merge.py
import json, sys, random, itertools
sys.path.insert(0, "/home/mikolajsemeniuk/Projects/inferenceoptimizationbench/scratch/explore/route")
from common import mean, PRE
REPO = "/home/mikolajsemeniuk/Projects/inferenceoptimizationbench/"
F, TAU, KAPPA = 36.2, 0.32, 0.619
step = lambda k, C: (F + k * (TAU + KAPPA * C)) / 1000
def single(P, T, c): return P / PRE[min(c, 12) if c in PRE else 12] + T * step(c, (P + T / 2) / 1000) / c
def together(P, Ts, c):
    """server seconds per question when len(Ts) streams of one question run to their own end"""
    ts = sorted(Ts); cost = P / PRE[c if c in PRE else 12]; prev = 0
    for j, t in enumerate(ts):
        alive = len(ts) - j
        cost += (t - prev) * step(c * alive, (P + (t + prev) / 2 / 1) / 1000) / c; prev = t
    return cost
for task in ("gsmsym", "mmlupro"):
    prob = {}
    for l in open(REPO + f"output/votedata/{task}/variants.jsonl"):
        v = json.loads(l); prob[v["id"]] = v["problem"]
    runs = {}
    for l in open(REPO + f"output/votedata/{task}/runs.jsonl"):
        r = json.loads(l)
        if r["mode"] == "think": runs.setdefault(r["variant"], {})[r["seed"]] = r
    V = [v for v, d in runs.items() if len(d) >= 5 and v in prob]; seeds = sorted(runs[V[0]])[:5]
    byp = {}
    for v in V: byp.setdefault(prob[v], []).append(v)
    P = list(byp); subs = list(itertools.combinations(seeds, 3))
    def vote(v, S):
        rs = [runs[v][s] for s in S]; cnt = {}
        for r in rs: cnt[r["answer"]] = cnt.get(r["answer"], 0) + 1
        top = max(cnt.values()); best = [r for r in rs if cnt[r["answer"]] == top]
        return min(best, key=lambda r: r["completion_tokens"])["score"]
    def stats(ps, c):
        vs = [v for p in ps for v in byp[p]]
        acc = mean([vote(v, S) for v in vs for S in subs]); ref = mean([runs[v][s]["score"] for v in vs for s in seeds])
        mc = mean([together(runs[v][S[0]]["prompt_tokens"], [runs[v][s]["completion_tokens"] for s in S], c) for v in vs for S in subs])
        sc = mean([single(runs[v][s]["prompt_tokens"], runs[v][s]["completion_tokens"], c) for v in vs for s in seeds])
        return acc - ref, mc / sc
    rnd = random.Random(4); row = f"{task}: majority of 3 seeds"
    d = stats(P, 1)[0]; b = sorted(stats(rnd.choices(P, k=len(P)), 1)[0] for _ in range(300))
    row += f" accuracy {100*d:+.1f} [{100*b[7]:+.1f}, {100*b[292]:+.1f}] vs one run; server seconds vs one run:"
    for c in (1, 2, 4):
        row += f" c={c}: {stats(P, c)[1]:.2f}x"
    print(row + "   (tokens: 3.00x)")
