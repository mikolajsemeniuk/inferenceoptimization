# T1/T2: where in the thinking of the full-document run do document facts enter, and when is the answer first written?
# Positions are in thinking tokens (character offset scaled by reasoning_tokens / len(reasoning)).
import sys, re; sys.path.insert(0, "/home/mikolajsemeniuk/Projects/inferenceoptimizationbench/scratch/explore/r3-closedbook")
from lib import *
ARM = sys.argv[1] if len(sys.argv) > 1 else "full"
rows, D = load(ARM), docs()
STOP = set("the a an of in on at to for and or is was were are be been by with from as that this it its his her their he she they who whom which what when where why how not no yes".split())

def anchors(text):
    # document-checkable anchors: capitalised word runs and numbers
    out = []
    for m in re.finditer(r"\b(?:[A-Z][\w'’\-]+(?:\s+(?:of|the|de|van|von|al|bin|di|da|la|le)\s+)?(?:\s+[A-Z][\w'’\-]+)*)|\b\d[\d,\.]*\b", text):
        out.append((m.start(), m.group(0).strip()))
    return out

def first_pos(hay_norm_map, needle):  # hay given as (normalised string, list of original offsets per normalised char)
    s, offs = hay_norm_map; i = s.find(needle)
    return offs[i] if i >= 0 else None

def normmap(text):
    out, offs = [], []; prev_space = True
    for i, ch in enumerate(text.lower()):
        if ch in string.punctuation: continue
        if ch.isspace():
            if not prev_space: out.append(" "); offs.append(i); prev_space = True
            continue
        out.append(ch); offs.append(i); prev_space = False
    s = "".join(out)
    # drop articles like norm(): done approximately by removing " the ", " a ", " an "
    return s, offs

def analyse(r):
    d = D[r["id"]]; R = r["reasoning"] or ""; T = max(r["reasoning_tokens"], 1)
    if len(R) < 20: return None
    scale = T / len(R)
    q, ctx = d["question"], d["context"]
    qn, cn = norm(q), norm(ctx)
    cwords = set(cn.split())
    nm = normmap(R)
    res = {"id": r["id"], "task": r["task"], "T": T, "score": r["score"], "prompt": r["prompt_tokens"], "kind": kind(q, d["answers"])}
    # gold answer first mention
    gp = None
    for a in d["answers"]:
        an = norm(a)
        if an in ("yes", "no") or len(an) < 2: continue
        an2 = "".join(ch for ch in a.lower() if ch not in string.punctuation); an2 = " ".join(an2.split())
        p = first_pos(nm, an2)
        if p is None and an != an2: p = first_pos(nm, an)
        if p is not None: gp = p if gp is None else min(gp, p)
    res["gold_pos"] = None if gp is None else gp * scale
    res["gold_in_q"] = any(norm(a) in qn for a in d["answers"])
    # final answer first mention (content as written, first line, without trailing period)
    c = (r["content"] or "").strip().split("\n")[0].strip().rstrip(".")
    cn2 = " ".join("".join(ch for ch in c.lower() if ch not in string.punctuation).split())
    res["final_pos"] = None
    if 2 <= len(cn2) <= 80 and cn2 not in ("yes", "no"):
        p = first_pos(nm, cn2); res["final_pos"] = None if p is None else p * scale
    # anchors: in the document, not in the question, first mention
    seen, firsts = set(), []
    for pos, a in anchors(R):
        an = norm(a)
        if not an or an in seen: continue
        toks = [w for w in an.split() if w not in STOP]
        if not toks: continue
        seen.add(an)
        if an in qn: continue                      # given by the question
        if an not in cn: continue                  # not checkable against the document (e.g. sentence-initial word, model's own word)
        if len(toks) == 1 and not re.search(r"\d", an) and len(an) < 4: continue
        if len(toks) == 1 and not re.search(r"\d", an) and pos > 0 and R[max(0, pos - 2):pos].strip()[-1:] in (".", "", "\n", "?", "!", ":") and an in STOP | {"okay", "first", "so", "but", "wait", "let", "now", "then", "looking", "therefore", "however", "also", "since", "next", "in", "passage"}: continue
        firsts.append((pos * scale, an))
    res["anchors"] = firsts
    res["last_new"] = max((p for p, _ in firsts), default=0.0)
    # passage references
    pr, pseen = [], set()
    for m in re.finditer(r"[Pp]assage\s+(\d+)", R):
        if m.group(1) not in pseen: pseen.add(m.group(1)); pr.append(m.start() * scale)
    res["last_new_passage"] = max(pr, default=0.0); res["n_passages"] = len(pr)
    # verbatim copying: 6-word shingles of the thinking that occur in the document, by position
    words = [(m.start(), m.group(0).lower()) for m in re.finditer(r"[\w'’\-]+", R)]
    cws = re.findall(r"[\w'’\-]+", ctx.lower()); sh = set(" ".join(cws[i:i + 6]) for i in range(len(cws) - 5))
    cp = [words[i][0] * scale for i in range(len(words) - 5) if " ".join(w for _, w in words[i:i + 6]) in sh]
    res["copy_pos"] = cp
    return res

A = [a for a in (analyse(r) for r in rows.values()) if a]
print(f"arm={ARM} traces with thinking: {len(A)} of {len(rows)}; mean thinking tokens {mean([a['T'] for a in A]):.0f}; mean F1 {mean([a['score'] for a in A]):.3f}")
def q(v, p): v = sorted(v); return v[min(len(v) - 1, int(p * len(v)))] if v else float("nan")

