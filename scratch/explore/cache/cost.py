# LmArena carries the recorded latency of every model call (gpt-4o-mini, gpt-4.1-nano). Does the cache save the
# expensive requests or the cheap ones? Is cost a property of the class (so that a cache could know it)?
# python3 -I cost.py
import sys, os, json, math, collections, statistics as st, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lib import *
meta = load_meta("lmarena", ["ID_Set", "plen", "response_gpt-4o-mini_lat", "response_gpt-4o-mini_len", "response_gpt-4.1-nano_lat", "response_gpt-4.1-nano_len"])
n = len(meta); cls = [m["ID_Set"] for m in meta]
M = json.load(open("lmarena.merged.json"))["norm"]; mc = [M[str(c)] for c in cls]
for key in ("response_gpt-4o-mini_lat", "response_gpt-4.1-nano_lat", "response_gpt-4o-mini_len"):
    v = sorted(m[key] for m in meta)
    q = lambda p: v[int(p * (n - 1))]
    tot = sum(v); top10 = sum(v[int(.9 * n):])
    print(f"{key}: p10 {q(.1):.2f} p50 {q(.5):.2f} p90 {q(.9):.2f} p99 {q(.99):.2f} max {v[-1]:.1f}; p90/p10 = {q(.9)/max(1e-9,q(.1)):.1f}x; the costliest 10% of requests hold {100*top10/tot:.0f}% of the total")
def icc(key, f=lambda x: x):
    g = collections.defaultdict(list)
    for m in meta: g[m["ID_Set"]].append(f(m[key]))
    allv = [x for v in g.values() for x in v]; gm = st.mean(allv)
    ssb = sum(len(v) * (st.mean(v) - gm) ** 2 for v in g.values()); sst = sum((x - gm) ** 2 for x in allv)
    return ssb / sst
print(f"share of variance explained by the class (eta^2): log latency 4o-mini {icc('response_gpt-4o-mini_lat', lambda x: math.log(max(x,1e-3))):.2f}, log response length {icc('response_gpt-4o-mini_len', lambda x: math.log(1+x)):.2f}, log latency 4.1-nano {icc('response_gpt-4.1-nano_lat', lambda x: math.log(max(x,1e-3))):.2f}")
# shuffle baseline for eta^2
rng = random.Random(1); lat = [math.log(max(m["response_gpt-4o-mini_lat"], 1e-3)) for m in meta]; sh = cls[:]; rng.shuffle(sh)
g = collections.defaultdict(list)
for c, x in zip(sh, lat): g[c].append(x)
gm = st.mean(lat); print(f"  (eta^2 with shuffled classes: {sum(len(v)*(st.mean(v)-gm)**2 for v in g.values())/sum((x-gm)**2 for x in lat):.2f})")
# predict a request's latency from the previous request of the same class: Spearman
last = {}; xs, ys = [], []
for m in meta:
    c = m["ID_Set"]
    if c in last: xs.append(last[c]); ys.append(m["response_gpt-4o-mini_lat"])
    last[c] = m["response_gpt-4o-mini_lat"]
def spearman(x, y):
    def rk(v):
        o = sorted(range(len(v)), key=lambda i: v[i]); r = [0.0] * len(v)
        for k, i in enumerate(o): r[i] = k
        return r
    a, b = rk(x), rk(y); ma, mb = st.mean(a), st.mean(b)
    return sum((u - ma) * (w - mb) for u, w in zip(a, b)) / math.sqrt(sum((u - ma) ** 2 for u in a) * sum((w - mb) ** 2 for w in b))
print(f"Spearman(latency of previous request of the class, latency of this one) = {spearman(xs, ys):.3f} (n={len(xs)})")
thr = sorted(lat)[int(.9 * n)]
pos = [math.log(max(y, 1e-3)) >= thr for y in ys]
print(f"AUC previous same-class latency -> this request is in the costliest 10%: {auc(xs, pos):.3f}")

print("\nhit rate vs share of model time saved (recorded runs; time = recorded gpt-4o-mini latency of the request that was not sent)")
OUT = "../../../output/"; tot = sum(m["response_gpt-4o-mini_lat"] for m in meta)
srt = sorted(range(n), key=lambda i: meta[i]["response_gpt-4o-mini_lat"]); tert = {}
for r, i in enumerate(srt): tert[i] = min(2, r * 3 // n)
for lab, p in [("static 0.90", "semanticcache/lmarena/steps_threshold_0.90.jsonl"), ("static 0.95", "semanticcache/lmarena/steps_threshold_0.95.jsonl"), ("static 0.98", "semanticcache/lmarena/steps_threshold_0.98.jsonl"),
               ("vCache 0.02", "vcache/lmarena/steps_delta_0.020.jsonl"), ("vCache 0.05", "vcache/lmarena/steps_delta_0.050.jsonl"), ("vCache 0.10", "vcache/lmarena/steps_delta_0.100.jsonl")]:
    h = 0; saved = 0.0; ht = [0, 0, 0]; reus = [0, 0, 0]; wrongt = [0, 0, 0]
    for l in open(OUT + p):
        s = json.loads(l); i = s["index"]
        if s["neighbor"] >= 0 and mc[i] == mc[s["neighbor"]]: reus[tert[i]] += 1
        if s["hit"]:
            h += 1; saved += meta[i]["response_gpt-4o-mini_lat"]; ht[tert[i]] += 1
            if mc[i] != mc[s["neighbor"]]: wrongt[tert[i]] += 1
    k = n / 3
    print(f"  {lab}: hit rate {100*h/n:.1f}% | model time saved {100*saved/tot:.1f}% | hit rate by latency third (cheap/mid/costly): {100*ht[0]/k:.1f} / {100*ht[1]/k:.1f} / {100*ht[2]/k:.1f} | corrected error by third: {100*wrongt[0]/k:.2f} / {100*wrongt[1]/k:.2f} / {100*wrongt[2]/k:.2f}")
# similarity structure by cost: reusable-neighbour similarity for cheap vs costly
knn = load_knn("lmarena")
rows = [(tert[k["i"]], k["can"][0][1], mc[k["can"][0][0]] == mc[k["i"]], meta[k["i"]]["plen"]) for k in knn if k["can"] and k["i"] >= n // 2]
for t, lab in enumerate(["cheap third", "middle third", "costly third"]):
    s = [r for r in rows if r[0] == t]; re = sorted(r[1] for r in s if r[2]); nr = sorted(r[1] for r in s if not r[2])
    print(f"  {lab}: n={len(s)} neighbour reusable {100*len(re)/len(s):.1f}% | median similarity of reusable neighbour {re[len(re)//2]:.3f}, p10 {re[len(re)//10]:.3f} | non-reusable p90 {nr[int(.9*len(nr))]:.3f} | AUC(sim -> reusable) {auc([r[1] for r in s], [r[2] for r in s]):.4f} | median prompt chars {st.median(r[3] for r in s)}")
