# Manual audit sample: wrong hits of the recorded static-threshold run that remain "wrong" after merging classes
# with identical normalised prompts. Prints query / served entry pairs for reading.
# python3 -I audit_residual.py <threshold, or d<delta> for the vCache run, e.g. d0.100> [n] [seed]
import sys, os, json, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lib import *
thr = sys.argv[1]; PATH = (f"../../../output/semanticcache/lmarena/steps_threshold_{thr}.jsonl" if not thr.startswith("d") else f"../../../output/vcache/lmarena/steps_delta_{thr[1:]}.jsonl"); N = int(sys.argv[2]) if len(sys.argv) > 2 else 40; seed = int(sys.argv[3]) if len(sys.argv) > 3 else 11
meta = load_meta("lmarena", ["prompt", "ID_Set"]); cls = [m["ID_Set"] for m in meta]
M = json.load(open("lmarena.merged.json"))["norm"]
res = []
for l in open(PATH):
    s = json.loads(l)
    if s["hit"] and M[str(cls[s["index"]])] != M[str(cls[s["neighbor"]])]:
        res.append((s["index"], s["neighbor"], s["similarity"]))
print(f"static {thr}: residual wrong hits after identical-prompt merge: {len(res)}")
random.Random(seed).shuffle(res)
for k, (i, j, s) in enumerate(res[:N]):
    print(f"--- #{k} sim {s:.3f} classes {cls[i]}/{cls[j]}")
    print("   Q:", meta[i]["prompt"][:330].replace("\n", " ").strip())
    print("   E:", meta[j]["prompt"][:330].replace("\n", " ").strip())
