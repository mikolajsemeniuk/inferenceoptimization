# Checks on the race result of s9: is "the first stream to finish gives the better answer" consistent across
# pairs and tasks, and how much shorter is the minimum of two thinking lengths?
# usage: python3 -I s9b_race_checks.py [held]   (held = the fresh questions, once their arms are finished)
import sys; sys.path.insert(0, "/home/mikolajsemeniuk/Projects/inferenceoptimizationbench/scratch/explore/mine")
from lib import *
import itertools
big = [t for t in ["embedding-0.25", "embedding-b3000", "embedding-b4500", "embedding-0.50", "full"] if t in T]
print(f"questions: {len(IDS)} from {BASE}; arms available: {[SHORT(t) for t in big]}")
if len(big) < 2: sys.exit("need at least two arms of 3000 tokens or more")
rnd = random.Random(8)
def corr(x, y):
    mx, my = mean(x), mean(y); return sum((a-mx)*(b-my) for a, b in zip(x, y)) / math.sqrt(sum((a-mx)**2 for a in x) * sum((b-my)**2 for b in y))
print(f"{'pair':14} {'F1 a':>6} {'F1 b':>6} {'first':>6} {'second':>6} {'first - second [95% CI]':>26} {'first - best single':>20} {'min/mean tokens':>16} {'corr log len':>12}")
for a, b in itertools.combinations(big, 2):
    fi = {i: (a if T[a][i]["completion_tokens"] <= T[b][i]["completion_tokens"] else b) for i in IDS}; se = {i: (b if fi[i] == a else a) for i in IDS}
    d = [T[fi[i]][i]["score"] - T[se[i]][i]["score"] for i in IDS]; bs = sorted(mean(rnd.choices(d, k=len(d))) for _ in range(2000))
    fa, fb = mean([T[a][i]["score"] for i in IDS]), mean([T[b][i]["score"] for i in IDS]); ff = mean([T[fi[i]][i]["score"] for i in IDS])
    mn = mean([min(T[a][i]["completion_tokens"], T[b][i]["completion_tokens"]) for i in IDS]); av = mean([(T[a][i]["completion_tokens"] + T[b][i]["completion_tokens"]) / 2 for i in IDS])
    print(f"{SHORT(a)+'+'+SHORT(b):14} {fa:6.3f} {fb:6.3f} {ff:6.3f} {mean([T[se[i]][i]['score'] for i in IDS]):6.3f} {100*mean(d):+10.1f} [{100*bs[50]:+5.1f},{100*bs[1949]:+5.1f}] {100*(ff-max(fa, fb)):+20.1f} {mn/av:16.2f} "
          f"{corr([math.log(1+T[a][i]['reasoning_tokens']) for i in IDS], [math.log(1+T[b][i]['reasoning_tokens']) for i in IDS]):12.2f}")
PA, PB = ("embedding-b3000", "embedding-b4500") if "embedding-b4500" in T else (big[1] if "embedding-b3000" in big else big[0], big[-1])
print(f"\nby task, race {SHORT(PA)}+{SHORT(PB)} (first to finish):")
for task in sorted(set(TASK.values())):
    S = [i for i in IDS if TASK[i] == task]; a, b = PA, PB
    w = {i: (a if T[a][i]["completion_tokens"] <= T[b][i]["completion_tokens"] else b) for i in S}
    print(f"  {task:9} first arm {mean([T[a][i]['score'] for i in S]):.3f}  second arm {mean([T[b][i]['score'] for i in S]):.3f}  first to finish {mean([T[w[i]][i]['score'] for i in S]):.3f}   mean tokens {mean([T[a][i]['completion_tokens'] for i in S]):.0f}, {mean([T[b][i]['completion_tokens'] for i in S]):.0f}, min {mean([min(T[a][i]['completion_tokens'], T[b][i]['completion_tokens']) for i in S]):.0f}")
print("\nwithout the runs that hit the 4096-token limit in either arm (the earlier 'shortest run wins' on GSM/MMLU was a cap artefact):")
a, b = PA, PB; S = [i for i in IDS if T[a][i]["finish_reason"] == "stop" and T[b][i]["finish_reason"] == "stop"]
w = {i: (a if T[a][i]["completion_tokens"] <= T[b][i]["completion_tokens"] else b) for i in S}
print(f"  n={len(S)}: {SHORT(a)} {mean([T[a][i]['score'] for i in S]):.3f}, {SHORT(b)} {mean([T[b][i]['score'] for i in S]):.3f}, first to finish {mean([T[w[i]][i]['score'] for i in S]):.3f}")
print("\nwhy the first finisher is better: when the two answers differ in score by >= 0.3, share of cases where the shorter run is the right one, by how different the lengths are:")
for lo, hi in ((1.0, 1.25), (1.25, 2.0), (2.0, 100)):
    w = l = 0
    for x, y in itertools.combinations([t for t in big if t != "embedding-0.25"], 2):
        for i in IDS:
            d = T[x][i]["score"] - T[y][i]["score"]
            if abs(d) < 0.3: continue
            rx, ry = T[x][i]["reasoning_tokens"], T[y][i]["reasoning_tokens"]; ratio = max(rx, ry) / max(1, min(rx, ry))
            if lo <= ratio < hi: w += (d > 0) == (rx < ry); l += (d > 0) != (rx < ry)
    print(f"  length ratio {lo}-{hi}: shorter run right in {w} of {w+l} flips ({100*w/max(1, w+l):.0f}%) (all pairs of arms of 3000+ tokens pooled, not independent)")
