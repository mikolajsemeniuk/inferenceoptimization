# Long-context QA (LongBench hotpotqa/2wikimqa/musique, n=50 each, no thinking):
# where is the gold answer string in the document, does compression keep it, where does time go.
# python3 -I longctx.py
import json, re, math, random, collections, statistics as st, os
ROOT = "../../../"
TASKS = ["hotpotqa", "2wikimqa", "musique"]
PC = ROOT + "output/promptcompress/"
TAGS = sorted(os.listdir(PC))

def norm(s):
    s = "".join(ch.lower() for ch in s if ch.isalnum() or ch.isspace() or ch == "_")
    s = re.sub(r"\b(a|an|the)\b", " ", s)
    return " ".join(s.split())

def chunks(text, n=100):
    out, cur, words = [], [], 0
    for line in text.split("\n"):
        w = len(line.split())
        if words > 0 and words + w > n:
            out.append("\n".join(cur)); cur, words = [], 0
        cur.append(line); words += w
    if words > 0:
        out.append("\n".join(cur))
    return out

def keep_idx(ch, scores, ratio):
    total = sum(len(c.encode()) for c in ch)
    order = sorted(range(len(ch)), key=lambda i: -scores[i])  # stable
    budget, keep = int(ratio * total), set()
    for i in order:
        L = len(ch[i].encode())
        if L <= budget:
            keep.add(i); budget -= L
    return keep

def bm25(query, docs):
    k1, b = 1.5, 0.75
    D = [norm(d).split() for d in docs]
    df = collections.Counter()
    for d in D:
        df.update(set(d))
    total = sum(len(d) for d in D)
    if not total:
        return [0.0] * len(docs)
    avg, n = total / len(D), len(D)
    q = norm(query).split()
    out = []
    for d in D:
        tf = collections.Counter(d); s = 0.0
        for t in q:
            f = tf[t]
            if f:
                s += math.log(1 + (n - df[t] + 0.5) / (df[t] + 0.5)) * f * (k1 + 1) / (f + k1 * (1 - b + b * len(d) / avg))
        out.append(s)
    return out

def spearman(x, y):
    def rk(v):
        o = sorted(range(len(v)), key=lambda i: v[i]); r = [0.0] * len(v); i = 0
        while i < len(o):
            j = i
            while j < len(o) and v[o[j]] == v[o[i]]:
                j += 1
            for k in range(i, j):
                r[o[k]] = (i + j - 1) / 2
            i = j
        return r
    a, b = rk(x), rk(y); ma, mb = st.mean(a), st.mean(b)
    den = math.sqrt(sum((u - ma) ** 2 for u in a) * sum((v - mb) ** 2 for v in b))
    return sum((u - ma) * (v - mb) for u, v in zip(a, b)) / den if den else 0.0

def boot_ci(vals, fn=st.mean, B=2000, seed=1):
    rng = random.Random(seed); out = []
    for _ in range(B):
        out.append(fn([vals[rng.randrange(len(vals))] for _ in vals]))
    out.sort()
    return out[int(.025 * B)], out[int(.975 * B)]

# ---- load
EX = {}
for t in TASKS:
    for l in open(ROOT + f"datasets/zai-org/LongBench/data/{t}.jsonl"):
        r = json.loads(l)
        EX[f"longbench-{t}-{r['_id']}"] = r
runs = collections.defaultdict(dict)  # id -> tag -> row
for tag in TAGS:
    for t in TASKS:
        p = PC + f"{tag}/nothink/longbench-{t}.jsonl"
        if os.path.exists(p):
            for l in open(p):
                r = json.loads(l); runs[r["id"]][tag] = r
ids = [i for i in runs if "full" in runs[i]]
print("examples with a full run:", len(ids), "tags:", TAGS)

feat = {}
for i in ids:
    e = EX[i]; ctx = e["context"]; low = ctx.lower()
    ans = [a for a in e["answers"]]
    pos = []
    for a in ans:
        al = a.lower().strip()
        if len(al) >= 2 and al not in ("yes", "no"):
            pos += [m.start() for m in re.finditer(re.escape(al), low)]
    ch = chunks(ctx)
    offs, o = [], 0
    for c in ch:
        offs.append(o); o += len(c) + 1
    def chunk_of(p):
        k = 0
        for j, s in enumerate(offs):
            if s <= p:
                k = j
        return k
    ach = sorted({chunk_of(p) for p in pos})
    feat[i] = dict(task=runs[i]["full"]["task"].split("-")[1], chars=len(ctx), tokens=runs[i]["full"]["prompt_tokens"],
                   npass=len(re.findall(r"^Passage \d+:", ctx, re.M)), nocc=len(pos),
                   relpos=(pos[0] / len(ctx) if pos else None), lastpos=(pos[-1] / len(ctx) if pos else None),
                   yesno=ans[0].lower().strip() in ("yes", "no"), ach=ach, nchunks=len(ch), chunks=ch, q=e["input"])
