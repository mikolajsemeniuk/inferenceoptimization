# Sufficiency ladder, offline: does a cheap pre-thinking signal pick the right compression per question?
# Signals come from output/explore/ladder/probe-seen (verdict P(A), no-thinking answer confidence, retrieval scores);
# labels are the thinking F1 of the accuracy grid at every ratio. usage: python3 -I route.py
import sys; sys.path.insert(0, "/home/mikolajsemeniuk/Projects/inferenceoptimizationbench/scratch/explore/route")
from common import *
random.seed(1)
ARM = {0.05: "embedding-0.05", 0.1: "embedding-0.10", 0.25: "embedding-0.25", 0.5: "embedding-0.50", 1: "full"}
RS = [0.05, 0.1, 0.25, 0.5, 1]
T = {r: load(t, "think") for r, t in ARM.items()}
P = {}
ONLY = sys.argv[1] if len(sys.argv) > 1 else ""  # optional task filter, e.g. hotpotqa
for f in glob.glob(ROOT + f"ladder/probe-seen/*{ONLY}*.jsonl"):
    for l in open(f):
        r = json.loads(l); P[(r["id"], r["ratio"])] = r
ids = sorted(i for i in T[1] if all((i, r) in P and i in T[r] for r in RS))
print("questions with probes and labels:", len(ids))

print("\n== mean verdict P(sufficient) and thinking F1 by ratio ==")
for r in RS:
    print(f"  ratio {r:<5} P(A)={mean([P[(i,r)]['p_yes'] for i in ids]):.3f}  says sufficient {100*mean([P[(i,r)]['p_yes']>0.5 for i in ids]):3.0f}%  think F1={mean([T[r][i]['score'] for i in ids]):.3f}  nothink F1={mean([P[(i,r)]['score'] for i in ids]):.3f}")

print("\n== does the signal at a ratio predict harm there (thinking F1 at least 0.3 below the full document)? AUC, higher signal = harm ==")
sigs = {
    "verdict P(missing) = 1 - P(A)": lambda i, r: 1 - P[(i, r)]["p_yes"],
    "nothink answer: -mean logprob": lambda i, r: -P[(i, r)]["logprob_mean"],
    "nothink answer: -min logprob": lambda i, r: -P[(i, r)]["logprob_min"],
    "nothink answer: -first logprob": lambda i, r: -P[(i, r)]["logprob_first"],
    "nothink answer differs from nothink at full": lambda i, r: 1 - f1(P[(i, r)]["answer"], P[(i, 1)]["answer"]),
    "nothink answer differs from next ratio": lambda i, r: 1 - f1(P[(i, r)]["answer"], P[(i, RS[RS.index(r)+1])]["answer"]),
    "retrieval: -top score": lambda i, r: -P[(i, r)]["top"][0],
    "retrieval: -mean of top 5": lambda i, r: -mean(P[(i, r)]["top"][:5]),
    "retrieval: flatness top1-top10": lambda i, r: -(P[(i, r)]["top"][0] - P[(i, r)]["top"][min(9, len(P[(i, r)]["top"])-1)]),
    "chunks in document": lambda i, r: P[(i, r)]["chunks"],
}
print(f"  {'signal':46} " + " ".join(f"r={r:<5}" for r in RS[:-1]))
for name, fn in sigs.items():
    row = []
    for r in RS[:-1]:
        harm = {i: T[1][i]["score"] - T[r][i]["score"] >= 0.3 for i in ids}
        row.append(auc([fn(i, r) for i in ids if harm[i]], [fn(i, r) for i in ids if not harm[i]]))
    print(f"  {name:46} " + " ".join(f"{a:7.3f}" for a in row))
print("  same, target = thinking answer at this ratio is wrong (F1 < 0.5):")
for name in list(sigs)[:4]:
    fn = sigs[name]; row = []
    for r in RS:
        bad = {i: T[r][i]["score"] < 0.5 for i in ids}
        row.append(auc([fn(i, r) for i in ids if bad[i]], [fn(i, r) for i in ids if not bad[i]]))
    print(f"  {name:46} " + " ".join(f"{a:7.3f}" for a in row))

# ---- ladder policy: climb from the smallest rung while the verdict says "missing"; think at the first sufficient rung
def run_cost(i, r, k):
    x = T[r][i]; return decode(x["prompt_tokens"], x["completion_tokens"], k)
