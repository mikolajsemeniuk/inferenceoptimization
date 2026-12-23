import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
R = [json.loads(l) for l in open(os.path.join(HERE, "res_variants.jsonl"))]
def k(r): return r["pol"] + ("" if not r.get("kw") else ":" + ",".join(f"{a}={b}" for a, b in sorted(r["kw"].items())))
cols = ["think", "early", "adapt", "nothink", "prog0", "prog1", "short:start=250", "short", "short:start=1000", "short:start=2000", "progshort:start=250", "progshort", "progshort:start=1000", "progshort:start=2000", "vote3", "vote5", "vote5:b0=0,bhit=2000", "vote5:prio=pop"]
for t in ("gsmsym", "mmlupro"):
    print(f"\n### {t}: acc / mean time to answer s / tokens per request")
    print("stream  rho | " + " | ".join(f"{c[:16]:^16}" for c in cols))
    for kind, ks in (("stat", [1, 3, 9]), ("shuf", [12])):
        for kk in ks:
            for rho in [0.5, 1.0, 1.5, 2.5]:
                ix = {k(r): r for r in R if r["task"] == t and r["kind"] == kind and r["k"] == kk and r["rho"] == rho}
                print(f"{kind}-{kk:<2} {rho:<4}| " + " | ".join(f"{ix[c]['acc']:4.1f} {ix[c]['lat_mean']:5.1f} {ix[c]['tok']:5.0f}" for c in cols))
