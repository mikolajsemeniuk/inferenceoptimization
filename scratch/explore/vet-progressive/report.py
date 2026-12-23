"""Print the tables of findings.md from res_*.jsonl."""
import json, os, sys, collections
HERE = os.path.dirname(os.path.abspath(__file__))
def rows(name):
    p = os.path.join(HERE, f"res_{name}.jsonl")
    return [json.loads(l) for l in open(p)] if os.path.exists(p) else []
def key(r): return json.dumps(r.get("kw", {}), sort_keys=True)
def table(R, task, kind, ks, rhos, pols, title):
    print(f"\n### {title} ({task})")
    print("k rho | " + " | ".join(f"{p:^31}" for p in pols)); print("      | " + " | ".join("acc   lat   p95   tok stale shal" for p in pols))
    ix = {(r["task"], r["kind"], r["k"], r["rho"], r["pol"]): r for r in R if not r.get("kw")}
    for k in ks:
        for rho in rhos:
            line = f"{k:>2} {rho:<4}| "
            for p in pols:
                r = ix.get((task, kind, k, rho, p))
                line += (f"{r['acc']:4.1f} {r['lat_mean']:5.0f} {r['lat_p95']:5.0f} {r['tok']:5.0f} {r['stale']:4.0f} {r['shallow']:4.0f}  | " if r else " " * 33 + "| ")
            print(line)
