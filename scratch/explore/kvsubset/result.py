# KV subset against the same chunks sent as text and against the full document: paired F1 with bootstrap CI, tokens re-evaluated, thinking length.
import sys, random
sys.path.insert(0, "/home/mikolajsemeniuk/Projects/inferenceoptimizationbench/scratch/explore/route")
from common import load, mean

def ci(d, n=4000):
    rnd = random.Random(0); m = len(d)
    b = sorted(mean([d[rnd.randrange(m)] for _ in range(m)]) for _ in range(n))
    return b[int(0.025 * n)], b[int(0.975 * n)]

full = load("full", "think")
print(f"{'arm':10} {'n':>3} {'F1':>6} {'text':>6} {'kv-text':>22} {'kv-full':>22} {'eval med':>8} {'eval mean':>9} {'>100':>5} {'think':>6} {'think text':>10} {'err':>3}")
for b in (3000, 2000, 1000, 0):
    kv = load(f"kv-b{b}", "think")
    tx = load(f"embedding-b{b}", "think") if b else {}
    ids = [i for i in kv if i in full and (not b or i in tx)]
    err = sum(1 for i in ids if kv[i].get("error"))
    s = [kv[i]["score"] for i in ids]
    dfull = [kv[i]["score"] - full[i]["score"] for i in ids]
    ev = sorted(kv[i].get("evaluated_tokens", 0) for i in ids)
    line = f"kv-b{b:<5} {len(ids):>3} {mean(s):6.3f} "
    if b:
        t = [tx[i]["score"] for i in ids]; d = [a - c for a, c in zip(s, t)]; lo, hi = ci(d)
        line += f"{mean(t):6.3f} {100*mean(d):+6.1f} [{100*lo:+5.1f},{100*hi:+5.1f}] "
    else:
        line += f"{'':6} {'':22} "
    lo, hi = ci(dfull)
    line += f"{100*mean(dfull):+6.1f} [{100*lo:+5.1f},{100*hi:+5.1f}] {ev[len(ev)//2]:8d} {mean(ev):9.0f} {sum(e > 100 for e in ev):5d} {mean([kv[i]['reasoning_tokens'] for i in ids]):6.0f} "
    line += f"{mean([tx[i]['reasoning_tokens'] for i in ids]):10.0f} " if b else f"{'':10} "
    print(line + f"{err:3d}")

print("\nper task: kv / text / full")
for b in (3000, 2000, 1000):
    kv = load(f"kv-b{b}", "think"); tx = load(f"embedding-b{b}", "think")
    for task in ("hotpotqa", "2wikimqa", "musique"):
        ids = [i for i in kv if task in i and i in tx and i in full]
        print(f"  b{b} {task:9} {mean([kv[i]['score'] for i in ids]):.3f} / {mean([tx[i]['score'] for i in ids]):.3f} / {mean([full[i]['score'] for i in ids]):.3f}")

print("\nonly requests that kept the cache (evaluated <= 16): kv vs text")
for b in (3000, 2000, 1000):
    kv = load(f"kv-b{b}", "think"); tx = load(f"embedding-b{b}", "think")
    ids = [i for i in kv if i in tx and kv[i].get("evaluated_tokens", 0) <= 16 and not kv[i].get("error")]
    d = [kv[i]["score"] - tx[i]["score"] for i in ids]; lo, hi = ci(d)
    print(f"  b{b} n={len(ids)} kv={mean([kv[i]['score'] for i in ids]):.3f} text={mean([tx[i]['score'] for i in ids]):.3f} diff={100*mean(d):+.1f} [{100*lo:+.1f},{100*hi:+.1f}]")

kv = load("kv-b3000", "think")
r = list(kv.values())
print(f"\nread once: {mean([x['read_tokens'] for x in r]):.0f} tokens in {mean([x['read_s'] for x in r]):.1f}s; save {mean([x['save_s'] for x in r]):.2f}s; restore {mean([x['restore_s'] for x in r]):.2f}s; prompt_s kv {mean([x['prompt_s'] for x in r]):.2f}s")
for b in (3000, 2000, 1000):
    kv = load(f"kv-b{b}", "think"); tx = load(f"embedding-b{b}", "think")
    print(f"  b{b} prompt tokens kv {mean([x['prompt_tokens'] for x in kv.values()]):.0f} text {mean([x['prompt_tokens'] for x in tx.values()]):.0f}; prompt_s kv {mean([x['prompt_s'] for x in kv.values()]):.2f} text {mean([x['prompt_s'] for x in tx.values()]):.2f}; latency kv {mean([x['latency_s'] for x in kv.values()]):.1f} text {mean([x['latency_s'] for x in tx.values()]):.1f}")
