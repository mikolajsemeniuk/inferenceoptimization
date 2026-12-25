# Shared code for the reality check: cost models, fixed-configuration frontier, gain of a policy, bootstrap, split-half.
# CPU only, standard library. Run with python3 -I.
import json, random, sys
sys.path.insert(0, "/home/mikolajsemeniuk/Projects/inferenceoptimizationbench/scratch/explore/route")
import common as C

OUT = "/home/mikolajsemeniuk/Projects/inferenceoptimizationbench/output/"
KS = (1, 4, 12)
COSTS = ("tok", "rec", "k1", "k4", "k12")  # generated tokens, recorded stream seconds in the run, modelled server seconds at 1/4/12 busy slots

# Step law per model: step_ms = a + b*k + c*k*ctx_tokens. Q8 and Q4 are fitted on output/explore/reread-smoke2.jsonl
# (25 and 15 points). The others are EXTRAPOLATED: a is linear in file size through the Q8 and Q4 fits, b and c as Q4
# (same architecture, same KV cache); for the 1.7B model c is scaled by layers (28/36).
_q4 = [r for r in C.smoke if r["label"] == "q4-unified" and r["step_ms"]]
_a4, _b4, _c4 = C.solve([[1, r["slots_busy"], r["slots_busy"] * (r["prompt_tokens"] + 175)] for r in _q4], [r["step_ms"] for r in _q4])
GB = {"Q8": 8.7095, "Q6": 6.7259, "Q4": 5.0278, "Q3": 4.1242, "Q2": 3.2817, "1.7B": 1.8344}
_beta = (C._a - _a4) / (GB["Q8"] - GB["Q4"]); _alpha = C._a - _beta * GB["Q8"]
LAW = {"Q8": (C._a, C._b, C._c), "Q4": (_a4, _b4, _c4)}
for m in ("Q6", "Q3", "Q2"):
    LAW[m] = (_alpha + _beta * GB[m], _b4, _c4)
LAW["1.7B"] = (_alpha + _beta * GB["1.7B"], _b4, _c4 * 28 / 36)

def step(model, k, ctx):
    a, b, c = LAW[model]
    return (a + b * k + c * k * ctx) / 1000

def server_s(model, P, T, k, cached=0):
    """Share of server seconds used by one call: cold prefill of the uncached prompt + T decode steps shared by k slots."""
    return max(P - cached, 0) / C.PRE[k] + T * step(model, k, P + T / 2) / k

def call_cost(model, r):
    """Cost vector of one recorded call (row with prompt_tokens, completion_tokens, prompt_s, predict_s)."""
    P, T = r.get("prompt_tokens", 0), r.get("completion_tokens", 0)
    d = {"tok": T, "rec": r.get("prompt_s", 0) + r.get("predict_s", 0)}
    for k in KS:
        d[f"k{k}"] = server_s(model, P, T, k)
    return d

def add(*ds):
    return {c: sum(d[c] for d in ds) for c in COSTS}

ZERO = {c: 0.0 for c in COSTS}

def load(path):
    rows = {}
    for l in open(OUT + path):
        r = json.loads(l)
        if not r.get("error"):
            rows[r["id"]] = r
    return rows

# ---------------------------------------------------------------- frontier
def hull(points):
    """Non-decreasing upper concave envelope of (cost, acc) points: list of vertices sorted by cost."""
    pts = sorted(points)
    # keep only points that improve accuracy as cost grows
    best, keep = -1, []
    for c, a in pts:
        if a > best:
            keep.append((c, a)); best = a
    h = []
    for p in keep:
        while len(h) >= 2:
            (x1, y1), (x2, y2) = h[-2], h[-1]
            if (y2 - y1) * (p[0] - x1) <= (p[1] - y1) * (x2 - x1):
                h.pop()
            else:
                break
        h.append(p)
    return h

def interp(vertices, x):
    """Accuracy of the piecewise-linear frontier through vertices at cost x (flat beyond the last, None before the first)."""
    v = sorted(vertices)
    if x < v[0][0] - 1e-12:
        return None
    for (x1, y1), (x2, y2) in zip(v, v[1:]):
        if x <= x2:
            return y1 + (y2 - y1) * (x - x1) / (x2 - x1) if x2 > x1 else max(y1, y2)
    return v[-1][1]

