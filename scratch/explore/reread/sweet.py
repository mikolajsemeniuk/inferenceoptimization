# Sweet spot of prompt compression as a function of busy slots.
# Inputs: accuracy grid output/explore/reread/<tag>/<mode>/*.jsonl (12 workers, n=100 per task) and the speed
# measurements output/explore/reread-smoke2.jsonl. usage: python3 -I sweet.py [think|nothink] [reread|held]
# (reread = the 300 grid questions, held = the 300 fresh questions)
import json, glob, os, random, sys
ROOT = "/home/mikolajsemeniuk/Projects/inferenceoptimizationbench/output/explore/"
MODE = sys.argv[1] if len(sys.argv) > 1 else "think"
BASE = sys.argv[2] if len(sys.argv) > 2 else "reread"
TAGS = ["full", "embedding-0.50", "embedding-0.25", "embedding-0.10", "embedding-0.05", "bm25-0.25",
        "embedding-b4500", "embedding-b3000", "embedding-b2000", "embedding-b1000"]
KS = [1, 2, 4, 8, 12]
random.seed(1)

def solve(A, y):  # least squares through normal equations, 3 unknowns
    n = len(A[0])
    M = [[sum(r[i] * r[j] for r in A) for j in range(n)] + [sum(r[i] * v for r, v in zip(A, y))] for i in range(n)]
    for i in range(n):
        p = max(range(i, n), key=lambda r: abs(M[r][i])); M[i], M[p] = M[p], M[i]
        for r in range(n):
            if r != i:
                f = M[r][i] / M[i][i]; M[r] = [a - f * b for a, b in zip(M[r], M[i])]
    return [M[i][n] / M[i][i] for i in range(n)]

# step law fitted on the clean speed measurement: step_ms = a + b*k + c*k*context (context = prompt + half of the window)
smoke = [json.loads(l) for l in open(ROOT + "reread-smoke2.jsonl")]
q8 = [r for r in smoke if r["label"] == "q8-unified" and r["step_ms"]]
A = [[1, r["slots_busy"], r["slots_busy"] * (r["prompt_tokens"] + 175)] for r in q8]
a, b, c = solve(A, [r["step_ms"] for r in q8])
err = [abs(a + b * r[1] + c * r[2] - s["step_ms"]) / s["step_ms"] for r, s in zip(A, q8)]
print(f"step law: {a:.1f} ms + {b:.2f} ms*k + {1000*c:.3f} ms*k per 1000 ctx tokens; mean abs error {100*sum(err)/len(err):.1f}%, max {100*max(err):.1f}%")
step = lambda k, ctx: (a + b * k + c * k * ctx) / 1000  # seconds per step, every busy slot gets one token
# cold prefill speed of the whole server, tokens/s, from first-token times of the cold runs
pre = {r["slots_busy"]: r["slots_busy"] * r["prompt_tokens"] / r["first_token_s"] for r in q8 if r["ratio"] == 1.0 and r["slots_busy"] > 1}
pre[1] = pre[2]
print("cold prefill tokens/s by busy slots:", {k: round(v) for k, v in sorted(pre.items())})

def load(tag):
    rows = {}
    for f in glob.glob(f"{ROOT}{BASE}/{tag}/{MODE}/longbench-*.jsonl"):
        for l in open(f):
            r = json.loads(l); rows[r["id"]] = r
    return rows

data = {t: load(t) for t in TAGS}
data = {t: d for t, d in data.items() if len(d) >= 300}
if "full" not in data: sys.exit("full arm missing")
ids = sorted(set.intersection(*[set(d) for d in data.values()]))
print(f"mode={MODE} arms={list(data)} paired questions={len(ids)}")
mean = lambda x: sum(x) / len(x)

def ci(diffs):
    bs = sorted(mean(random.choices(diffs, k=len(diffs))) for _ in range(5000))
    return bs[125], bs[4875]

def walls(tag):
    return sum(json.load(open(f))["wall_s"] for f in glob.glob(f"{ROOT}{BASE}/{tag}/{MODE}/longbench-*.summary.json"))

