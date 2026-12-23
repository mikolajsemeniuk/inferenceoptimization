"""Static (no queue) curves: accuracy and tokens of an entry deepened under budget B, by answer rule. Bootstrap over problems."""
import random, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lib import *
def m(x): return sum(x) / len(x) if x else float("nan")
def boot(V, f, n=1000, seed=0):
    """f(list of variants) -> number; resample problems"""
    by = {}
    for v in V.values(): by.setdefault(v["problem"], []).append(v)
    ps = sorted(by); rnd = random.Random(seed); xs = []
    for _ in range(n):
        s = [w for p in (rnd.choice(ps) for _ in ps) for w in by[p]]
        xs.append(f(s))
    xs.sort(); return xs[int(0.025 * n)], xs[int(0.975 * n)]
for task in ["gsmsym", "mmlupro"]:
    V = load(task); vs = list(V.values())
    print(f"===== {task} n={len(vs)} variants, {len(set(v['problem'] for v in vs))} problems")
    nt = lambda S: 100 * m([v["nt0"][0]["score"] for v in S])
    th = lambda S: 100 * m([fg_think(v)[2] for v in S])
    th16 = lambda S: 100 * m([fg_think(v, cap=16384)[2] for v in S])
    ee = lambda S: 100 * m([fg_early(v)[2] for v in S])
    print("no-think         acc %.1f CI %s tokens %.0f" % (nt(vs), "[%.1f, %.1f]" % boot(V, nt), m([v["nt0"][0]["g"] for v in vs])))
    print("think 8k+forced  acc %.1f CI %s tokens %.0f" % (th(vs), "[%.1f, %.1f]" % boot(V, th), m([fg_think(v)[0] for v in vs])))
    print("think 16k (cont) acc %.1f CI %s tokens %.0f" % (th16(vs), "[%.1f, %.1f]" % boot(V, th16), m([fg_think(v, cap=16384)[0] for v in vs])))
    print("early exit (c)   acc %.1f CI %s tokens %.0f" % (ee(vs), "[%.1f, %.1f]" % boot(V, ee), m([fg_early(v)[0] for v in vs])))
    d = lambda S: 100 * (m([fg_early(v)[2] for v in S]) - m([fg_think(v)[2] for v in S])); print("  early - think: %.1f CI [%.1f, %.1f]" % ((d(vs),) + boot(V, d)))
    d = lambda S: 100 * (m([fg_think(v)[2] for v in S]) - m([v["nt0"][0]["score"] for v in S])); print("  think - nothink: %.1f CI [%.1f, %.1f]" % ((d(vs),) + boot(V, d)))
    print("deepening of a no-think entry: accuracy of the entry after the budget is spent / mean bg tokens / share converged-or-finished")
    print("budget   | " + " | ".join(f"zero={z:d} {r:<6}" for z in (1, 0) for r in ("hold", "latest", "plur")))
    for cap in CUTS + [8192, 16384]:
        row = f"{cap:>8} | "
        for z in (1, 0):
            for r in ("hold", "latest", "plur"):
                acc = []; tok = []; dn = []
                for v in vs:
                    ev = timeline(v, zero=bool(z), rule=r, cap=cap)
                    if ev: acc.append(ev[-1][3]); tok.append(ev[-1][1]); dn.append(ev[-1][4])
                    else: acc.append(v["nt0"][0]["score"]); tok.append(0); dn.append(0)
                row += f"{100*m(acc):5.1f} {m(tok):5.0f} {100*m(dn):3.0f}% | "
        print(row)
    # split-half check of the rule choice at each budget: choose best (zero, rule) on half A of problems, report on half B
    ps = sorted(set(v["problem"] for v in vs)); rnd = random.Random(1); gains = {c: [] for c in CUTS + [8192]}
    for rep in range(200):
        rnd.shuffle(ps); A = set(ps[:len(ps) // 2])
        for cap in CUTS + [8192]:
            best = None
            for z in (1, 0):
                for r in ("hold", "latest", "plur"):
                    a = m([(timeline(v, bool(z), r, cap) or [(0, 0, 0, v["nt0"][0]["score"])])[-1][3] for v in vs if v["problem"] in A])
                    if best is None or a > best[0]: best = (a, z, r)
            _, z, r = best
            b = m([(timeline(v, bool(z), r, cap) or [(0, 0, 0, v["nt0"][0]["score"])])[-1][3] for v in vs if v["problem"] not in A])
            b0 = m([(timeline(v, True, "plur", cap) or [(0, 0, 0, v["nt0"][0]["score"])])[-1][3] for v in vs if v["problem"] not in A])
            gains[cap].append(100 * (b - b0))
    print("split-half: tuned rule minus fixed (zero=1, plur) on held-out problems, mean over 200 splits:", {c: round(m(g), 2) for c, g in gains.items()})
    # CI for the fixed rule vs think
    for cap in CUTS + [8192, 16384]:
        f = lambda S, cap=cap: 100 * m([(timeline(v, True, "plur", cap) or [(0, 0, 0, v["nt0"][0]["score"])])[-1][3] for v in S])
        g = lambda S, cap=cap: f(S) - 100 * m([fg_think(v)[2] for v in S])
        h = lambda S, cap=cap: f(S) - 100 * m([v["nt0"][0]["score"] for v in S])
        print(f"  zero=1 plur budget {cap}: acc {f(vs):.1f}  minus think8k {g(vs):+.1f} CI [%.1f, %.1f]   minus nothink {h(vs):+.1f} CI [%.1f, %.1f]" % (boot(V, g) + boot(V, h)))
