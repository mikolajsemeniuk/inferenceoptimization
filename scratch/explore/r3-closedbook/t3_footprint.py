# T3: evidence footprint. Which sentences of the document does the thinking of the full-document run actually use,
# how many tokens are they, do they contain the gold answer, and how early has the trace touched all of them?
import sys, re, json; sys.path.insert(0, "/home/mikolajsemeniuk/Projects/inferenceoptimizationbench/scratch/explore/r3-closedbook")
from lib import *
rows, D = load("full"), docs()
def q(v, p): v = sorted(v); return v[min(len(v) - 1, int(p * len(v)))] if v else float("nan")
W = re.compile(r"[\w'’\-]+")
def sents(ctx):
    out = []
    for m in re.finditer(r"[^\n.!?]+(?:[.!?]+|\n|$)", ctx):
        s = m.group(0)
        if len(s.strip()) > 15: out.append(s)
    return out
N = 5
res = []
for i, r in rows.items():
    d = D[i]; R = r["reasoning"] or ""; T = max(r["reasoning_tokens"], 1); ctx = d["context"]
    cpt = len(ctx) / max(r["prompt_tokens"] - 60, 1)  # characters per token of this document
    S = sents(ctx)
    rw = [(m.start(), m.group(0).lower()) for m in W.finditer(R)]
    rsh = {}
    for j in range(len(rw) - N + 1):
        rsh.setdefault(" ".join(w for _, w in rw[j:j + N]), rw[j][0] * T / len(R))
    used = []
    for si, s in enumerate(S):
        sw = [w.lower() for w in W.findall(s)]
        first = None
        for j in range(len(sw) - N + 1):
            p = rsh.get(" ".join(sw[j:j + N]))
            if p is not None: first = p if first is None else min(first, p)
        if first is not None: used.append((si, first, len(s) / cpt))
    foot = sum(t for _, _, t in used)
    # +-1 sentence window around each used sentence
    win = set()
    for si, _, _ in used: win.update(x for x in (si - 1, si, si + 1) if 0 <= x < len(S))
    foot_w = sum(len(S[x]) / cpt for x in win)
    text_w = norm(" ".join(S[x] for x in sorted(win)))
    gold = [norm(a) for a in d["answers"] if norm(a) not in ("yes", "no")]
    res.append({"id": i, "task": r["task"], "score": r["score"], "T": T, "nsent": len(S), "used": len(used), "foot": foot, "foot_w": foot_w,
                "gold_in": (any(g in text_w for g in gold) if gold else None), "gold_in_doc": (any(g in norm(ctx) for g in gold) if gold else None),
                "last_first": max((p for _, p, _ in used), default=0.0), "prompt": r["prompt_tokens"]})
print(f"document: sentences p50 {q([x['nsent'] for x in res],.5)}, p90 {q([x['nsent'] for x in res],.9)}; prompt tokens mean {mean([x['prompt'] for x in res]):.0f}")
for name, S_ in [("all", res), ("correct", [x for x in res if x["score"] >= 0.5]), ("wrong", [x for x in res if x["score"] < 0.5])] + [(t, [x for x in res if x["task"].endswith(t)]) for t in TASKS]:
    u = [x["used"] for x in S_]; f = [x["foot"] for x in S_]; fw = [x["foot_w"] for x in S_]
    gi = [x for x in S_ if x["gold_in"] is not None and x["gold_in_doc"]]
    print(f"{name:9s} n={len(S_):3d} document sentences quoted (5-word overlap) p50/p75/p90 = {q(u,.5)}/{q(u,.75)}/{q(u,.9)}; their tokens p50/p75/p90 = {q(f,.5):.0f}/{q(f,.75):.0f}/{q(f,.9):.0f}; with +-1 sentence p50/p75/p90 = {q(fw,.5):.0f}/{q(fw,.75):.0f}/{q(fw,.9):.0f}; no quote at all: {sum(1 for x in u if x==0)}; gold inside the +-1 window: {sum(x['gold_in'] for x in gi)}/{len(gi)}; last quoted sentence first touched at token p50/p75/p90 = {q([x['last_first'] for x in S_],.5):.0f}/{q([x['last_first'] for x in S_],.75):.0f}/{q([x['last_first'] for x in S_],.9):.0f}")
