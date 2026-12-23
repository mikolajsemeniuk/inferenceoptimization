"""Experiment runner: python3 -I run.py <experiment> ; writes res_<experiment>.jsonl (one row per configuration, mean and sd over seeds)."""
import sys, os, json, random, time, itertools, multiprocessing as mp
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import *
VS = {}
MU = {}
def init():
    for t in ("gsmsym", "mmlupro"): VS[t] = load(t)
POL = {  # name -> (policy, kwargs)
    "think": ("think", {}), "nothink": ("nothink", {}), "early": ("early", {}), "adapt": ("adapt", {}),
    "prog0": ("prog", {"zero": True, "rule": "plur"}),            # no-think answer is probe zero
    "prog1": ("prog", {"zero": False, "rule": "plur"}),           # probes from 250 tokens on (= early exit in the background)
    "progfull": ("prog", {"rule": "noprobe"}),                    # plain thinking run in the background, no probes
    "short": ("short", {}), "progshort": ("progshort", {}),      # first answer after a short thought (start=500), then nothing / then the same stream continues in the background
    "vote3": ("prog", {"votes": 3}), "vote5": ("prog", {"votes": 5}),   # background = 3 or 5 full thinking runs, entry serves the plurality answer
    "hybrid0": ("hybrid", {"zero": True, "rule": "plur"}),        # load shedding + background deepening of the shed entries
    "hybrid1": ("hybrid", {"zero": False, "rule": "plur"}),
}
METRICS = ["acc", "lat_mean", "lat_p50", "lat_p95", "lat_p99", "gpu_s", "tok", "stale", "shallow", "fg_run", "miss", "preempt", "bg_tok", "final_entries"]
def one(job):
    task, kind, k, rho, tau, copies, seed, pol, kw, mu, gate = job
    V = VS[task]; rnd = random.Random(seed * 7919 + 13)
    if kind == "shuf": st, arr = stream_shuffled(V, k, rho * mu, rnd, copies)
    elif kind == "stat": st, arr = stream_stationary(V, k, rho * mu, tau, rnd, copies)
    else: st, arr = stream_zipf(V, k, rho * mu, tau, rnd, copies)      # tau field carries the Zipf exponent
    p, base = POL[pol] if pol in POL else ("prog", {})
    r = simulate(V, st, arr, p, gate=gate, **{**base, **kw})
    r["n"] = len(st)
    return r
def sweep(name, configs, seeds=20):
    """configs: list of dicts(task, kind, k, rho, tau, copies, pol, kw, gate)"""
    jobs = []; idx = []
    for ci, c in enumerate(configs):
        for s in range(seeds):
            jobs.append((c["task"], c["kind"], c["k"], c["rho"], c.get("tau", 600), c.get("copies", 1), s, c["pol"], c.get("kw", {}), MU[c["task"]], c.get("gate", "recorded"))); idx.append(ci)
    t0 = time.time()
    with mp.Pool(18, initializer=init) as pool: res = pool.map(one, jobs, chunksize=8)
    out = open(os.path.join(HERE, f"res_{name}{'_alt' if os.environ.get('STEPMODEL') == 'alt' else ''}.jsonl"), "w")
    for ci, c in enumerate(configs):
        rs = [r for r, i in zip(res, idx) if i == ci]; row = dict(c); row["kw"] = {k: (v if v != INF else "inf") for k, v in c.get("kw", {}).items()}; row["seeds"] = len(rs); row["n"] = rs[0]["n"]
        for m in METRICS:
            xs = [r[m] for r in rs]; mean = sum(xs) / len(xs)
            row[m] = round(mean, 3); row[m + "_sd"] = round((sum((x - mean) ** 2 for x in xs) / max(len(xs) - 1, 1)) ** 0.5, 3)
        out.write(json.dumps(row) + "\n")
    out.close(); print(f"{name}: {len(configs)} configs, {len(jobs)} simulations, {time.time()-t0:.0f}s", flush=True)
