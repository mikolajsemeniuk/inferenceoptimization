# How much of the recorded cache "error" on LmArena is label noise (twin classes = same prompt, different class id)?
# Re-scores the recorded per-request steps of the static-threshold and vCache simulations with merged labels.
# python3 -I noise_impact.py
import sys, os, json, glob, collections, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lib import *
OUT = "../../../output/"
name = "lmarena"
meta = load_meta(name, ["ID_Set"]); cls = [m["ID_Set"] for m in meta]; n = len(cls)
M = json.load(open(f"{name}.merged.json"))
m0 = [M["norm"][str(c)] for c in cls]; m2 = [M["norm_or_knn"][str(c)] for c in cls]
twin0 = collections.Counter(m0); csz = collections.Counter(cls)
is_twin = [twin0[m0[i]] != csz[cls[i]] for i in range(n)]   # class was merged with another one
print(f"{name}: n={n}; requests in twin classes (normalised-string merge): {sum(is_twin)} ({100*sum(is_twin)/n:.1f}%)")

def score(path):
    hits = wrong = w0 = w2 = 0; h_t = h_n = 0; wsim = []
    for l in open(path):
        s = json.loads(l)
        if s["hit"]:
            i, j = s["index"], s["neighbor"]
            hits += 1
            if is_twin[i]: h_t += 1
            else: h_n += 1
            if cls[i] != cls[j]:
                wrong += 1
                w0 += m0[i] != m0[j]; w2 += m2[i] != m2[j]
    return hits, wrong, w0, w2, h_t, h_n

nt, nn_ = sum(is_twin), n - sum(is_twin)
print("\npolicy            | hit %  | error % recorded | error % after merging identical prompts | after merging + near-identical (cos>=0.97 x3) | share of recorded errors that are label noise | hit % in twin classes / other classes")
for pol, pat, key in [("static", "semanticcache/lmarena/steps_threshold_*.jsonl", "t"), ("vcache", "vcache/lmarena/steps_delta_*.jsonl", "d")]:
    for p in sorted(glob.glob(OUT + pat)):
        v = p.rsplit("_", 1)[1][:-6]
        hits, wrong, w0, w2, h_t, h_n = score(p)
        print(f"{pol:6s} {v:>6s}     | {100*hits/n:5.1f}  | {100*wrong/n:5.2f} (n={wrong:4d})   | {100*w0/n:5.2f}                                   | {100*w2/n:5.2f}                                         | {100*(wrong-w0)/max(1,wrong):4.0f}% / {100*(wrong-w2)/max(1,wrong):4.0f}%                                   | {100*h_t/nt:5.1f} / {100*h_n/nn_:5.1f}")
