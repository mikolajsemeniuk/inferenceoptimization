# Time of a request that the server does not count as reading or generating: latency - prompt_s - predict_s.
# In a closed loop with 12 workers every request starts on the slot that has just finished, so the server first
# copies that slot's old prompt state to the host prompt cache (default --cache-ram 8192) before the new prompt starts.
# Usage: python3 -I gap.py
import json, glob, statistics as st
ROOT = "/home/mikolajsemeniuk/Projects/inferenceoptimizationbench/output/explore/"
def rows(base, tag, mode="think"):
    out = []
    for f in glob.glob(f"{ROOT}{base}/{tag}/{mode}/longbench-*.jsonl"):
        for l in open(f):
            r = json.loads(l)
            if "prompt_s" in r and "predict_s" in r: out.append(r)
    return out
print(f"{'arm':28s} {'n':>4s} {'prompt tok':>10s} {'latency':>8s} {'read':>6s} {'gen':>7s} {'gap mean':>8s} {'gap med':>7s} {'gap p90':>7s} {'gap share':>9s} {'ttft-read med':>13s}")
for base, tags in (("reread", ["full", "embedding-0.50", "embedding-0.25", "embedding-b4500", "embedding-b3000", "embedding-b2000", "embedding-b1000", "embedding-0.05", "kv-b3000", "kv-b1000"]),
                   ("held", ["full", "embedding-0.50", "embedding-0.25", "embedding-b3000", "embedding-b2000", "embedding-0.10"])):
    for tag in tags:
        rs = rows(base, tag)
        if not rs: continue
        gap = sorted(r["latency_s"] - r["prompt_s"] - r["predict_s"] for r in rs)
        tg = sorted(r["ttft_s"] - r["prompt_s"] for r in rs if "ttft_s" in r)
        m = lambda k: st.mean(r[k] for r in rs)
        print(f"{base + '/' + tag:28s} {len(rs):4d} {m('prompt_tokens'):10.0f} {m('latency_s'):8.1f} {m('prompt_s'):6.2f} {m('predict_s'):7.1f} "
              f"{st.mean(gap):8.2f} {gap[len(gap)//2]:7.2f} {gap[int(len(gap)*0.9)]:7.2f} {sum(gap)/sum(r['latency_s'] for r in rs):9.3f} {tg[len(tg)//2] if tg else float('nan'):13.2f}")
