# Manual audit sample: class pairs merged by the embedding rule (>=3 cross-class pairs with cosine>=0.97) but NOT by
# the identical-normalised-prompt rule. Prints the closest cross-class pair per sampled class pair.
# python3 -I audit_merge.py [n]
import sys, os, json, random, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lib import *
N = int(sys.argv[1]) if len(sys.argv) > 1 else 30
name = "lmarena"
meta = load_meta(name, ["prompt", "ID_Set"]); cls = [m["ID_Set"] for m in meta]
M = json.load(open(f"{name}.merged.json")); m0 = M["norm"]; m2 = M["norm_or_knn"]
best = {}
for l in open(f"{name}.knn.jsonl"):
    k = json.loads(l); i = k["i"]
    for j, s in k["all"]:
        a, b = cls[i], cls[j]
        if a != b and m0[str(a)] != m0[str(b)] and m2[str(a)] == m2[str(b)] and s >= 0.97:
            key = (min(a, b), max(a, b))
            if key not in best or s > best[key][0]:
                best[key] = (s, i, j)
print("class pairs merged only by the embedding rule (with a direct cos>=0.97 pair):", len(best))
keys = sorted(best); random.Random(7).shuffle(keys)
for key in keys[:N]:
    s, i, j = best[key]
    print(f"--- {key} sim {s:.3f}")
    print("   A:", meta[i]["prompt"][:400].replace("\n", " ").strip())
    print("   B:", meta[j]["prompt"][:400].replace("\n", " ").strip())
