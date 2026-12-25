# Thinking-budget policies (estimate = TALE-style self-estimated budget, route = think on/off from the estimate)
# against the frontier of fixed budgets on the same 200 questions per task.
import re, json, sys
sys.path.insert(0, "/home/mikolajsemeniuk/Projects/inferenceoptimizationbench/scratch/explore/r4-realitycheck")
from lib import *

TASKS = ("gsm8k", "math500", "mmlupro")
QUANT = {"Q6": "Q6_K", "Q4": "Q4_K_M", "Q3": "Q3_K_M", "Q2": "Q2_K"}

def arm_from(rows, model="Q8", extra=None):
    return {i: (r["score"], add(call_cost(model, r), extra(r) if extra else ZERO)) for i, r in rows.items()}

def overhead(r):  # the estimate call: prompt of overhead_tokens-3 tokens, 3 generated tokens, thinking off
    P, T = max(r["overhead_tokens"] - 3, 0), 3
    d = {"tok": T, "rec": r["overhead_s"]}
    for k in KS: d[f"k{k}"] = server_s("Q8", P, T, k)
    return d

outs = {}
for task in TASKS:
    fam = {f"budget-{b}": arm_from(load(f"thinkingbudget/budget-{b}/think/{task}.jsonl")) for b in (0, 128, 256, 512, 1024, 2048)}
    fam["full"] = arm_from(load(f"baseline/Q8_0/think/{task}.jsonl"))
    allf = dict(fam)
    allf["Q8-nothink-cap4096"] = arm_from(load(f"baseline/Q8_0/nothink/{task}.jsonl"))  # same config as budget-0, answer capped at 4096
    for m, tag in QUANT.items():
        allf[f"{m}-nothink"] = arm_from(load(f"quantization/{tag}/nothink/{task}.jsonl"), m)
    est_rows = load(f"thinkingbudget/estimate/think/{task}.jsonl")
    route_rows = load(f"thinkingbudget/route/think/{task}.jsonl")
    ids = sorted(set.intersection(*[set(a) for a in allf.values()], set(est_rows), set(route_rows)))
    est = {}
    for i in ids:
        m = re.match(r"think=(\w+) budget=(\d+)", est_rows[i]["note"])
        think, b = m.group(1) == "true", int(m.group(2))
        est[i] = b if (think and b > 0) else (0 if not think else 10**9)
    pol = {"estimate (as run)": arm_from(est_rows, extra=overhead), "route@150 (as run)": arm_from(route_rows, extra=overhead)}
    oh = {i: overhead(est_rows[i]) for i in ids}
    tun_route, tun_ladder = {}, {}
    for t in (100, 150, 200, 300, 400, 500, 600, 800, 1000):
        tun_route[f"route@{t}"] = {i: ((fam["budget-0"][i][0], add(fam["budget-0"][i][1], oh[i])) if est[i] <= t else (fam["full"][i][0], add(fam["full"][i][1], oh[i]))) for i in ids}
    budgets = [0, 128, 256, 512, 1024, 2048]
    for al in (0.25, 0.5, 1, 2, 4):
        def pick(i):
            if est[i] == 0: return "budget-0"
            for b in budgets[1:]:
                if b >= al * est[i]: return f"budget-{b}"
            return "full"
        tun_ladder[f"ladder x{al}"] = {i: (fam[pick(i)][i][0], add(fam[pick(i)][i][1], oh[i])) for i in ids}
    print(f"\n{task}: estimate values: zero={sum(e==0 for e in est.values())} failed={sum(e>=10**9 for e in est.values())} quartiles={[sorted(est.values())[len(ids)*q//4] for q in (1,2,3)]}")
    outs[task] = evaluate(f"thinking budget / {task}", ids, {"budgets": fam, "all-fixed": allf}, pol,
                          {"route@t": tun_route, "budget ladder": tun_ladder})
p = pool(outs)
dump("/home/mikolajsemeniuk/Projects/inferenceoptimizationbench/scratch/explore/r4-realitycheck/results/tb.json", outs, p)
