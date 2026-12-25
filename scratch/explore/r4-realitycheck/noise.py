# Rerun noise floor on the short-prompt tasks: the same configuration recorded in several benchmark runs,
# and what an "oracle over configurations" gains when the configurations are reruns of one configuration.
import json, sys, itertools, random
sys.path.insert(0, "/home/mikolajsemeniuk/Projects/inferenceoptimizationbench/scratch/explore/r4-realitycheck")
from lib import *
res = {}
SETS = {
 "Q8 no thinking": ["baseline/Q8_0/nothink/{t}.jsonl", "thinkingbudget/budget-0/think/{t}.jsonl", "tracecompress/none/nothink/{t}.jsonl"],
 "Q3_K_M no thinking": ["quantization/Q3_K_M/nothink/{t}.jsonl"],
}
def cascade_cheap(tag, t):
    return {r["id"]: {"score": r["cheap_score"]} for r in map(json.loads, open(OUT + f"cascade/{tag}/{t}.jsonl")) if not r.get("error")}
for t in ("gsm8k", "math500", "mmlupro"):
    for name, paths in SETS.items():
        runs = []
        for p in paths:
            try: runs.append(load(p.format(t=t)))
            except FileNotFoundError: pass
        if name.startswith("Q3"):
            try: runs.append(cascade_cheap("Qwen3-8B-Q3_K_M", t))
            except FileNotFoundError: pass
        if len(runs) < 2: continue
        ids = sorted(set.intersection(*[set(r) for r in runs]))
        same = [sum(a[i].get("content") == b[i].get("content") for i in ids) / len(ids) for a, b in itertools.combinations(runs, 2)] if "content" in runs[-1][ids[0]] else []
        print("   byte-identical answers between pairs:", ["%.0f%%" % (100 * x) for x in same])
        accs = [sum(r[i]["score"] for i in ids) / len(ids) for r in runs]
        flips = [sum(a[i]["score"] != b[i]["score"] for i in ids) / len(ids) for a, b in itertools.combinations(runs, 2)]
        best = sum(max(r[i]["score"] for r in runs) for i in ids) / len(ids)
        best2 = [sum(max(a[i]["score"], b[i]["score"]) for i in ids) / len(ids) - (sum(a[i]["score"] for i in ids) + sum(b[i]["score"] for i in ids)) / 2 / len(ids) for a, b in itertools.combinations(runs, 2)]
        res[f"{t}|{name}"] = {"n": len(ids), "runs": len(runs), "acc": accs, "flip": flips, "oracle_all": best, "best2_gain": best2}
        print(f"{t:8s} {name:20s} n={len(ids)} runs={len(runs)} acc={['%.3f' % a for a in accs]} flips between pairs={['%.1f%%' % (100*f) for f in flips]} "
              f"best-of-2 gain={['%+.1f' % (100*b) for b in best2]} oracle over all {len(runs)} reruns={best:.3f} (mean single {sum(accs)/len(accs):.3f})")
# oracle over different fixed configurations versus what reruns alone would give
print()
for t in ("gsm8k", "math500", "mmlupro"):
    arms = {f"budget-{b}": load(f"thinkingbudget/budget-{b}/think/{t}.jsonl") for b in (0, 128, 256, 512, 1024, 2048)}
    arms["full"] = load(f"baseline/Q8_0/think/{t}.jsonl")
    ids = sorted(set.intersection(*[set(a) for a in arms.values()]))
    single = max(sum(a[i]["score"] for i in ids) / len(ids) for a in arms.values())
    oracle = sum(max(a[i]["score"] for a in arms.values()) for i in ids) / len(ids)
    # null: every question has one true success probability p_i = its mean over the 7 arms; 7 independent draws; expected max
    null = sum(1 - (1 - sum(a[i]["score"] for a in arms.values()) / len(arms)) ** len(arms) for i in ids) / len(ids)
    res[f"{t}|oracle7"] = {"best_single": single, "oracle": oracle, "null_exchangeable": null}
    print(f"{t:8s} oracle over 7 thinking budgets: {oracle:.3f}; best single budget {single:.3f}; headroom {100*(oracle-single):+.1f} pts; "
          f"oracle expected if the 7 arms were exchangeable reruns (per-question success rate = its mean over arms): {null:.3f}")
json.dump(res, open("/home/mikolajsemeniuk/Projects/inferenceoptimizationbench/scratch/explore/r4-realitycheck/results/noise.json", "w"), indent=0)