F = lambda i, tag: runs[i][tag]["score"]
print("yes/no answers:", sum(f["yesno"] for f in feat.values()), "| answer string not found in context:", sum((not f["yesno"]) and f["nocc"] == 0 for f in feat.values()))
loc = [i for i in ids if feat[i]["relpos"] is not None]
print("examples with a located answer string:", len(loc), "| median occurrences:", st.median(feat[i]["nocc"] for i in loc))

print("\n--- 1. F1 of the FULL prompt vs position of the first answer occurrence (lost in the middle?)")
for lab, sel in [("all", loc)] + [(t, [i for i in loc if feat[i]["task"] == t]) for t in TASKS]:
    xs = [feat[i]["relpos"] for i in sel]; ys = [F(i, "full") for i in sel]
    b = [[], [], []]
    for x, y in zip(xs, ys):
        b[min(2, int(x * 3))].append(y)
    rng = random.Random(2); bs = []
    for _ in range(2000):
        s = [rng.randrange(len(sel)) for _ in sel]
        bs.append(spearman([xs[k] for k in s], [ys[k] for k in s]))
    bs.sort()
    print(f"  {lab:9s} n={len(sel):3d} F1 by position third (start/middle/end): " + " / ".join(f"{st.mean(v):.3f} (n={len(v)})" if v else "-" for v in b) +
          f" | Spearman(relpos,F1)={spearman(xs, ys):+.3f} [{bs[50]:+.3f},{bs[1949]:+.3f}]")
# position of single-occurrence answers only (cleaner evidence proxy)
single = [i for i in loc if feat[i]["nocc"] == 1]
b = [[], [], []]
for i in single:
    b[min(2, int(feat[i]["relpos"] * 3))].append(F(i, "full"))
print(f"  single-occurrence answers n={len(single)}: " + " / ".join(f"{st.mean(v):.3f} (n={len(v)})" if v else "-" for v in b))
print("  F1 by number of answer occurrences: " + " | ".join(f"{lab}: {st.mean(F(i,'full') for i in s):.3f} (n={len(s)})" for lab, s in
      [("0 (not found, not yes/no)", [i for i in ids if not feat[i]['yesno'] and feat[i]['nocc'] == 0]), ("1", single), ("2-3", [i for i in loc if 2 <= feat[i]['nocc'] <= 3]), (">=4", [i for i in loc if feat[i]['nocc'] >= 4]), ("yes/no", [i for i in ids if feat[i]['yesno']])] if s))

print("\n--- 2. F1 vs prompt length (tertiles of prompt tokens, pooled)")
srt = sorted(ids, key=lambda i: feat[i]["tokens"]); T = len(srt) // 3
for k, lab in enumerate(["short", "medium", "long"]):
    s = srt[k * T:(k + 1) * T if k < 2 else len(srt)]
    line = f"  {lab:6s} n={len(s)} tokens {feat[s[0]]['tokens']}-{feat[s[-1]]['tokens']}:"
    for tag in ["full", "embedding-0.50", "embedding-0.25", "embedding-0.10", "bm25-0.50", "bm25-0.25", "llm-0.03", "first-0.50"]:
        line += f" {tag}={st.mean(F(i, tag) for i in s if tag in runs[i]):.3f}"
    print(line)
print("  Spearman(tokens, F1 full) = %+.3f (n=%d)" % (spearman([feat[i]["tokens"] for i in ids], [F(i, "full") for i in ids]), len(ids)))
for tag in ["embedding-0.25", "bm25-0.50", "llm-0.03"]:
    d = [F(i, tag) - F(i, "full") for i in ids]
    lo, hi = boot_ci(d)
    print(f"  delta F1 {tag} - full: {st.mean(d):+.3f} [{lo:+.3f},{hi:+.3f}] n={len(d)}; Spearman(tokens, delta)={spearman([feat[i]['tokens'] for i in ids], d):+.3f}; better/same/worse = {sum(x>0 for x in d)}/{sum(x==0 for x in d)}/{sum(x<0 for x in d)}")

print("\n--- 3. Does the compressor keep the chunk with the answer string? (first / bm25 selections replicated offline)")
def kept_stats(tag, scorer):
    ratio = float(tag.split("-")[1]); kept, lost, match = [], [], 0
    for i in loc:
        f = feat[i]; ch = f["chunks"]
        ks = keep_idx(ch, scorer(f, ch), ratio)
        chars = len("\n".join(ch[j] for j in sorted(ks)).encode())
        m = re.search(r"chars=(\d+)", runs[i][tag]["note"])
        match += (m and int(m.group(1)) == chars)
        (kept if any(a in ks for a in f["ach"]) else lost).append(F(i, tag))
    return kept, lost, match
for tag in ["first-0.50", "first-0.25", "first-0.10", "bm25-0.50", "bm25-0.25", "bm25-0.10"]:
    scorer = (lambda f, ch: [-j for j in range(len(ch))]) if tag.startswith("first") else (lambda f, ch: bm25(f["q"], ch))
    kept, lost, match = kept_stats(tag, scorer)
    print(f"  {tag:11s} replication matches recorded size in {match}/{len(loc)}; answer chunk kept in {len(kept)}/{len(loc)} = {100*len(kept)/len(loc):.0f}%; F1 kept {st.mean(kept) if kept else float('nan'):.3f} (n={len(kept)}) vs lost {st.mean(lost) if lost else float('nan'):.3f} (n={len(lost)})")
