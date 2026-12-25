# Pre-registered predictions for the running test (BRIEF5): wall time per document and per question for every arm.
# Written and run BEFORE any file under output/explore/fork/ was opened. Uses only the model (model.py), the dataset files
# and thinking lengths recorded on other tasks. usage: python3 -I predict.py  -> predictions.json + table on stdout
import json, random, statistics as st, sys
sys.path.insert(0, "/home/mikolajsemeniuk/Projects/inferenceoptimizationbench/scratch/explore/r5-sharevsselect")
from model import burst, lengths_pool, EMBED_S, prefill_s
from docs import load, chunks, kept, bm25, CPT

CHARS_PER_TOKEN = {"narrativeqa": 3.9, "qmsum": 3.5}   # my guess from the text format (hotpotqa measured: 4.15); tool assumes 4.4
THINK_SCALE = {"narrativeqa": 0.85, "qmsum": 1.20}     # mean generated tokens: about 445 and 625 (pool mean 522)
SELECT_THINK = 1.10                                    # recorded runs: 3000-token contexts think 10-20% longer
IDLE_COPY = 0.05                                       # s per 1000 idle tokens copied to the host cache at a launch (stock server only)
EMBED_AS_RUN = lambda m: EMBED_S * m * 0.6             # the tool embeds all chunks once per QUESTION, m calls in parallel on 4 embedding slots
ARMS = ["separate", "fork-rows", "fork-dense", "select-b3000", "union-b3000"]

random.seed(11); pool = lengths_pool(); out = []
for sub in ("narrativeqa", "qmsum"):
    docs = load(sub); prev = {a: 0.0 for a in ARMS}
    for d, (text, qs) in enumerate(docs):
        cpt = CHARS_PER_TOKEN[sub]; D = len(text) / cpt / 1000; m = len(qs)
        ch = chunks(text); keeps = [kept(ch, bm25(q, ch), int(3000 * CPT)) for q in qs]
        Bud = st.mean(sum(len(c) for c, k in zip(ch, kp) if k) for kp in keeps) / cpt / 1000
        U = sum(len(c) for i, c in enumerate(ch) if any(kp[i] for kp in keeps)) / cpt / 1000
        acc = {a: [] for a in ARMS}; lat = {a: [] for a in ARMS}
        for _ in range(400):
            G = [min(4096, int(random.choice(pool) * THINK_SCALE[sub])) for _ in range(m)]
            Gs = [min(4096, int(g * SELECT_THINK)) for g in G]
            o = {"separate": burst("separate", D, G), "fork-rows": burst("share", D, G, path="rows"), "fork-dense": burst("share", D, G, path="dense"),
                 "select-b3000": burst("select", D, Gs, Bud=Bud, embed=EMBED_AS_RUN(m)), "union-b3000": burst("union", D, G, U=U, path="rows", embed=EMBED_AS_RUN(m))}
            for a in ARMS: acc[a].append(o[a]["wall"]); lat[a].append(o[a]["latency"])
        row = dict(task=sub, doc=d, m=m, D=round(D, 2), budget=round(Bud, 2), union=round(U, 2))
        for a in ARMS:
            extra = IDLE_COPY * prev[a] if a in ("separate", "select-b3000") else 0.0
            row[a] = round(st.mean(acc[a]) + extra, 1); row[a + "_lat"] = round(st.mean(lat[a]) + extra, 1)
        prev["separate"] = m * (D + 0.5); prev["select-b3000"] = m * (Bud + 0.5)
        out.append(row)
json.dump(out, open("/home/mikolajsemeniuk/Projects/inferenceoptimizationbench/scratch/explore/r5-sharevsselect/predictions.json", "w"), indent=0)

for sub in ("narrativeqa", "qmsum"):
    rows = [r for r in out if r["task"] == sub]
    print(f"== {sub}: predicted wall seconds per document (mean over thinking-length draws)")
    print(" doc   m    D(k)  sel(k) union(k)  " + "  ".join(f"{a:>12s}" for a in ARMS))
    for r in rows: print(f" {r['doc']:3d} {r['m']:3d} {r['D']:6.1f} {r['budget']:6.2f} {r['union']:6.1f}    " + "  ".join(f"{r[a]:12.1f}" for a in ARMS))
    n = sum(r["m"] for r in rows)
    print(" task totals: " + "  ".join(f"{a} {sum(r[a] for r in rows):.0f}s" for a in ARMS))
    print(" per question: " + "  ".join(f"{a} {sum(r[a] for r in rows)/n:.1f}s" for a in ARMS))
    print(" mean latency per question: " + "  ".join(f"{a} {sum(r[a+'_lat']*r['m'] for r in rows)/n:.1f}s" for a in ARMS))
    print(" by number of questions (mean wall per document; ratio to select):")
    for lo, hi in ((1, 3), (4, 4), (5, 6), (7, 8), (9, 12)):
        g = [r for r in rows if lo <= r["m"] <= hi]
        if g: print(f"   m {lo}-{hi} ({len(g)} docs, mean D {st.mean(r['D'] for r in g):.1f}k): " + "  ".join(f"{a} {st.mean(r[a] for r in g):.0f}" for a in ARMS)
                    + f"   fork-rows/select {sum(r['fork-rows'] for r in g)/sum(r['select-b3000'] for r in g):.2f}  fork-dense/select {sum(r['fork-dense'] for r in g)/sum(r['select-b3000'] for r in g):.2f}  fork-rows/separate {sum(r['fork-rows'] for r in g)/sum(r['separate'] for r in g):.2f}")
    emb = sum(EMBED_AS_RUN(r["m"]) - EMBED_S for r in rows)
    print(f" select with the document embedded once instead of once per question: total {sum(r['select-b3000'] for r in rows) - emb:.0f}s")
