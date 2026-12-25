# Own candidate: the model's FINAL answer says the passages do not contain the information ("abstention").
# Escalate only those questions to a larger context. usage: python3 -I s3_abstain.py
import sys; sys.path.insert(0, "/home/mikolajsemeniuk/Projects/inferenceoptimizationbench/scratch/explore/mine")
from lib import *
ABST = re.compile(r"\bnot (explicitly |directly |specifically |clearly )?(mentioned|provided|specified|stated|given|available|identified|included|found|listed|indicated|named)|"
                  r"\b(does|do|did)(n't| not) (explicitly |directly |specifically )?(provide|mention|contain|specify|include|state|identify|indicate|name|give|list)|"
                  r"\bno (information|mention|data|details|reference|record)|cannot be determined|can't be determined|unable to determine|not enough information|insufficient|"
                  r"\bunknown\b|none of the (provided |given )?(passages|texts|documents)|there is no |cannot determine|is unclear|not possible to determine")
def abst(t, i): return bool(ABST.search(T[t][i]["content"].lower())) or T[t][i]["finish_reason"] == "length" or not T[t][i]["content"].strip()
ORDER = ["embedding-0.05", "embedding-b1000", "embedding-0.10", "embedding-b2000", "embedding-0.25", "embedding-b3000", "embedding-b4500", "embedding-0.50", "full"]
print("== abstention in the final answer, by arm ==")
print(f"{'arm':8} {'abstains':>8} {'F1|abst':>8} {'F1|answers':>10}   F1 of larger arms on the abstained questions")
for t in ORDER:
    A = [i for i in IDS if abst(t, i)]; B = [i for i in IDS if not abst(t, i)]
    print(f"{SHORT(t):8} {len(A):8d} {mean([T[t][i]['score'] for i in A]):8.3f} {mean([T[t][i]['score'] for i in B]):10.3f}   "
          + "  ".join(f"{SHORT(u)} {mean([T[u][i]['score'] for i in A]):.3f}" for u in ORDER[ORDER.index(t)+1:] if u in ("embedding-b2000", "embedding-b3000", "embedding-b4500", "full")))
print("  abstentions by task at b1000:", {task: sum(abst("embedding-b1000", i) for i in IDS if TASK[i] == task) for task in sorted(set(TASK.values()))})
print("  are abstentions persistent? b1000 abstains ->", {SHORT(u): sum(abst(u, i) for i in IDS if abst("embedding-b1000", i)) for u in ORDER[2:]})

def cascade(rungs):
    pol = {}
    for k in KS:
        p = {}
        for i in IDS:
            cost = 0
            for j, t in enumerate(rungs):
                cost += run_cost(t, i, k, embed=(j == 0))
                if j == len(rungs) - 1 or not abst(t, i): break
            p[i] = (cost, T[t][i]["score"])
        pol[k] = p
    return pol
import itertools
configs = [(">".join(SHORT(t) for t in r), cascade(list(r))) for n in (2, 3) for r in itertools.combinations(ORDER, n)]
res = report("abstention cascade: answer on a small context, redo on a larger one only when the final answer abstains", configs, top=6)
# pre-specified, not selected: the natural two-rung ladders
for name in ("b1000>b3000", "b1000>b4500", "b2000>b4500", "b1000>b2000>b4500", "0.10>b3000", "0.05>b3000", "b2000>b3000", "b3000>full", "b3000>b4500"):
    pol = dict(configs)[name]
    print(f"  {name:20} " + "  ".join(f"k={k}: cost {gain(pol[k], k, IDS)[1]:5.2f}s F1 {gain(pol[k], k, IDS)[2]:.3f} gain {100*gain(pol[k], k, IDS)[0]:+5.1f} [{100*boot(pol[k], k, 600)[0]:+5.1f},{100*boot(pol[k], k, 600)[1]:+5.1f}]" for k in KS))
