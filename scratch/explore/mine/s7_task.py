# Is the pre-run router of s6 (0.10 -> b3000, +3.9 pts held-out at k=12) a per-question method or task identity?
#  a) AUC of its out-of-fold predictions WITHIN each task
#  b) the same router trained on two tasks and applied to the third (leave-one-task-out)
#  c) a static rule that only knows the task: best fixed arm per task, chosen on one half, scored on the other
#  d) a one-feature rule: document length
# usage: python3 -I s7_task.py
import sys; sys.path.insert(0, "/home/mikolajsemeniuk/Projects/inferenceoptimizationbench/scratch/explore/mine")
from lib import *
import s6_router as R6   # reuses feature code (prints its own report first)
print("\n\n==================== s7: task identity check ====================")
PRE = R6.PRE; names = sorted(next(iter(PRE.values())))
TASKS = sorted(set(TASK.values()))
def fit_predict(tr, te, y, F=PRE, l2=3.0):
    mu = [mean([float(F[i][n]) for i in tr]) for n in names]
    sd = [max(1e-9, math.sqrt(mean([(float(F[i][n]) - m) ** 2 for i in tr]))) for n, m in zip(names, mu)]
    z = lambda i: [(float(F[i][n]) - m) / s for n, m, s in zip(names, mu, sd)]
    w = R6.logreg([z(i) for i in tr], [y[i] for i in tr], l2)
    return {i: 1 / (1 + math.exp(-max(-30, min(30, w[-1] + sum(a * b for a, b in zip(w, z(i))))))) for i in te}
for s, b in (("embedding-0.10", "embedding-b3000"), ("embedding-b1000", "embedding-b3000"), ("embedding-0.05", "embedding-b3000")):
    y = {i: 1.0 * (T[s][i]["score"] >= T[b][i]["score"] - 0.1) for i in IDS}
    p = R6.oof(PRE, y)
    print(f"\n{SHORT(s)} -> {SHORT(b)}: out-of-fold AUC all {auc([p[i] for i in IDS if y[i]], [p[i] for i in IDS if not y[i]]):.3f}; within task: "
          + ", ".join(f"{t} {auc([p[i] for i in IDS if y[i] and TASK[i] == t], [p[i] for i in IDS if not y[i] and TASK[i] == t]):.3f} (good enough {100*mean([y[i] for i in IDS if TASK[i] == t]):.0f}%)" for t in TASKS))
    q = {}
    for t in TASKS: q.update(fit_predict([i for i in IDS if TASK[i] != t], [i for i in IDS if TASK[i] == t], y))
    print(f"   leave-one-task-out AUC all {auc([q[i] for i in IDS if y[i]], [q[i] for i in IDS if not y[i]]):.3f}; per task: "
          + ", ".join(f"{t} {auc([q[i] for i in IDS if y[i] and TASK[i] == t], [q[i] for i in IDS if not y[i] and TASK[i] == t]):.3f}" for t in TASKS))
    cfg = [(f"LOTO pre {SHORT(s)}->{SHORT(b)} tau={tau}", {k: {i: ((run_cost(s, i, k), T[s][i]["score"]) if q[i] >= tau else (run_cost(b, i, k), T[b][i]["score"])) for i in IDS} for k in KS}) for tau in R6.TAUS]
    report(f"leave-one-task-out pre-run router {SHORT(s)}->{SHORT(b)}", cfg, top=2)
    # one feature: document length (ratio arms keep a share, so long documents keep more tokens)
    cfg = [(f"doc >= {D} tokens: {SHORT(s)}, else {SHORT(b)}", {k: {i: ((run_cost(s, i, k), T[s][i]["score"]) if T["full"][i]["prompt_tokens"] >= D else (run_cost(b, i, k), T[b][i]["score"])) for i in IDS} for k in KS})
           for D in (6000, 8000, 10000, 12000, 14000, 15000, 16000)]
    report(f"document-length rule {SHORT(s)}->{SHORT(b)}", cfg, top=2)

# c) static rule by task
import itertools
CAND = ["embedding-0.05", "embedding-b1000", "embedding-0.10", "embedding-b2000", "embedding-b3000", "embedding-b4500"]
cfg = []
for combo in itertools.product(CAND, repeat=3):
    arm = dict(zip(TASKS, combo))
    cfg.append(("by task: " + " ".join(f"{t[:5]}={SHORT(arm[t])}" for t in TASKS), {k: {i: (run_cost(arm[TASK[i]], i, k), T[arm[TASK[i]]][i]["score"]) for i in IDS} for k in KS}))
report("static rule that knows the task (one fixed arm per task)", cfg, top=3, splits=10)
