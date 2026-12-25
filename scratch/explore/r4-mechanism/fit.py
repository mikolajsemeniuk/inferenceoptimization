# Step-law fits for the mechanism question. usage: python3 -I fit.py
# Reads output/explore/reread-smoke2.jsonl (old rows) and output/explore/kvprec.jsonl (new rows, may be partial).
# Models (k = generating slots, C = mean context per slot in thousands of tokens = prompt_tokens + 175 generated on average):
#   M0  a + b*k + c*k*C                  (own cells, read once per step)
#   M1  a + b*k + c*k*C + d*k*k*C        (adds "every slot attends to the cells of all slots")
#   M2  a + b*k + d*k*k*C                (only the union reading)
import json, random, math
ROOT = "/home/mikolajsemeniuk/Projects/inferenceoptimizationbench/"
KV_BYTES = {"f16": 36 * 8 * 128 * 2 * 2, "q8_0": 36 * 8 * 128 * 2 * 34 / 32, "q4_0": 36 * 8 * 128 * 2 * 18 / 32}  # per cell, all layers

def solve(A, y):
    n = len(A[0])
    M = [[sum(r[i] * r[j] for r in A) for j in range(n)] + [sum(r[i] * v for r, v in zip(A, y))] for i in range(n)]
    for i in range(n):
        p = max(range(i, n), key=lambda r: abs(M[r][i])); M[i], M[p] = M[p], M[i]
        if abs(M[i][i]) < 1e-12: return None
        for r in range(n):
            if r != i:
                f = M[r][i] / M[i][i]; M[r] = [a - f * b for a, b in zip(M[r], M[i])]
    return [M[i][n] / M[i][i] for i in range(n)]

FEATS = {
    "M0": lambda k, C: [1, k, k * C],
    "M1": lambda k, C: [1, k, k * C, k * k * C],
    "M2": lambda k, C: [1, k, k * k * C],
}
def fit(rows, model):
    f = FEATS[model]
    A = [f(r["k"], r["C"]) for r in rows]; y = [r["y"] for r in rows]
    w = solve(A, y)
    if w is None: return None, None, None
    pred = [sum(a * b for a, b in zip(x, w)) for x in A]
    mape = sum(abs(p - t) / t for p, t in zip(pred, y)) / len(y)
    rmse = math.sqrt(sum((p - t) ** 2 for p, t in zip(pred, y)) / len(y))
    return w, mape, rmse
def loo(rows, model):
    errs = []
    for i in range(len(rows)):
        w, _, _ = fit(rows[:i] + rows[i + 1:], model)
        if w is None: return float("nan")
        p = sum(a * b for a, b in zip(FEATS[model](rows[i]["k"], rows[i]["C"]), w))
        errs.append(abs(p - rows[i]["y"]) / rows[i]["y"])
    return sum(errs) / len(errs)
def boot(rows, model, n=2000, seed=1):
    rnd = random.Random(seed); out = []
    for _ in range(n):
        s = [rnd.choice(rows) for _ in rows]
        w, _, _ = fit(s, model)
        if w: out.append(w)
    cis = []
    for j in range(len(out[0])):
        v = sorted(w[j] for w in out); cis.append((v[int(0.025 * len(v))], v[int(0.975 * len(v))]))
    return cis, out

def load():
    groups = {}
    for l in open(ROOT + "output/explore/reread-smoke2.jsonl"):
        r = json.loads(l)
        if r["step_ms"]: groups.setdefault("old:" + r["label"], []).append(r)
    try:
        for l in open(ROOT + "output/explore/kvprec.jsonl"):
            r = json.loads(l)["row"]
            if r["step_ms"]: groups.setdefault("new:" + r["label"], []).append(r)
    except FileNotFoundError:
        pass
    return {g: [{"k": r["slots_busy"], "C": (r["prompt_tokens"] + 175) / 1000, "y": r["step_ms"]} for r in rs] for g, rs in groups.items()}

if __name__ == "__main__":
    G = load(); coef = {}
    for g, rows in G.items():
        ks = sorted(set(r["k"] for r in rows))
        print(f"\n== {g}: {len(rows)} rows, slots {ks}")
        for m in ("M0", "M1", "M2"):
            if len(rows) < len(FEATS[m](1, 1)) + 2: continue
            w, mape, rmse = fit(rows, m)
            if w is None: continue
            cis, bs = boot(rows, m)
            s = "  ".join(f"{x:.3f} [{lo:.3f}, {hi:.3f}]" for x, (lo, hi) in zip(w, cis))
            print(f"  {m}: {s}   mean abs err {100 * mape:.1f}%  rmse {rmse:.2f} ms  leave-one-out {100 * loo(rows, m):.1f}%")
            if m == "M0": coef[g] = (w, bs)
    # implied bandwidth from the two constants of the f16 unified fit
    for g in ("old:q8-unified", "new:kv-f16"):
        if g in coef:
            w = coef[g][0]
            print(f"\n{g}: weights 8.05-8.71 GB / a = {8.05 / w[0] * 1000:.0f}-{8.71 / w[0] * 1000:.0f} GB/s; "
                  f"KV f16 {KV_BYTES['f16'] / 1000:.0f} KB per cell / c = {KV_BYTES['f16'] * 1000 / (w[2] / 1000) / 1e9:.0f} GB/s")
    # byte ledger: bytes MOVED per cell and step by the code path of b12444 with --kv-unified (read from the source, see findings.md)
    #   f16: the flash-attention kernel reads each own cell once.
    #   q8_0 / q4_0: read the quantised cell, write it as f16 into a scratch buffer, read the f16 copy in the kernel.
    BW = 240e9  # bytes/s, measured for this machine class in arXiv 2610.38210 (not our number)
    moved = {"f16": KV_BYTES["f16"], "q8_0": KV_BYTES["q8_0"] + 2 * KV_BYTES["f16"], "q4_0": KV_BYTES["q4_0"] + 2 * KV_BYTES["f16"]}
    print("\nbyte ledger at 240 GB/s (prediction from the source code, no fitted constant):")
    for t in ("f16", "q8_0", "q4_0"):
        g = "new:kv-" + t if "new:kv-" + t in coef else ("old:q8-unified" if t == "f16" else None)
        meas = f"{coef[g][0][2]:.3f} ({g})" if g else "no rows yet"
        print(f"  {t:5s} stored {KV_BYTES[t] / 1000:6.1f} KB  moved {moved[t] / 1000:6.1f} KB  predicted c {moved[t] * 1000 / BW * 1000:.3f} ms per 1000 cells   measured {meas}")
    # ratio of context coefficients against f16, bootstrap over rows of both groups
    ref = "new:kv-f16" if "new:kv-f16" in coef else "old:q8-unified"
    for g in coef:
        if g == ref or not g.startswith("new:"): continue
        rs = sorted(a[2] / b[2] for a, b in zip(coef[g][1], coef[ref][1]) if b[2] > 0)
        t = g.split("kv-")[-1]
        print(f"context coefficient {g} / {ref}: {coef[g][0][2] / coef[ref][0][2]:.2f} [{rs[int(0.025 * len(rs))]:.2f}, {rs[int(0.975 * len(rs))]:.2f}]"
              f"   byte-traffic models predict {KV_BYTES.get(t, float('nan')) / KV_BYTES['f16']:.2f}")