def policy(rungs, tau, k, nested, sample, score=lambda i, r: P[(i, r)]["p_yes"]):
    cs, fs, picks = [], [], {r: 0 for r in rungs}
    for i in sample:
        c, seen = EMBED_S, 0
        for j, r in enumerate(rungs):
            pt = T[r][i]["prompt_tokens"]
            c += prefill(pt - seen, k) if nested else prefill(pt, k)   # nested: only the new chunks are read
            if nested: seen = pt
            last = j == len(rungs) - 1
            if not last: c += prefill(70, k) + step(k, pt)             # the verdict: ~70 prompt tokens + one generated token
            if last or score(i, r) >= tau:
                c += run_cost(i, r, k) + (0 if nested or last else 0); break
        picks[r] += 1; cs.append(c); fs.append(T[r][i]["score"])
    return mean(cs), mean(fs), picks
def fixed(r, k, sample):
    return (mean([(EMBED_S if r < 1 else 0) + prefill(T[r][i]["prompt_tokens"], k) + run_cost(i, r, k) for i in sample]), mean([T[r][i]["score"] for i in sample]))
def hull(points):
    pts = sorted(points); h = []
    for p in pts:
        while len(h) >= 2 and (h[-1][0]-h[-2][0])*(p[1]-h[-2][1]) - (h[-1][1]-h[-2][1])*(p[0]-h[-2][0]) >= 0: h.pop()
        h.append(p)
    top = max(h, key=lambda p: p[1]); h = [p for p in h if p[0] <= top[0]]
    def at(c):
        if c <= h[0][0]: return h[0][1]
        if c >= h[-1][0]: return h[-1][1]
        for a, b in zip(h, h[1:]):
            if a[0] <= c <= b[0]: return a[1] + (b[1]-a[1]) * (c-a[0]) / (b[0]-a[0])
    return at
LADDERS = [[0.05, 0.1, 0.25, 0.5], [0.05, 0.1, 0.25, 0.5, 1], [0.1, 0.25, 0.5], [0.1, 0.25, 0.5, 1], [0.05, 0.25, 1], [0.1, 0.5], [0.25, 0.5, 1], [0.05, 0.1, 0.25], [0.1, 0.25]]
TAUS = [0.05, 0.2, 0.5, 0.8, 0.95, 0.99, 0.999]
def gain(cfg, k, sample, nested):
    c, f, picks = policy(cfg[0], cfg[1], k, nested, sample)
    return f - hull([fixed(r, k, sample) for r in RS])(c), c, f, picks

for nested in (True, False):
    print(f"\n== ladder vs fixed compression at equal server cost, cold documents, {'nested layout (rungs reuse the KV cache)' if nested else 'plain layout (every rung read again)'} ==")
    for k in KS:
        fx = {r: fixed(r, k, ids) for r in RS}
        res = sorted(((gain((L, t), k, ids, nested), L, t) for L in LADDERS for t in TAUS), key=lambda x: -x[0][0])
        (g, c, f, picks), L, t = res[0]
        bs = sorted(gain((L, t), k, random.choices(ids, k=len(ids)), nested)[0] for _ in range(300))
        # honest version: pick the configuration on one half of the questions, score it on the other half, 20 splits
        cv = []
        for _ in range(20):
            s = ids[:]; random.shuffle(s); a, b = s[:len(s)//2], s[len(s)//2:]
            for tr, te in ((a, b), (b, a)):
                best = max(((L2, t2) for L2 in LADDERS for t2 in TAUS), key=lambda cfg: gain(cfg, k, tr, nested)[0])
                cv.append(gain(best, k, te, nested)[0])
        print(f"  k={k:<2} fixed: " + " ".join(f"{r}=({fx[r][0]:.1f}s,{fx[r][1]:.3f})" for r in RS))
        print(f"       best ladder {L} tau={t}: cost {c:.1f}s F1 {f:.3f} picks {picks}  gain {100*g:+.1f} pts [{100*bs[7]:+.1f},{100*bs[292]:+.1f}]  held-out halves: {100*mean(cv):+.1f} pts (min {100*min(cv):+.1f}, max {100*max(cv):+.1f})")
