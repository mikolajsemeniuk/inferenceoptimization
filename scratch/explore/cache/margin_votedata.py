# Margin vs similarity on the project's own near-miss data (GSM-Symbolic: 200 classes x 3 phrasings, near miss =
# same template with other numbers; MMLU-Pro: 120 x 4, no near misses). bge-m3 embeddings from output/votedata.
# For every query variant two situations are scored with a cache holding ONE random phrasing of every class:
#   known : the query's class is in the cache (through another phrasing)  -> serving the nearest entry is right
#           iff the nearest entry is of the query's class
#   novel : the query's class is NOT in the cache                          -> any hit is wrong
# A good hit signal ranks "known and nearest is right" above everything else.
# python3 -I margin_votedata.py
import sys, os, json, random, math, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lib import *
R = "../../../output/votedata/"
for task in ("gsmsym", "mmlupro"):
    V = {}
    for l in open(R + task + "/variants.jsonl"):
        v = json.loads(l); V[v["id"]] = v
    E = {}
    for l in open(R + task + "/embeddings.jsonl"):
        e = json.loads(l); x = e["vec"]; nrm = math.sqrt(sum(a * a for a in x)); E[e["id"]] = [a / nrm for a in x]
    ids = sorted(V); byc = collections.defaultdict(list)
    for i in ids: byc[V[i]["class"]].append(i)
    rng = random.Random(1)
    S, G, B, Y, KIND = [], [], [], [], []
    for rep in range(3):
        for q in ids:
            c = V[q]["class"]
            cache = {}
            for cc, members in byc.items():
                cand = [m for m in members if m != q]
                cache[cc] = rng.choice(cand)
            qv = E[q]
            sims = sorted(((sum(a * b for a, b in zip(qv, E[m])), cc) for cc, m in cache.items()), reverse=True)
            for kind in ("known", "novel"):
                ss = sims if kind == "known" else [x for x in sims if x[1] != c]
                s1, c1 = ss[0]; s2 = ss[1][0]
                S.append(s1); G.append(s1 - s2); B.append(s1 + (s1 - s2)); Y.append(kind == "known" and c1 == c); KIND.append(kind)
    n = len(Y); kn = [k for k in range(n) if KIND[k] == "known"]
    print(f"\n=== {task}: {len(ids)} variants, {len(byc)} classes, 3 random caches; decisions n={n} (half known, half novel)")
    print(f"  known class: nearest entry is the right class in {100*sum(Y[k] for k in kn)/len(kn):.1f}% (n={len(kn)})")
    print(f"  AUC 'serving is right': similarity {auc(S, Y):.4f} | margin (s1-s2) {auc(G, Y):.4f} | s1 + margin {auc(B, Y):.4f}")
    for lab, sc in (("similarity", S), ("margin", G), ("s1+margin", B)):
        out = []
        for budget in (0.0, 0.005, 0.01):
            t, h, w = best_threshold(sc, Y, budget)
            out.append(f"wrong<= {100*budget:.1f}%: serves {100*(h-w)/sum(Y):.1f}% of the servable (threshold {t:.3f})")
        print(f"    {lab:11s} " + " | ".join(out))
    # the dangerous case alone: novel query whose nearest entry is a near miss (same problem, other numbers)
    if task == "gsmsym":
        prob = {i: V[i]["problem"] for i in ids}