print("  (random baseline keeps a given chunk with probability = ratio)")
# rank of the best answer chunk under BM25
ranks = []
for i in loc:
    f = feat[i]; sc = bm25(f["q"], f["chunks"]); order = sorted(range(len(sc)), key=lambda j: -sc[j])
    ranks.append(min(order.index(a) for a in f["ach"]) / len(sc))
print(f"  BM25 relative rank of the best answer-bearing chunk: median {st.median(ranks):.3f}, p75 {sorted(ranks)[int(.75*len(ranks))]:.3f}, share in top 10% of chunks {100*sum(r<0.10 for r in ranks)/len(ranks):.0f}% (n={len(ranks)})")

print("\n--- 4. Oracle choice between the full prompt and a compressed one (per example)")
for tag in ["embedding-0.25", "bm25-0.50", "llm-0.03"]:
    full = st.mean(F(i, "full") for i in ids); comp = st.mean(F(i, tag) for i in ids); orc = st.mean(max(F(i, "full"), F(i, tag)) for i in ids)
    print(f"  full {full:.3f} | {tag} {comp:.3f} | oracle max {orc:.3f} (n={len(ids)})")
allm = st.mean(max(F(i, t) for t in runs[i]) for i in ids)
print(f"  oracle over all {len(TAGS)} variants: {allm:.3f}")
# all compressed variants wrong but full right, and reverse
print("  full==0 & embedding-0.25>0:", sum(F(i, 'full') == 0 and F(i, 'embedding-0.25') > 0 for i in ids), "| full>0 & embedding-0.25==0:", sum(F(i, 'full') > 0 and F(i, 'embedding-0.25') == 0 for i in ids))

print("\n--- 5. Where does the time go (full prompts, 4 parallel slots)")
rows = [runs[i]["full"] for i in ids]
tp, tg, ov = sum(r["prompt_s"] for r in rows), sum(r["predict_s"] for r in rows), sum(r["latency_s"] - r["prompt_s"] - r["predict_s"] for r in rows)
print(f"  full: prompt processing {tp:.0f}s ({100*tp/(tp+tg+ov):.0f}%), generation {tg:.0f}s, queue/other {ov:.0f}s; mean prompt tokens {st.mean(r['prompt_tokens'] for r in rows):.0f}, mean completion tokens {st.mean(r['completion_tokens'] for r in rows):.1f}")
def fit(pts):  # y = a*x + b*x^2 least squares through origin
    sxx = sum(x * x for x, _ in pts); sx3 = sum(x ** 3 for x, _ in pts); sx4 = sum(x ** 4 for x, _ in pts)
    sxy = sum(x * y for x, y in pts); sx2y = sum(x * x * y for x, y in pts)
    det = sxx * sx4 - sx3 * sx3
    return (sxy * sx4 - sx2y * sx3) / det, (sxx * sx2y - sx3 * sxy) / det
for tag in ["full", "embedding-0.50", "embedding-0.25", "embedding-0.10"]:
    pts = [(runs[i][tag]["prompt_tokens"] / 1000, runs[i][tag]["prompt_s"]) for i in ids if tag in runs[i]]
    a, b = fit(pts)
    tps = sum(x for x, _ in pts) * 1000 / sum(y for _, y in pts)
    print(f"  {tag:15s} n={len(pts)} mean tokens {1000*st.mean(x for x,_ in pts):.0f}: prompt_s ~ {a:.2f}*kTok + {b:.3f}*kTok^2; throughput {tps:.0f} prompt tok/s per request; TTFT mean {st.mean(runs[i][tag]['ttft_s'] for i in ids):.1f}s; overhead {st.mean(runs[i][tag]['overhead_s'] for i in ids):.2f}s")
# pooled across all variants: prompt_s per 1k tokens by token bucket
pool = [(r["prompt_tokens"], r["prompt_s"]) for i in ids for r in runs[i].values()]
for lo, hi in [(0, 1000), (1000, 2000), (2000, 4000), (4000, 8000), (8000, 12000), (12000, 16000), (16000, 40000)]:
    s = [(x, y) for x, y in pool if lo <= x < hi]
    if s:
        print(f"    tokens {lo:5d}-{hi:5d} n={len(s):4d}: {1000*sum(y for _,y in s)/sum(x for x,_ in s):.2f} s per 1k prompt tokens")
# prefix cache cold at NP=1 for comparison
pc = [json.loads(l) for t in TASKS for l in open(ROOT + f"output/prefixcache/longbench-{t}.jsonl")]
cold = [r for r in pc if r["mode"] == "cold"]
print(f"  prefixcache cold (NP=1) n={len(cold)}: {1000*sum(r['prompt_s'] for r in cold)/sum(r['prompt_tokens'] for r in cold):.2f} s per 1k prompt tokens = {sum(r['prompt_tokens'] for r in cold)/sum(r['prompt_s'] for r in cold):.0f} tok/s")
print("  prefixcache modes:", collections.Counter(r["mode"] for r in pc))
