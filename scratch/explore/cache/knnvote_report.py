# Table of the consensus-cache simulation (knnvote/main.go) next to the recorded vCache / static runs on Classification.
# python3 -I knnvote_report.py
import json, math
rows = [json.loads(l) for l in open("knnvote.results.jsonl")]
def ci(k, n):
    p = k / n; se = 1.96 * math.sqrt(p * (1 - p) / n); return 100 * (p - se), 100 * (p + se)
print("consensus cache K:C:T (serve the majority answer of the K nearest stored requests if >=C agree and the K-th similarity >= T)")
print("policy          subset  | hit %  | error % (served != own 8b answer, of all requests) | on served: cache==70b % vs model==70b % (diff, n) | whole system ==70b % vs model alone % | stored")
for r in rows:
    if r["subset"] not in ("all", "half2"): continue
    h = r["hits"]; d = (r["served_cache_eq_70b"] - r["served_model_eq_70b"]) / max(1, h)
    # paired difference CI (normal approx on discordant pairs is not available from aggregates): report unpaired SE as a conservative bound
    se = 1.96 * math.sqrt(2 * 0.06 * 0.94 / max(1, h))
    print(f"{r['policy']:15s} {r['subset']:6s} | {100*r['hit_rate']:5.1f} | {100*r['error_rate']:5.2f} | {100*r['served_cache_eq_70b']/max(1,h):5.2f} vs {100*r['served_model_eq_70b']/max(1,h):5.2f} ({100*d:+.2f} pts, n={h}, unpaired 95% half-width {100*se:.2f}) | {100*r['system_eq_70b']/r['n']:5.2f} vs {100*r['model_eq_70b']/r['n']:5.2f} | {r['cache_size']}")
print("\nby dataset (policy 5:5:0.75):")
for r in rows:
    if r["policy"] == "5:5:0.75" and r["subset"] not in ("all", "half2"):
        h = r["hits"]
        print(f"  {r['subset']:22s} n={r['n']:5d} hit {100*r['hit_rate']:5.1f}% err {100*r['error_rate']:5.2f}% | served: cache==70b {100*r['served_cache_eq_70b']/max(1,h):5.2f}% vs model==70b {100*r['served_model_eq_70b']/max(1,h):5.2f}% (n={h})")
print("\nrecorded baselines on Classification (whole stream, n=45000):")
for p, key in [("../../../output/vcache/classification/summary.json", "delta"), ("../../../output/semanticcache/classification/summary.json", "threshold")]:
    for r in json.load(open(p)):
        if 0.003 <= r["error_rate"] <= 0.04:
            print(f"  {r['policy']:7s} {key}={r[key]:<6} hit {100*r['hit_rate']:5.1f}% error {100*r['error_rate']:5.2f}%")
