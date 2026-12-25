# Candidate 2 under the accounting the brief hints at ("batching makes extra streams cheap but each still pays
# its own context cost"): the server holds c concurrent QUESTIONS and has idle slots. A policy that runs m
# streams per question raises the busy slots to k = c*m; every stream pays its prefill and its share of the
# step at that k. Fixed arms run at k = c. Cost stays "server seconds per question", so the comparison with the
# hull is the same as everywhere else; only k differs between a race and a single run.
#   race(S)        : all budgets of S start together, the first to finish answers, the rest are cancelled
#   hedge(A->B, L) : B starts only if A is still thinking after L tokens (phase 2 costed at k = 2c)
# Valid while c*m <= 12 slots (the range the step law was fitted on). usage: python3 -I s9_idle.py [strict]
import sys; sys.path.insert(0, "/home/mikolajsemeniuk/Projects/inferenceoptimizationbench/scratch/explore/mine")
from lib import *
import lib, itertools
CS = [1, 2, 4]
lib.KS = CS
def pre_rate(k):   # server prefill tokens/s at k busy slots, linear between measured points
    ks = sorted(PRE)
    if k in PRE: return PRE[k]
    lo = max(x for x in ks if x < k); hi = min(x for x in ks if x > k)
    return PRE[lo] + (PRE[hi] - PRE[lo]) * (k - lo) / (hi - lo)
pf = lambda P, k: P / pre_rate(k)
POOL = ["embedding-b2000", "embedding-0.25", "embedding-b3000", "embedding-b4500", "embedding-0.50", "full"]

def race_one(S, i, c):
    """(cost, score, wall seconds at c = 1, winner) of a race among S for question i"""
    m = len(S); k = c * m
    # the stream with the shorter prompt starts generating earlier: head start measured in steps
    st = step(k, mean([T[t][i]["prompt_tokens"] for t in S]))
    fin = {t: pf(T[t][i]["prompt_tokens"], k) * k / m + T[t][i]["completion_tokens"] * st for t in S}   # wall time of each stream
    w = min(S, key=lambda t: fin[t]); n = T[w][i]["completion_tokens"]
    cost = EMBED_S
    for t in S:
        nt = max(0, min(T[t][i]["completion_tokens"], int((fin[w] - pf(T[t][i]["prompt_tokens"], k) * k / m) / st)))  # tokens produced until the winner ends
        cost += pf(T[t][i]["prompt_tokens"], k) + decode(T[t][i]["prompt_tokens"], nt, k)
    return cost, T[w][i]["score"], w
def race(S):
    return {c: {i: race_one(S, i, c)[:2] for i in IDS} for c in CS if c * len(S) <= 12}
def hedge(a, b, L):
    pol = {}
    for c in CS:
        p = {}
        for i in IDS:
            ra, rb = T[a][i], T[b][i]; na, nb = ra["completion_tokens"], rb["completion_tokens"]
            cost = EMBED_S + pf(ra["prompt_tokens"], c)
            if na <= L: p[i] = (cost + decode(ra["prompt_tokens"], na, c), ra["score"]); continue
            k = 2 * c; head = int(pf(rb["prompt_tokens"], k) * k / 2 / step(k, (ra["prompt_tokens"] + rb["prompt_tokens"]) / 2))  # steps A makes while B reads
            cost += decode(ra["prompt_tokens"], L, c) + pf(rb["prompt_tokens"], k)
            if na - L <= head + nb: d = na - L; cost += decode(ra["prompt_tokens"], d, k) + decode(rb["prompt_tokens"], max(0, d - head), k); p[i] = (cost, ra["score"])
            else: cost += decode(ra["prompt_tokens"], head + nb, k) + decode(rb["prompt_tokens"], nb, k); p[i] = (cost, rb["score"])
        pol[c] = p
    return pol

def show(name, pol):
    row = f"  {name:34}"
    for c in CS:
        if c not in pol: row += f" | c={c}: needs more than 12 slots     "; continue
        g, cost, f = gain(pol[c], c, IDS); lo, hi = boot(pol[c], c, 600)
        b3 = mean([run_cost("embedding-b3000", i, c) for i in IDS])
        row += f" | c={c}: {cost:5.2f}s ({cost/b3:.2f}x b3000) F1 {f:.3f} gain {100*g:+4.1f} [{100*lo:+4.1f},{100*hi:+4.1f}]"
    print(row)
