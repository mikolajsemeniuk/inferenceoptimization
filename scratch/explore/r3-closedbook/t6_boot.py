# T6: bootstrap intervals (over questions) for the headline shares, and a spot check of what a "late new document fact" looks like.
import sys, json, random; sys.path.insert(0, "/home/mikolajsemeniuk/Projects/inferenceoptimizationbench/scratch/explore/r3-closedbook")
from lib import *
A = json.load(open(REPO + "scratch/explore/r3-closedbook/timeline_full.json"))
def bootratio(num, den, n=2000, seed=1):
    rnd = random.Random(seed); m = len(num); out = []
    for _ in range(n):
        idx = [rnd.randrange(m) for _ in range(m)]
        d = sum(den[i] for i in idx); out.append(sum(num[i] for i in idx) / d if d else 0)
    out.sort(); return out[int(.025 * n)], out[int(.975 * n)]
def show(name, num, den):
    lo, hi = bootratio(num, den); print(f"{name:88s} {sum(num)/sum(den):5.1%} [{lo:.1%}, {hi:.1%}]")
show("thinking tokens written after the last new document fact", [a["T"] - a["last_new"] for a in A], [a["T"] for a in A])
G = [a for a in A if a["gold_pos"] is not None and not a["gold_in_q"]]
show("thinking tokens written after the gold answer first appears (traces where it appears)", [a["T"] - a["gold_pos"] for a in G], [a["T"] for a in G])
for n in (200, 300, 500):
    L = [a for a in A if a["T"] > n]
    show(f"traces longer than {n} tokens that add a new document fact after token {n}", [float(any(p > n for p, _ in a['anchors'])) for a in L], [1.0] * len(L))
    show(f"thinking tokens that come after token {n}", [max(a["T"] - n, 0) for a in A], [a["T"] for a in A])
    C = [a for a in G if a["score"] >= 0.5]
    show(f"correct traces whose gold answer is first written after token {n}", [float(a["gold_pos"] > n) for a in C], [1.0] * len(C))
late = [a for a in A if a["T"] > 300 and sum(1 for p, _ in a["anchors"] if p > 300) >= 3]
show("thinking tokens held by traces with 3+ new document facts after token 300", [a["T"] if a in late else 0 for a in A], [a["T"] for a in A])
show("share of the arm's F1 mass held by those traces", [a["score"] if a in late else 0 for a in A], [a["score"] for a in A])
print("\nspot check, late anchors of 6 random long traces:")
rnd = random.Random(7)
for a in rnd.sample(late, 6):
    print(f"  {a['id'][-8:]} {a['task'][10:]:9s} T={a['T']:4d} F1={a['score']:.2f} late: " + "; ".join(f"{p:.0f}:{x}" for p, x in a["anchors"] if p > 300)[:260])
