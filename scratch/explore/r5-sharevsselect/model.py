# Cost model for "share or select": step law with a unique-cell term, prefill, burst and staggered arrivals.
# CPU only; reads output/explore/fork-smoke.jsonl, fork-patched.jsonl, reread-smoke2.jsonl. Never opens output/explore/fork/.
# usage: python3 -I model.py            (prints the fits and the tables used in findings.md)
import json, random, statistics as st
ROOT = "/home/mikolajsemeniuk/Projects/inferenceoptimizationbench/output/explore/"
A, B, C = 36.1, 0.37, 0.611          # published step law of this project: ms, ms per generating slot, ms per 1000 cells read
GEN = 0.175                          # mean generated tokens (thousands) inside the smoke window (350 generated)
EMBED_S = 1.56                       # embedding all chunks of one document, measured upper bound (scratch/explore/route/common.py)

def lsq(X, y):
    n = len(X[0])
    M = [[sum(r[i] * r[j] for r in X) for j in range(n)] + [sum(r[i] * v for r, v in zip(X, y))] for i in range(n)]
    for i in range(n):
        p = max(range(i, n), key=lambda r: abs(M[r][i])); M[i], M[p] = M[p], M[i]
        for r in range(n):
            if r != i:
                f = M[r][i] / M[i][i]; M[r] = [a - f * b for a, b in zip(M[r], M[i])]
    return [M[i][n] / M[i][i] for i in range(n)]

# ---------------------------------------------------------------- 1. effective reads of the shared part
def smoke_rows():
    out = []
    for f in ("fork-smoke.jsonl", "fork-patched.jsonl"):
        for l in open(ROOT + f):
            r = json.loads(l)
            path = "dense" if "dense" in r["label"] else "rows"
            patched = r["label"].startswith("patched")
            k = r["slots_busy"]; S = r["shared_prefix_tokens"] / 1000
            ev = st.mean(r["tokens_evaluated"]) / 1000
            shared = r["arm"] == "ncmpl" or (r["arm"] in ("fork", "fork-again") and (patched or k == 1))
            out.append(dict(path=path, arm=r["arm"], k=k, step=r["step_ms"], shared=shared, S=S if shared else 0.0,
                            tail=(ev - S if shared else ev) + GEN, patched=patched, ft=r["first_token_s"], primer=r.get("primer_s")))
    return out

def fit_reads(rows, verbose=True):
    res = {}
    for path in ("rows", "dense"):
        own = [r for r in rows if r["path"] == path and not r["shared"]]
        # session constants: a and c free, b fixed (three slot counts cannot separate a, b, c reliably)
        a, c = lsq([[1, r["k"] * r["tail"]] for r in own], [r["step"] - B * r["k"] for r in own])
        err = st.mean(abs(a + B * r["k"] + c * r["k"] * r["tail"] - r["step"]) / r["step"] for r in own)
        if verbose: print(f"[{path}] own copies, {len(own)} rows: a = {a:.2f} ms, c = {c:.4f} ms per 1000 cells (b fixed {B}); mean error {100*err:.1f}%")
        for k in (1, 4, 12):
            for arms, name in ((("ncmpl",), "identical prompts"), (("fork", "fork-again"), "different questions")):
                sh = [r for r in rows if r["path"] == path and r["shared"] and r["k"] == k and r["arm"] in arms]
                if not sh: continue
                for label, (aa, cc) in (("session", (a, c)), ("law", (A + (a - 37.09 if path == "dense" else 0), C))):
                    rr = [((r["step"] - aa - B * k) / cc - k * r["tail"]) / r["S"] for r in sh]
                    res[(path, k, name, label)] = st.mean(rr)
                if verbose:
                    print(f"   k={k:2d} {name:20s} n={len(sh)} step {st.mean(r['step'] for r in sh):6.1f} ms   reads of the shared part: "
                          f"{res[(path,k,name,'session')]:.2f} (session constants)  {res[(path,k,name,'law')]:.2f} (law constants)")
        res[(path, "a")], res[(path, "c")] = a, c
    return res

