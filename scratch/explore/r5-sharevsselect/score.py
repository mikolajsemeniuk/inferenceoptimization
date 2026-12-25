# Scores the running test (output/explore/fork/<arm>/think/longbench-*.jsonl) against predictions.json and the cost model.
# Opened only after predictions.md was written. CPU only. usage: python3 -I score.py
import json, os, random, statistics as st, sys, collections
HERE = "/home/mikolajsemeniuk/Projects/inferenceoptimizationbench/scratch/explore/r5-sharevsselect/"
sys.path.insert(0, HERE)
import model
from model import A, B, C, reads, prefill_s, burst, EMBED_S
ROOT = "/home/mikolajsemeniuk/Projects/inferenceoptimizationbench/output/explore/fork/"
ARMS = ["separate", "fork-rows", "fork-dense", "select-b3000", "union-b3000"]
TASKS = ["narrativeqa", "qmsum"]
random.seed(5)

def load():
    data = {}
    for arm in ARMS:
        for task in TASKS:
            f = f"{ROOT}{arm}/think/longbench-{task}.jsonl"
            if not os.path.exists(f): continue
            docs = collections.OrderedDict()
            for l in open(f):
                r = json.loads(l); docs.setdefault(r["doc"], []).append(r)
            data[(arm, task)] = docs
    return data

def boot(docs_a, docs_b, n=4000):   # paired bootstrap over documents of mean score per question, a - b
    keys = [d for d in docs_a if d in docs_b]
    def diff(ks):
        sa = [r["score"] for d in ks for r in docs_a[d]]; sb = [r["score"] for d in ks for r in docs_b[d]]
        return st.mean(sa) - st.mean(sb)
    v = sorted(diff([random.choice(keys) for _ in keys]) for _ in range(n))
    return diff(keys), v[int(.025 * n)], v[int(.975 * n)]

def boot1(docs, n=4000):
    keys = list(docs); f = lambda ks: st.mean(r["score"] for d in ks for r in docs[d])
    v = sorted(f([random.choice(keys) for _ in keys]) for _ in range(n))
    return f(keys), v[int(.025 * n)], v[int(.975 * n)]

def retro(arm, rs):   # model wall time for one document given the generated tokens that this arm actually produced
    G = [r["completion_tokens"] for r in rs]; P = st.mean(r["prompt_tokens"] for r in rs) / 1000
    q = 0.045
    if arm == "separate": return burst("separate", P - q, G, q=q)
    if arm == "fork-rows": return burst("share", P - q, G, q=q, path="rows")
    if arm == "fork-dense": return burst("share", P - q, G, q=q, path="dense")
    if arm == "select-b3000": return burst("select", 0, G, Bud=P - q, q=q, embed=0.0)
    if arm == "union-b3000": return burst("union", 0, G, U=P - q, q=q, path="rows", embed=0.0)

def segments(arm, rs):   # step time while exactly k sharers generate, from the gaps between consecutive finishes
    rs = sorted(rs, key=lambda r: r["completion_tokens"]); m = len(rs); out = []
    S = st.mean(r["prompt_tokens"] - r["evaluated_tokens"] for r in rs) / 1000
    q = st.mean(r["evaluated_tokens"] for r in rs) / 1000
    prev_g, prev_t, dead = 0, None, 0.0
    for j, r in enumerate(rs):
        k = m - j; g = r["completion_tokens"]; n = g - prev_g
        t = r["latency_s"]
        dur = r["predict_s"] if prev_t is None else t - prev_t
        if n >= 40 and dur > 0:
            ms = 1000 * dur / n; mid = (prev_g + g) / 2000
            out.append(dict(k=k, n=n, ms=ms, S=S, tail=k * (q + mid), dead=dead, m=m))
        prev_g, prev_t = g, t; dead += q + g / 1000
    return out