if __name__ == "__main__":
    init()
    for t in VS: MU[t] = mu_think(VS[t])
    print("capacity of always-think, distinct questions per second:", MU, flush=True)
    which = sys.argv[1:] or ["all"]
    T = ["gsmsym", "mmlupro"]; KS = [1, 2, 3, 5, 9, 12]; RHO = [0.25, 0.5, 0.75, 1.0, 1.5, 2.5, 4.0]
    base = ["think", "early", "nothink", "adapt", "prog0", "prog1", "progfull"]
    if "all" in which or "main" in which:       # E1: stationary stream, all policies, load x repetition
        sweep("main", [dict(task=t, kind="stat", k=k, rho=r, tau=600, copies=3, pol=p) for t in T for k in KS for r in RHO for p in base])
    if "all" in which or "shuf" in which:       # E2: the recorded-study stream (random order)
        sweep("shuf", [dict(task=t, kind="shuf", k=k, rho=r, copies=1, pol=p) for t in T for k in KS for r in RHO for p in base])
    if "all" in which or "prio" in which:       # priority rules, stationary and Zipf
        pr = [("fifo", {}), ("lifo", {}), ("pop", {}), ("short", {}), ("long", {}), ("flip", {}), ("popflip", {}), ("oracle", {})]
        cf = []
        for t in T:
            for z, zn in ((True, "prog0"), (False, "prog1")):
                for r in [0.75, 1.5, 2.5, 4.0, 6.0]:
                    for k in [3, 9]:
                        for p, _ in pr: cf.append(dict(task=t, kind="stat", k=k, rho=r, tau=600, copies=3, pol=zn, kw={"prio": p}))
                    for p, _ in pr: cf.append(dict(task=t, kind="zipf", k=4, rho=r, tau=1.0, copies=3, pol=zn, kw={"prio": p}))
        for t in T:
            for r in [0.75, 1.5, 2.5, 4.0, 6.0]:
                for p in ["think", "early", "nothink", "adapt"]:
                    cf.append(dict(task=t, kind="zipf", k=4, rho=r, tau=1.0, copies=3, pol=p))
                    for k in [3, 9]: cf.append(dict(task=t, kind="stat", k=k, rho=r, tau=600, copies=3, pol=p))
        sweep("prio", cf)
    if "all" in which or "budget" in which:     # idle budget per entry, slots for background work, allowance per hit
        cf = []
        for t in T:
            for r in [0.5, 1.5, 4.0]:
                for k in [3, 9]:
                    for zn in ("prog0", "prog1"):
                        for cap in [250, 500, 1000, 2000, 4000, 8192, 16384]: cf.append(dict(task=t, kind="stat", k=k, rho=r, tau=600, copies=3, pol=zn, kw={"cap": cap}))
                        for bm in [1, 2, 3, 4, 6, 8, 12]: cf.append(dict(task=t, kind="stat", k=k, rho=r, tau=600, copies=3, pol=zn, kw={"bgmax": bm}))
                        for rs in [1, 2, 4]: cf.append(dict(task=t, kind="stat", k=k, rho=r, tau=600, copies=3, pol=zn, kw={"reserve": rs}))
                        for b0 in [0, 250, 500, 1000]:
                            for bh in [250, 500, 1000, 4000, INF]: cf.append(dict(task=t, kind="stat", k=k, rho=r, tau=600, copies=3, pol=zn, kw={"b0": b0, "bhit": bh}))
        sweep("budget", cf)
    if "all" in which or "tau" in which:        # gap between repeats
        cf = [dict(task=t, kind="stat", k=k, rho=r, tau=tau, copies=3, pol=p) for t in T for k in [3, 9] for r in [0.5, 1.5, 4.0] for tau in [10, 30, 120, 600, 3600] for p in ["think", "early", "nothink", "adapt", "prog0", "prog1"]]
        sweep("tau", cf)
    if "all" in which or "extra" in which:      # hybrid, polite background, thinking admission threshold, hold rule
        cf = []
        for t in T:
            for kind, ks in (("stat", [1, 3, 9]), ("shuf", [3, 12])):
                for k in ks:
                    for r in [0.5, 1.0, 1.5, 2.5, 4.0]:
                        c0 = dict(task=t, kind=kind, k=k, rho=r, tau=600, copies=3 if kind == "stat" else 1)
                        for p in ["early", "adapt", "nothink", "prog0", "prog1", "hybrid0", "hybrid1"]: cf.append(dict(c0, pol=p))
                        for p in ["prog0", "prog1"]:
                            cf.append(dict(c0, pol=p, kw={"polite": 0})); cf.append(dict(c0, pol=p, kw={"polite": 1})); cf.append(dict(c0, pol=p, kw={"rule": "hold"}))
                            cf.append(dict(c0, pol=p, kw={"b0": 0})); cf.append(dict(c0, pol=p, kw={"b0": 0, "rule": "hold"}))
                        for m in [1, 2, 4, 6, 8]:
                            for p in ["adapt", "hybrid1"]: cf.append(dict(c0, pol=p, kw={"think_max": m}))
        sweep("extra", cf)
    if "all" in which or "variants" in which:   # short-thought first answer, idle-time voting
        cf = []
        for t in T:
            for kind, ks in (("stat", [1, 3, 9]), ("shuf", [12])):
                for k in ks:
                    for r in [0.5, 1.0, 1.5, 2.5]:
                        c0 = dict(task=t, kind=kind, k=k, rho=r, tau=600, copies=3 if kind == "stat" else 1)
                        for p in ["think", "early", "adapt", "nothink", "prog0", "prog1", "short", "progshort", "vote3", "vote5"]: cf.append(dict(c0, pol=p))
                        for st in [250, 1000, 2000]:
                            cf.append(dict(c0, pol="short", kw={"start": st})); cf.append(dict(c0, pol="progshort", kw={"start": st}))
                        cf.append(dict(c0, pol="vote5", kw={"b0": 0, "bhit": 2000})); cf.append(dict(c0, pol="vote5", kw={"prio": "pop"}))
        sweep("variants", cf)
    if "all" in which or "lowload" in which:    # idle server: more votes for the entries (breadth first), from light to full load
        cf = []
        for t in T:
            for k in [3, 9]:
                for r in [0.05, 0.1, 0.25, 0.5, 1.0]:
                    c0 = dict(task=t, kind="stat", k=k, rho=r, tau=600, copies=3)
                    for p in ["think", "early", "nothink", "short", "progshort", "prog0", "prog1"]: cf.append(dict(c0, pol=p))
                    for xv in [3, 5]:
                        for pr in ["fifo", "las", "pop"]:
                            cf.append(dict(c0, pol="progshort", kw={"xvotes": xv, "prio": pr})); cf.append(dict(c0, pol="prog1", kw={"xvotes": xv, "prio": pr}))
                    cf.append(dict(c0, pol="vote5", kw={"prio": "las"}))
        sweep("lowload", cf)
    if "all" in which or "gate" in which:       # oracle gate instead of the recorded verdicts
        cf = [dict(task=t, kind="stat", k=k, rho=1.0, tau=600, copies=3, pol=p, gate=g) for t in T for k in [3, 9] for g in ["recorded", "oracle"] for p in ["think", "early", "nothink", "prog0", "prog1"]]
        sweep("gate", cf)
