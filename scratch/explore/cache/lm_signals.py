# Which cheap signals predict that the nearest cache entry is a true hit, beyond similarity?
# Cache = "canonical" vCache cache (entries whose nearest entry had another class); see knn/main.go.
# Signals: s1 (similarity), gap to the 2nd nearest entry, gap to the nearest entry of ANOTHER class than e1
# (a ratio test: the cache knows which entries were verified as different), prompt length, token overlap, numbers.
# python3 -I lm_signals.py <stream> [orig|norm]     (norm = evaluate with identical-prompt classes merged)
import sys, os, json, statistics as st, math, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script folder
from lib import *
name = sys.argv[1] if len(sys.argv) > 1 else "lmarena"
lab = sys.argv[2] if len(sys.argv) > 2 else "orig"
meta = load_meta(name, ["prompt", "plen"])
knn = load_knn(name)
n = len(knn)
cls = [k["c"] for k in knn]
ev = cls
if lab != "orig":
    M = json.load(open(f"{name}.merged.json"))[lab]; ev = [M[str(c)] for c in cls]
rows = []
for k in knn:
    can = k["can"]
    if not can:
        continue
    i = k["i"]; j1, s1 = can[0]
    s2 = can[1][1] if len(can) > 1 else 0.0
    sd = next((s for j, s in can[1:] if cls[j] != cls[j1]), can[-1][1] if len(can) > 1 else 0.0)
    a, b = meta[i]["prompt"], meta[j1]["prompt"]
    sa, sb = set(tokens(a)), set(tokens(b))
    rows.append((i, ev[j1] == ev[i], s1, s1 - s2, s1 - sd, meta[i]["plen"], len(sa & sb) / max(1, len(sa | sb)), numbers(a) == numbers(b), bool(numbers(a) or numbers(b))))
I, Y, S1, GAP, GAPD, PLEN, JAC, NUMEQ, HASNUM = range(9)
print(f"=== {name} (labels for evaluation: {lab}): requests n={n}, with a cache neighbour {len(rows)}, canonical cache entries {sum(k['add'] for k in knn)}; classes {len(set(ev))}")
half = n // 2; N = n - half
tr = [r for r in rows if r[I] < half]; te = [r for r in rows if r[I] >= half]
print(f"  second half n={len(te)}: nearest entry reusable {100*sum(r[Y] for r in te)/len(te):.1f}%")
for labv in (True, False):
    v = sorted(r[S1] for r in te if r[Y] == labv)
    print("    similarity deciles,", "reusable    " if labv else "non-reusable", f"n={len(v)}:", " ".join(f"{v[int(q*len(v)/10)]:.3f}" for q in range(1, 10)))
y = [r[Y] for r in te]
print("  AUC for 'nearest entry is reusable' (second half): " + ", ".join(f"{nm} {auc([r[c] for r in te], y):.3f}" for nm, c in [("s1", S1), ("gap(2nd)", GAP), ("gap(other class)", GAPD), ("prompt chars", PLEN), ("token Jaccard", JAC)]))
def table(col, cuts, labels, title):
    print(f"  P(reusable | similarity bin, {title}) second half:")
    bins = [(0.0, 0.7), (0.7, 0.8), (0.8, 0.85), (0.85, 0.9), (0.9, 0.93), (0.93, 0.96), (0.96, 0.98), (0.98, 1.01)]
    print("     sim bin     " + "".join(f"{l:>22s}" for l in labels))
    for lo, hi in bins:
        line = f"     {lo:.2f}-{hi:.2f}  "
        sub = [r for r in te if lo <= r[S1] < hi]
        for c in range(len(cuts) + 1):
            s = [r[Y] for r in sub if (c == 0 or r[col] >= cuts[c - 1]) and (c == len(cuts) or r[col] < cuts[c])]
            line += f"{100*sum(s)/len(s):13.1f}% n={len(s):<5d}" if s else " " * 22
        print(line)
table(GAPD, [0.02, 0.05, 0.10], ["gap<.02", ".02-.05", ".05-.10", ">=.10"], "gap to nearest other-class entry")
table(PLEN, [60, 150, 400], ["chars<60", "60-150", "150-400", ">=400"], "prompt length")
table(NUMEQ, [1], ["numbers differ", "numbers equal"], "number multiset equality")
print("  hit rate at an error budget (wrong hits / requests); threshold tuned on first half, applied to second half [95% binomial CI of hit rate]:")
def run(label, score, budgets=(0.002, 0.005, 0.01, 0.02)):
    out = []
    str_ = [score(r) for r in tr]; ste = [score(r) for r in te]
    for b in budgets:
        t, _, _ = best_threshold(str_, [r[Y] for r in tr], b, total=half)
        h, w = apply_threshold(ste, y, t)
        p = h / N; se = 1.96 * math.sqrt(p * (1 - p) / N)
        out.append(f"{100*b:.1f}%: hit {100*p:5.1f} [{100*(p-se):.1f},{100*(p+se):.1f}] err {100*w/N:.2f}")
    print(f"    {label:36s} " + " | ".join(out))
run("similarity s1", lambda r: r[S1])
run("gap to 2nd entry", lambda r: r[GAP])
run("gap to nearest other-class entry", lambda r: r[GAPD])
for w in (0.5, 1.0, 2.0):
    run(f"s1 + {w}*gap(other class)", lambda r, w=w: r[S1] + w * r[GAPD])
run("s1 + 0.1*token Jaccard", lambda r: r[S1] + 0.1 * r[JAC])
run("s1 - 0.1 if numbers differ", lambda r: r[S1] - (0 if r[NUMEQ] else 0.1))
print("  oracle ceiling (every reusable neighbour served): %.1f%%" % (100 * sum(y) / N))
