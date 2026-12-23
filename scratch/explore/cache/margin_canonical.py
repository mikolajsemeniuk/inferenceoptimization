# Margin rule on the canonical cache (python cross-check of margin/main.go) and same-footing comparison with the
# recorded vCache / static runs: whole stream and second half, original labels and identical-prompt-merged labels.
# python3 -I margin_canonical.py <stream>
import sys, os, json, math, glob
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lib import *
name = sys.argv[1] if len(sys.argv) > 1 else "lmarena"
knn = load_knn(name); n = len(knn); cls = [k["c"] for k in knn]; half = n // 2
mp = f"{name}.merged.json"
mc = cls
if os.path.exists(mp):
    M = json.load(open(mp)); M = M["bag" if name == "search" else "norm"]; mc = [M[str(c)] for c in cls]  # corrected labels: identical normalised prompt (lmarena) / identical stemmed bag of words (search)
def line(lab, H, W, WM, H2, W2, WM2):
    print(f"  {lab:34s} | whole stream: hit {100*H/n:5.1f}%  err {100*W/n:5.2f}%  err(corrected) {100*WM/n:5.2f}% | second half: hit {100*H2/(n-half):5.1f}%  err {100*W2/(n-half):5.2f}%  err(corrected) {100*WM2/(n-half):5.2f}%")
print(f"=== {name} n={n}")
OUT = "../../../output/"
for pol, pat in [("static t=", f"semanticcache/{name}/steps_threshold_*.jsonl"), ("vCache delta=", f"vcache/{name}/steps_delta_*.jsonl")]:
    for p in sorted(glob.glob(OUT + pat)):
        v = p.rsplit("_", 1)[1][:-6]
        a = [0] * 6
        for l in open(p):
            s = json.loads(l)
            if s["hit"]:
                i, j = s["index"], s["neighbor"]; w = cls[i] != cls[j]; wm = mc[i] != mc[j]
                a[0] += 1; a[1] += w; a[2] += wm
                if i >= half: a[3] += 1; a[4] += w; a[5] += wm
        line(pol + v, *a)
for mode in ("second", "other-class"):
    for g in (0.02, 0.05, 0.08, 0.10, 0.15, 0.20):
        a = [0] * 6
        for k in knn:
            can = k["can"]
            if len(can) < 2: continue
            i = k["i"]; j1, s1 = can[0]
            if mode == "second": s2 = can[1][1]
            else: s2 = next((s for j, s in can[1:] if cls[j] != cls[j1]), can[-1][1])
            if s1 - s2 >= g:
                w = cls[i] != cls[j1]; wm = mc[i] != mc[j1]
                a[0] += 1; a[1] += w; a[2] += wm
                if i >= half: a[3] += 1; a[4] += w; a[5] += wm
        line(f"margin({mode}) g={g}", *a)
print("  margin(second) with a similarity floor (kills the cold-cache false hits of the first requests):")
for f in (0.7, 0.8, 0.85):
    for g in (0.03, 0.05, 0.08, 0.10, 0.15):
        a = [0] * 6
        for k in knn:
            can = k["can"]
            if len(can) < 2: continue
            i = k["i"]; j1, s1 = can[0]
            if s1 >= f and s1 - can[1][1] >= g:
                w = cls[i] != cls[j1]; wm = mc[i] != mc[j1]
                a[0] += 1; a[1] += w; a[2] += wm
                if i >= half: a[3] += 1; a[4] += w; a[5] += wm
        line(f"margin g={g} floor={f}", *a)
# where do the margin errors come from in time?
dec = [[0, 0] for _ in range(10)]
for k in knn:
    can = k["can"]
    if len(can) < 2: continue
    i = k["i"]; j1, s1 = can[0]
    if s1 - can[1][1] >= 0.10:
        d = dec[i * 10 // n]; d[0] += 1; d[1] += cls[i] != cls[j1]
print("  margin g=0.10 without floor, by stream decile (hit % / error % of requests in the decile): " + "  ".join(f"{100*h/(n/10):.0f}/{100*w/(n/10):.2f}" for h, w in dec))