def mean_of(arm, ids, cost):
    """arm: id -> (score, costdict). Returns (mean cost, mean score) over ids (with repetition)."""
    n = len(ids)
    return sum(arm[i][1][cost] for i in ids) / n, sum(arm[i][0] for i in ids) / n

def gain(policy, fixed, ids, cost):
    """Policy accuracy minus fixed-frontier accuracy at the policy's cost, on the questions ids.
    If the policy is cheaper than every fixed arm, it is compared with the cheapest fixed arm (and flagged)."""
    pc, pa = mean_of(policy, ids, cost)
    pts = [mean_of(a, ids, cost) for a in fixed.values()]
    h = hull(pts)
    f = interp(h, pc)
    below = f is None
    if below:
        f = h[0][1]
    return pa - f, pc, pa, f, below

def boot_gain(policy, fixed, ids, cost, B=2000, seed=0):
    rnd = random.Random(seed)
    g0 = gain(policy, fixed, ids, cost)
    gs = []
    for _ in range(B):
        s = [rnd.choice(ids) for _ in ids]
        gs.append(gain(policy, fixed, s, cost)[0])
    REPS.append(list(gs))
    gs.sort()
    return g0, gs[int(0.025 * B)], gs[int(0.975 * B)]

REPS = []  # replicate lists of the most recent calls, for pooling over independent tasks
def pooled(reps):
    """Mean over independent tasks: interval of the mean of one replicate per task."""
    n = min(len(r) for r in reps)
    m = sorted(sum(r[j] for r in reps) / len(reps) for j in range(n))
    return m[int(0.025 * n)], m[int(0.975 * n)]

