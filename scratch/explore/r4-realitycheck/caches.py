# Semantic caches. (a) vCache (per-entry learned threshold, error target delta) against the frontier of static thresholds
# on the three vCache benchmark streams (replay of precomputed embeddings and responses, no model of ours).
# (b) the in-house vote cache study: vCache / vote cache / LLM gate against static thresholds on streams of a thinking model.
import json, glob, re, sys, os
sys.path.insert(0, "/home/mikolajsemeniuk/Projects/inferenceoptimizationbench/scratch/explore/r4-realitycheck")
import lib
from lib import *

def blocks(path, nb=300):
    """Per-block (acc, cost): acc = 1 - share of requests served a wrong cached answer, cost = share of requests sent to the model."""
    hit, err = [], []
    for l in open(path):
        r = json.loads(l)
        hit.append(r["hit"]); err.append(r["hit"] and not r["reusable"])
    n = len(hit); size = n // nb
    out = {}
    for b in range(nb):
        h, e = hit[b * size:(b + 1) * size], err[b * size:(b + 1) * size]
        out[b] = (1 - sum(e) / len(e), {"calls": 1 - sum(h) / len(h)})
    return out, n, sum(hit) / n, sum(err) / n

lib.COSTS = COSTS = ("calls",)
res = {}
for ds in ("lmarena", "classification", "search"):
    fixed, pol = {}, {}
    print(f"\n##### {ds}")
    for p in sorted(glob.glob(OUT + f"semanticcache/{ds}/steps_threshold_*.jsonl")):
        t = re.search(r"threshold_([\d.]+)\.jsonl", p).group(1)
        fixed[f"static-{t}"], n, h, e = blocks(p)
        print(f"  static {t}: hit {100*h:5.1f}% error {100*e:5.2f}%")
    for p in sorted(glob.glob(OUT + f"vcache/{ds}/steps_delta_*.jsonl")):
        d = re.search(r"delta_([\d.]+)\.jsonl", p).group(1)
        pol[f"vcache-{d}"], n, h, e = blocks(p)
        print(f"  vcache {d}: hit {100*h:5.1f}% error {100*e:5.2f}%")
    ids = list(range(300))
    fixed["no cache"] = {b: (1.0, {"calls": 1.0}) for b in ids}
    o = lib.evaluate(f"vCache vs static thresholds / {ds} (n={n} requests, 300 blocks)", ids, {"static thresholds": fixed}, pol, {"vcache delta": pol}, B=1000, R=400)
    res[ds] = o
lib.dump("/home/mikolajsemeniuk/Projects/inferenceoptimizationbench/scratch/explore/r4-realitycheck/results/vcache.json", res)

# ---------------------------------------------------------------- vote cache study (thinking model, recorded runs replayed)
lib.COSTS = COSTS = ("calls", "tok", "rec", "k1", "k12")
res = {}
for task in ("gsmsym", "mmlupro"):
    for rep in ("r1", "r3"):
        arms = {}
        for p in sorted(glob.glob(OUT + f"votecache/{task}/steps-{rep}-*.jsonl")):
            name = os.path.basename(p)[len(f"steps-{rep}-"):-6]
            per = {}
            for l in open(p):
                r = json.loads(l)
                cls = r["variant"].rsplit("-p", 1)[0]
                calls, tok = r["calls"], r["tokens"]
                c = {"calls": calls, "tok": tok, "rec": r["seconds"]}
                for k in (1, 12):  # approximation: tokens split evenly over the calls of the request, prompt 150; gate call: prompt 400, 2 tokens
                    c[f"k{k}"] = (calls * server_s("Q8", 150, tok / calls, k) if calls else 0) + r["gate_calls"] * server_s("Q8", 400, 2, k)
                per.setdefault(cls, []).append((float(r["correct"]), c))
            arms[name] = {cls: (sum(s for s, _ in v) / len(v), {c: sum(x[c] for _, x in v) / len(v) for c in COSTS}) for cls, v in per.items()}
        ids = sorted(set.intersection(*[set(a) for a in arms.values()]))
        is_fixed = lambda n: n.startswith("static") or n.startswith("nocache")
        fixed_a = {n: a for n, a in arms.items() if is_fixed(n) and "retry" not in n}
        fixed_b = {n: a for n, a in arms.items() if is_fixed(n)}
        pol = {n: a for n, a in arms.items() if not is_fixed(n)}
        groups = {"vcache": {n: a for n, a in pol.items() if n.startswith("vcache-0")},
                  "vote cache (all variants)": {n: a for n, a in pol.items() if n.startswith("votecache")},
                  "LLM gate only": {n: a for n, a in pol.items() if n.startswith("gate-only")}}
        groups = {g: v for g, v in groups.items() if v}
        o = lib.evaluate(f"vote cache study / {task} {rep} (classes as units)", ids, {"static": fixed_a, "static+retry": fixed_b}, pol, groups, B=1000, R=400)
        res[f"{task}-{rep}"] = o
lib.dump("/home/mikolajsemeniuk/Projects/inferenceoptimizationbench/scratch/explore/r4-realitycheck/results/votecache.json", res)
