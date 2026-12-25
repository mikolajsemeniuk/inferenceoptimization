"""Two offline checks on the LongBench thinking traces (300 grid questions, all arms).

(a) Gap admitted by 2606.00206 (logit penalty on overthinking markers, tested on math / code / science):
    do the same markers ("wait", "but", "alternatively", ...) mark the long thinking that does not pay here?
(b) Gap admitted by 2604.01161 (Reasoning Shift, synthetic contexts only): does thinking get shorter and
    lose self-verification as the real document gets longer?
Usage: python3 -I markers.py
"""
import re, sys, random
sys.path.insert(0, "/home/mikolajsemeniuk/Projects/inferenceoptimizationbench/scratch/explore/route")
import common as C

OVER = re.compile(r"\b(wait|but|alternatively|however|hmm|actually|maybe|perhaps)\b", re.I)
VERIFY = re.compile(r"\b(double[- ]check|let me check|let me verify|verify|confirm|re-?read|make sure|check again|let me re-?check)\b", re.I)
ARMS = ["full", "embedding-0.50", "embedding-b4500", "embedding-b3000", "embedding-0.25", "embedding-b2000", "embedding-0.10", "embedding-b1000", "embedding-0.05"]

def feats(r):
    t = r.get("reasoning") or ""
    n = max(1, r.get("reasoning_tokens") or 1)
    cpt = len(t) / n
    head = t[: int(200 * cpt)]
    return {"n": n, "over": len(OVER.findall(t)), "ver": len(VERIFY.findall(t)),
            "over_head": len(OVER.findall(head)), "score": r["score"], "ptok": r["prompt_tokens"]}

def boot_diff(a, b, n=2000):
    r = random.Random(3); m = len(a); ds = []
    for _ in range(n):
        idx = [r.randrange(m) for _ in range(m)]
        ds.append(sum(a[i] - b[i] for i in idx) / m)
    ds.sort(); return ds[50], ds[1950]

data = {a: C.load(a, "think") for a in ARMS}
ids = sorted(set.intersection(*[set(v) for v in data.values()]))
F = {a: {i: feats(data[a][i]) for i in ids} for a in ARMS}
print(f"n={len(ids)} questions, same in every arm\n")
print("(b) thinking length and self-verification by context size")
print(f"{'arm':18s} {'prompt':>7s} {'think':>6s} {'verify/q':>9s} {'verify per 1k':>14s} {'q with verify':>14s} {'over per 1k':>12s} {'F1':>6s}")
for a in ARMS:
    f = F[a]
    print(f"{a:18s} {C.mean([f[i]['ptok'] for i in ids]):7.0f} {C.mean([f[i]['n'] for i in ids]):6.0f} {C.mean([f[i]['ver'] for i in ids]):9.2f} "
          f"{1000*sum(f[i]['ver'] for i in ids)/sum(f[i]['n'] for i in ids):14.2f} {C.mean([f[i]['ver']>0 for i in ids]):14.2f} "
          f"{1000*sum(f[i]['over'] for i in ids)/sum(f[i]['n'] for i in ids):12.1f} {C.mean([f[i]['score'] for i in ids]):6.3f}")
for small in ("embedding-b3000", "embedding-0.10", "embedding-b1000"):
    a = [F[small][i]["ver"] for i in ids]; b = [F["full"][i]["ver"] for i in ids]
    lo, hi = boot_diff(a, b)
    an = [F[small][i]["n"] for i in ids]; bn = [F["full"][i]["n"] for i in ids]
    lo2, hi2 = boot_diff(an, bn)
    print(f"  {small} minus full: verification phrases per question {C.mean(a)-C.mean(b):+.2f} [{lo:+.2f}, {hi:+.2f}]; thinking tokens {C.mean(an)-C.mean(bn):+.0f} [{lo2:+.0f}, {hi2:+.0f}]")

print("\n(a) overthinking markers and the long tail (arm embedding-b3000 and full)")
for a in ("embedding-b3000", "full"):
    f = F[a]
    long_ = [i for i in ids if f[i]["n"] > 700]; short = [i for i in ids if f[i]["n"] <= 700]
    dens = lambda S: 1000 * sum(f[i]["over"] for i in S) / sum(f[i]["n"] for i in S)
    print(f" {a}: thinking>700 n={len(long_)} F1 {C.mean([f[i]['score'] for i in long_]):.3f} markers per 1k tokens {dens(long_):.1f} | <=700 n={len(short)} F1 {C.mean([f[i]['score'] for i in short]):.3f} markers per 1k {dens(short):.1f}")
    share = sum(f[i]["over"] for i in long_) / max(1, sum(f[i]["over"] for i in ids))
    print(f"   share of all markers that sit in the long runs: {share:.2f}; share of thinking tokens there: {sum(f[i]['n'] for i in long_)/sum(f[i]['n'] for i in ids):.2f}")
    pos = [f[i]["over_head"] for i in long_]; neg = [f[i]["over_head"] for i in short if f[i]["n"] >= 200]
    print(f"   markers in the first 200 thinking tokens predict a run past 700 tokens: AUC {C.auc(pos, neg):.3f}")
    wrong = [f[i]["over"] / f[i]["n"] for i in ids if f[i]["score"] < 0.5]; right = [f[i]["over"] / f[i]["n"] for i in ids if f[i]["score"] >= 0.5]
    print(f"   marker density predicts a wrong answer: AUC {C.auc(wrong, right):.3f}")
    # crude upper bound of what removing marker-led sentences could save: tokens in sentences that start with a marker
    tot = cut = 0
    for i in ids:
        t = data[a][i].get("reasoning") or ""
        for s in re.split(r"(?<=[.!?])\s+", t):
            tot += len(s)
            if re.match(r"\s*(wait|but|alternatively|however|hmm|actually)\b", s, re.I):
                cut += len(s)
    print(f"   share of thinking characters in sentences that open with a marker: {cut/tot:.3f}")