def split_gain(policies, fixed, ids, cost, R=400, seed=0, boot=True):
    """Split-half protocol. On half A: build the frontier (choose its vertices) and choose the policy (largest gain on A
    among `policies`, a dict name -> arm). On half B: frontier = line through the A-chosen fixed arms re-measured on B,
    gain = chosen policy on B minus that line at the policy's B cost. Returns mean gain over R random splits and a
    95% interval from (random split x bootstrap of B)."""
    rnd = random.Random(seed)
    gs, picks = [], {}
    names = list(fixed)
    for _ in range(R):
        s = ids[:]; rnd.shuffle(s)
        A, Bh = s[: len(s) // 2], s[len(s) // 2:]
        ptsA = {n: mean_of(fixed[n], A, cost) for n in names}
        hA = hull(list(ptsA.values()))
        chosen = [n for n in names if ptsA[n] in hA]
        best, bestg = None, -9
        for pn, p in policies.items():
            pc, pa = mean_of(p, A, cost)
            f = interp(hA, pc)
            if f is None: f = hA[0][1]
            if pa - f > bestg: best, bestg = pn, pa - f
        picks[best] = picks.get(best, 0) + 1
        if boot:
            Bh = [rnd.choice(Bh) for _ in Bh]
        ptsB = [mean_of(fixed[n], Bh, cost) for n in chosen]
        pc, pa = mean_of(policies[best], Bh, cost)
        f = interp(ptsB, pc)
        if f is None: f = min(ptsB)[1]
        gs.append(pa - f)
    REPS.append(list(gs))
    gs.sort()
    return sum(gs) / len(gs), gs[int(0.025 * R)], gs[int(0.975 * R)], picks

def fmt(g, lo, hi):
    return f"{100*g:+5.1f} [{100*lo:+5.1f},{100*hi:+5.1f}]"

# ---------------------------------------------------------------- driver
def evaluate(label, ids, fixed_sets, as_run, tuned, B=1000, R=400, verbose=True):
    """as_run: policies without a free parameter -> in-sample gain, bootstrap interval (frontier rebuilt in every replicate).
    tuned: group name -> {setting: arm}; setting and frontier chosen on half A, scored on half B.
    Returns {(policy, fixed set, cost): {"g","lo","hi","reps","acc","cost","below"}}."""
    out = {}
    if verbose:
        print(f"\n=== {label}  n={len(ids)}")
        big = max(fixed_sets.values(), key=len)
        for n, a in big.items():
            print(f"  fixed {n:22s} acc={mean_of(a, ids, COSTS[0])[1]:.3f} " + " ".join(f"{c}={mean_of(a, ids, c)[0]:8.2f}" for c in COSTS))
        for fname, fixed in fixed_sets.items():
            for c in COSTS:
                pts = {n: mean_of(a, ids, c) for n, a in fixed.items()}
                h = hull(list(pts.values()))
                print(f"  frontier[{fname}][{c}]: " + " -> ".join(next(n for n in pts if pts[n] == p) for p in h))
    for fname, fixed in fixed_sets.items():
        if verbose: print(f"-- gain over the frontier of '{fname}', accuracy points at equal cost")
        for pn, p in as_run.items():
            line = f"  {pn:26s}"
            for c in COSTS:
                (g, pc, pa, f, below), lo, hi = boot_gain(p, fixed, ids, c, B=B)
                out[(pn, fname, c)] = {"g": g, "lo": lo, "hi": hi, "reps": REPS[-1], "acc": pa, "cost": pc, "below": below}
                line += f" {c}:{fmt(g, lo, hi)}{'*' if below else ' '}"
            if verbose: print(line + f" acc={pa:.3f}")
        for gname, group in tuned.items():
            line = f"  {gname + ' [split-half]':26s}"
            for c in COSTS:
                g, lo, hi, picks = split_gain(group, fixed, ids, c, R=R)
                top = max(picks, key=picks.get)
                out[(gname + " [split-half]", fname, c)] = {"g": g, "lo": lo, "hi": hi, "reps": REPS[-1], "pick": f"{top} {picks[top]}/{R}"}
                line += f" {c}:{fmt(g, lo, hi)} "
            if verbose: print(line + f" pick@k12: {top} {picks[top]}/{R}")
            line = f"  {gname + ' [in-sample best]':26s}"
            for c in COSTS:
                best = max(group.items(), key=lambda kv: gain(kv[1], fixed, ids, c)[0])
                g = gain(best[1], fixed, ids, c)[0]
                out[(gname + " [in-sample best]", fname, c)] = {"g": g, "lo": None, "hi": None, "reps": None, "pick": best[0]}
                line += f" {c}:{100*g:+5.1f} ({best[0]})".ljust(27)
            if verbose: print(line)
    return out

def pool(outs, verbose=True):
    """outs: {task: evaluate() result}. Mean gain over tasks with an interval, per (policy, fixed set, cost)."""
    keys = set.intersection(*[set(o) for o in outs.values()])
    res = {}
    for k in sorted(keys):
        g = sum(o[k]["g"] for o in outs.values()) / len(outs)
        if all(o[k]["reps"] for o in outs.values()):
            lo, hi = pooled([o[k]["reps"] for o in outs.values()])
        else:
            lo = hi = None
        res[k] = (g, lo, hi)
    if verbose:
        print("\n=== pooled over " + ", ".join(outs))
        for (pn, fname) in sorted({(k[0], k[1]) for k in res}):
            line = f"  {pn:34s} vs {fname:10s}"
            for c in COSTS:
                g, lo, hi = res[(pn, fname, c)]
                line += f" {c}:" + (fmt(g, lo, hi) if lo is not None else f"{100*g:+5.1f}".ljust(19))
            print(line)
    return res

def dump(path, outs, pooled_res=None):
    j = {t: {"|".join(k): {x: y for x, y in v.items() if x != "reps"} for k, v in o.items()} for t, o in outs.items()}
    if pooled_res: j["pooled"] = {"|".join(k): v for k, v in pooled_res.items()}
    json.dump(j, open(path, "w"), indent=0)

def perm_null(make, signal, fixed, ids, cost, N=300, seed=0):
    """Shuffled-signal null. make(signal dict) -> {setting: arm}. Statistic: best in-sample gain over the settings.
    The signal is permuted over questions, so the policy keeps its escalation rate and loses only its information.
    Returns observed statistic, mean and 95th percentile of the null, p-value."""
    rnd = random.Random(seed)
    stat = lambda sig: max(gain(a, fixed, ids, cost)[0] for a in make(sig).values())
    obs = stat(signal)
    vals = [signal[i] for i in ids]
    null = []
    for _ in range(N):
        v = vals[:]; rnd.shuffle(v)
        null.append(stat(dict(zip(ids, v))))
    null.sort()
    return obs, sum(null) / N, null[int(0.95 * N)], sum(x >= obs - 1e-12 for x in null) / N
