# Candidate 5: why does compression sometimes IMPROVE the answer over the full document? Is "this question
# prefers a small context" a property of the question (then a method could use it) or run-to-run noise?
# usage: python3 -I s5_why.py
import sys; sys.path.insert(0, "/home/mikolajsemeniuk/Projects/inferenceoptimizationbench/scratch/explore/mine")
from lib import *
Q = questions()
def corr(x, y):
    mx, my = mean(x), mean(y); d = math.sqrt(sum((a-mx)**2 for a in x) * sum((b-my)**2 for b in y))
    return sum((a-mx)*(b-my) for a, b in zip(x, y)) / d if d else float("nan")
S = lambda t: [T[t][i]["score"] for i in IDS]
def cboot(fn, n=1000, seed=4):
    rnd = random.Random(seed); v = sorted(fn(rnd.choices(IDS, k=len(IDS))) for _ in range(n)); return v[int(.025*n)], v[int(.975*n)-1]

print("== 1. flips against the full document are symmetric ==")
for t in ("embedding-0.50", "embedding-b4500", "embedding-b3000", "embedding-0.25", "embedding-b2000", "embedding-0.10", "embedding-b1000"):
    up = [i for i in IDS if T[t][i]["score"] - T["full"][i]["score"] >= 0.3]; dn = [i for i in IDS if T["full"][i]["score"] - T[t][i]["score"] >= 0.3]
    print(f"  {SHORT(t):6}: improved over full {len(up):3d}, harmed {len(dn):3d}   improved by task {dict((k, sum(TASK[i] == k for i in up)) for k in sorted(set(TASK.values())))}")

print("\n== 2. is 'prefers the smaller context' a property of the question? ==")
print("   correlation of (small - large) score differences measured on DISJOINT pairs of arms; 0 = pure noise")
tests = [(("embedding-b3000", "full"), ("embedding-0.25", "embedding-0.50")), (("embedding-b3000", "full"), ("embedding-b4500", "embedding-0.50")),
         (("embedding-b4500", "full"), ("embedding-b3000", "embedding-0.50")), (("embedding-b4500", "full"), ("embedding-0.25", "embedding-0.50")),
         (("embedding-0.25", "full"), ("embedding-b4500", "embedding-0.50")), (("embedding-0.25", "full"), ("embedding-b3000", "embedding-0.50")),
         (("embedding-b1000", "embedding-b3000"), ("embedding-0.10", "embedding-0.25")), (("embedding-b1000", "embedding-b4500"), ("embedding-0.10", "embedding-b3000")),
         (("embedding-b2000", "embedding-b4500"), ("embedding-0.10", "embedding-b3000")), (("embedding-0.05", "embedding-b3000"), ("embedding-b1000", "embedding-b4500"))]
for (a, b), (c, d) in tests:
    f = lambda ids: corr([T[a][i]["score"] - T[b][i]["score"] for i in ids], [T[c][i]["score"] - T[d][i]["score"] for i in ids])
    lo, hi = cboot(f)
    both = sum(T[a][i]["score"] - T[b][i]["score"] >= 0.3 and T[c][i]["score"] - T[d][i]["score"] >= 0.3 for i in IDS)
    na = sum(T[a][i]["score"] - T[b][i]["score"] >= 0.3 for i in IDS); nc = sum(T[c][i]["score"] - T[d][i]["score"] >= 0.3 for i in IDS)
    hb = sum(T[b][i]["score"] - T[a][i]["score"] >= 0.3 and T[d][i]["score"] - T[c][i]["score"] >= 0.3 for i in IDS)
    ha = sum(T[b][i]["score"] - T[a][i]["score"] >= 0.3 for i in IDS); hc = sum(T[d][i]["score"] - T[c][i]["score"] >= 0.3 for i in IDS)
    print(f"  ({SHORT(a)} - {SHORT(b)}) vs ({SHORT(c)} - {SHORT(d)}): r = {f(IDS):+.3f} [{lo:+.3f},{hi:+.3f}]   small wins in both {both} (chance {na*nc/len(IDS):.1f});  small loses in both {hb} (chance {ha*hc/len(IDS):.1f})")