print(f"hull = {'thinking and no-thinking fixed arms (strict)' if lib.STRICT[0] else 'thinking fixed arms'}")
print("fixed arms, server seconds per question at c concurrent questions: " + "  ".join(f"{SHORT(t)} " + "/".join(f"{mean([run_cost(t, i, c) for i in IDS]):.1f}" for c in CS) for t in ("embedding-b3000", "embedding-b4500", "embedding-0.50", "full")))
print("\n== pre-specified, not selected: the arms with the best single F1 (b3000, b4500), then adding 0.50 / full ==")
for S in (["embedding-b3000", "embedding-b4500"], ["embedding-b3000", "embedding-b4500", "embedding-0.50"], ["embedding-b3000", "embedding-b4500", "full"], ["embedding-b3000", "embedding-b4500", "embedding-0.50", "full"]):
    show("race " + "+".join(SHORT(t) for t in S), race(S))
for L in (300, 450, 700):
    show(f"hedge b3000->b4500 after {L}", hedge("embedding-b3000", "embedding-b4500", L)); show(f"hedge b4500->b3000 after {L}", hedge("embedding-b4500", "embedding-b3000", L))

print("\n== paired with single runs: F1 difference and cost ratio, bootstrap over questions ==")
rnd = random.Random(11)
for S in (["embedding-b3000", "embedding-b4500"], ["embedding-b3000", "embedding-b4500", "embedding-0.50"]):
    pol = race(S)
    for ref in ("embedding-b3000", "embedding-b4500"):
        for c in CS:
            if c not in pol: continue
            df, cr = [], []
            for _ in range(2000):
                s = rnd.choices(IDS, k=len(IDS))
                df.append(mean([pol[c][i][1] - T[ref][i]["score"] for i in s])); cr.append(mean([pol[c][i][0] for i in s]) / mean([run_cost(ref, i, c) for i in s]))
            df.sort(); cr.sort()
            print(f"  race {'+'.join(SHORT(t) for t in S):18} vs {SHORT(ref):5} c={c}: dF1 {100*mean([pol[c][i][1] - T[ref][i]['score'] for i in IDS]):+4.1f} [{100*df[50]:+4.1f},{100*df[1949]:+4.1f}]  cost ratio {mean([pol[c][i][0] for i in IDS])/mean([run_cost(ref, i, c) for i in IDS]):.2f} [{cr[50]:.2f},{cr[1949]:.2f}]")

print("\n== latency on an idle server (c = 1: wall time = cost), seconds ==")
def pct(v, q): v = sorted(v); return v[int(q * (len(v) - 1))]
for name, v in (("b3000 alone", [run_cost("embedding-b3000", i, 1) for i in IDS]), ("b4500 alone", [run_cost("embedding-b4500", i, 1) for i in IDS]), ("full alone", [run_cost("full", i, 1) for i in IDS]),
                ("race b3000+b4500", [race_one(["embedding-b3000", "embedding-b4500"], i, 1)[0] for i in IDS]),
                ("race b3000+b4500+0.50", [race_one(["embedding-b3000", "embedding-b4500", "embedding-0.50"], i, 1)[0] for i in IDS])):
    print(f"  {name:22} mean {mean(v):5.1f}  median {pct(v, .5):5.1f}  p90 {pct(v, .9):5.1f}  p95 {pct(v, .95):5.1f}  max {max(v):5.1f}")
print("  winner shares, race b3000+b4500:", {SHORT(t): sum(race_one(["embedding-b3000", "embedding-b4500"], i, 1)[2] == t for i in IDS) for t in ("embedding-b3000", "embedding-b4500")})

configs = [("race " + "+".join(SHORT(t) for t in S), race(list(S))) for n in (2, 3, 4) for S in itertools.combinations(POOL, n)]
configs += [(f"hedge {SHORT(a)}->{SHORT(b)} after {L}", hedge(a, b, L)) for a in POOL for b in POOL if a != b for L in (300, 450, 700, 1200)]
# report() needs every config at every c: fill missing c (too many slots) with a hopeless point
for n, p in configs:
    for c in CS:
        if c not in p: p[c] = {i: (1e3, 0.0) for i in IDS}
report("all races and hedges, idle-slot accounting (c concurrent questions)", configs, top=5, splits=10)
print("\n== sensitivity: context term of the step law 2x larger (1.24 ms per 1000 tokens per slot, the upper value seen in other fits) ==")
import common
c0 = common._c; common._c = 2 * c0
for S in (["embedding-b3000", "embedding-b4500"], ["embedding-b3000", "embedding-b4500", "embedding-0.50"]):
    row = f"  race {'+'.join(SHORT(t) for t in S):20}"
    for c in CS:
        if c * len(S) > 12: continue
        cost = mean([race_one(S, i, c)[0] for i in IDS]); row += f" | c={c}: {cost:5.2f}s vs b3000 {mean([run_cost('embedding-b3000', i, c) for i in IDS]):5.2f}s, b4500 {mean([run_cost('embedding-b4500', i, c) for i in IDS]):5.2f}s"
    print(row)
common._c = c0
