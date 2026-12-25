# Post hoc (after the test was read): the cost model with the MEASURED read counts and the MEASURED thinking lengths of the two tasks.
# usage: python3 -I after.py
import json, random, statistics as st, sys
HERE = "/home/mikolajsemeniuk/Projects/inferenceoptimizationbench/scratch/explore/r5-sharevsselect/"
sys.path.insert(0, HERE)
import model, score
from model import A, B, C, burst, reads, prefill_s, EMBED_S, PRIMER_MS
data = score.load(); random.seed(3)
# measured r(k), default path, law constants (score.py section D/G); k = 9 had one segment, taken as 10
model.ROWS_TABLE = {1: 1.23, 2: 1.11, 3: 1.22, 4: 1.27, 5: 1.59, 6: 1.67, 7: 6.38, 8: 1.59, 9: 3.11, 10: 3.10, 11: 3.03, 12: 3.15}
pools = {t: [r["completion_tokens"] for a in ("fork-rows", "fork-dense", "separate") if (a, t) in data for v in data[(a, t)].values() for r in v] for t in score.TASKS}
for t, p in pools.items(): print(f"thinking lengths {t}: n {len(p)} mean {st.mean(p):.0f} median {st.median(p):.0f} p90 {sorted(p)[int(.9*len(p))]} share at the 4096 limit {sum(x>=4096 for x in p)/len(p):.3f}")

print("\n== step-level: cells read for the document part, select m*B against share r(m)*D (B = 3.2k real tokens)")
print("   m    select | share-dense, share-rows at D/B = 2, 3, 4, 6   (thousands of cells; * = share cheaper)")
Bud = 3.2
for m in range(1, 13):
    cells = []
    for ratio in (2, 3, 4, 6):
        D = ratio * Bud; d, r = 1.0 * D, reads("rows", m) / 1.23 * D   # rows normalised to one read at m = 1
        cells.append(f"{d:5.1f}{'*' if d < m*Bud else ' '} {r:6.1f}{'*' if r < m*Bud else ' '}")
    print(f"  {m:2d}   {m*Bud:6.1f} | " + "   ".join(cells))

print("\n== lone burst on an idle server: mean wall per document and mean latency per question, ratio share / select")
print("   (document embedded once = 1.56 s; 1500 draws per cell; thinking lengths drawn from the task's recorded runs)")
for t in score.TASKS:
    for ratio in (2, 4, 6):
        D = ratio * Bud; line = []
        for m in (1, 2, 3, 4, 5, 6, 8, 10, 12):
            w = {k: [] for k in ("sel", "rows", "dense")}; l = {k: [] for k in w}
            for _ in range(1500):
                G = [random.choice(pools[t]) for _ in range(m)]
                for k, o in (("sel", burst("select", D, G, Bud=Bud)), ("rows", burst("share", D, G, path="rows")), ("dense", burst("share", D, G, path="dense"))):
                    w[k].append(o["wall"]); l[k].append(o["latency"])
            line.append(f"m={m}: {st.mean(w['dense'])/st.mean(w['sel']):.2f}/{st.mean(w['rows'])/st.mean(w['sel']):.2f} | {st.mean(l['dense'])/st.mean(l['sel']):.2f}/{st.mean(l['rows'])/st.mean(l['sel']):.2f}")
        print(f"   {t:11s} D/B={ratio} (wall dense/rows | latency dense/rows): " + "   ".join(line))

print("\n== same with a thinking cap of 1500 generated tokens (runaways cut)")
for t in score.TASKS:
    D = 4 * Bud; line = []
    for m in (2, 4, 6, 8, 12):
        w = {k: [] for k in ("sel", "rows", "dense")}
        for _ in range(1500):
            G = [min(1500, random.choice(pools[t])) for _ in range(m)]
            for k, o in (("sel", burst("select", D, G, Bud=Bud)), ("rows", burst("share", D, G, path="rows")), ("dense", burst("share", D, G, path="dense"))): w[k].append(o["wall"])
        line.append(f"m={m}: {st.mean(w['dense'])/st.mean(w['sel']):.2f}/{st.mean(w['rows'])/st.mean(w['sel']):.2f}")
    print(f"   {t:11s} D/B=4 wall dense/rows: " + "   ".join(line))

print("\n== steady state (slots refilled, m askers of the document always active): step ms and latency of one question, G = mean of the task")
for t in score.TASKS:
    g = st.mean(pools[t]) / 1000
    for n_other in (0, 6):
        print(f"   {t}, {n_other} other busy slots with 3.3k context, D = 12.8k, B = 3.2k")
        for m in (1, 2, 3, 4, 6, 8, 12):
            if m + n_other > 12: continue
            base = A + B * (m + n_other) + C * n_other * 3.3; tail = m * (0.045 + g / 2); D = 12.8
            ss = base + C * (m * Bud + tail); sr = base + C * (reads("rows", m) / 1.23 * D + tail); sd = base + 0.8 + C * (D + tail)
            ttft = prefill_s(1, Bud) * (1 + 0.1 * (m + n_other - 1))
            print(f"     m={m:2d}: step select {ss:5.1f} rows {sr:5.1f} dense {sd:5.1f} ms; latency select {ttft + 1000*g*ss/1000:5.1f} s (first token {ttft:.1f}), share-rows {0.1 + 1000*g*sr/1000:5.1f}, share-dense {0.1 + 1000*g*sd/1000:5.1f}")
