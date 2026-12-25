# Fixed arms: cost and F1 at k = 1, 4, 12, the hull, score re-computation check, and the noise floor
# (how often two arms of nearly the same size flip a question in either direction).
import sys; sys.path.insert(0, "/home/mikolajsemeniuk/Projects/inferenceoptimizationbench/scratch/explore/mine")
from lib import *
print("questions:", len(IDS), {t: sum(1 for i in IDS if TASK[i] == t) for t in set(TASK.values())})
# score field must equal max f1(content, gold): we re-score voted answers later with the same function
bad = sum(abs(score_of(T[t][i]["content"], i) - T[t][i]["score"]) > 1e-6 for t in ARMS for i in IDS)
print("rows where recomputed F1 differs from stored score:", bad, "of", len(ARMS) * len(IDS))
print("finish reasons:", {SHORT(t): {fr: sum(1 for i in IDS if T[t][i]["finish_reason"] == fr) for fr in {T[t][i]["finish_reason"] for i in IDS}} for t in ARMS})
print("\n== fixed thinking arms, cold documents ==")
print(f"{'arm':10} {'F1':>6} {'prompt':>7} {'think':>6} " + " ".join(f"{'cost k='+str(k):>11}" for k in KS) + "   on hull at k=")
for t in sorted(ARMS, key=lambda t: mean([T[t][i]["prompt_tokens"] for i in IDS])):
    on = []
    for k in KS:
        pts = fixed_points(k, IDS); h = hull(pts); c, f = pts[ARMS.index(t)]
        if abs(h(c) - f) < 1e-9 and c <= max(pts, key=lambda p: p[1])[0]: on.append(str(k))
    print(f"{SHORT(t):10} {mean([T[t][i]['score'] for i in IDS]):6.3f} {mean([T[t][i]['prompt_tokens'] for i in IDS]):7.0f} {mean([T[t][i]['reasoning_tokens'] for i in IDS]):6.0f} "
          + " ".join(f"{mean([run_cost(t, i, k) for i in IDS]):11.2f}" for k in KS) + "   " + ",".join(on))
print("\nno-thinking arms (not in the hull by the route.py standard; shown for reference):")
for t in N:
    print(f"  {SHORT(t):10} F1 {mean([N[t][i]['score'] for i in IDS]):.3f} " + " ".join(f"cost k={k}: {mean([run_cost(t, i, k, mode='nothink') for i in IDS]):5.2f}" for k in KS))

print("\n== noise floor: per-question flips between arms (|dF1| >= 0.3) ==")
pairs = [("embedding-b3000", "embedding-0.25"), ("embedding-b4500", "embedding-0.50"), ("embedding-b4500", "embedding-b3000"),
         ("full", "embedding-0.50"), ("full", "embedding-b4500"), ("full", "embedding-b3000"), ("embedding-b3000", "embedding-b2000"),
         ("embedding-b2000", "embedding-b1000"), ("full", "embedding-b1000")]
for a, b in pairs:
    up = sum(T[a][i]["score"] - T[b][i]["score"] >= 0.3 for i in IDS); dn = sum(T[b][i]["score"] - T[a][i]["score"] >= 0.3 for i in IDS)
    same = sum(agree(T[a][i]["content"], T[b][i]["content"], "overlap", 0.6) for i in IDS)
    print(f"  {SHORT(a):6} vs {SHORT(b):6}: first better {up:3d}, second better {dn:3d}, net {up-dn:+3d}; answers agree on {same} of {len(IDS)}")

print("\n== oracles (in-sample, inflated by picking the maximum of noisy scores) ==")
for name, arms in (("budget arms + full", BUDGET + ["full"]), ("b1000,b2000,b3000", BUDGET[1:]), ("b1000,b2000", BUDGET[2:]), ("b2000,b3000", BUDGET[1:3]), ("all arms", ARMS)):
    print(f"  best of {name:20}: F1 {mean([max(T[t][i]['score'] for t in arms) for i in IDS]):.3f}")
# how much of an 'oracle of two' is pure noise? compare with two arms of equal size
print(f"  best of b3000, 0.25 (same size, different chunks): {mean([max(T['embedding-b3000'][i]['score'], T['embedding-0.25'][i]['score']) for i in IDS]):.3f}")
print(f"  best of b4500, 0.50: {mean([max(T['embedding-b4500'][i]['score'], T['embedding-0.50'][i]['score']) for i in IDS]):.3f}")
