# Cold start of vCache from the recorded per-request steps: how many observations an entry has when a request
# arrives, and how much traffic is forced to explore because the entry has fewer than 4 real observations.
# python3 -I coldstart.py
import sys, os, json, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lib import *
OUT = "../../../output/vcache/"
for name in ("lmarena", "search", "classification"):
    for delta in ("0.050",):
        obs = collections.Counter()      # entry (query index) -> observations so far
        served = collections.Counter()   # entry -> hits
        landed = collections.Counter()   # entry -> requests whose nearest entry it was
        n = 0; byk = collections.defaultdict(lambda: [0, 0, 0, 0])  # k -> [requests, hits, reusable, wrong hits]
        cold = []   # (index, sim, reusable) of requests landing on an entry with <4 observations
        entries = 0
        for l in open(f"{OUT}{name}/steps_delta_{delta}.jsonl"):
            s = json.loads(l); n += 1
            if s["added"]: entries += 1
            e = s["neighbor"]
            if e < 0: continue
            k = obs[e]; landed[e] += 1
            b = byk[min(k, 12)]
            b[0] += 1; b[1] += s["hit"]; b[2] += s["reusable"]; b[3] += (s["hit"] and not s["reusable"])
            if k < 4: cold.append((s["index"], s["similarity"], s["reusable"]))
            if s["hit"]: served[e] += 1
            else: obs[e] += 1
        print(f"\n=== {name} vCache delta={delta}: requests {n}, cache entries {entries}")
        tot = sum(b[0] for b in byk.values())
        print("  observations on the nearest entry when the request arrives -> share of requests, hit rate, reusable share")
        for k in sorted(byk):
            b = byk[k]
            print(f"    k={'12+' if k == 12 else k:>3}: {100*b[0]/n:5.1f}% of requests | served {100*b[1]/b[0]:5.1f}% | neighbour reusable {100*b[2]/b[0]:5.1f}%")
        c = len(cold); cr = sum(r for _, _, r in cold)
        print(f"  requests landing on an entry with <4 observations (vCache must call the LLM): {c} = {100*c/n:.1f}% of the stream; of these the neighbour WAS reusable: {cr} = {100*cr/n:.1f}% of the stream")
        never = [e for e in landed if obs[e] < 4]
        print(f"  entries that received a request: {len(landed)}; never reach 4 observations: {len(never)} ({100*len(never)/max(1,len(landed)):.0f}%); entries that never get any request: {entries-len(landed)} ({100*(entries-len(landed))/entries:.0f}% of the cache)")
        # how much of the cold traffic a pooled similarity rule could serve: threshold tuned on first-half cold requests
        half = n // 2
        tr = [(s_, r) for i, s_, r in cold if i < half]; te = [(s_, r) for i, s_, r in cold if i >= half]
        for budget in (0.005, 0.01, 0.02):
            t, h, w = best_threshold([s_ for s_, _ in tr], [r for _, r in tr], budget, total=half)
            hh, ww = apply_threshold([s_ for s_, _ in te], [r for _, r in te], t)
            print(f"  pooled rule on cold requests, extra error budget {100*budget:.1f}% of stream: threshold {t:.3f} (tuned on first half) -> second half: +{100*hh/(n-half):.1f} pts of hit rate, +{100*ww/(n-half):.2f} pts of error (cold requests in second half: {100*len(te)/(n-half):.1f}%)")