print("\n== 1. When is the gold answer first written in the thinking (span answers, gold found in thinking)")
G = [a for a in A if a["gold_pos"] is not None]
print(f"gold answer is not yes/no and appears in the thinking: {len(G)} traces; of them gold already in the question: {sum(a['gold_in_q'] for a in G)}")
for name, S in [("all", G), ("gold not in question", [a for a in G if not a["gold_in_q"]]), ("  correct (F1>=0.5)", [a for a in G if not a["gold_in_q"] and a["score"] >= 0.5]), ("  wrong", [a for a in G if not a["gold_in_q"] and a["score"] < 0.5])]:
    if not S: continue
    pos = [a["gold_pos"] for a in S]; frac = [a["gold_pos"] / a["T"] for a in S]
    print(f"{name:24s} n={len(S):3d} first mention at token p25/p50/p75/p90 = {q(pos,.25):.0f}/{q(pos,.5):.0f}/{q(pos,.75):.0f}/{q(pos,.9):.0f}; as share of the trace p50 = {q(frac,.5):.2f}, mean = {mean(frac):.2f}; thinking after first mention: mean {mean([a['T']-a['gold_pos'] for a in S]):.0f} tokens ({sum(a['T']-a['gold_pos'] for a in S)/sum(a['T'] for a in S):.0%} of their thinking)")

print("\n== 2. When does the last new document fact enter (anchor = name or number present in the document, absent from the question)")
for name, S in [("all", A), ("correct", [a for a in A if a["score"] >= 0.5]), ("wrong", [a for a in A if a["score"] < 0.5]), ("thinking<=700", [a for a in A if a["T"] <= 700]), ("thinking>700", [a for a in A if a["T"] > 700])] + [(t, [a for a in A if a["task"].endswith(t)]) for t in TASKS]:
    ln = [a["last_new"] for a in S]; fr = [a["last_new"] / a["T"] for a in S]
    na = mean([len(a["anchors"]) for a in S])
    after = sum(a["T"] - a["last_new"] for a in S) / sum(a["T"] for a in S)
    print(f"{name:14s} n={len(S):3d} anchors/trace {na:4.1f}; last new anchor at token p25/p50/p75/p90 = {q(ln,.25):.0f}/{q(ln,.5):.0f}/{q(ln,.75):.0f}/{q(ln,.9):.0f}; share of trace p50 {q(fr,.5):.2f}; thinking tokens after it: {after:.0%}; F1 {mean([a['score'] for a in S]):.3f}")

print("\n== 3. Fixed cut at n thinking tokens: what is still to come after the cut")
print("n     traces_longer  share_of_thinking_after_n  traces_with_new_anchor_after_n(of longer)  new_anchors_after_n/trace  gold_first_after_n(of gold-found, longer)  copy6_after_n_share")
allT = sum(a["T"] for a in A)
for n in (100, 150, 200, 300, 400, 500, 700):
    L = [a for a in A if a["T"] > n]
    after = sum(a["T"] - n for a in L) / allT
    wn = [a for a in L if any(p > n for p, _ in a["anchors"])]
    nn = mean([sum(1 for p, _ in a["anchors"] if p > n) for a in L]) if L else 0
    GL = [a for a in L if a["gold_pos"] is not None and not a["gold_in_q"]]
    gl = sum(1 for a in GL if a["gold_pos"] > n)
    cp_all = sum(len(a["copy_pos"]) for a in A); cp_after = sum(sum(1 for p in a["copy_pos"] if p > n) for a in A)
    print(f"{n:4d}  {len(L):3d}            {after:5.0%}                      {len(wn):3d} ({len(wn)/max(len(L),1):.0%})                             {nn:4.1f}                      {gl:3d}/{len(GL):3d} ({gl/max(len(GL),1):.0%})                        {cp_after/max(cp_all,1):.0%}")

print("\n== 4. Density of new document facts along the trace (deciles of each trace), and of verbatim copying")
dec_new = [0] * 10; dec_copy = [0] * 10
for a in A:
    for p, _ in a["anchors"]: dec_new[min(9, int(10 * p / a["T"]))] += 1
    for p in a["copy_pos"]: dec_copy[min(9, int(10 * p / a["T"]))] += 1
tn, tc = sum(dec_new), sum(dec_copy)
print("decile        " + " ".join(f"{i+1:5d}" for i in range(10)))
print("new anchors   " + " ".join(f"{x/tn:5.0%}" for x in dec_new))
print("6-word copies " + " ".join(f"{x/max(tc,1):5.0%}" for x in dec_copy))

print("\n== 5. Late look-ups and accuracy: traces split by whether a new document fact enters after token 300")
for name, S in [("T<=300", [a for a in A if a["T"] <= 300]), ("T>300, nothing new after 300", [a for a in A if a["T"] > 300 and not any(p > 300 for p, _ in a["anchors"])]), ("T>300, 1-2 new after 300", [a for a in A if a["T"] > 300 and 1 <= sum(1 for p, _ in a["anchors"] if p > 300) <= 2]), ("T>300, 3+ new after 300", [a for a in A if a["T"] > 300 and sum(1 for p, _ in a["anchors"] if p > 300) >= 3])]:
    if S: print(f"{name:30s} n={len(S):3d} F1 {mean([a['score'] for a in S]):.3f}  mean thinking {mean([a['T'] for a in S]):.0f}  share of all thinking tokens {sum(a['T'] for a in S)/allT:.0%}")

import json as _j
_j.dump([{k: v for k, v in a.items() if k != "copy_pos"} for a in A], open(f"/home/mikolajsemeniuk/Projects/inferenceoptimizationbench/scratch/explore/r3-closedbook/timeline_{ARM}.json", "w"))
