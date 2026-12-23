# Long-context QA: the same question was answered from 15 different "views" of the document (full prompt and
# 14 compressed ones). Do answers that AGREE across cheap views predict correctness, and does voting over cheap
# views beat the full prompt at a fraction of the tokens?  (n=150, no thinking; F1 recomputed for voted answers)
# python3 -I longctx_views.py
import json, os, re, random, collections, statistics as st, itertools
ROOT = "../../../"; PC = ROOT + "output/promptcompress/"
TASKS = ["hotpotqa", "2wikimqa", "musique"]; TAGS = sorted(os.listdir(PC))
def norm(s):
    s = "".join(ch.lower() for ch in s if ch.isalnum() or ch.isspace())
    return " ".join(re.sub(r"\b(a|an|the)\b", " ", s).split())
def f1(p, r):
    p, r = norm(p).split(), norm(r).split()
    if not p or not r: return float(len(p) == len(r))
    left = collections.Counter(r); same = 0
    for t in p:
        if left[t] > 0: left[t] -= 1; same += 1
    if not same: return 0.0
    pr, rc = same / len(p), same / len(r)
    return 2 * pr * rc / (pr + rc)
runs = collections.defaultdict(dict)
for tag in TAGS:
    for t in TASKS:
        for l in open(PC + f"{tag}/nothink/longbench-{t}.jsonl"):
            r = json.loads(l); runs[r["id"]][tag] = r
ids = sorted(runs); n = len(ids)
score = lambda i, ans: max(f1(ans, a) for a in runs[i]["full"]["answers"])
# check that recomputed F1 matches the recorded score
dif = sum(abs(score(i, runs[i][t]["content"]) - runs[i][t]["score"]) > 1e-6 for i in ids for t in TAGS)
print(f"n={n}; recomputed F1 differs from the recorded score in {dif} of {n*len(TAGS)} runs")
tok = {t: st.mean(runs[i][t]["prompt_tokens"] for i in ids) for t in TAGS}
lat = {t: st.mean(runs[i][t]["latency_s"] + runs[i][t]["overhead_s"] for i in ids) for t in TAGS}
def boot(vals, B=2000, seed=1):
    rng = random.Random(seed); o = sorted(st.mean(vals[rng.randrange(len(vals))] for _ in vals) for _ in range(B))
    return o[int(.025 * B)], o[int(.975 * B)]
print("\n--- 1. agreement between two views as a correctness signal")
for a, b in [("full", "embedding-0.25"), ("embedding-0.10", "bm25-0.10"), ("embedding-0.25", "bm25-0.25"), ("embedding-0.10", "embedding-0.25"), ("embedding-0.25", "llm-0.03")]:
    ag = [i for i in ids if norm(runs[i][a]["content"]) == norm(runs[i][b]["content"])]; dg = [i for i in ids if i not in set(ag)]
    print(f"  {a} vs {b}: agree in {len(ag)}/{n}; F1 of {a} when they agree {st.mean(runs[i][a]['score'] for i in ag):.3f} (n={len(ag)}), when they differ {st.mean(runs[i][a]['score'] for i in dg):.3f} (n={len(dg)})")
print("\n--- 2. vote over views (answer = normalised string with most votes; ties -> first listed view)")
def vote(i, views):
    c = collections.Counter(norm(runs[i][v]["content"]) for v in views)
    top = max(c.values())
    for v in views:
        if c[norm(runs[i][v]["content"])] == top: return runs[i][v]["content"], top
full = [runs[i]["full"]["score"] for i in ids]
print(f"  full prompt: F1 {st.mean(full):.3f}, mean prompt tokens {tok['full']:.0f}, mean latency {lat['full']:.1f}s")
sets = {"3 cheap views (emb .10, bm25 .10, emb .25)": ["embedding-0.25", "embedding-0.10", "bm25-0.10"],
        "3 embedding views (.50,.25,.10)": ["embedding-0.25", "embedding-0.50", "embedding-0.10"],
        "5 views (emb .50/.25/.10, bm25 .25/.10)": ["embedding-0.25", "embedding-0.50", "embedding-0.10", "bm25-0.25", "bm25-0.10"],
        "full + emb .25 + bm25 .25": ["full", "embedding-0.25", "bm25-0.25"],
        "all 15 views": ["full"] + [t for t in TAGS if t != "full"]}
for lab, views in sets.items():
    sc = [score(i, vote(i, views)[0]) for i in ids]
    d = [x - y for x, y in zip(sc, full)]; lo, hi = boot(d)
    best1 = max(views, key=lambda v: st.mean(runs[i][v]["score"] for i in ids))
    print(f"  {lab}: F1 {st.mean(sc):.3f} (delta vs full {st.mean(d):+.3f} [{lo:+.3f},{hi:+.3f}]); best single view in the set {best1} {st.mean(runs[i][best1]['score'] for i in ids):.3f}; prompt tokens summed {sum(tok[v] for v in views):.0f} ({100*sum(tok[v] for v in views)/tok['full']:.0f}% of full)")
print("\n--- 3. escalate on disagreement: answer from two cheap views; if they disagree, run the full prompt")
for a, b in [("embedding-0.10", "bm25-0.10"), ("embedding-0.25", "bm25-0.25"), ("embedding-0.10", "embedding-0.25")]:
    sc, toks, esc = [], [], 0
    for i in ids:
        if norm(runs[i][a]["content"]) == norm(runs[i][b]["content"]):
            sc.append(runs[i][a]["score"]); toks.append(runs[i][a]["prompt_tokens"] + runs[i][b]["prompt_tokens"])
        else:
            esc += 1; sc.append(runs[i]["full"]["score"]); toks.append(runs[i][a]["prompt_tokens"] + runs[i][b]["prompt_tokens"] + runs[i]["full"]["prompt_tokens"])
    d = [x - y for x, y in zip(sc, full)]; lo, hi = boot(d)
    print(f"  {a} + {b}: escalated {esc}/{n}; F1 {st.mean(sc):.3f} (delta vs full {st.mean(d):+.3f} [{lo:+.3f},{hi:+.3f}]); prompt tokens {100*st.mean(toks)/tok['full']:.0f}% of full")
print("\n--- 4. how unstable is the answer across views?")
distinct = [len(set(norm(runs[i][t]["content"]) for t in TAGS)) for i in ids]
print(f"  distinct normalised answers per question over 15 views: median {st.median(distinct)}, mean {st.mean(distinct):.1f}; questions with one answer everywhere: {sum(d == 1 for d in distinct)}")
anyc = sum(max(runs[i][t]["score"] for t in TAGS) >= 0.99 for i in ids); maj = [vote(i, ["full"] + [t for t in TAGS if t != "full"]) for i in ids]
print(f"  some view answers with F1=1 in {anyc}/{n} questions; full prompt F1=1 in {sum(x >= 0.99 for x in full)}/{n}")
share = [m[1] / len(TAGS) for m in maj]; sc_all = [score(i, m[0]) for i, m in zip(ids, maj)]
for lo_, hi_ in [(0, .34), (.34, .67), (.67, 1.01)]:
    s = [x for x, sh in zip(sc_all, share) if lo_ <= sh < hi_]
    if s: print(f"  share of views backing the top answer {lo_:.2f}-{hi_:.2f}: n={len(s)}, F1 of that answer {st.mean(s):.3f}")
