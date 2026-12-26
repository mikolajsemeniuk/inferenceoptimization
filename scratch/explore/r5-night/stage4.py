# Stage 4 of round 5: clocked versions of modelled claims. Paired F1 differences with bootstrap intervals over questions.
import sys, random, json, glob
sys.path.insert(0, "/home/mikolajsemeniuk/Projects/inferenceoptimizationbench/scratch/explore/route")
from common import load, mean, ROOT

def ci(d, n=4000):
    rnd = random.Random(0); m = len(d)
    b = sorted(mean([d[rnd.randrange(m)] for _ in range(m)]) for _ in range(n))
    return b[int(0.025 * n)], b[int(0.975 * n)]

def wall(base, tag, mode="think"):  # seconds of the run: sum over tasks of (max end - min start) is not logged, use the summaries
    t = 0
    for f in glob.glob(f"{ROOT}{base}/{tag}/{mode}/*.summary.json") + glob.glob(f"{ROOT}{base}/{tag}/{mode}/summary.json"):
        pass
    return t

def line(name, a, ref, refname):
    ids = [i for i in a if i in ref]
    d = [a[i]["score"] - ref[i]["score"] for i in ids]; lo, hi = ci(d)
    th = mean([a[i].get("reasoning_tokens", 0) for i in ids]); lat = mean([a[i]["latency_s"] for i in ids])
    print(f"  {name:28} n={len(ids):3} F1 {mean([a[i]['score'] for i in ids]):.3f}  vs {refname}: {100*mean(d):+5.1f} [{100*lo:+5.1f},{100*hi:+5.1f}]  thinking {th:4.0f}  mean latency {lat:5.1f}s (ref {mean([ref[i]['latency_s'] for i in ids]):5.1f}s)")

for base, capbase, title in (("reread", "cap", "grid questions"), ("held", "held-cap", "fresh questions")):
    print(f"== {title}, thinking")
    full = load("full", "think", base); b3 = load("embedding-b3000", "think", base)
    line("3000 tokens, no cap", b3, full, "full")
    for cap in (700, 500, 350):
        a = load("embedding-b3000", "think", f"{capbase}{cap}")
        line(f"3000 tokens, cap {cap}", a, b3, "b3000"); line(f"   same", a, full, "full ")
    if base == "held":
        n = load("self-w150", "think", base); line("notes self-w150", n, full, "full"); line("   same", n, b3, "b3000")
        print("== fresh questions, no thinking")
        nf = load("full", "nothink", base)
        for tag in ("embedding-b3000", "embedding-0.25", "embedding-0.10"):
            line(tag, load(tag, "nothink", base), nf, "full")
        line("thinking full vs no-thinking full", full, nf, "nothink")
print("== pooled 600 questions, thinking cap on 3000 tokens against no cap")
for cap in (700, 500, 350):
    a = {**load("embedding-b3000", "think", f"cap{cap}"), **load("embedding-b3000", "think", f"held-cap{cap}")}
    ref = {**load("embedding-b3000", "think", "reread"), **load("embedding-b3000", "think", "held")}
    full = {**load("full", "think", "reread"), **load("full", "think", "held")}
    line(f"cap {cap}", a, ref, "b3000"); line("   same", a, full, "full ")
print("== Q4_K_M weights (grid questions)")
q8f = load("full", "think", "reread"); q8b = load("embedding-b3000", "think", "reread")
line("Q4 full", load("full", "think", "q4"), q8f, "Q8 full"); line("Q4 3000 tokens", load("embedding-b3000", "think", "q4"), q8b, "Q8 3000"); line("   same", load("embedding-b3000", "think", "q4"), q8f, "Q8 full")