ALPHA = 0.018   # rows path: r(k) = 1 + ALPHA (k-1)^2, set from the two measured points (k = 4 and 12); see fit below
ROWS_TABLE = None   # set by score.py AFTER the test was read: measured r(k) on the default path, replaces the pre-registered curve
def reads(path, k):
    if k <= 0: return 0.0
    if path == "dense": return 1.0 if k <= 16 else -(-k // 16)   # one pass over the pool per 16 queries (r4-mechanism, code)
    if ROWS_TABLE: return ROWS_TABLE.get(k, float(k))
    return min(k, 1 + ALPHA * (k - 1) ** 2)

# ---------------------------------------------------------------- 2. prefill
def fit_prefill(verbose=True):
    rows = [json.loads(l) for l in open(ROOT + "reread-smoke2.jsonl")]
    rows = [r for r in rows if r["label"] == "q8-unified" and r["slots_busy"] > 1 and r["ratio"] >= 0.1]
    X = [[1, r["slots_busy"], r["slots_busy"] * r["prompt_tokens"] / 1000] for r in rows]
    y = [1000 * r["first_token_s"] / (r["slots_busy"] * r["prompt_tokens"]) for r in rows]   # ms per prompt token
    p = lsq(X, y)
    err = st.mean(abs(sum(a * b for a, b in zip(p, x)) - v) / v for x, v in zip(X, y))
    if verbose: print(f"prefill, {len(rows)} rows (2-12 slots, 1.5k-14k prompts): ms per token = {p[0]:.3f} + {p[1]:.4f} k + {p[2]:.5f} k P[thousands]; mean error {100*err:.1f}%")
    return p
PRE = fit_prefill(False)
PRIMER_MS = 0.381    # one stream reading 11.5k tokens: 4.3-4.43 s in six primer rows

def prefill_s(k, P):   # seconds until k slots have each read P thousand tokens, all at once (default path)
    if k <= 0 or P <= 0: return 0.0
    if k == 1: return PRIMER_MS * P
    return (PRE[0] + PRE[1] * k + PRE[2] * k * P) * k * P

# ---------------------------------------------------------------- 3. one burst of m questions about one document
# D, Bud, U, q in thousands of tokens; G = list of generated tokens per question; n_other busy slots with C_other thousand tokens each
def burst(arm, D, G, Bud=3.0, U=None, q=0.05, n_other=0, C_other=0.0, path="rows", embed=EMBED_S, cells=None):
    m = len(G); order = sorted(range(m), key=lambda i: G[i])
    if arm == "separate": pre, S, P, retr = prefill_s(m, D + q), 0.0, D, 0.0
    elif arm == "select":  pre, S, P, retr = prefill_s(m, Bud + q), 0.0, Bud, embed
    elif arm == "share":   pre, S, P, retr = prefill_s(1, D) + prefill_s(m, q), D, 0.0, 0.0
    elif arm == "union":   pre, S, P, retr = prefill_s(1, U) + prefill_s(m, q), U, 0.0, embed
    else: raise ValueError(arm)
    a = A + (0.8 if path == "dense" else 0.0)          # dense path: one slot is 0.7-0.9 ms slower (smoke rows)
    cpen = 1.05 if (path == "dense" and not S) else 1.0  # dense path without sharing: step +5% at 12 slots (smoke rows)
    t, done, prev, dead = 0.0, [0.0] * m, 0, 0.0
    for j, i in enumerate(order):
        k = m - j; n = G[i] - prev
        if n > 0:
            mid = (prev + G[i]) / 2 / 1000
            own = k * (P + q + mid)
            shared = reads(path, k) * S + (dead if path == "dense" else 0.0)   # dense path also scans the tails of finished slots
            ms = a + B * (k + n_other) + C * cpen * (own + shared + n_other * C_other)
            t += n * ms / 1000
        done[i] = t; prev = G[i]; dead += q + G[i] / 1000
    lat = [retr + pre + d for d in done]
    return dict(wall=retr + pre + t, prefill=pre, retrieval=retr, decode=t, latency=st.mean(lat), latencies=lat)

# closed form, equal thinking lengths g (thousands), burst on an otherwise idle server, per document, seconds
def wall_closed(arm, m, D, g, Bud=3.0, U=None, q=0.05, path="rows", embed=EMBED_S, n_other=0, C_other=0.0):
    T = 1000 * g
    base = A + B * (m + n_other) + C * n_other * C_other
    tail = m * (q + g / 2)
    if arm == "separate": return prefill_s(m, D + q) + T * (base + C * (m * D + tail)) / 1000
    if arm == "select":   return embed + prefill_s(m, Bud + q) + T * (base + C * (m * Bud + tail)) / 1000
    if arm == "share":    return prefill_s(1, D) + prefill_s(m, q) + T * (base + C * (reads(path, m) * D + tail)) / 1000
    if arm == "union":    return embed + prefill_s(1, U) + prefill_s(m, q) + T * (base + C * (reads(path, m) * U + tail)) / 1000

def crossover_dense(D, Bud, g, v1=1 / PRIMER_MS, vm=None, embed=EMBED_S, straggler=1.0):
    # m* = (D (1/v1 + c g s) - E) / (Bud (1/vm + c g)), s = E[max G] / E[G] in the burst (1 if slots are refilled by other traffic)
    vm = vm or v1
    return (D * (1 / v1 + C * g * straggler) - embed) / (Bud * (1 / vm + C * g))

def union_size(D, Bud, m, overlap=1.0):   # independent selections: U = D (1 - (1 - Bud/D)^m); BM25 proxy on the two tasks is close (docs.py)
    return D * (1 - (1 - min(1.0, Bud / D)) ** (m ** overlap))

# ---------------------------------------------------------------- thinking lengths (proxy from recorded runs on other tasks)
def lengths_pool():
    pool = []
    for base in ("reread", "held"):
        for task in ("hotpotqa", "2wikimqa"):
            for l in open(f"{ROOT}{base}/full/think/longbench-{task}.jsonl"):
                pool.append(json.loads(l)["completion_tokens"])
    return pool

if __name__ == "__main__":
    rows = smoke_rows()
    print("== 1. effective number of reads of the shared part per decode step")
    res = fit_reads(rows)
    for k in (4, 12):
        vals = [res[("rows", k, n, l)] for n in ("identical prompts", "different questions") for l in ("session", "law")]
        print(f"   rows path, k={k}: reads {min(vals):.2f}-{max(vals):.2f}; alpha = (r-1)/(k-1)^2 = {(min(vals)-1)/(k-1)**2:.4f}-{(max(vals)-1)/(k-1)**2:.4f}; rho = (r-1)/(k-1) = {(min(vals)-1)/(k-1):.3f}-{(max(vals)-1)/(k-1):.3f}")
    print(f"   used below: rows r(k) = 1 + {ALPHA} (k-1)^2 -> r(2,3,4,6,8,12) = " + ", ".join(f"{reads('rows',k):.2f}" for k in (2, 3, 4, 6, 8, 12)) + "; dense r = 1 up to 16 sharers")
    print("   check against measured steps (different questions, 11.52k shared, tails 0.032+0.175k):")
    for path in ("rows", "dense"):
        for k in (1, 4, 12):
            a = A + (0.8 if path == "dense" else 0)
            pred = a + B * k + C * (reads(path, k) * 11.52 + k * 0.207)
            meas = [r["step"] for r in rows if r["path"] == path and r["k"] == k and r["shared"] and r["arm"] in ("fork", "fork-again")]
            print(f"     {path:5s} k={k:2d}: model {pred:5.1f} ms, measured {st.mean(meas):5.1f} ms ({len(meas)} rows)")
    print("\n== 2. prefill"); fit_prefill()
    print(f"   one stream (primer): {PRIMER_MS} ms per token at 11.5k (4.3-4.43 s, six rows)")
    for k, P in ((12, 11.55), (4, 11.55), (12, 3.05), (8, 3.05), (4, 3.05), (2, 3.05)):
        print(f"   {k:2d} slots x {P:5.2f}k: {prefill_s(k, P):6.1f} s ({1000*k*P/prefill_s(k,P):.0f} tok/s)")
    print("   measured: 12 x 11.55k 82.5-83.4 s; 4 x 11.55k 20.6 s; dense path 145 s and 26 s")

    print("\n== 3. step-level crossover (decode only): select reads m*Bud, share reads r(m)*D")
    for D in (6, 8, 11.5, 14, 18, 22):
        line = []
        for path in ("dense", "rows"):
            ms = [m for m in range(1, 13) if reads(path, m) * D < m * 3.0]
            line.append(f"{path}: share cheaper for m in {ms if ms else 'none'}")
        print(f"   D={D:5.1f}k, budget 3k   " + "   ".join(line))

    print("\n== 4. burst on an idle server, equal thinking length g: wall seconds per question (document 11.5k, budget 3k)")
    for g in (0.3, 0.67, 1.5):
        print(f"   g = {int(1000*g)} generated tokens")
        print("     m   separate  select  share-rows  share-dense  union-rows  union-dense   (union size, thousands)")
        for m in (1, 2, 3, 4, 6, 8, 12):
            U = union_size(11.5, 3.0, m)
            v = [wall_closed("separate", m, 11.5, g), wall_closed("select", m, 11.5, g), wall_closed("share", m, 11.5, g, path="rows"),
                 wall_closed("share", m, 11.5, g, path="dense"), wall_closed("union", m, 11.5, g, U=U, path="rows"), wall_closed("union", m, 11.5, g, U=U, path="dense")]
            print(f"    {m:2d}  " + "  ".join(f"{x / m:9.2f}" for x in v) + f"      {U:5.1f}")

    print("\n== 5. closed-form crossover on the dense path, m* = (D (1/v1 + c g s) - E) / (Bud (1/vm + c g))")
    for D in (6, 11.5, 18):
        for g in (0.3, 0.67, 1.5):
            row = []
            for s, name in ((1.0, "refilled slots"), (2.5, "lone burst, max/mean thinking 2.5")):
                for E, en in ((EMBED_S, "embed"), (0.0, "chunks pre-embedded")):
                    row.append(f"{crossover_dense(D, 3.0, g, vm=1/0.45, embed=E, straggler=s):5.1f} ({name}, {en})")
            print(f"   D={D:4.1f}k g={int(1000*g):4d}: " + "; ".join(row))

    print("\n== 6. burst with real thinking-length spread (pool: full-document runs on HotpotQA and 2WikiMQA, 400 questions)")
    pool = lengths_pool(); random.seed(7)
    print(f"   pool: mean {st.mean(pool):.0f}, median {st.median(pool):.0f}, p90 {sorted(pool)[int(.9*len(pool))]}, max {max(pool)}")
    print("   document 11.5k, budget 3k, 2000 draws per m: mean wall seconds per document | mean latency per question")
    print("     m   separate        select          share-rows      share-dense     union-rows      E[max]/E[mean]")
    for m in (1, 2, 3, 4, 6, 8, 12):
        acc = {k: [] for k in ("separate", "select", "share-rows", "share-dense", "union-rows")}; lat = {k: [] for k in acc}; sr = []
        for _ in range(2000):
            G = [random.choice(pool) for _ in range(m)]; sr.append(max(G) / st.mean(G))
            U = union_size(11.5, 3.0, m)
            for name, kw in (("separate", dict(arm="separate")), ("select", dict(arm="select")), ("share-rows", dict(arm="share", path="rows")),
                             ("share-dense", dict(arm="share", path="dense")), ("union-rows", dict(arm="union", U=U, path="rows"))):
                o = burst(D=11.5, G=G, **kw); acc[name].append(o["wall"]); lat[name].append(o["latency"])
        print(f"    {m:2d}  " + "  ".join(f"{st.mean(acc[k]):6.1f} | {st.mean(lat[k]):5.1f}" for k in acc) + f"     {st.mean(sr):.2f}")

    print("\n== 7. staggered arrivals: askers of one cached document arrive one after another, server has n other busy slots (3k context each)")
    print("   steady state with m askers of the document active at any time; per-question seconds = first-token delay + g * step / 1 (its own stream)")
    print("   g = 670; document 11.5k; 'share' pays the document read once per residency (amortised over N askers), select reads 3k every time")
    for n_other in (0, 8):
        print(f"   other busy slots: {n_other}")
        print("     m   step select  step share-rows  step share-dense   TTFT select  TTFT share(cached)   latency select  share-rows  share-dense")
        for m in (1, 2, 3, 4, 6, 8, 12 - n_other if n_other else 12):
            if m + n_other > 12: continue
            g = 0.67; tail = m * (0.05 + g / 2)
            base = A + B * (m + n_other) + C * n_other * 3.3
            ss = base + C * (m * 3.0 + tail); sr_ = base + C * (reads("rows", m) * 11.5 + tail); sd = base + 0.8 + C * (11.5 + tail)
            # a newcomer reads its prompt while the others generate: one stream of prefill, interleaved with decode steps
            ttft_sel = PRIMER_MS * 3.05 * (1 + 0.1 * (m + n_other - 1)) + 0.13; ttft_sh = PRIMER_MS * 0.05 + 0.1
            print(f"    {m:2d}   {ss:8.1f}   {sr_:10.1f}   {sd:12.1f}      {ttft_sel:8.2f}   {ttft_sh:10.2f}        "
                  f"{ttft_sel + 670*ss/1000:8.1f}   {ttft_sh + 670*sr_/1000:8.1f}   {ttft_sh + 670*sd/1000:8.1f}")
