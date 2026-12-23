# Print high-similarity pairs from different classes (false-hit candidates) and low-similarity same-class pairs.
# python3 -I peek_errors.py <stream> [n]
import sys, os, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lib import *
name = sys.argv[1]; N = int(sys.argv[2]) if len(sys.argv) > 2 else 25
meta = load_meta(name, ["prompt", "plen"]); knn = load_knn(name); cls = [k["c"] for k in knn]
fh = [(k["i"], k["can"][0][0], k["can"][0][1]) for k in knn if k["can"] and cls[k["can"][0][0]] != k["c"] and k["can"][0][1] >= 0.93]
print(f"{name}: different-class nearest entry with sim>=0.93: {len(fh)}")
random.Random(3).shuffle(fh)
for i, j, s in fh[:N]:
    print(f"--- sim {s:.3f}  classes {cls[i]} vs {cls[j]}")
    print("   Q:", meta[i]["prompt"][:260].replace("\n", " ").strip())
    print("   E:", meta[j]["prompt"][:260].replace("\n", " ").strip())
lo = [(k["i"], k["can"][0][0], k["can"][0][1]) for k in knn if k["can"] and cls[k["can"][0][0]] == k["c"] and k["can"][0][1] < 0.80]
print(f"\n{name}: same-class nearest entry with sim<0.80: {len(lo)}")
random.Random(4).shuffle(lo)
for i, j, s in lo[:N // 2]:
    print(f"--- sim {s:.3f}")
    print("   Q:", meta[i]["prompt"][:260].replace("\n", " ").strip())
    print("   E:", meta[j]["prompt"][:260].replace("\n", " ").strip())
