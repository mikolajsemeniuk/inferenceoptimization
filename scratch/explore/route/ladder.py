# Simulated "escalation ladder": think on a strongly compressed document first; if the model's own thinking says
# evidence is missing (phrase) or runs long, stop and redo on a bigger document. Compared with fixed compression
# at equal server cost (upper convex hull of the fixed arms). Uses only the finished grid.
import sys; sys.path.insert(0, "/home/mikolajsemeniuk/Projects/inferenceoptimizationbench/scratch/explore/route")
from common import *
random.seed(1)
T = {t: load(t, "think") for t in TAGS}
ids = sorted(set.intersection(*[set(d) for d in T.values()]))
ARMS = ["full", "embedding-0.50", "embedding-0.25", "embedding-0.10", "embedding-0.05"]
MISS = re.compile(r"not mention|no mention|doesn't mention|does not mention|not provided|no information|not stated|isn't mention|not explicitly|don't see|do not see|not enough|insufficient|doesn't say|does not say|doesn't specify|does not specify|no direct|not given")

def trigger(r, L, phrase):
    """tokens of thinking spent before the gateway gives up on this rung, or None when it lets the run finish"""
    R, txt = r["reasoning_tokens"], r["reasoning"].lower()
    at = None
    if phrase:
        m = MISS.search(txt)
        if m: at = int(R * m.end() / max(1, len(txt))) + 1
    if L and R > L: at = min(at, L) if at is not None else L
    return at

def fixed(t, k):
    return [(prefill(T[t][i]["prompt_tokens"], k) + decode(T[t][i]["prompt_tokens"], T[t][i]["completion_tokens"], k)
             + (EMBED_S if t != "full" else 0), T[t][i]["score"]) for i in ids]

def ladder(rungs, k, L, phrase):
    out, esc = [], 0
    for i in ids:
        c = EMBED_S
        for j, t in enumerate(rungs):
            r = T[t][i]; c += prefill(r["prompt_tokens"], k)
            at = trigger(r, L, phrase) if j < len(rungs) - 1 else None
            if at is None:
                c += decode(r["prompt_tokens"], r["completion_tokens"], k); break
            c += decode(r["prompt_tokens"], at, k); esc += 1
        out.append((c, r["score"]))
    return out, esc / len(ids)

def hull(points):  # upper convex hull of (cost, f1), as a function cost -> best F1 by mixing two fixed arms
    pts = sorted(points); h = []
    for p in pts:
        while len(h) >= 2 and (h[-1][0]-h[-2][0])*(p[1]-h[-2][1]) - (h[-1][1]-h[-2][1])*(p[0]-h[-2][0]) >= 0: h.pop()
        h.append(p)
    top = max(h, key=lambda p: p[1]); h = [p for p in h if p[0] <= top[0]]
    def at(c):
        if c <= h[0][0]: return h[0][1]
        if c >= h[-1][0]: return h[-1][1]
        for a, b in zip(h, h[1:]):
            if a[0] <= c <= b[0]: return a[1] + (b[1]-a[1]) * (c-a[0]) / (b[0]-a[0])
    return at

def gain(pol, fx, sample):
    m = lambda rows: (mean([rows[j][0] for j in sample]), mean([rows[j][1] for j in sample]))
    c, f = m(pol)
    return f - hull([m(v) for v in fx.values()])(c), c, f

n = len(ids); allidx = list(range(n))
configs = []
for rungs in (["embedding-0.05", "embedding-0.25"], ["embedding-0.05", "embedding-0.50"], ["embedding-0.10", "embedding-0.50"],
              ["embedding-0.10", "full"], ["embedding-0.25", "full"], ["embedding-0.05", "embedding-0.10", "embedding-0.50"],
              ["embedding-0.10", "embedding-0.25", "full"], ["embedding-0.05", "embedding-0.25", "full"],
              ["embedding-0.10", "embedding-0.25", "embedding-0.50"]):
    for L, phrase in ((0, True), (600, False), (1000, False), (600, True), (1000, True), (1500, True)):
        configs.append((rungs, L, phrase))
for k in KS:
    fx = {t: fixed(t, k) for t in ARMS}
    print(f"\n== k={k} busy slots, cold documents. fixed arms (server s, F1): " + "  ".join(f"{t.replace('embedding-','')}=({mean([x[0] for x in v]):.1f}, {mean([x[1] for x in v]):.3f})" for t, v in fx.items()))
    res = []
    for rungs, L, phrase in configs:
        pol, esc = ladder(rungs, k, L, phrase)
        g, c, f = gain(pol, fx, allidx)
        res.append((g, c, f, esc, rungs, L, phrase, pol))
    res.sort(key=lambda x: -x[0])
    for g, c, f, esc, rungs, L, phrase, pol in res[:6]:
        bs = sorted(gain(pol, fx, random.choices(allidx, k=n))[0] for _ in range(400))
        name = ">".join(r.replace("embedding-", "") for r in rungs) + f" L={L or '-'} phrase={'y' if phrase else 'n'}"
        print(f"  {name:34} cost {c:5.1f}s F1 {f:.3f} escalated {100*esc:3.0f}%  gain over fixed at equal cost {100*g:+5.1f} pts [{100*bs[10]:+5.1f},{100*bs[389]:+5.1f}]")
