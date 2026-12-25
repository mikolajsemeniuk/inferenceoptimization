# Long-context QA (LongBench HotpotQA + 2WikiMQA + MuSiQue, 300 questions, every arm on the same questions):
# fixed retrieval budgets as the frontier, per-question policies re-scored from the recorded arms with the same driver.
import json, sys
sys.path.insert(0, "/home/mikolajsemeniuk/Projects/inferenceoptimizationbench/scratch/explore/r4-realitycheck")
import lib
from lib import *
lib.COSTS = COSTS = ("tok", "tot", "rec", "k1", "k4", "k12")   # tot = prompt + generated tokens
lib.ZERO = {c: 0.0 for c in COSTS}

TAGS = ["full", "embedding-0.50", "embedding-0.25", "embedding-0.10", "embedding-0.05", "bm25-0.25", "embedding-b4500", "embedding-b3000", "embedding-b2000", "embedding-b1000"]
def cost(r):
    P, T = r["prompt_tokens"], r["completion_tokens"]
    d = {"tok": T, "tot": P + T, "rec": r["latency_s"]}
    for k in KS: d[f"k{k}"] = server_s("Q8", P, T, k)
    return d
R = {}
for mode in ("think", "nothink"):
    for t in TAGS:
        rows = C.load(t, mode)
        if rows: R[(t, mode)] = rows
ids = sorted(set.intersection(*[set(r) for r in R.values()]))
print("arms:", [f"{t}/{m}" for (t, m) in R], "n =", len(ids))
arm = {k: {i: (r[i]["score"], cost(r[i])) for i in ids} for k, r in R.items()}
name = lambda k: f"{k[0].replace('embedding-', '')}/{k[1]}"
fixed_think = {name(k): a for k, a in arm.items() if k[1] == "think"}
fixed_all = {name(k): a for k, a in arm.items()}
agree = lambda a, b, tau: C.f1(a["content"], b["content"]) >= tau

def seq(i, *keys):  # run several recorded arms one after another, answer of the last
    return (arm[keys[-1]][i][0], add(*[arm[k][i][1] for k in keys]))
T = "think"; N = "nothink"
pols = {}
# 1) agreement cascade between two small thinking budgets, escalate to a larger one on disagreement
for (a, b) in (("embedding-b1000", "embedding-b2000"), ("embedding-0.05", "embedding-0.10"), ("embedding-b2000", "embedding-b3000")):
    for e in ("embedding-b4500", "full"):
        for tau in (0.5, 1.0):
            pols[f"agree({name((a,T))},{name((b,T))})>={tau} else {name((e,T))}"] = {i: (seq(i, (a, T), (b, T)) if agree(R[(a, T)][i], R[(b, T)][i], tau) else seq(i, (a, T), (b, T), (e, T))) for i in ids}
agreement = dict(pols)
# 2) no-thinking probes: two cheap answers without thinking; agree -> serve it, else think
probe = {}
for (a, b) in (("embedding-b1000", "embedding-b3000"), ("embedding-b3000", "embedding-b4500"), ("embedding-0.10", "embedding-0.25")):
    if (a, N) not in R or (b, N) not in R: continue
    for e in ("embedding-b3000", "embedding-b4500", "full"):
        probe[f"nothink {name((a,N))}={name((b,N))} else think {name((e,T))}"] = {i: (seq(i, (a, N), (b, N)) if agree(R[(a, N)][i], R[(b, N)][i], 1.0) else seq(i, (a, N), (b, N), (e, T))) for i in ids}
# 3) thinking-length ladder: start small, rerun with more context when thinking ran long
ladder = {}
for s in ("embedding-0.10", "embedding-b1000", "embedding-b2000"):
    for e in ("embedding-b4500", "full"):
        for t in (300, 500, 700, 1000, 1500):
            ladder[f"{name((s,T))} then {name((e,T))} if thinking>{t}"] = {i: (seq(i, (s, T), (e, T)) if R[(s, T)][i]["reasoning_tokens"] > t else seq(i, (s, T))) for i in ids}
# 4) think on/off router from the no-thinking answer length / the same probes: no-thinking answer at b3000, think only if two no-thinking answers differ (covered by 2)
out = lib.evaluate("LongBench 300 q", ids, {"fixed thinking arms": fixed_think, "all-fixed (think+nothink)": fixed_all}, {},
               {"agreement cascade": agreement, "nothink-probe router": probe, "thinking-length ladder": ladder}, R=400)
lib.dump("/home/mikolajsemeniuk/Projects/inferenceoptimizationbench/scratch/explore/r4-realitycheck/results/longctx.json", {"longbench": out})

# ---- does the verdict depend on the cost definition? paired bootstrap of gain(c1) - gain(c2) for fixed policies
import random
def diff_boot(p, fixed, c1, c2, B=1000, seed=1):
    rnd = random.Random(seed); ds = []
    d0 = gain(p, fixed, ids, c1)[0] - gain(p, fixed, ids, c2)[0]
    for _ in range(B):
        s = [rnd.choice(ids) for _ in ids]
        ds.append(gain(p, fixed, s, c1)[0] - gain(p, fixed, s, c2)[0])
    ds.sort()
    return d0, ds[int(0.025 * B)], ds[int(0.975 * B)]
