# Direction (a), draft-model speculation under load: what the step law predicts for a 0.6B drafter next to the 8B
# target when slots fill and contexts grow. The drafter keeps its own KV cache of the same prompt, so every draft
# step pays the drafter's context tax; the target pays its own once per cycle.
# Calibrated on the four recorded single-slot runs (output/specdecode), then extrapolated: NOT measured at k > 1.
# Assumptions: drafts of all slots are produced in one batched call (as the b12444 server loop does), acceptance
# does not depend on load or context, a draft token costs the target 0.32 ms (it rides in its sequence's step).
# usage: python3 -I s4_specmodel.py
import json
REPO = "/home/mikolajsemeniuk/Projects/inferenceoptimizationbench/"
F, TAU, KAPPA = 36.2, 0.32, 0.619
GB = {"8B": 8.7, "0.6B": 0.64, "1.7B": 1.83}                  # Q8_0 file sizes
KV = {"8B": 36 * 4096, "0.6B": 28 * 4096, "1.7B": 28 * 4096}  # bytes of KV per token (layers x 2 x 8 KV heads x 128 x f16)
OVER = 1.35                                                   # ms per draft step outside the model (fitted on draft0.6B-n8 thinking)
def target(k, C): return F + k * (TAU + KAPPA * C)
def draft_step(m, k, C): return F * GB[m] / GB["8B"] + OVER + k * (0.05 + KAPPA * KV[m] / KV["8B"] * C)
def tokens(n, p): return 1 + sum(p ** j for j in range(1, n + 1))
def rate(m, n, p, k, C):                                      # tokens per second of the whole server
    return 1000 * k * tokens(n, p) / (target(k, C) + k * n * TAU + n * draft_step(m, k, C))
print("check against the recorded single-slot runs (tokens per second, model vs measured):")
for tag, m, n in (("draft0.6B-n8", "0.6B", 8), ("draft0.6B-n16", "0.6B", 16), ("draft1.7B-n8", "1.7B", 8), ("draft1.7B-n16", "1.7B", 16)):
    for mode in ("nothink", "think"):
        for r in json.load(open(REPO + f"output/specdecode/{tag}/{mode}/summary.json")):
            if r["task"] != "gsm8k": continue
            C = (r["prompt_tokens"]["mean"] + r["completion_tokens"]["mean"] / 2) / 1000; acc = r["draft_acceptance"]
            pred = 1000 * (1 + acc * n) / (target(1, C) + n * TAU + n * draft_step(m, 1, C))
            print(f"  {tag:14} {mode:7} acceptance {acc:.2f}: model {pred:5.1f}, measured {r['tokens_per_s']['mean']:5.1f}")
P = 0.845   # per-token acceptance that reproduces 0.51 x 8 and 0.305 x 16 accepted tokens (thinking, GSM8K)
print(f"\npredicted speedup of the whole server over no speculation, drafter 0.6B, per-token acceptance {P} (thinking):")
print("  context (k tokens) | k=1: n=4 / 8 / 16 | k=4 | k=12 | best n at k = 1 / 2 / 4 / 8 / 12")
for C, lab in ((1.0, "short prompt, long thinking"), (3.6, "3000-token budget"), (6.7, "50% of the document"), (12.9, "full document")):
    row = f"  {C:4.1f} {lab:28}"
    for k in (1, 4, 12):
        row += " | " + " / ".join(f"{rate('0.6B', n, P, k, C) / (1000 * k / target(k, C)):.2f}" for n in (4, 8, 16))
    best = []
    for k in (1, 2, 4, 8, 12):
        n = max(range(0, 17), key=lambda n: rate("0.6B", n, P, k, C) if n else 1000 * k / target(k, C)); best.append(str(n))
    print(row + " | " + " / ".join(best))
print("\nsame with a model-free draft (no drafter cost), tokens per step and drafted per step from s1_ngram.py (LongBench full, N=2):")
for M, tps, dps in ((4, 1.521, 2.19), (8, 1.592, 4.20)):
    for C in (3.6, 12.9):
        print(f"  M={M} context {C:4.1f}k: " + " / ".join(f"k={k}: {tps * target(k, C) / (target(k, C) + k * dps * TAU):.2f}" for k in (1, 2, 4, 8, 12)))
print("\nfull table for the report: drafter 0.6B, speedup at k = 1 / 2 / 4 / 8 / 12 for fixed n = 8, fixed n = 4 and the best n at each k")
for C in (1.0, 3.6, 12.9):
    base = lambda k: 1000 * k / target(k, C)
    f = lambda n: " / ".join(f"{rate('0.6B', n, P, k, C) / base(k):.2f}" for k in (1, 2, 4, 8, 12))
    b = " / ".join(f"{max(max(rate('0.6B', n, P, k, C) for n in range(1, 17)) / base(k), 1.0):.2f}" for k in (1, 2, 4, 8, 12))
    print(f"  context {C:4.1f}k: n=8: {f(8)} | n=4: {f(4)} | best n: {b}")