print("\n== accuracy and measured cost at 12 workers (cold prompts) ==")
print(f"{'arm':15} {'F1':>6} {'dF1 vs full [95% CI]':>24} {'prompt':>7} {'think':>6} {'out':>5} {'wall_s':>7} {'F1/h':>7}")
stat = {}
for t, d in data.items():
    f1 = mean([d[i]["score"] for i in ids]); diffs = [d[i]["score"] - data["full"][i]["score"] for i in ids]
    lo, hi = ci(diffs) if t != "full" else (0, 0)
    P = mean([d[i]["prompt_tokens"] for i in ids]); T = mean([d[i]["completion_tokens"] for i in ids])
    R = mean([d[i]["reasoning_tokens"] for i in ids]); O = mean([d[i].get("overhead_s", 0) for i in ids]); w = walls(t)
    stat[t] = dict(f1=f1, P=P, T=T, R=R, O=O, lo=lo, hi=hi, d=mean(diffs), wall=w)
    print(f"{t:15} {f1:6.3f} {100*mean(diffs):+7.1f} [{100*lo:+5.1f},{100*hi:+5.1f}] {P:7.0f} {R:6.0f} {T:5.0f} {w:7.0f} {f1*len(ids)*3600/w:7.0f}")
    for task in sorted({d[i]["task"] for i in ids}):
        sub = [i for i in ids if d[i]["task"] == task]
        print(f"    {task:22} F1={mean([d[i]['score'] for i in sub]):.3f} think={mean([d[i]['reasoning_tokens'] for i in sub]):.0f}")

# compression time: embedding all chunks costs the same for every ratio; the per-arm numbers differ only because 12
# workers queued on the embedding server, so every embedding arm gets the smallest measured mean (still an upper bound)
EMB = min([stat[t]["O"] for t in data if t.startswith("embedding")] or [0])
OVER = {t: EMB if t.startswith("embedding") else stat[t]["O"] for t in data}
print(f"\ncompression seconds per question used in the cold model: {({t: round(v,2) for t,v in OVER.items()})}")

# per-question cost at k busy slots: every question uses its own prompt and output length
def cost(t, k, cold):
    d = data[t]; out = []
    for i in ids:
        r = d[i]; P, T = r["prompt_tokens"], r["completion_tokens"]
        s = T * step(k, P + T / 2) / k  # server seconds: k streams share each step
        if cold: s += P / pre[k] + OVER[t]
        out.append(s)
    return mean(out)

for cold in (False, True):
    print(f"\n== modelled server seconds per question, {'cold prompt (prefill + compression included)' if cold else 'warm prompt (prefix cached, decoding only)'} ==")
    print(f"{'arm':15} " + " ".join(f"{'k='+str(k):>16}" for k in KS))
    for t in data:
        print(f"{t:15} " + " ".join(f"{cost(t,k,cold):7.2f}s x{cost('full',k,cold)/cost(t,k,cold):5.2f}  " for k in KS))
    print("F1 per server second (higher is better), best arm marked *")
    for t in data:
        row = []
        for k in KS:
            v = {u: stat[u]["f1"] / cost(u, k, cold) for u in data}
            row.append(f"{v[t]:9.3f}{'*' if v[t]==max(v.values()) else ' '}      ")
        print(f"{t:15} " + " ".join(row))
    for tol in (0.02, 0.04):
        ok = [t for t in data if stat[t]["d"] >= -tol]
        print(f"cheapest arm with F1 loss <= {100*tol:.0f} pts:", {k: min(ok, key=lambda t: cost(t, k, cold)) for k in KS},
              "| speed-up vs full:", {k: round(cost("full", k, cold) / min(cost(t, k, cold) for t in ok), 2) for k in KS})

# cost of one lost F1 point: how many server seconds per question does the arm save for every point of F1 it gives up
print("\n== warm: seconds saved per question vs full, by busy slots (and F1 change in points) ==")
for t in data:
    if t == "full": continue
    print(f"{t:15} dF1={100*stat[t]['d']:+5.1f}  " + " ".join(f"k={k}: {cost('full',k,False)-cost(t,k,False):6.2f}s" for k in KS))

# how stable is the best arm: resample questions 2000 times, count which arm wins F1 per server second
print("\n== share of bootstrap resamples in which the arm has the best F1 per server second ==")
per = {(t, k, cold): None for t in data for k in KS for cold in (False, True)}
def percost(t, k, cold):
    out = []
    for i in ids:
        r = data[t][i]; P, T = r["prompt_tokens"], r["completion_tokens"]
        out.append(T * step(k, P + T / 2) / k + ((P / pre[k] + OVER[t]) if cold else 0))
    return out
for key in per: per[key] = percost(*key)
sc = {t: [data[t][i]["score"] for i in ids] for t in data}
n = len(ids)
for cold in (False, True):
    wins = {k: {t: 0 for t in data} for k in KS}
    for _ in range(2000):
        s = [random.randrange(n) for _ in range(n)]
        f = {t: sum(sc[t][j] for j in s) for t in data}
        for k in KS:
            wins[k][max(data, key=lambda t: f[t] / sum(per[(t, k, cold)][j] for j in s))] += 1
    print("cold" if cold else "warm")
    for t in data: print(f"  {t:15} " + " ".join(f"k={k}: {wins[k][t]/20:5.1f}%" for k in KS))
print("\nmeasured wall seconds per question at 12 workers vs cold model at k=12:",
      {t: (round(stat[t]["wall"] / len(ids), 1), round(cost(t, 12, True), 1)) for t in data})