if __name__ == "__main__":
    which = sys.argv[1:] or ["main", "shuf", "prio", "budget", "tau"]
    pols = ["think", "early", "adapt", "nothink", "prog0", "prog1", "progfull"]
    if "main" in which:
        R = rows("main")
        for t in ("gsmsym", "mmlupro"): table(R, t, "stat", [1, 2, 3, 5, 9, 12], [0.25, 0.5, 0.75, 1.0, 1.5, 2.5, 4.0], pols, "stationary stream, repeats after exp(600 s); acc %, mean and p95 time to answer s, tokens per request, stale %, shallow %")
        print("\nseed sd of accuracy (20 seeds), mmlupro k=3 rho=1:", {r["pol"]: r["acc_sd"] for r in R if r["task"] == "mmlupro" and r["k"] == 3 and r["rho"] == 1.0})
        print("GPU-seconds per request, mmlupro:"); 
        for k in (3, 9):
            for rho in (0.5, 1.0, 2.5): print(f"  k={k} rho={rho}: " + "  ".join(f"{r['pol']} {r['gpu_s']:.2f}" for r in R if r["task"] == "mmlupro" and r["k"] == k and r["rho"] == rho))
        print("foreground run time of a miss (s), mmlupro k=3:")
        for rho in (0.25, 1.0, 2.5): print(f"  rho={rho}: " + "  ".join(f"{r['pol']} {r['fg_run']:.1f}" for r in R if r["task"] == "mmlupro" and r["k"] == 3 and r["rho"] == rho))
    if "shuf" in which:
        R = rows("shuf")
        for t in ("gsmsym", "mmlupro"): table(R, t, "shuf", [1, 3, 9, 12], [0.25, 0.75, 1.5, 4.0], pols, "shuffled stream (recorded-study style); same columns")
    if "prio" in which:
        R = rows("prio"); pr = ["fifo", "lifo", "pop", "short", "long", "flip", "popflip", "oracle"]
        for t in ("gsmsym", "mmlupro"):
            print(f"\n### priority rules ({t}): accuracy % (sd over seeds of fifo in brackets); stale % for fifo")
            print("stream      rho  variant | " + " ".join(f"{p:>7}" for p in pr) + " | early  adapt nothink | stale(fifo) tok(fifo) tok(flip)")
            for kind, k in (("stat", 3), ("stat", 9), ("zipf", 4)):
                for rho in (0.75, 1.5, 2.5, 4.0, 6.0):
                    for zn in ("prog0", "prog1"):
                        ix = {r["kw"].get("prio"): r for r in R if r["task"] == t and r["kind"] == kind and r["k"] == k and r["rho"] == rho and r["pol"] == zn}
                        b = {r["pol"]: r for r in R if r["task"] == t and r["kind"] == kind and r["k"] == k and r["rho"] == rho and not r.get("kw")}
                        if not ix: continue
                        print(f"{kind}-{k:<2}     {rho:<4} {zn:7} | " + " ".join(f"{ix[p]['acc']:7.1f}" for p in pr) + f" | {b['early']['acc']:5.1f} {b['adapt']['acc']:5.1f} {b['nothink']['acc']:5.1f}   | {ix['fifo']['stale']:5.1f} [{ix['fifo']['acc_sd']:.1f}] {ix['fifo']['tok']:6.0f} {ix['flip']['tok']:6.0f}")
    if "budget" in which:
        R = rows("budget")
        for t in ("gsmsym", "mmlupro"):
            for zn in ("prog0", "prog1"):
                print(f"\n### idle budget per entry ({t}, {zn}): acc / mean time to answer s / tokens per request / stale %")
                caps = [250, 500, 1000, 2000, 4000, 8192, 16384]
                print("k rho | " + " | ".join(f"{c:^21}" for c in caps))
                for k in (3, 9):
                    for rho in (0.5, 1.5, 4.0):
                        ix = {r["kw"]["cap"]: r for r in R if r["task"] == t and r["pol"] == zn and r["k"] == k and r["rho"] == rho and list(r["kw"]) == ["cap"]}
                        print(f"{k} {rho:<4}| " + " | ".join(f"{ix[c]['acc']:4.1f} {ix[c]['lat_mean']:5.1f} {ix[c]['tok']:5.0f} {ix[c]['stale']:4.1f}" for c in caps))
                print(f"### slots open to background work ({t}, {zn}): acc / mean time to answer / p95 / foreground run s / stale %")
                bms = [1, 2, 3, 4, 6, 8, 12]
                print("k rho | " + " | ".join(f"{c:^27}" for c in bms))
                for k in (3, 9):
                    for rho in (0.5, 1.5, 4.0):
                        ix = {r["kw"]["bgmax"]: r for r in R if r["task"] == t and r["pol"] == zn and r["k"] == k and r["rho"] == rho and list(r["kw"]) == ["bgmax"]}
                        print(f"{k} {rho:<4}| " + " | ".join(f"{ix[c]['acc']:4.1f} {ix[c]['lat_mean']:5.1f} {ix[c]['lat_p95']:5.0f} {ix[c]['fg_run']:5.1f} {ix[c]['stale']:4.1f}" for c in bms))
                print(f"### free slots kept in reserve ({t}, {zn}): acc / mean time to answer / p95 / stale %")
                for k in (3, 9):
                    for rho in (0.5, 1.5, 4.0):
                        ix = {r["kw"]["reserve"]: r for r in R if r["task"] == t and r["pol"] == zn and r["k"] == k and r["rho"] == rho and list(r["kw"]) == ["reserve"]}
                        print(f"{k} {rho:<4}| " + " | ".join(f"res={c}: {ix[c]['acc']:4.1f} {ix[c]['lat_mean']:5.1f} {ix[c]['lat_p95']:5.0f} {ix[c]['stale']:4.1f}" for c in (1, 2, 4)))
                print(f"### allowance: b0 thinking tokens before any repeat, +bhit per repeat ({t}, {zn}): acc / tokens per request / stale %")
                for k in (3, 9):
                    for rho in (0.5, 1.5, 4.0):
                        for b0 in (0, 250, 500, 1000):
                            ix = {r["kw"]["bhit"]: r for r in R if r["task"] == t and r["pol"] == zn and r["k"] == k and r["rho"] == rho and r["kw"].get("b0") == b0}
                            print(f"{k} {rho:<4} b0={b0:<5}| " + " | ".join(f"bhit={c}: {ix[c]['acc']:4.1f} {ix[c]['tok']:5.0f} {ix[c]['stale']:4.1f}" for c in (250, 500, 1000, 4000, "inf")))
    if "tau" in which:
        R = rows("tau")
        for t in ("gsmsym", "mmlupro"):
            print(f"\n### gap between repeats ({t}): acc / mean time to answer / stale % ")
            ps = ["think", "early", "adapt", "nothink", "prog0", "prog1"]
            print("k rho  tau  | " + " | ".join(f"{p:^17}" for p in ps))
            for k in (3, 9):
                for rho in (0.5, 1.5, 4.0):
                    for tau in (10, 30, 120, 600, 3600):
                        ix = {r["pol"]: r for r in R if r["task"] == t and r["k"] == k and r["rho"] == rho and r["tau"] == tau}
                        print(f"{k} {rho:<4} {tau:<5}| " + " | ".join(f"{ix[p]['acc']:4.1f} {ix[p]['lat_mean']:6.1f} {ix[p]['stale']:4.1f}" for p in ps))
