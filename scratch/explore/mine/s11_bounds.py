# Upper bounds: what could a PERFECT per-question choice of context save, at no loss of F1 against b3000?
# (in-sample oracle, flattered by noise: it also "saves" on lucky flips). usage: python3 -I s11_bounds.py
import sys; sys.path.insert(0, "/home/mikolajsemeniuk/Projects/inferenceoptimizationbench/scratch/explore/mine")
from lib import *
import s3_abstain as A   # for abst(); prints its own report first
print("\n\n==================== s11: bounds ====================")
ref = "embedding-b3000"
for name, arms in (("b1000, b2000, b3000", ["embedding-b1000", "embedding-b2000", "embedding-b3000"]), ("all embedding arms up to b3000", ["embedding-0.05", "embedding-b1000", "embedding-0.10", "embedding-b2000", "embedding-0.25", "embedding-b3000"]), ("all ten arms", ARMS)):
    row = f"  oracle = cheapest arm among [{name}] whose answer is no worse than b3000's:"
    for k in KS:
        c = mean([min(run_cost(t, i, k) for t in arms if T[t][i]["score"] >= T[ref][i]["score"] - 1e-9) for i in IDS]); b = mean([run_cost(ref, i, k) for i in IDS])
        row += f"  k={k}: {c:.2f}s = {c/b:.2f}x b3000"
    print(row)
print("  the same oracle with a coin instead of knowledge (cheapest arm of the set, whatever its answer) shows how much of that is just 'short runs are cheap':")
for k in KS:
    arms = ["embedding-b1000", "embedding-b2000", "embedding-b3000"]
    print(f"    k={k}: always-cheapest-of-three {mean([min(run_cost(t, i, k) for t in arms) for i in IDS]):.2f}s, F1 {mean([T[min(arms, key=lambda t: run_cost(t, i, k))][i]['score'] for i in IDS]):.3f}")
print("\n  where the server time of b3000 goes, by thinking length of the run:")
for k in KS:
    tot = sum(run_cost(ref, i, k) for i in IDS)
    print(f"    k={k}: " + "  ".join(f"R in ({lo},{hi}]: {100*sum(run_cost(ref, i, k) for i in IDS if lo < T[ref][i]['reasoning_tokens'] <= hi)/tot:.0f}% of time, {sum(lo < T[ref][i]['reasoning_tokens'] <= hi for i in IDS)} q, F1 {mean([T[ref][i]['score'] for i in IDS if lo < T[ref][i]['reasoning_tokens'] <= hi]):.2f}" for lo, hi in ((0, 300), (300, 700), (700, 5000))))
print("\n  abstention repair, paired with b3000 alone (an abstaining answer scores ~0, so redoing it cannot lose F1):")
rnd = random.Random(2)
for b in ("embedding-b4500", "embedding-0.50", "full"):
    d = [(T[b][i]["score"] - T[ref][i]["score"]) if A.abst(ref, i) else 0.0 for i in IDS]; bs = sorted(mean(rnd.choices(d, k=len(d))) for _ in range(2000))
    print(f"    b3000, redo on {SHORT(b):5} when the answer abstains ({sum(A.abst(ref, i) for i in IDS)} questions): dF1 {100*mean(d):+.1f} [{100*bs[50]:+.1f},{100*bs[1949]:+.1f}]  cost x b3000: "
          + " ".join(f"k={k} {1 + sum(run_cost(b, i, k, embed=False) for i in IDS if A.abst(ref, i)) / sum(run_cost(ref, i, k) for i in IDS):.2f}" for k in KS))
