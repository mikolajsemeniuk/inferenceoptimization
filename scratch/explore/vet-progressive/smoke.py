import sys, os, random, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import *
for task, k in [("gsmsym", 9), ("mmlupro", 12)]:
    V = load(task); rnd = random.Random(0); st = build_stream(V, k, rnd)
    cap_ = {p: capacity(V, st, p) for p in ("think", "early", "nothink")}
    print(task, "requests", len(st), "saturated throughput req/s", {p: round(x, 3) for p, x in cap_.items()})
    for rho in (0.3, 0.7, 1.2, 2.0):
        arr = poisson(len(st), rho * cap_["think"], random.Random(1))
        print(f" rho={rho} rate={rho*cap_['think']:.3f}/s span={arr[-1]:.0f}s")
        for pol, kw in [("think", {}), ("early", {}), ("nothink", {}), ("adapt", {}), ("prog", {}), ("prog", {"zero": False}), ("prog", {"bgmax": 4}), ("prog", {"prio": "pop"}), ("prog", {"b0": 0}), ("prog", {"prio": "oracle"})]:
            t0 = time.time(); r = simulate(V, st, arr, pol, **kw)
            print(f"   {pol:8} {str(kw):18} acc {r['acc']:5.1f} lat {r['lat_mean']:7.1f} p95 {r['lat_p95']:7.1f} gpu {r['gpu_s']:6.2f} tok {r['tok']:6.0f} stale {r['stale']:5.1f} shallow {r['shallow']:5.1f} fg_run {r['fg_run']:6.1f} miss {r['miss']:4.1f} pre {r['preempt']:.2f} final {r['final_entries']:.0f}  ({time.time()-t0:.2f}s)")
