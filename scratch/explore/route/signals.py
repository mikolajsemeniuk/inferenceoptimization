# Is there a per-question signal that says "this question does not survive compression"? Uses only the finished grid.
import sys; sys.path.insert(0, "/home/mikolajsemeniuk/Projects/inferenceoptimizationbench/scratch/explore/route")
from common import *
T = {t: load(t, "think") for t in TAGS}; N = {t: load(t, "nothink") for t in TAGS}
ids = sorted(set.intersection(*[set(d) for d in list(T.values()) + list(N.values())]))
print("questions:", len(ids))
E = ["embedding-0.50", "embedding-0.25", "embedding-0.10", "embedding-0.05"]

print("\n== oracle: per question the strongest compression whose thinking answer is no worse than with the full document ==")
pick = {}
for i in ids:
    pick[i] = next(t for t in reversed(["full"] + E) if T[t][i]["score"] >= T["full"][i]["score"] - 1e-9)
print({t: sum(1 for i in ids if pick[i] == t) for t in ["full"] + E}, "F1", round(mean([T[pick[i]][i]["score"] for i in ids]), 3))
best = {i: max(["full"] + E, key=lambda t: (T[t][i]["score"], -T[t][i]["prompt_tokens"])) for i in ids}
print("oracle best-score arm:", {t: sum(1 for i in ids if best[i] == t) for t in ["full"] + E}, "F1", round(mean([T[best[i]][i]["score"] for i in ids]), 3))

for low in ("embedding-0.10", "embedding-0.25"):
    print(f"\n== signals for harm at {low} (harm = thinking F1 drops by >= 0.3 vs full) ==")
    harm = {i: T["full"][i]["score"] - T[low][i]["score"] >= 0.3 for i in ids}
    gain = {i: T[low][i]["score"] - T["full"][i]["score"] >= 0.3 for i in ids}
    print(f"harmed {sum(harm.values())}, improved {sum(gain.values())}, of {len(ids)}")
    sig = {
        "thinking tokens at low": lambda i: T[low][i]["reasoning_tokens"],
        "nothink answers low vs 0.50 disagree": lambda i: 1 - f1(N[low][i]["content"], N["embedding-0.50"][i]["content"]),
        "nothink answers low vs 0.25 disagree": lambda i: 1 - f1(N[low][i]["content"], N["embedding-0.25"][i]["content"]),
        "nothink answers low vs full disagree": lambda i: 1 - f1(N[low][i]["content"], N["full"][i]["content"]),
        "nothink 0.05 vs low disagree": lambda i: 1 - f1(N["embedding-0.05"][i]["content"], N[low][i]["content"]),
        "nothink answer length at low": lambda i: N[low][i]["completion_tokens"],
        "think answer vs nothink answer at low disagree": lambda i: 1 - f1(T[low][i]["content"], N[low][i]["content"]),
        "reasoning says missing": lambda i: len(re.findall(r"not mention|no mention|doesn't mention|does not mention|not provided|no information|not stated|not specif|isn't mention|not directly|unclear|not explicitly|don't see|do not see", T[low][i]["reasoning"].lower())),
        "question length": lambda i: len(T[low][i].get("prompt", "")[-300:]),
    }
    for name, fn in sig.items():
        pos = [fn(i) for i in ids if harm[i]]; neg = [fn(i) for i in ids if not harm[i]]
        print(f"  AUC {auc(pos, neg):.3f}  {name}")
    for task in sorted({T[low][i]["task"] for i in ids}):
        sub = [i for i in ids if T[low][i]["task"] == task]
        print(f"  {task}: harmed {sum(harm[i] for i in sub)} improved {sum(gain[i] for i in sub)}")