if __name__ == "__main__":
    data = load(); pred = json.load(open(HERE + "predictions.json"))
    have = sorted({a for a, _ in data}, key=ARMS.index)
    print("arms present:", ", ".join(f"{a}/{t} ({sum(len(v) for v in data[(a,t)].values())} rows)" for a in have for t in TASKS if (a, t) in data))

    print("\n== A. accuracy (F1 of the answer), mean over questions, 95% interval by bootstrap over documents")
    for task in TASKS + ["both"]:
        for arm in have:
            if task == "both":
                if not all((arm, t) in data for t in TASKS): continue
                docs = {(t, d): v for t in TASKS for d, v in data[(arm, t)].items()}
            elif (arm, task) in data: docs = data[(arm, task)]
            else: continue
            mu, lo, hi = boot1(docs)
            n = sum(len(v) for v in docs.values())
            gen = st.mean(r["completion_tokens"] for v in docs.values() for r in v)
            ln = sum(r["finish_reason"] == "length" for v in docs.values() for r in v)
            print(f"   {task:12s} {arm:13s} n={n:3d} docs={len(docs):2d}  F1 {mu:.3f} [{lo:.3f}, {hi:.3f}]   generated tokens mean {gen:5.0f}, hit the 4096 limit: {ln}")
    print("   paired differences (first minus second), bootstrap over documents:")
    pairs = [("fork-rows", "separate"), ("fork-dense", "separate"), ("fork-dense", "fork-rows"), ("select-b3000", "separate"), ("select-b3000", "fork-rows"),
             ("select-b3000", "fork-dense"), ("union-b3000", "separate"), ("union-b3000", "fork-rows"), ("union-b3000", "select-b3000")]
    for a, b in pairs:
        for task in TASKS + ["both"]:
            if task == "both":
                if not all((x, t) in data for x in (a, b) for t in TASKS): continue
                da = {(t, d): v for t in TASKS for d, v in data[(a, t)].items()}; db = {(t, d): v for t in TASKS for d, v in data[(b, t)].items()}
            elif (a, task) in data and (b, task) in data: da, db = data[(a, task)], data[(b, task)]
            else: continue
            mu, lo, hi = boot(da, db)
            print(f"   {a:13s} - {b:13s} {task:12s} {100*mu:+5.1f} points [{100*lo:+5.1f}, {100*hi:+5.1f}]")
    # share = the two fork arms pooled (same prompts as separate); full = fork-rows + fork-dense + separate
    for task in TASKS + ["both"]:
        ts = TASKS if task == "both" else [task]
        full = [a for a in ("separate", "fork-rows", "fork-dense") if all((a, t) in data for t in ts)]
        if all(("select-b3000", t) in data for t in ts) and full:
            sel = {(t, d): v for t in ts for d, v in data[("select-b3000", t)].items()}
            keys = list(sel)
            def diff(ks):
                s = st.mean(r["score"] for k in ks for r in sel[k])
                f = st.mean(st.mean(r["score"] for k in ks for r in data[(a, k[0])][k[1]]) for a in full)
                return s - f
            v = sorted(diff([random.choice(keys) for _ in keys]) for _ in range(4000))
            print(f"   select-b3000 - mean of the {len(full)} full-document arms, {task:12s} {100*diff(keys):+5.1f} points [{100*v[100]:+5.1f}, {100*v[3900]:+5.1f}]")

    print("\n== B. wall time: totals, and measured against the pre-registered prediction")
    for task in TASKS:
        print(f"   {task}")
        for arm in have:
            if (arm, task) not in data: continue
            docs = data[(arm, task)]
            wall = sum(v[0]["doc_wall_s"] for v in docs.values()); n = sum(len(v) for v in docs.values())
            lat = st.mean(r["latency_s"] for v in docs.values() for r in v)
            med = st.median(r["latency_s"] for v in docs.values() for r in v)
            p = sum(r[arm] for r in pred if r["task"] == task); pl = sum(r[arm + "_lat"] * r["m"] for r in pred if r["task"] == task) / n
            ret = sum(retro(arm, v)["wall"] for v in docs.values())
            print(f"     {arm:13s} wall {wall:6.0f} s ({wall/n:5.1f} per question)  predicted {p:6.0f} ({wall/p:4.2f}x)   mean latency {lat:5.1f} (predicted {pl:5.1f}), median {med:5.1f}"
                  f"   model with the real lengths: {ret:6.0f} ({wall/ret:4.2f}x)")
    print("   ratios of total wall time (measured | predicted)")
    predtot = lambda arm, task: sum(r[arm] for r in pred if r["task"] == task)
    tot = lambda arm, task: sum(v[0]["doc_wall_s"] for v in data[(arm, task)].values())
    for a, b in (("fork-rows", "separate"), ("fork-dense", "fork-rows"), ("fork-rows", "select-b3000"), ("fork-dense", "select-b3000"), ("union-b3000", "fork-rows"), ("select-b3000", "separate")):
        for task in TASKS:
            if (a, task) in data and (b, task) in data:
                print(f"     {a:13s} / {b:13s} {task:12s} {tot(a,task)/tot(b,task):.2f} | {predtot(a,task)/predtot(b,task):.2f}")

    print("\n== C. the model given the generated tokens each arm really produced (no free constant), per document")
    for arm in have:
        errs, tot_m, tot_p = [], 0.0, 0.0
        for task in TASKS:
            if (arm, task) not in data: continue
            for d, v in data[(arm, task)].items():
                w = v[0]["doc_wall_s"]; p = retro(arm, v)["wall"]; errs.append((w - p) / w); tot_m += w; tot_p += p
        if errs: print(f"   {arm:13s} {len(errs)} documents: measured / model total {tot_m/tot_p:.3f}; per document mean error {100*st.mean(errs):+.1f}%, mean absolute {100*st.mean(map(abs, errs)):.1f}%")

    print("\n== D. effective reads of the shared document per step, by number of active sharers (gaps between consecutive finishes)")
    for arm, path in (("fork-rows", "rows"), ("fork-dense", "dense"), ("union-b3000", "rows")):
        segs = []
        for task in TASKS:
            if (arm, task) in data:
                for d, v in data[(arm, task)].items():
                    for s in segments(arm, v): s["doc"] = (task, d); segs.append(s)
        if not segs: continue
        a = A + (0.8 if path == "dense" else 0)
        print(f"   {arm}: {len(segs)} segments from {len({s['doc'] for s in segs})} documents; r = ((step - a - b k)/c - own tails{' - finished tails' if path=='dense' else ''}) / shared tokens")
        print("     k   segments  tokens   mean step ms   shared k-tokens   reads r(k) [95% over documents]   model r(k)   step predicted")
        for k in range(1, 13):
            g = [s for s in segs if s["k"] == k]
            if len(g) < 2: continue
            def est(gs):
                w = sum(s["n"] for s in gs)
                return sum(s["n"] * ((s["ms"] - a - B * k) / C - s["tail"] - (s["dead"] if path == "dense" else 0)) / s["S"] for s in gs) / w
            docs_ = sorted({s["doc"] for s in g}); by = {d: [s for s in g if s["doc"] == d] for d in docs_}
            bs = sorted(est([s for d in [random.choice(docs_) for _ in docs_] for s in by[d]]) for _ in range(2000))
            w = sum(s["n"] for s in g)
            prd = sum(s["n"] * (a + B * k + C * (reads(path, k) * s["S"] + s["tail"] + (s["dead"] if path == "dense" else 0))) for s in g) / w
            print(f"    {k:2d}   {len(g):5d}   {w:6d}   {sum(s['n']*s['ms'] for s in g)/w:8.1f}      {sum(s['n']*s['S'] for s in g)/w:8.1f}         {est(g):5.2f} [{bs[50]:5.2f}, {bs[1950]:5.2f}]            {reads(path,k):5.2f}       {prd:6.1f}")
        if path == "rows":   # one-parameter fits r = 1 + alpha (k-1)^2 and r = 1 + rho (k-1), weighted by tokens
            num = den = num2 = den2 = 0.0
            for s in segs:
                k = s["k"]; r = ((s["ms"] - a - B * k) / C - s["tail"]) / s["S"]; w = s["n"] * s["S"] ** 2
                num += w * (r - 1) * (k - 1) ** 2; den += w * (k - 1) ** 4; num2 += w * (r - 1) * (k - 1); den2 += w * (k - 1) ** 2
            al, rho = num / den, num2 / den2
            e = lambda f: (sum(s["n"] * abs(a + B * s["k"] + C * (f(s["k"]) * s["S"] + s["tail"]) - s["ms"]) / s["ms"] for s in segs) / sum(s["n"] for s in segs))
            print(f"     fit r = 1 + alpha (k-1)^2: alpha = {al:.4f}, weighted step error {100*e(lambda k: 1 + al*(k-1)**2):.1f}%;  r = 1 + rho (k-1): rho = {rho:.3f}, error {100*e(lambda k: 1 + rho*(k-1)):.1f}%;  r = 1 (read once): error {100*e(lambda k: 1.0):.1f}%;  r = k (own copies): error {100*e(lambda k: k):.1f}%")
        else:
            e = lambda f, dd: (sum(s["n"] * abs(a + B * s["k"] + C * (f(s["k"]) * s["S"] + s["tail"] + dd * s["dead"]) - s["ms"]) / s["ms"] for s in segs) / sum(s["n"] for s in segs))
            print(f"     weighted step error: r = 1 with finished tails read {100*e(lambda k: 1.0, 1):.1f}%; r = 1 without them {100*e(lambda k: 1.0, 0):.1f}%")

    print("\n== E. wall time per document by number of questions (measured mean | predicted mean)")
    for task in TASKS:
        print(f"   {task}:  m-range  docs   " + "   ".join(f"{a:>17s}" for a in have if (a, task) in data))
        for lo, hi in ((1, 3), (4, 4), (5, 6), (7, 8), (9, 12)):
            line = []; nd = 0
            for arm in have:
                if (arm, task) not in data: continue
                g = [v for v in data[(arm, task)].values() if lo <= len(v) <= hi]; nd = len(g)
                p = [r[arm] for r in pred if r["task"] == task and lo <= r["m"] <= hi]
                if g: line.append(f"{st.mean(v[0]['doc_wall_s'] for v in g):7.0f} | {st.mean(p):7.0f}")
            if line: print(f"            {lo:2d}-{hi:2d}    {nd:3d}    " + "   ".join(line))

    print("\n== F. smaller pre-registered numbers")
    for task in TASKS:
        for arm in have:
            if (arm, task) not in data: continue
            rows = [r for v in data[(arm, task)].values() for r in v]
            pr = [v[0]["primer_s"] for v in data[(arm, task)].values()]
            pt = [st.mean(r["prompt_tokens"] for r in v) for v in data[(arm, task)].values()]
            print(f"   {task:12s} {arm:13s} generated mean {st.mean(r['completion_tokens'] for r in rows):5.0f} median {st.median(r['completion_tokens'] for r in rows):5.0f}  "
                  f"primer mean {st.mean(pr):5.2f} s ({1000*sum(pr)/max(1,sum(pt)):.3f} ms per token)  evaluated mean {st.mean(r['evaluated_tokens'] for r in rows):6.0f}  prompt tokens per document mean {st.mean(pt):6.0f}")

    # ------------------------------------------------------------------ post hoc (NOT pre-registered) from here on
    print("\n== G. post hoc: measured r(k) on the default path as a table, checked across tasks")
    def table(tasks):
        segs = [s for t in tasks if ("fork-rows", t) in data for v in data[("fork-rows", t)].values() for s in segments("fork-rows", v)]
        tab = {}
        for k in range(1, 13):
            g = [s for s in segs if s["k"] == k]
            if g: tab[k] = sum(s["n"] * ((s["ms"] - A - B * k) / C - s["tail"]) / s["S"] for s in g) / sum(s["n"] for s in g)
        for k in range(1, 13):
            if k not in tab:
                near = sorted(tab, key=lambda x: (abs(x - k), -x)); tab[k] = tab[near[0]] if near[0] != 7 else tab[near[1]]
        return tab
    if ("fork-rows", "qmsum") in data and ("fork-rows", "narrativeqa") in data:
        for fit_t, test_t in (("qmsum", "narrativeqa"), ("narrativeqa", "qmsum")):
            model.ROWS_TABLE = table([fit_t]); errs = []; tm = tp = 0.0
            for d, v in data[("fork-rows", test_t)].items():
                w = v[0]["doc_wall_s"]; p = retro("fork-rows", v)["wall"]; errs.append(abs(w - p) / w); tm += w; tp += p
            print(f"   table fitted on {fit_t}, wall time of {test_t} documents: measured / model {tm/tp:.3f}, mean absolute error per document {100*st.mean(errs):.1f}%")
        model.ROWS_TABLE = table(TASKS)
        print("   table from both tasks (law constants, so r(1) carries the session offset): " + ", ".join(f"{k}: {model.ROWS_TABLE[k]:.2f}" for k in range(1, 13)))
        # single-stream constants of this session from the k = 1 segments
        for arm, path in (("fork-rows", "rows"), ("fork-dense", "dense")):
            segs = [s for t in TASKS if (arm, t) in data for v in data[(arm, t)].values() for s in segments(arm, v) if s["k"] == 1]
            X = [[1, s["S"] + s["tail"] + (s["dead"] if path == "dense" else 0)] for s in segs]; y = [s["ms"] - B for s in segs]
            a1, c1 = model.lsq(X, y)
            print(f"   {arm}: one active sharer, {len(segs)} segments: step = {a1:.1f} + {B} + {c1:.3f} x cells (law: {A} and {C})")

    print("\n== H. post hoc: all arms at EQUAL thinking lengths (model with the measured read counts; lengths taken from each recorded full-document run)")
    full_arms = [a for a in ("fork-rows", "fork-dense", "separate") if any((a, t) in data for t in TASKS)]
    rowsH = []
    for task in TASKS:
        base = next((a for a in ("fork-rows", "fork-dense") if (a, task) in data), None)
        if not base: continue
        for d, v in data[(base, task)].items():
            m = len(v); q = 0.045; D = st.mean(r["prompt_tokens"] for r in v) / 1000 - q
            sel = data.get(("select-b3000", task), {}).get(d); uni = data.get(("union-b3000", task), {}).get(d)
            Bud = (st.mean(r["prompt_tokens"] for r in sel) / 1000 - q) if sel else min(D, 3.0 * 4.4 / 4.1)
            U = (st.mean(r["prompt_tokens"] for r in uni) / 1000 - q) if uni else None
            acc = collections.defaultdict(list); lat = collections.defaultdict(list)
            for a in full_arms:
                if (a, task) not in data or d not in data[(a, task)]: continue
                G = [r["completion_tokens"] for r in data[(a, task)][d]]
                for name, o in (("separate", burst("separate", D, G, q=q)), ("select", burst("select", D, G, Bud=Bud, q=q)),
                                ("share-rows", burst("share", D, G, q=q, path="rows")), ("share-dense", burst("share", D, G, q=q, path="dense")),
                                ("union-rows", burst("union", D, G, U=U, q=q, path="rows") if U else None)):
                    if o: acc[name].append(o["wall"]); lat[name].append(o["latency"])
            rowsH.append(dict(task=task, doc=d, m=m, D=D, Bud=Bud, U=U, **{k: st.mean(x) for k, x in acc.items()}, **{k + "_lat": st.mean(x) for k, x in lat.items()}))
    names = ["separate", "select", "share-rows", "share-dense", "union-rows"]
    for task in TASKS:
        g = [r for r in rowsH if r["task"] == task]
        if not g: continue
        n = sum(r["m"] for r in g)
        print(f"   {task}: total wall s  " + "  ".join(f"{k} {sum(r[k] for r in g if k in r):.0f}" for k in names if any(k in r for r in g))
              + "   | mean latency s  " + "  ".join(f"{k} {sum(r[k+'_lat']*r['m'] for r in g if k in r)/n:.1f}" for k in names if any(k in r for r in g)))
    print("   by number of questions (both tasks): documents, mean D, mean D/budget, then wall ratio to select and latency ratio to select")
    for lo, hi in ((1, 3), (4, 4), (5, 6), (7, 7), (8, 8), (9, 12)):
        g = [r for r in rowsH if lo <= r["m"] <= hi]
        if not g: continue
        f = lambda k, suf="": sum(r[k + suf] * (r["m"] if suf else 1) for r in g) / sum(r["select" + suf] * (r["m"] if suf else 1) for r in g)
        print(f"     m {lo:2d}-{hi:2d}: {len(g):2d} docs, D {st.mean(r['D'] for r in g):5.1f}k, D/budget {st.mean(r['D']/r['Bud'] for r in g):4.1f}   wall: share-rows {f('share-rows'):.2f} share-dense {f('share-dense'):.2f} separate {f('separate'):.2f}"
              f"   latency: share-rows {f('share-rows','_lat'):.2f} share-dense {f('share-dense','_lat'):.2f} separate {f('separate','_lat'):.2f}")
    print("   documents where the model says sharing is faster than select in wall time (dense | rows), by D/budget and m:")
    for lo, hi in ((0, 3), (3, 4), (4, 5), (5, 9)):
        g = [r for r in rowsH if lo <= r["D"] / r["Bud"] < hi]
        if g: print(f"     D/budget {lo}-{hi}: {len(g):2d} docs, mean m {st.mean(r['m'] for r in g):.1f}: dense wins in {sum(r['share-dense'] < r['select'] for r in g)}, rows wins in {sum(r['share-rows'] < r['select'] for r in g)};"
                    f" latency: dense wins in {sum(r['share-dense_lat'] < r['select_lat'] for r in g)}, rows in {sum(r['share-rows_lat'] < r['select_lat'] for r in g)}")
    json.dump(rowsH, open(HERE + "equal_lengths.json", "w"))

    print("\n== I. post hoc: measured, noise-robust comparison (questions that did not run away: under 1500 generated tokens in both arms)")
    for a, b in (("fork-rows", "separate"), ("fork-dense", "separate"), ("fork-rows", "select-b3000"), ("fork-dense", "select-b3000"), ("union-b3000", "select-b3000"), ("fork-dense", "fork-rows")):
        for task in TASKS:
            if (a, task) not in data or (b, task) not in data: continue
            la, lb, wa, wb, nd = [], [], 0.0, 0.0, 0
            for d in data[(a, task)]:
                if d not in data[(b, task)]: continue
                va, vb = data[(a, task)][d], data[(b, task)][d]
                if max(r["completion_tokens"] for r in va + vb) < 1500: wa += va[0]["doc_wall_s"]; wb += vb[0]["doc_wall_s"]; nd += 1
                bb = {r["id"]: r for r in vb}
                for r in va:
                    if r["completion_tokens"] < 1500 and bb[r["id"]]["completion_tokens"] < 1500: la.append(r["latency_s"]); lb.append(bb[r["id"]]["latency_s"])
            print(f"   {a:13s} / {b:13s} {task:12s} wall of the {nd} documents without a runaway: {wa/wb if wb else float('nan'):.2f}   mean latency of {len(la)} questions: {st.mean(la):.1f} / {st.mean(lb):.1f} s = {st.mean(la)/st.mean(lb):.2f}")

    print("\n== J. select and union as run: retrieval overhead, and share against select by number of questions")
    def overhead(v):   # seconds before the first request reached the server: retrieval (+ primer for union), from the fastest question
        return max(0.0, min(r["latency_s"] - r["prompt_s"] - r["predict_s"] for r in v))
    for arm in ("select-b3000", "union-b3000"):
        for task in TASKS:
            if (arm, task) not in data: continue
            docs = data[(arm, task)]
            oh = [overhead(v) - (v[0]["primer_s"] if arm.startswith("union") else 0) for v in docs.values()]
            print(f"   {arm} {task}: time before the server got the questions, minus primer: mean {st.mean(oh):.1f} s per document (max {max(oh):.1f}); "
                  f"a gateway that embeds the chunks once would pay about {EMBED_S} s. Prompt tokens mean {st.mean(r['prompt_tokens'] for v in docs.values() for r in v):.0f}, evaluated mean {st.mean(r['evaluated_tokens'] for v in docs.values() for r in v):.0f}")
    if any(("select-b3000", t) in data for t in TASKS):
        print("   wall per document, ratio to select (as run | select charged 1.56 s of retrieval | only documents where no question passed 1500 tokens in either arm, as run)")
        for arm in ("fork-rows", "fork-dense", "union-b3000", "separate"):
            for lo, hi in ((1, 3), (4, 4), (5, 6), (7, 8), (9, 12), (1, 12)):
                wa = ws = wc = na = ra = rs = 0.0; nd = 0
                for task in TASKS:
                    if (arm, task) not in data or ("select-b3000", task) not in data: continue
                    for d, v in data[(arm, task)].items():
                        s = data[("select-b3000", task)].get(d)
                        if not s or not lo <= len(v) <= hi: continue
                        nd += 1; wa += v[0]["doc_wall_s"]; ws += s[0]["doc_wall_s"]; wc += s[0]["doc_wall_s"] - overhead(s) + EMBED_S
                        if max(r["completion_tokens"] for r in v + s) < 1500: ra += v[0]["doc_wall_s"]; rs += s[0]["doc_wall_s"]; na += 1
                if nd: print(f"     {arm:13s} m {lo:2d}-{hi:2d} ({nd:2d} docs): {wa/ws:.2f} | {wa/wc:.2f} | {ra/rs if rs else float('nan'):.2f} ({int(na)} docs)")
        print("   mean latency per question, ratio to select, by number of questions")
        for arm in ("fork-rows", "fork-dense", "union-b3000"):
            line = []
            for lo, hi in ((1, 3), (4, 4), (5, 6), (7, 8), (9, 12), (1, 12)):
                la = [r["latency_s"] for t in TASKS if (arm, t) in data and ("select-b3000", t) in data for d, v in data[(arm, t)].items() if lo <= len(v) <= hi and d in data[("select-b3000", t)] for r in v]
                ls = [r["latency_s"] for t in TASKS if (arm, t) in data and ("select-b3000", t) in data for d, v in data[("select-b3000", t)].items() if lo <= len(v) <= hi and d in data[(arm, t)] for r in v]
                if la and ls: line.append(f"m {lo}-{hi}: {st.mean(la)/st.mean(ls):.2f}")
            if line: print(f"     {arm:13s} " + "   ".join(line))