print("\n== 3. how much of the oracle headroom is the maximum of noisy runs? ==")
big = ["embedding-b3000", "embedding-b4500", "embedding-0.50", "full"]
print("   four arms with statistically equal F1 (0.642-0.659), i.e. interchangeable 'full information' runs:")
m = [mean([T[t][i]["score"] for t in big]) for i in IDS]
allr = sum(min(T[t][i]["score"] for t in big) >= 0.5 for i in IDS); allw = sum(max(T[t][i]["score"] for t in big) < 0.5 for i in IDS)
print(f"   right in all four {allr}, wrong in all four {allw}, mixed {len(IDS)-allr-allw} of {len(IDS)}")
import itertools
print(f"   mean F1 of one arm {mean(m):.3f}; best of 2 (mean over pairs) {mean([mean([max(T[a][i]['score'], T[b][i]['score']) for i in IDS]) for a, b in itertools.combinations(big, 2)]):.3f}; best of 3 {mean([mean([max(T[t][i]['score'] for t in c) for i in IDS]) for c in itertools.combinations(big, 3)]):.3f}; best of 4 {mean([max(T[t][i]['score'] for t in big) for i in IDS]):.3f}")
print(f"   the 'smallest context no worse than full' oracle (0.703) and 'best arm' oracle (0.759-0.793) sit inside this range: picking the maximum over 2-4 runs of EQUAL quality already gives +5..+10 pts")
# model check: if runs were independent draws with a per-question success probability, what would best-of-n be?
right = {i: [T[t][i]["score"] >= 0.5 for t in big] for i in IDS}
p = [mean([1.0 * x for x in right[i]]) for i in IDS]
print(f"   accuracy (F1>=0.5) one arm {mean(p):.3f}; best-of-4 observed {mean([1.0*any(right[i]) for i in IDS]):.3f}")
print(f"   pairwise agreement of right/wrong between two of the four arms: {mean([mean([1.0*(right[i][a] == right[i][b]) for i in IDS]) for a, b in itertools.combinations(range(4), 2)]):.3f}")

print("\n== 4. systematic effect of document length (the only place where 'distraction' could show) ==")
D = sorted(IDS, key=lambda i: T["full"][i]["prompt_tokens"]); n = len(D) // 3
rnd = random.Random(9)
for name, part in (("shortest third", D[:n]), ("middle third", D[n:2*n]), ("longest third", D[2*n:])):
    row = f"  {name:14} doc {mean([T['full'][i]['prompt_tokens'] for i in part]):6.0f} tok  full F1 {mean([T['full'][i]['score'] for i in part]):.3f} |"
    for t in ("embedding-0.50", "embedding-b4500", "embedding-b3000", "embedding-b2000"):
        d = [T[t][i]["score"] - T["full"][i]["score"] for i in part]; bs = sorted(mean(rnd.choices(d, k=len(d))) for _ in range(1000))
        row += f" {SHORT(t)} {100*mean(d):+5.1f} [{100*bs[25]:+5.1f},{100*bs[974]:+5.1f}] |"
    print(row)
for task in sorted(set(TASK.values())):
    part = [i for i in IDS if TASK[i] == task]; row = f"  {task:14} doc {mean([T['full'][i]['prompt_tokens'] for i in part]):6.0f} tok  full F1 {mean([T['full'][i]['score'] for i in part]):.3f} |"
    for t in ("embedding-0.50", "embedding-b4500", "embedding-b3000", "embedding-b2000"):
        d = [T[t][i]["score"] - T["full"][i]["score"] for i in part]; bs = sorted(mean(rnd.choices(d, k=len(d))) for _ in range(1000))
        row += f" {SHORT(t)} {100*mean(d):+5.1f} [{100*bs[25]:+5.1f},{100*bs[974]:+5.1f}] |"
    print(row)

print("\n== 5. full wrong while b3000 AND b4500 are right (by >= 0.3), and the mirror case. Both comparisons share the one full run, so this is not a replication of 'compression helps' ==")
rep_up = [i for i in IDS if all(T[t][i]["score"] - T["full"][i]["score"] >= 0.3 for t in ("embedding-b3000", "embedding-b4500"))]
rep_dn = [i for i in IDS if all(T["full"][i]["score"] - T[t][i]["score"] >= 0.3 for t in ("embedding-b3000", "embedding-b4500"))]
print(f"  full is the odd one out and wrong: {len(rep_up)}; full is the odd one out and right: {len(rep_dn)} (of {len(IDS)})")
ABST = re.compile(r"not (explicitly |directly )?(mentioned|provided|specified|stated|given)|does not (provide|mention|contain|specify)|do not (provide|mention|contain|specify)|no (information|mention)|cannot be determined")
for name, part in (("improved", rep_up), ("harmed", rep_dn)):
    print(f"  {name}: by task {dict((k, sum(TASK[i] == k for i in part)) for k in sorted(set(TASK.values())))}; doc tokens {mean([T['full'][i]['prompt_tokens'] for i in part]):.0f}; "
          f"thinking full {mean([T['full'][i]['reasoning_tokens'] for i in part]):.0f} vs b3000 {mean([T['embedding-b3000'][i]['reasoning_tokens'] for i in part]):.0f}; "
          f"full abstains {sum(bool(ABST.search(T['full'][i]['content'].lower())) for i in part)}, b3000 abstains {sum(bool(ABST.search(T['embedding-b3000'][i]['content'].lower())) for i in part)}; "
          f"0.50 F1 there {mean([T['embedding-0.50'][i]['score'] for i in part]):.3f}, 0.25 F1 {mean([T['embedding-0.25'][i]['score'] for i in part]):.3f}, nothink full {mean([N['full'][i]['score'] for i in part]):.3f}")
for i in rep_up:
    print(f"    + {TASK[i][:5]} Q: {Q[i]['input'][:80]} | gold {GOLD[i][0][:25]} | full: {T['full'][i]['content'][:60]!r} (R {T['full'][i]['reasoning_tokens']}) | b3000: {T['embedding-b3000'][i]['content'][:40]!r} (R {T['embedding-b3000'][i]['reasoning_tokens']})")