print("\n-- single policies, in-sample gain vs all-fixed with bootstrap interval, and the swing between cost definitions")
sel = {"nothink 0.10=0.25 else think b3000": probe["nothink 0.10/nothink=0.25/nothink else think b3000/think"],
       "nothink 0.10=0.25 else think b4500": probe["nothink 0.10/nothink=0.25/nothink else think b4500/think"],
       "agree(b1000,b2000)>=1.0 else b4500": agreement["agree(b1000/think,b2000/think)>=1.0 else b4500/think"],
       "b1000 then b4500 if thinking>700": ladder["b1000/think then b4500/think if thinking>700"]}
single = {}
for n, p in sel.items():
    line = f"  {n:38s}"
    for c in COSTS:
        (g, pc, pa, f, below), lo, hi = boot_gain(p, fixed_all, ids, c, B=1000)
        single[f"{n}|{c}"] = (g, lo, hi)
        line += f" {c}:{fmt(g, lo, hi)}"
    print(line + f" acc={pa:.3f}")
    for c1, c2 in (("tok", "k12"), ("k1", "k12"), ("tot", "k12")):
        d = diff_boot(p, fixed_all, c1, c2)
        single[f"{n}|swing {c1}-{c2}"] = d
        print(f"      gain[{c1}] - gain[{c2}] = {fmt(*d)}")
json.dump(single, open("/home/mikolajsemeniuk/Projects/inferenceoptimizationbench/scratch/explore/r4-realitycheck/results/longctx-single.json", "w"), indent=0)

# ---- the frontier moves with load: cost rank of the fixed arms under each definition
def spearman(x, y):
    rk = lambda v: {k: r for r, k in enumerate(sorted(v, key=v.get))}
    rx, ry = rk(x), rk(y); n = len(x)
    return 1 - 6 * sum((rx[k] - ry[k]) ** 2 for k in x) / (n * (n * n - 1))
for fname, fixed in (("10 thinking arms", fixed_think), ("16 arms", fixed_all)):
    cst = {c: {n: mean_of(a, ids, c)[0] for n, a in fixed.items()} for c in COSTS}
    print(f"\n-- Spearman rank correlation of the mean cost of {fname} between cost definitions")
    for c1 in COSTS:
        print(f"  {c1:4s} " + " ".join(f"{c2}:{spearman(cst[c1], cst[c2]):+.2f}" for c2 in COSTS))
    for c in COSTS:
        print(f"  order[{c}]: " + " < ".join(sorted(cst[c], key=cst[c].get)))
# which fixed thinking arm is the best at a required accuracy within 2 points of the best arm, by cost definition, with bootstrap share
rnd = random.Random(3)
best = max(mean_of(a, ids, "tok")[1] for a in fixed_think.values())
print("\n-- cheapest fixed thinking arm among those within 2 F1 points of the best arm (share of 1000 bootstrap samples)")
for c in COSTS:
    cnt = {}
    for _ in range(1000):
        s = [rnd.choice(ids) for _ in ids]
        m = {n: mean_of(a, s, c) for n, a in fixed_think.items()}
        top = max(v[1] for v in m.values())
        w = min((n for n in m if m[n][1] >= top - 0.02), key=lambda n: m[n][0])
        cnt[w] = cnt.get(w, 0) + 1
    print(f"  {c:4s} " + ", ".join(f"{n} {v/10:.0f}%" for n, v in sorted(cnt.items(), key=lambda kv: -kv[1])[:4]))

# ---- sensitivity: nested prompts with prefix reuse (generous to the policy): a later call pays prefill only for
# the tokens beyond the longest prompt already read on that slot; decode is unchanged.
def nested(i, keys):
    seen = 0; tot = {c: 0.0 for c in COSTS}
    for k in keys:
        r = R[k][i]; P, T = r["prompt_tokens"], r["completion_tokens"]
        tot["tok"] += T; tot["tot"] += max(P - seen, 0) + T; tot["rec"] += r["latency_s"]
        for kk in KS: tot[f"k{kk}"] += server_s("Q8", P, T, kk, cached=min(seen, P))
        seen = max(seen, P)
    return (arm[keys[-1]][i][0], tot)
a, b, e = ("embedding-0.10", N), ("embedding-0.25", N), ("embedding-b3000", T)
pn = {i: (nested(i, [a, b]) if agree(R[a][i], R[b][i], 1.0) else nested(i, [a, b, e])) for i in ids}
line = "  probe router with nested prompts and prefix reuse:"
for c in COSTS:
    (g, pc, pa, f, below), lo, hi = boot_gain(pn, fixed_all, ids, c, B=1000)
    line += f" {c}:{fmt(g, lo, hi)}"
print("\n" + line)
for c1, c2 in (("tok", "k12"), ("k1", "k12")):
    print(f"      gain[{c1}] - gain[{c2}] = {fmt(*diff_boot(pn, fixed_all, c1, c2))}")
esc = sum(not agree(R[a][i], R[b][i], 1.0) for i in ids) / len(ids)
print(f"  escalation rate {esc:.2f}; accuracy when probes agree {sum(R[b][i]['score'] for i in ids if agree(R[a][i], R[b][i], 1.0)) / max(1, sum(agree(R[a][i], R[b][i], 1.0) for i in ids)):.3f}")
