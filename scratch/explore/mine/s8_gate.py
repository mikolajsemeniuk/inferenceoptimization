# Own candidate "think only in the middle": answer without thinking first (cheap), keep that answer when it is
# confident; otherwise think on the same context (prompt already in the KV cache), and optionally give up
# thinking after L tokens and fall back to the no-thinking answer.
# Signals come from ladder/probe-seen (no-thinking answer + logprobs at ratios 0.05..1).
# Compared with the STRICT hull (thinking and no-thinking fixed arms). usage: python3 -I s8_gate.py strict
import sys; sys.path.insert(0, "/home/mikolajsemeniuk/Projects/inferenceoptimizationbench/scratch/explore/mine")
from lib import *
import lib
lib.STRICT[0] = True
ARM = {0.05: "embedding-0.05", 0.1: "embedding-0.10", 0.25: "embedding-0.25", 0.5: "embedding-0.50", 1: "full"}
P = {}
for f in glob.glob(ROOT + "ladder/probe-seen/*.jsonl"):
    for l in open(f):
        r = json.loads(l); P[(r["id"], r["ratio"])] = r
assert all((i, r) in P for i in IDS for r in ARM)
SIG = {"mean logprob": lambda x: x["logprob_mean"], "min logprob": lambda x: x["logprob_min"], "first logprob": lambda x: x["logprob_first"], "P(sufficient)": lambda x: x["p_yes"]}
print("== can the no-thinking answer's confidence tell when thinking is unnecessary? ==")
print("   target A: no-thinking answer is right (F1 >= 0.5); target B: thinking on the same context would not beat it by more than 0.1")
for r in (0.1, 0.25, 0.5, 1):
    t = ARM[r]; yA = {i: P[(i, r)]["score"] >= 0.5 for i in IDS}; yB = {i: P[(i, r)]["score"] >= T[t][i]["score"] - 0.1 for i in IDS}
    print(f"  ratio {r:<4} no-think F1 {mean([P[(i, r)]['score'] for i in IDS]):.3f}, think F1 {mean([T[t][i]['score'] for i in IDS]):.3f}, thinking unnecessary on {100*mean([1.0*yB[i] for i in IDS]):.0f}% | AUC "
          + "  ".join(f"{n}: A {auc([fn(P[(i, r)]) for i in IDS if yA[i]], [fn(P[(i, r)]) for i in IDS if not yA[i]]):.2f} B {auc([fn(P[(i, r)]) for i in IDS if yB[i]], [fn(P[(i, r)]) for i in IDS if not yB[i]]):.2f}" for n, fn in SIG.items()))

def gate(r, sig, q, L, think_arm=None):
    """accept the no-thinking answer for the top q share by confidence; else think (cap L, None = no cap)"""
    fn = SIG[sig]; vals = sorted(fn(P[(i, r)]) for i in IDS); tau = vals[int((1 - q) * (len(vals) - 1))] if q > 0 else float("inf")
    t = think_arm or ARM[r]; same = think_arm is None
    pol = {}
    for k in KS:
        p = {}
        for i in IDS:
            x = P[(i, r)]; pt = x["prompt_tokens"]; na = max(2, len(x["answer"]) // 4 + 2)
            c = (EMBED_S if r < 1 else 0) + prefill(pt, k) + decode(pt, na, k)
            if sig == "P(sufficient)": c += prefill(70, k) + step(k, pt)
            if q > 0 and fn(x) >= tau: p[i] = (c, x["score"]); continue
            y = T[t][i]
            if not same: c += prefill(y["prompt_tokens"], k)
            if L is None or y["reasoning_tokens"] <= L: p[i] = (c + decode(y["prompt_tokens"], y["completion_tokens"], k), y["score"])
            else: p[i] = (c + decode(y["prompt_tokens"], L, k), x["score"])
        pol[k] = p
    return pol
QS = [0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7]
clean = [(f"gate r={r} {sig} accept top {int(100*q)}% cap {L}", gate(r, sig, q, L)) for r in (0.1, 0.25, 0.5, 1) for sig in ("mean logprob", "min logprob", "first logprob") for q in QS for L in (None, 450, 800, 1500)
         if not (q == 0 and sig != "mean logprob")]
report("think only in the middle, same context for both modes (clean simulation)", clean, top=5, splits=10)
report("  ... gate only, no cap", [c for c in clean if c[0].endswith("cap None") and "top 0%" not in c[0]], top=3, splits=10)
proxy = [(f"gate r={r} {sig} top {int(100*q)}% -> think {SHORT(t)} cap {L}", gate(r, sig, q, L, t)) for r, t in ((0.25, "embedding-b3000"), (0.5, "embedding-b4500"), (0.1, "embedding-b3000"))
         for sig in ("mean logprob", "min logprob") for q in QS[1:] for L in (None, 600, 1000)]
report("gate on a ratio context, thinking on a budget arm, prefill paid twice (PROXY, conservative on cost)", proxy, top=5, splits=10)
