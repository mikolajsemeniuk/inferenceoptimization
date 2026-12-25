# T7: robustness of the "new document fact" heuristic. Strict anchors only: multi-word names, numbers with 3+ digits,
# and single words that are never written in lower case anywhere in the 300 thinking traces (so: proper names).
import sys, json, re, collections; sys.path.insert(0, "/home/mikolajsemeniuk/Projects/inferenceoptimizationbench/scratch/explore/r3-closedbook")
from lib import *
A = json.load(open(REPO + "scratch/explore/r3-closedbook/timeline_full.json")); rows = load("full")
low = collections.Counter()
for r in rows.values():
    for w in re.findall(r"\b[a-z][a-z'’\-]+\b", r["reasoning"] or ""): low[w] += 1
def strict(an):
    if " " in an: return True
    if re.fullmatch(r"[\d]+", an): return len(an) >= 3
    return low[an] == 0 and len(an) >= 4
def q(v, p): v = sorted(v); return v[min(len(v) - 1, int(p * len(v)))] if v else float("nan")
for a in A:
    a["sa"] = [(p, x) for p, x in a["anchors"] if strict(x)]
    a["sl"] = max((p for p, _ in a["sa"]), default=0.0)
allT = sum(a["T"] for a in A)
print(f"strict anchors per trace: {mean([len(a['sa']) for a in A]):.1f} (loose: {mean([len(a['anchors']) for a in A]):.1f})")
print(f"last new strict anchor at token p25/p50/p75/p90 = {q([a['sl'] for a in A],.25):.0f}/{q([a['sl'] for a in A],.5):.0f}/{q([a['sl'] for a in A],.75):.0f}/{q([a['sl'] for a in A],.9):.0f}; share of the trace p50 {q([a['sl']/a['T'] for a in A],.5):.2f}")
print(f"thinking tokens after the last new strict anchor: {sum(a['T']-a['sl'] for a in A)/allT:.0%}")
for name, S in [("correct", [a for a in A if a["score"] >= 0.5]), ("wrong", [a for a in A if a["score"] < 0.5])]:
    print(f"  {name}: last new strict anchor p50/p75/p90 = {q([a['sl'] for a in S],.5):.0f}/{q([a['sl'] for a in S],.75):.0f}/{q([a['sl'] for a in S],.9):.0f}; tokens after it {sum(a['T']-a['sl'] for a in S)/sum(a['T'] for a in S):.0%}")
for n in (150, 200, 300, 500):
    L = [a for a in A if a["T"] > n]; w = [a for a in L if any(p > n for p, _ in a["sa"])]
    C = [a for a in L if a["score"] >= 0.5]; wc = [a for a in C if any(p > n for p, _ in a["sa"])]
    print(f"cut {n}: traces longer {len(L)}; with a new strict anchor later {len(w)} ({len(w)/len(L):.0%}); among correct longer traces {len(wc)}/{len(C)} ({len(wc)/max(len(C),1):.0%}); new strict anchors later per trace {mean([sum(1 for p,_ in a['sa'] if p>n) for a in L]):.1f}")
late = [a for a in A if a["T"] > 300 and sum(1 for p, _ in a["sa"] if p > 300) >= 3]
print(f"traces with 3+ new strict anchors after token 300: {len(late)}; thinking tokens {sum(a['T'] for a in late)/allT:.0%}; F1 {mean([a['score'] for a in late]):.3f}; F1 mass {sum(a['score'] for a in late)/sum(a['score'] for a in A):.0%}")
dec = [0] * 10
for a in A:
    for p, _ in a["sa"]: dec[min(9, int(10 * p / a["T"]))] += 1
print("strict anchors by decile of the trace: " + " ".join(f"{x/sum(dec):.0%}" for x in dec))
