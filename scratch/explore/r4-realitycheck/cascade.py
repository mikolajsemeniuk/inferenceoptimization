# Cascades (cheap model without thinking first, strong thinking model on low confidence; FrugalGPT / AutoMix style)
# against the frontier of fixed configurations on the same 200 questions per task.
import json, sys
sys.path.insert(0, "/home/mikolajsemeniuk/Projects/inferenceoptimizationbench/scratch/explore/r4-realitycheck")
from lib import *

QUANT = {"Q6": "Q6_K", "Q4": "Q4_K_M", "Q3": "Q3_K_M", "Q2": "Q2_K"}
CHEAP = {"Qwen3-8B-Q3_K_M": "Q3", "Qwen3-1.7B-Q8_0": "1.7B"}

def raw(path):
    return {r["id"]: r for r in map(json.loads, open(OUT + path)) if not r.get("error")}

def samples_cost(m, r):
    """Three sampled cheap answers. Generous to the policy: recorded time = the slowest sample (parallel),
    server seconds = sum of shares, the prompt is prefilled once."""
    cs = [call_cost(m, s) for s in r["samples"]]
    d = add(*cs)
    d["rec"] = max(c["rec"] for c in cs)
    P = r["samples"][0]["prompt_tokens"]
    for k in KS: d[f"k{k}"] -= 2 * P / C.PRE[k]
    return d

def arm_from(rows, model="Q8"):
    return {i: (r["score"], call_cost(model, r)) for i, r in rows.items()}

outs, nulls = {}, {}
for task in ("gsm8k", "mmlu", "mmlupro"):
    shared = {"Q8-nothink": arm_from(load(f"baseline/Q8_0/nothink/{task}.jsonl"))}
    for m, tag in QUANT.items():
        shared[f"{m}-nothink"] = arm_from(load(f"quantization/{tag}/nothink/{task}.jsonl"), m)
    if task != "mmlu":
        for b in (128, 256, 512, 1024, 2048):
            shared[f"budget-{b}"] = arm_from(load(f"thinkingbudget/budget-{b}/think/{task}.jsonl"))
    casc = {tag: raw(f"cascade/{tag}/{task}.jsonl") for tag in CHEAP}
    for tag, m in CHEAP.items():
        rows = casc[tag]
        cheap = {i: (r["cheap_score"], call_cost(m, r["cheap"])) for i, r in rows.items()}
        strong = {i: (r["strong_score"], call_cost("Q8", r["strong"])) for i, r in rows.items()}
        sc3 = {i: (r["vote_score"], samples_cost(m, r)) for i, r in rows.items()}
        ends = {"cheap": cheap, "strong": strong}
        allf = {**shared, "cheap": cheap, "strong": strong, "cheap-vote3 (never escalate)": sc3}
        other = [t for t in CHEAP if t != tag][0]
        allf[f"other cheap ({CHEAP[other]})"] = {i: (r["cheap_score"], call_cost(CHEAP[other], r["cheap"])) for i, r in casc[other].items()}
        ids = sorted(set.intersection(*[set(a) for a in allf.values()]))
        def consistency(agree, T):
            return {i: ((strong[i][0], add(sc3[i][1], strong[i][1])) if agree[i] < T - 1e-9 else sc3[i]) for i in ids}
        def verify(ok):
            base = {i: (cheap[i][0], add(cheap[i][1], call_cost(m, rows[i]["verification"]))) for i in ids}
            return {i: ((strong[i][0], add(base[i][1], strong[i][1])) if not ok[i] else base[i]) for i in ids}
        agree = {i: rows[i]["agreement"] for i in ids}
        ok = {i: rows[i]["verified"] for i in ids}
        pol = {"consistency-2of3": consistency(agree, 2 / 3), "consistency-3of3": consistency(agree, 1.0), "verify": verify(ok)}
        esc = {n: sum(1 for i in ids if p[i][1]["tok"] > (sc3[i][1]["tok"] if n != "verify" else cheap[i][1]["tok"] + 5) + 1) / len(ids) for n, p in pol.items()}
        label = f"cascade {CHEAP[tag]}->Q8think / {task}"
        print(f"\n{label}: escalation rates {esc}")
        o = evaluate(label, ids, {"endpoints": ends, "all-fixed": allf}, pol, {"cascade (any of 3 rules)": pol})
        outs[label] = o
        for c in ("tok", "k12"):
            for fname, fixed in (("endpoints", ends), ("all-fixed", allf)):
                n1 = perm_null(lambda s: {"2of3": consistency(s, 2 / 3), "3of3": consistency(s, 1.0)}, agree, fixed, ids, c)
                nulls[f"{label}|consistency|{fname}|{c}"] = n1
                print(f"  shuffled-signal null, consistency rules vs {fname} [{c}]: observed {100*n1[0]:+.1f}, null mean {100*n1[1]:+.1f}, null 95% {100*n1[2]:+.1f}, p={n1[3]:.3f}")
for cheap_tag in ("Q3", "1.7B"):
    sub = {k: v for k, v in outs.items() if f"cascade {cheap_tag}->" in k}
    p = pool(sub)
    dump(f"/home/mikolajsemeniuk/Projects/inferenceoptimizationbench/scratch/explore/r4-realitycheck/results/cascade-{cheap_tag}.json", sub, p)
json.dump(nulls, open("/home/mikolajsemeniuk/Projects/inferenceoptimizationbench/scratch/explore/r4-realitycheck/results/cascade-nulls.json", "w"), indent=0)
