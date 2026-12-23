# Error-bounded margin cache with ONE online-calibrated global threshold (no per-entry learning, no tuned constant).
# The margin m = s1 - s2 (nearest minus second-nearest cache entry) is comparable across entries, so all verified
# requests are pooled: g* = smallest margin such that the pooled verified requests with margin >= g* have a 95%
# Wilson upper error bound <= delta. Verified = every miss (the model is called anyway) + a share eps of would-be
# hits that are sent to the model on purpose (exploration, keeps the calibration alive).
# Simulated on the canonical cache lists (knn/main.go); learning uses the ORIGINAL labels.
# python3 -I margin_online.py <stream> [floor]
import sys, os, json, math, random, bisect
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lib import *
name = sys.argv[1] if len(sys.argv) > 1 else "lmarena"
floor = float(sys.argv[2]) if len(sys.argv) > 2 else 0.0
knn = load_knn(name); n = len(knn); cls = [k["c"] for k in knn]; half = n // 2
mc = cls
if os.path.exists(f"{name}.merged.json"):
    M = json.load(open(f"{name}.merged.json")); key = "bag" if name == "search" and "bag" in M else "norm"
    mc = [M[key][str(c)] for c in cls]
def wilson_up(neg, tot, z=1.96):
    if tot == 0: return 1.0
    p = neg / tot
    return (p + z * z / (2 * tot) + z * math.sqrt(p * (1 - p) / tot + z * z / (4 * tot * tot))) / (1 + z * z / tot)
def calibrate(obs, delta, minobs=50):
    o = sorted(obs, reverse=True); best = 9.0; neg = 0
    for k, (m, y) in enumerate(o):
        neg += (not y)
        if k + 1 < len(o) and o[k + 1][0] == m: continue
        if k + 1 >= minobs and wilson_up(neg, k + 1) <= delta: best = m
    return best
print(f"=== {name} n={n} floor={floor} (corrected labels = {'none' if mc is cls else key})")
print("  delta  eps  window | whole stream: hit %  err %  err corrected % | second half: hit %  err %  err corrected % | LLM calls % | final g*")
for delta in (0.002, 0.005, 0.01, 0.02, 0.05):
    for eps, window in ((0.02, 4000), (0.05, 4000), (0.02, 0)):
        rng = random.Random(1); obs = []; g = 9.0; last = 0
        a = [0] * 6; calls = 0
        for k in knn:
            can = k["can"]; i = k["i"]
            if len(can) < 2:
                calls += 1; continue
            j1, s1 = can[0]; m = round(s1 - can[1][1], 3); y = cls[j1] == cls[i]
            want = m >= g and s1 >= floor
            if want and rng.random() >= eps:
                a[0] += 1; a[1] += (not y); a[2] += mc[j1] != mc[i]
                if i >= half: a[3] += 1; a[4] += (not y); a[5] += mc[j1] != mc[i]
            else:
                calls += 1
                if s1 >= floor: obs.append((m, y))
                if len(obs) - last >= 200:
                    g = calibrate(obs[-window:] if window else obs, delta); last = len(obs)
        N2 = n - half
        print(f"  {delta:5.3f} {eps:4.2f} {window:6d} | {100*a[0]/n:5.1f} {100*a[1]/n:5.2f} {100*a[2]/n:5.2f} | {100*a[3]/N2:5.1f} {100*a[4]/N2:5.2f} {100*a[5]/N2:5.2f} | {100*calls/n:5.1f} | {g:.3f}")
