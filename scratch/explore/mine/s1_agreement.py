# Candidate 1: agreement of final thinking answers across context sizes as a correctness signal, and the
# cascade built on it (run A and B; if they agree answer with B, else run C and answer with C).
# Every run is paid in full (embedding once, prefill and decode for each run). usage: python3 -I s1_agreement.py
import sys; sys.path.insert(0, "/home/mikolajsemeniuk/Projects/inferenceoptimizationbench/scratch/explore/mine")
from lib import *
import itertools
ORDER = ["embedding-0.05", "embedding-b1000", "embedding-0.10", "embedding-b2000", "embedding-0.25", "embedding-b3000", "embedding-b4500", "embedding-0.50", "full"]
MODES = [("f1", 0.5), ("overlap", 0.6), ("exact", 0)]
AG = {}
def ag(a, b, i, m):
    key = (a, b, i, m)
    if key not in AG: AG[key] = agree(T[a][i]["content"], T[b][i]["content"], *m)
    return AG[key]

print("== agreement between two arms as a signal that the answer of the larger arm is right (F1 >= 0.5) ==")
print(f"{'pair':16} {'agree%':>6} {'F1(B)|agree':>12} {'F1(B)|differ':>13} {'AUC':>6}   F1 of the best single arm of the pair")
for a, b in [("embedding-b1000", "embedding-b2000"), ("embedding-b1000", "embedding-b3000"), ("embedding-b2000", "embedding-b3000"),
             ("embedding-b2000", "embedding-b4500"), ("embedding-b3000", "embedding-b4500"), ("embedding-b3000", "full"),
             ("embedding-b4500", "full"), ("embedding-0.10", "embedding-b3000"), ("embedding-0.05", "embedding-b3000")]:
    m = MODES[1]
    A = [i for i in IDS if ag(a, b, i, m)]; D = [i for i in IDS if not ag(a, b, i, m)]
    right = lambda i: T[b][i]["score"] >= 0.5
    print(f"{SHORT(a)+'+'+SHORT(b):16} {100*len(A)/len(IDS):6.0f} {mean([T[b][i]['score'] for i in A]):12.3f} {mean([T[b][i]['score'] for i in D]):13.3f} "
          f"{auc([1.0*ag(a, b, i, m) for i in IDS if right(i)], [1.0*ag(a, b, i, m) for i in IDS if not right(i)]):6.3f}   {max(mean([T[t][i]['score'] for i in IDS]) for t in (a, b)):.3f}")

print("\n== what the third run buys on the questions where A and B differ (overlap agreement) ==")
for a, b, c in [("embedding-b1000", "embedding-b2000", "embedding-b4500"), ("embedding-b1000", "embedding-b2000", "full"),
                ("embedding-b2000", "embedding-b3000", "full"), ("embedding-b3000", "embedding-b4500", "full")]:
    D = [i for i in IDS if not ag(a, b, i, MODES[1])]
    print(f"  {SHORT(a)}+{SHORT(b)} differ on {len(D)}: F1 there  A {mean([T[a][i]['score'] for i in D]):.3f}  B {mean([T[b][i]['score'] for i in D]):.3f}  C={SHORT(c)} {mean([T[c][i]['score'] for i in D]):.3f}"
          f"   | where they agree ({len(IDS)-len(D)}): B {mean([T[b][i]['score'] for i in IDS if i not in set(D)]):.3f}  C {mean([T[c][i]['score'] for i in IDS if i not in set(D)]):.3f}")

def cascade(a, b, c, m):
    pol = {}
    for k in KS:
        p = {}
        for i in IDS:
            cost = run_cost(a, i, k) + run_cost(b, i, k, embed=(a == "full"))
            if ag(a, b, i, m): p[i] = (cost, T[b][i]["score"])
            else: p[i] = (cost + run_cost(c, i, k, embed=False), T[c][i]["score"])
        pol[k] = p
    return pol
configs = [(f"{SHORT(a)}+{SHORT(b)} agree[{m[0]}] else {SHORT(c)}", cascade(a, b, c, m)) for a, b, c in itertools.combinations(ORDER, 3) for m in MODES]
res = report("agreement cascade: run A and B, accept B if they agree, else run C", configs)
# the literal proposal of the brief
lit = [(n, p) for n, p in configs if n.startswith("b1000+b2000 ")]
report("the literal proposal: b1000 + b2000, else b3000 / b4500 / 0.50 / full", lit)

# sequential variant: A answers alone when a *free* signal allows; here the cheapest possible check, A vs the
# no-thinking answer on a ratio arm of similar size (the no-thinking run is cheap), else run C.
NT = {"embedding-b1000": "embedding-0.10", "embedding-b2000": "embedding-0.25", "embedding-b3000": "embedding-0.25", "embedding-0.10": "embedding-0.10",
      "embedding-0.25": "embedding-0.25", "embedding-0.50": "embedding-0.50", "embedding-b4500": "embedding-0.50"}
def nt_cascade(a, c, m):
    pol = {}
    for k in KS:
        p = {}
        for i in IDS:
            cost = run_cost(a, i, k) + run_cost(NT[a], i, k, embed=False, mode="nothink")
            if agree(T[a][i]["content"], N[NT[a]][i]["content"], *m): p[i] = (cost, T[a][i]["score"])
            else: p[i] = (cost + run_cost(c, i, k, embed=False), T[c][i]["score"])
        pol[k] = p
    return pol
configs2 = [(f"{SHORT(a)} think vs {SHORT(NT[a])} nothink [{m[0]}] else {SHORT(c)}", nt_cascade(a, c, m)) for a in NT for c in ORDER if ORDER.index(c) > ORDER.index(a) for m in MODES]
report("thinking answer checked against a no-thinking answer on a similar context, else run C", configs2)
