"""Paired bootstrap over problems (and arrival seeds) of the headline differences. Each replicate: draw the problems with
replacement (n = number of problems), build one stream, run every policy on that same stream."""
import sys, os, json, random, multiprocessing as mp
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import *
from run import POL
VS = {}
def init():
    for t in ("gsmsym", "mmlupro"): VS[t] = load(t)
def one(job):
    task, kind, k, rho, mu, copies, rep, arms = job
    V = VS[task]; rnd = random.Random(rep * 104729 + 7)
    ps = sorted(set(v["problem"] for v in V.values())); pick_ = [rnd.choice(ps) for _ in ps] * copies
    if kind == "stat": st, arr = stream_stationary(V, k, rho * mu, 600, rnd, problems=pick_)
    else: st, arr = stream_shuffled(V, k, rho * mu, rnd, problems=pick_)
    out = {}
    for name, pol, kw in arms:
        p, base = POL[pol]; r = simulate(V, st, arr, p, **{**base, **kw}); out[name] = (r["acc"], r["lat_mean"], r["lat_p95"], r["tok"])
    return out
def ci(xs):
    xs = sorted(xs); n = len(xs); return sum(xs) / n, xs[int(0.025 * n)], xs[int(0.975 * n)]
if __name__ == "__main__":
    init(); MU = {t: mu_think(VS[t]) for t in VS}; B = 400
    arms = [("think", "think", {}), ("early", "early", {}), ("adapt", "adapt", {}), ("nothink", "nothink", {}), ("prog0", "prog0", {}), ("prog1", "prog1", {}),
            ("adapt2", "adapt", {"think_max": 2}), ("hybrid2", "hybrid1", {"think_max": 2}), ("adapt1", "adapt", {"think_max": 1}), ("hybrid1", "hybrid1", {"think_max": 1}), ("hybrid12", "hybrid1", {})]
    arms += [("p_" + p, "prog1", {"prio": p}) for p in ("lifo", "pop", "short", "long", "flip", "popflip", "oracle")]
    cmp_ = [("prog1", "nothink"), ("prog0", "nothink"), ("prog1", "early"), ("prog1", "adapt"), ("prog1", "think"), ("early", "think"), ("hybrid2", "adapt2"), ("hybrid1", "adapt1"), ("hybrid12", "adapt"), ("prog1", "adapt1"),
            ("p_lifo", "prog1"), ("p_pop", "prog1"), ("p_short", "prog1"), ("p_long", "prog1"), ("p_flip", "prog1"), ("p_popflip", "prog1"), ("p_oracle", "prog1")]
    out = open(os.path.join(HERE, "boot.out"), "w")
    def say(s):
        print(s, flush=True); out.write(s + "\n")
    with mp.Pool(18, initializer=init) as pool:
        for task in ("mmlupro", "gsmsym"):
            for kind, k, rho in (("stat", 3, 1.0), ("stat", 9, 1.0), ("stat", 9, 2.5), ("stat", 3, 2.5), ("shuf", 12, 1.0), ("shuf", 3, 1.0)):
                res = pool.map(one, [(task, kind, k, rho, MU[task], 3 if kind == "stat" else 1, b, arms) for b in range(B)], chunksize=4)
                say(f"\n== {task} {kind} k={k} rho={rho}  (B={B}; mean [2.5%, 97.5%])")
                for a, _, _ in arms[:11]:
                    say("  %-9s acc %5.1f [%5.1f, %5.1f]  time to answer %6.1f [%6.1f, %6.1f]  p95 %6.1f  tokens %5.0f" % ((a,) + ci([r[a][0] for r in res]) + ci([r[a][1] for r in res]) + (ci([r[a][2] for r in res])[0], ci([r[a][3] for r in res])[0])))
                for a, b in cmp_:
                    d = ci([r[a][0] - r[b][0] for r in res]); l = ci([r[a][1] / r[b][1] for r in res])
                    say("  %-9s - %-8s acc %+5.2f [%+5.2f, %+5.2f]   time ratio %5.2f [%5.2f, %5.2f]" % ((a, b) + d + l))
