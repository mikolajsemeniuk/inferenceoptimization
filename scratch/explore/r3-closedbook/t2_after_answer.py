# T2b: what happens after the answer is first written; how many passages a trace uses; which question kinds lose
# when the evidence is pre-extracted (retrieval budgets) or when the model reads without thinking.
import sys, re, json; sys.path.insert(0, "/home/mikolajsemeniuk/Projects/inferenceoptimizationbench/scratch/explore/r3-closedbook")
from lib import *
HERE = REPO + "scratch/explore/r3-closedbook/"
A = json.load(open(HERE + "timeline_full.json")); D = docs()
full, fullnt = load("full"), load("full", "nothink")
def q(v, p): v = sorted(v); return v[min(len(v) - 1, int(p * len(v)))] if v else float("nan")
allT = sum(a["T"] for a in A)

print("== 1. After the gold answer is first written (gold not given by the question)")
G = [a for a in A if a["gold_pos"] is not None and not a["gold_in_q"]]
for name, S in [("correct", [a for a in G if a["score"] >= 0.5]), ("wrong", [a for a in G if a["score"] < 0.5])]:
    new_after = [sum(1 for p, _ in a["anchors"] if p > a["gold_pos"] + 30) for a in S]
    none = sum(1 for x in new_after if x == 0)
    tok_after = sum(a["T"] - a["gold_pos"] for a in S)
    print(f"{name:8s} n={len(S):3d}; thinking after the first mention: {mean([a['T']-a['gold_pos'] for a in S]):.0f} tokens/trace, {tok_after/allT:.0%} of ALL thinking tokens of the arm; traces with no new document fact afterwards: {none} ({none/len(S):.0%}); new facts afterwards per trace p50/p75/p90 = {q(new_after,.5)}/{q(new_after,.75)}/{q(new_after,.9)}")
NG = [a for a in A if a["gold_pos"] is None]
print(f"gold never written in the thinking or yes/no answer: n={len(NG)}, F1 {mean([a['score'] for a in NG]):.3f}, thinking {mean([a['T'] for a in NG]):.0f}, share of all thinking tokens {sum(a['T'] for a in NG)/allT:.0%}")

print("\n== 2. How many passages does a trace cite ('Passage N'), and how many passages has the document")
for name, S in [("all", A), ("correct", [a for a in A if a["score"] >= 0.5]), ("wrong", [a for a in A if a["score"] < 0.5])]:
    npass = [a["n_passages"] for a in S]
    ndoc = [len(re.findall(r"Passage \d+:", D[a["id"]]["context"])) for a in S]
    print(f"{name:8s} passages cited p25/p50/p75/p90 = {q(npass,.25)}/{q(npass,.5)}/{q(npass,.75)}/{q(npass,.9)} (mean {mean(npass):.1f}); passages in the document p50 = {q(ndoc,.5)}; traces citing <=3 passages: {sum(1 for x in npass if x<=3)/len(S):.0%}; last new passage cited at token p50/p75/p90 = {q([a['last_new_passage'] for a in S],.5):.0f}/{q([a['last_new_passage'] for a in S],.75):.0f}/{q([a['last_new_passage'] for a in S],.9):.0f}")

print("\n== 3. Question kinds: full document with thinking, without thinking, and small retrieval budgets (F1; lenient = gold string inside the answer)")
def lenient(r, answers):
    c = norm(r["content"] or "")
    for a in answers:
        an = norm(a)
        if an in ("yes", "no"):
            if c.split()[:1] == [an]: return 1.0
        elif an and an in c: return 1.0
    return 0.0
arms = {"full think": full, "full no-think": fullnt, "b3000": load("embedding-b3000"), "b2000": load("embedding-b2000"), "b1000": load("embedding-b1000")}
kinds = {}
for i, r in full.items(): kinds.setdefault(kind(D[i]["question"], D[i]["answers"]), []).append(i)
print(f"{'kind':12s} {'n':>3s} " + " ".join(f"{n:>14s}" for n in arms) + "   thinking(full)")
for kd, ids in sorted(kinds.items(), key=lambda x: -len(x[1])) + [("ALL", list(full))]:
    cells = []
    for n, rr in arms.items():
        cells.append(f"{mean([rr[i]['score'] for i in ids]):.3f}/{mean([lenient(rr[i], D[i]['answers']) for i in ids]):.3f}")
    print(f"{kd:12s} {len(ids):3d} " + " ".join(f"{c:>14s}" for c in cells) + f"   {mean([full[i]['reasoning_tokens'] for i in ids]):.0f}")
print("by task:")
for t in TASKS:
    ids = [i for i in full if t in i]
    print(f"{t:12s} {len(ids):3d} " + " ".join(f"{mean([rr[i]['score'] for i in ids]):.3f}/{mean([lenient(rr[i], D[i]['answers']) for i in ids]):.3f}".rjust(14) for rr in arms.values()))

print("\n== 4. Does thinking on the full document help where one-pass reading fails? (lenient correctness)")
a11 = a10 = a01 = a00 = 0; T = {"11": [], "10": [], "01": [], "00": []}
for i in full:
    t, n = lenient(full[i], D[i]["answers"]), lenient(fullnt[i], D[i]["answers"])
    T[f"{int(t)}{int(n)}"].append(full[i]["reasoning_tokens"])
for k2, name in [("11", "both right"), ("10", "only thinking right"), ("01", "only no-thinking right"), ("00", "both wrong")]:
    print(f"{name:24s} n={len(T[k2]):3d} mean thinking {mean(T[k2]):.0f} tokens, share of thinking tokens {sum(T[k2])/allT:.0%}")
