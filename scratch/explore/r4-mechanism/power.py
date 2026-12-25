# GPU power against k and C. usage: python3 -I power.py
# For every kvprec row: the decode window (all busy slots generating) is [end - wall_s + first_token_s, + window_s],
# the prefill window is [end - wall_s, end - wall_s + first_token_s]. Power is sampled once per second.
import json, bisect, math
ROOT = "/home/mikolajsemeniuk/Projects/inferenceoptimizationbench/"
ts, ws, us = [], [], []
for l in open(ROOT + "logs/kvprec-power.csv"):
    p = l.strip().split(",")
    try: ts.append(int(p[0])); ws.append(float(p[1])); us.append(float(p[2]))
    except (ValueError, IndexError): pass
def window(a, b):
    i, j = bisect.bisect_left(ts, a), bisect.bisect_right(ts, b)
    return ws[i:j], us[i:j]
mean = lambda x: sum(x) / len(x) if x else float("nan")
sd = lambda x: math.sqrt(sum((v - mean(x)) ** 2 for v in x) / max(1, len(x) - 1)) if len(x) > 1 else float("nan")
rows = []
for l in open(ROOT + "output/explore/kvprec.jsonl"):
    d = json.loads(l); r = d["row"]
    if not r["step_ms"]: continue
    t0 = d["end"] - r["wall_s"]; a = t0 + r["first_token_s"]
    w, u = window(a + 1, a + r["window_s"] - 1)       # one second of margin on both sides
    pw, _ = window(t0 + 1, a - 1)
    k, C = r["slots_busy"], (r["prompt_tokens"] + 175) / 1000
    rows.append({"label": r["label"], "k": k, "C": C, "step": r["step_ms"], "W": mean(w), "sdW": sd(w), "n": len(w), "util": mean(u),
                 "prefillW": mean(pw), "J_tok": mean(w) * r["step_ms"] / 1000 / k})
idle = sorted(ws)[: max(1, len(ws) // 50)]
print(f"samples {len(ts)}, idle floor (lowest 2%) {mean(idle):.1f} W, max {max(ws):.1f} W")
print("label      k     C  step_ms  decode W (sd, n)   util%  prefill W   J/token   J/token above idle")
for r in rows:
    print(f"{r['label']:9s} {r['k']:2d} {r['C']:5.1f} {r['step']:7.1f}  {r['W']:6.1f} ({r['sdW']:4.1f}, {r['n']:2d})  {r['util']:5.0f}  {r['prefillW']:8.1f}  {r['J_tok']:7.3f}  {(r['W'] - mean(idle)) * r['step'] / 1000 / r['k']:7.3f}")

def solve(A, y):
    n = len(A[0])
    M = [[sum(r[i] * r[j] for r in A) for j in range(n)] + [sum(r[i] * v for r, v in zip(A, y))] for i in range(n)]
    for i in range(n):
        p = max(range(i, n), key=lambda r: abs(M[r][i])); M[i], M[p] = M[p], M[i]
        for r in range(n):
            if r != i:
                f = M[r][i] / M[i][i]; M[r] = [a - f * b for a, b in zip(M[r], M[i])]
    return [M[i][n] / M[i][i] for i in range(n)]
# is decode power a constant? regress W on the share of the step spent on the context term
for lab in sorted(set(r["label"] for r in rows)):
    g = [r for r in rows if r["label"] == lab and r["n"] >= 3]
    if len(g) < 5: continue
    W = [r["W"] for r in g]
    print(f"\n{lab}: decode power mean {mean(W):.1f} W, sd across rows {sd(W):.1f} W, min {min(W):.1f}, max {max(W):.1f}")
    w = solve([[1, r["k"], r["k"] * r["C"]] for r in g], W)
    print(f"  W = {w[0]:.1f} + {w[1]:.2f}*k + {w[2]:.3f}*k*C   (k*C in thousands of cells)")
    # energy per token = W * step / k; compare with (mean W) * step / k
    err = [abs(mean(W) * r["step"] / r["k"] / 1000 - r["J_tok"]) / r["J_tok"] for r in g]
    print(f"  'energy per token = time x constant power': mean abs error {100 * mean(err):.1f}%, worst {100 * max(err):.1f}%")
