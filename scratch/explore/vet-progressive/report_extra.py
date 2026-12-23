import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
R = [json.loads(l) for l in open(os.path.join(HERE, "res_extra.jsonl"))]
def k(r): return r["pol"] + ("" if not r.get("kw") else ":" + ",".join(f"{a}={b}" for a, b in sorted(r["kw"].items())))
cols = ["early", "adapt", "nothink", "prog0", "prog1", "hybrid0", "hybrid1", "prog1:polite=0", "prog1:polite=1", "prog0:rule=hold", "prog1:rule=hold", "prog0:b0=0", "prog1:b0=0", "prog1:b0=0,rule=hold"]
for t in ("gsmsym", "mmlupro"):
    print(f"\n### {t}: acc / mean time to answer s / tokens per request")
    print("stream  rho | " + " | ".join(f"{c[:16]:^16}" for c in cols))
    for kind, ks in (("stat", [1, 3, 9]), ("shuf", [3, 12])):
        for kk in ks:
            for rho in [0.5, 1.0, 1.5, 2.5, 4.0]:
                ix = {k(r): r for r in R if r["task"] == t and r["kind"] == kind and r["k"] == kk and r["rho"] == rho}
                print(f"{kind}-{kk:<2} {rho:<4}| " + " | ".join(f"{ix[c]['acc']:4.1f} {ix[c]['lat_mean']:5.1f} {ix[c]['tok']:5.0f}" for c in cols))
    print(f"### {t}: foreground run time s and stale %: prog1 vs polite")
    for kind, kk in (("stat", 3), ("stat", 9)):
        for rho in [0.5, 1.0, 1.5, 2.5, 4.0]:
            ix = {k(r): r for r in R if r["task"] == t and r["kind"] == kind and r["k"] == kk and r["rho"] == rho}
            print(f"{kind}-{kk:<2} {rho:<4}| " + " | ".join(f"{c}: fg {ix[c]['fg_run']:5.1f} p95 {ix[c]['lat_p95']:5.0f} stale {ix[c]['stale']:4.1f} pre {ix[c]['preempt']:.2f}" for c in ["nothink", "prog1", "prog1:polite=0", "prog1:polite=1"]))
    print(f"### {t}: admission threshold for foreground thinking (think only while fewer than m foreground runs are active): acc / mean time to answer / p95")
    for kind, kk in (("stat", 3), ("stat", 9), ("shuf", 12)):
        for rho in [0.5, 1.0, 1.5, 2.5, 4.0]:
            ix = {k(r): r for r in R if r["task"] == t and r["kind"] == kind and r["k"] == kk and r["rho"] == rho}
            print(f"{kind}-{kk:<2} {rho:<4}| " + " | ".join(f"m={m}: A {ix[f'adapt:think_max={m}']['acc']:4.1f} {ix[f'adapt:think_max={m}']['lat_mean']:4.0f} {ix[f'adapt:think_max={m}']['lat_p95']:4.0f} H {ix[f'hybrid1:think_max={m}']['acc']:4.1f} {ix[f'hybrid1:think_max={m}']['lat_mean']:4.0f} {ix[f'hybrid1:think_max={m}']['lat_p95']:4.0f}" for m in [1, 2, 4, 8]) + f" | m=12: A {ix['adapt']['acc']:4.1f} {ix['adapt']['lat_mean']:4.0f} {ix['adapt']['lat_p95']:4.0f} H {ix['hybrid1']['acc']:4.1f} {ix['hybrid1']['lat_mean']:4.0f} {ix['hybrid1']['lat_p95']:4.0f}")
