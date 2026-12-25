"""Step-law cost of the KV-subsetting candidates, per question, on the 300 grid questions.

Server seconds per question at k busy slots, document KV already on the server (warm), all from recorded
prompt / thinking lengths. Accuracy of the reuse arms is NOT known offline; this is cost only.

Usage: python3 -I cost.py
"""
import json
import random
import sys

sys.path.insert(0, "/home/mikolajsemeniuk/Projects/inferenceoptimizationbench/scratch/explore/route")
import common as C  # noqa: E402  (step law fitted on reread-smoke2.jsonl)

HERE = "/home/mikolajsemeniuk/Projects/inferenceoptimizationbench/scratch/explore/r3-gaps/"
RESTORE_S = 0.16   # slot restore from disk, measured in output/prefixcache (13.5k-token document)
GLUE = 150         # tokens that must be read again: question, chunk edges, template
KS = [1, 2, 4, 8, 12]


def boot(xs, n=2000, seed=1):
    r = random.Random(seed)
    m = len(xs)
    means = sorted(sum(xs[r.randrange(m)] for _ in range(m)) / m for _ in range(n))
    return means[int(0.025 * n)], means[int(0.975 * n)]


def main():
    arms = {a: C.load(a, "think") for a in ["full", "embedding-b3000", "embedding-b4500", "embedding-b2000"]}
    cite = {r["id"]: r for r in json.load(open(HERE + "cite_full.json"))}
    ids = sorted(set.intersection(*[set(v) for v in arms.values()]))
    print(f"n={len(ids)} questions; F1 full {C.mean([arms['full'][i]['score'] for i in ids]):.3f}, "
          f"b3000 {C.mean([arms['embedding-b3000'][i]['score'] for i in ids]):.3f}, b4500 {C.mean([arms['embedding-b4500'][i]['score'] for i in ids]):.3f}")
    table = {}
    for k in KS:
        cost = {n: [] for n in ["full warm", "full cold", "b3000 text (prefill every time)", "b4500 text (prefill every time)",
                                "b3000 KV subset", "b4500 KV subset", "b2000 KV subset", "evict at thinking token 300 (named passages)",
                                "evict at 300, tail only (thinking > 700)"]}
        for i in ids:
            f, b3, b45, b2 = arms["full"][i], arms["embedding-b3000"][i], arms["embedding-b4500"][i], arms["embedding-b2000"][i]
            P, T = f["prompt_tokens"], f["completion_tokens"]
            cost["full warm"].append(C.decode(P, T, k))
            cost["full cold"].append(C.prefill(P, k) + C.decode(P, T, k))
            for name, r in [("b3000", b3), ("b4500", b45)]:
                cost[f"{name} text (prefill every time)"].append(C.prefill(r["prompt_tokens"], k) + C.decode(r["prompt_tokens"], r["completion_tokens"], k))
            for name, r in [("b3000", b3), ("b4500", b45), ("b2000", b2)]:
                cost[f"{name} KV subset"].append(RESTORE_S + C.prefill(GLUE, k) + C.decode(r["prompt_tokens"], r["completion_tokens"], k))
            # mid-thinking eviction: first 300 tokens on the full document, the rest on the passages named so far
            c = cite[i]
            t0 = min(T, 300)
            rest = T - t0
            kept = c["kept_300"] + 200  # named passages + question / template
            e = C.decode(P, t0, k)
            if rest > 0:
                e += C.prefill(GLUE, k) + rest * C.step(k, kept + t0 + rest / 2) / k
            cost["evict at thinking token 300 (named passages)"].append(e)
            cost["evict at 300, tail only (thinking > 700)"].append(e if T > 700 else C.decode(P, T, k))
        table[k] = cost
    names = list(table[1])
    print("\nserver seconds per question (mean), document KV warm unless stated")
    print(f"{'arm':48s}" + "".join(f"  k={k:<5d}" for k in KS))
    for n in names:
        print(f"{n:48s}" + "".join(f"  {C.mean(table[k][n]):7.2f}" for k in KS))
    print("\nspeed-up over 'full warm' (ratio of means) with bootstrap 95% interval over questions")
    for n in names:
        if n == "full warm":
            continue
        line = f"{n:48s}"
        for k in (1, 4, 12):
            a, b = table[k]["full warm"], table[k][n]
            r = random.Random(7)
            m = len(a)
            rs = []
            for _ in range(1000):
                idx = [r.randrange(m) for _ in range(m)]
                rs.append(sum(a[j] for j in idx) / sum(b[j] for j in idx))
            rs.sort()
            line += f"  k={k}: {sum(a)/sum(b):.2f}x [{rs[25]:.2f}, {rs[975]:.2f}]"
        print(line)
    print("\nspeed-up of 'b3000 KV subset' over 'b3000 text'")
    for k in KS:
        a, b = table[k]["b3000 text (prefill every time)"], table[k]["b3000 KV subset"]
        print(f"  k={k}: {sum(a)/sum(b):.2f}x  (prefill share of the text arm {1 - sum(C.decode(arms['embedding-b3000'][i]['prompt_tokens'], arms['embedding-b3000'][i]['completion_tokens'], k) for i in ids)/sum(a):.2f})")


if __name__ == "__main__":
    main()
