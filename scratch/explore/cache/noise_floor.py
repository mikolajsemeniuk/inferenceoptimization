# (1) Exact-repeat disagreement floor: how often does an exact repeat of an earlier prompt carry another class id?
# (2) Where (in similarity) are the wrong hits of vCache vs a static threshold, with and without label correction?
# (3) Search stream: lexical lower bound on label noise among wrong hits (same words, different id_set).
# python3 -I noise_floor.py
import sys, os, json, re, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lib import *
def norm(s):
    s = s.lower().replace("&gt;", " ")
    return " ".join(re.sub(r"[^a-z0-9\u00c0-\uffff]+", " ", s).split())
STOP = set("a an the of to in on at for and or is are do does can you i my me your with by from near how what s".split())
def stem(w):
    for suf in ("ies", "es", "s", "ing", "ed"):
        if len(w) > len(suf) + 2 and w.endswith(suf):
            return w[:-len(suf)]
    return w
def bag(s):
    return tuple(sorted(stem(w) for w in norm(s).split() if w not in STOP))

print("--- 1. exact-repeat floor")
for name, key in [("lmarena", "ID_Set"), ("search", "id_set")]:
    meta = load_meta(name, ["prompt", key]); first = {}; rep = dis = 0
    for m in meta:
        t = norm(m["prompt"])
        if t in first:
            rep += 1; dis += first[t] != m[key]
        else:
            first[t] = m[key]
    print(f"  {name}: requests repeating an earlier normalised prompt exactly: {rep} of {len(meta)} ({100*rep/len(meta):.1f}%); of these labelled with a DIFFERENT class than the first occurrence: {dis} ({100*dis/max(1,rep):.1f}%)")

print("\n--- 2. similarity of wrong hits (LmArena, recorded runs)")
meta = load_meta("lmarena", ["ID_Set"]); cls = [m["ID_Set"] for m in meta]; n = len(cls)
M = json.load(open("lmarena.merged.json"))["norm"]; mc = [M[str(c)] for c in cls]
OUT = "../../../output/"
for lab, p in [("vCache delta 0.05", "vcache/lmarena/steps_delta_0.050.jsonl"), ("vCache delta 0.10", "vcache/lmarena/steps_delta_0.100.jsonl"),
               ("static 0.95", "semanticcache/lmarena/steps_threshold_0.95.jsonl"), ("static 0.90", "semanticcache/lmarena/steps_threshold_0.90.jsonl")]:
    hs, ws, wm = [], [], []
    for l in open(OUT + p):
        s = json.loads(l)
        if s["hit"]:
            hs.append(s["similarity"])
            if not s["reusable"]:
                ws.append(s["similarity"])
                if mc[s["index"]] != mc[s["neighbor"]]: wm.append(s["similarity"])
    f = lambda v, t: 100 * sum(x < t for x in v) / max(1, len(v))
    print(f"  {lab:18s} hits {len(hs)} ({100*len(hs)/n:.1f}%): below 0.80: {f(hs,.8):.1f}%, below 0.90: {f(hs,.9):.1f}% | recorded wrong {len(ws)}: below 0.80 {f(ws,.8):.0f}%, 0.80-0.95 {f(ws,.95)-f(ws,.8):.0f}%, >=0.95 {100-f(ws,.95):.0f}% | wrong after identical-prompt merge {len(wm)}: below 0.80 {f(wm,.8):.0f}%, 0.80-0.95 {f(wm,.95)-f(wm,.8):.0f}%, >=0.95 {100-f(wm,.95):.0f}%")
    if lab.startswith("vCache"):
        # precision of vCache hits by similarity band (corrected labels)
        bands = [(0, .7), (.7, .8), (.8, .9), (.9, .95), (.95, 1.01)]
        line = "      vCache hits by similarity band (share of hits / corrected precision): "
        for lo, hi in bands:
            h = sum(lo <= x < hi for x in hs); w = sum(lo <= x < hi for x in wm)
            line += f"[{lo:.2f}-{hi:.2f}) {100*h/len(hs):.1f}% / {100*(1-w/max(1,h)):.2f}%  "
        print(line)

print("\n--- 3. Search: wrong hits of static thresholds that have the same stemmed bag of content words (lower bound on label noise)")
meta = load_meta("search", ["prompt", "id_set", "cluster_id"]); n = len(meta)
bags = [bag(m["prompt"]) for m in meta]; nrm = [norm(m["prompt"]) for m in meta]
for thr in ("0.90", "0.95", "0.97", "0.99"):
    hits = wrong = same_bag = same_norm = same_cluster = 0
    for l in open(OUT + f"semanticcache/search/steps_threshold_{thr}.jsonl"):
        s = json.loads(l)
        if s["hit"]:
            hits += 1
            if not s["reusable"]:
                i, j = s["index"], s["neighbor"]; wrong += 1
                same_bag += bags[i] == bags[j]; same_norm += nrm[i] == nrm[j]; same_cluster += meta[i]["cluster_id"] == meta[j]["cluster_id"]
    print(f"  static {thr}: hit {100*hits/n:.1f}%, recorded error {100*wrong/n:.2f}% (n={wrong}); wrong hits with identical normalised string {same_norm} ({100*same_norm/wrong:.1f}%), identical stemmed bag of words {same_bag} ({100*same_bag/wrong:.1f}%), same cluster_id {100*same_cluster/wrong:.1f}%; error after removing same-bag pairs {100*(wrong-same_bag)/n:.2f}%")
for d in ("0.050", "0.100"):
    hits = wrong = same_bag = 0; ws = []
    for l in open(OUT + f"vcache/search/steps_delta_{d}.jsonl"):
        s = json.loads(l)
        if s["hit"]:
            hits += 1
            if not s["reusable"]:
                wrong += 1; same_bag += bags[s["index"]] == bags[s["neighbor"]]; ws.append(s["similarity"])
    print(f"  vCache {d}: hit {100*hits/n:.1f}%, recorded error {100*wrong/n:.2f}% (n={wrong}); same stemmed bag {same_bag} ({100*same_bag/wrong:.1f}%); wrong hits below sim 0.90: {100*sum(x<.9 for x in ws)/wrong:.0f}%; error after removing same-bag pairs {100*(wrong-same_bag)/n:.2f}%")
