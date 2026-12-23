# Scores the compact step dumps written by sim/main.go ([index, neighbour, similarity, hit, reusable, added, confidence])
# with the original labels and with identical-prompt classes merged.
# python3 -I eval_steps.py <steps dir>
import sys, os, json, glob, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lib import *
d = sys.argv[1]
meta = load_meta("lmarena", ["ID_Set"]); cls = [m["ID_Set"] for m in meta]; n = len(cls)
M = json.load(open("lmarena.merged.json"))["norm"]; mc = [M[str(c)] for c in cls]
cnt = collections.Counter(mc); csz = collections.Counter(cls); twin = [cnt[mc[i]] != csz[cls[i]] for i in range(n)]; nt = sum(twin)
print("run | hit % | error % (original labels) | error % (identical prompts merged) | hit % in twin classes / elsewhere | hits served by the pooled rule % | cache entries")
for p in sorted(glob.glob(d + "/lmarena.*.jsonl")):
    h = w = wm = ht = pooled = added = 0
    for l in open(p):
        i, j, s, hit, re, ad, conf = json.loads(l)
        added += ad
        if hit:
            h += 1; w += cls[i] != cls[j]; wm += mc[i] != mc[j]; ht += twin[i]; pooled += conf == 2
    print(f"{os.path.basename(p)[8:-6]:32s} | {100*h/n:5.1f} | {100*w/n:5.2f} | {100*wm/n:5.2f} | {100*ht/nt:5.1f} / {100*(h-ht)/(n-nt):5.1f} | {100*pooled/max(1,h):5.1f} | {added}")
