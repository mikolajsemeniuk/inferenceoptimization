# Shared loading for the routing study: accuracy grid rows by arm and mode, cost model from the speed measurement.
import json, glob, re, string, random
ROOT = "/home/mikolajsemeniuk/Projects/inferenceoptimizationbench/output/explore/"
TAGS = ["full", "embedding-0.50", "embedding-0.25", "embedding-0.10", "embedding-0.05", "bm25-0.25"]
KS = [1, 2, 4, 8, 12]
mean = lambda x: sum(x) / len(x) if x else float("nan")

def load(tag, mode, base="reread"):
    rows = {}
    for f in glob.glob(f"{ROOT}{base}/{tag}/{mode}/longbench-*.jsonl"):
        for l in open(f):
            r = json.loads(l); rows[r["id"]] = r
    return rows

def solve(A, y):
    n = len(A[0])
    M = [[sum(r[i] * r[j] for r in A) for j in range(n)] + [sum(r[i] * v for r, v in zip(A, y))] for i in range(n)]
    for i in range(n):
        p = max(range(i, n), key=lambda r: abs(M[r][i])); M[i], M[p] = M[p], M[i]
        for r in range(n):
            if r != i:
                f = M[r][i] / M[i][i]; M[r] = [a - f * b for a, b in zip(M[r], M[i])]
    return [M[i][n] / M[i][i] for i in range(n)]

smoke = [json.loads(l) for l in open(ROOT + "reread-smoke2.jsonl")]
q8 = [r for r in smoke if r["label"] == "q8-unified" and r["step_ms"]]
_a, _b, _c = solve([[1, r["slots_busy"], r["slots_busy"] * (r["prompt_tokens"] + 175)] for r in q8], [r["step_ms"] for r in q8])
step = lambda k, ctx: (_a + _b * k + _c * k * ctx) / 1000
PRE = {r["slots_busy"]: r["slots_busy"] * r["prompt_tokens"] / r["first_token_s"] for r in q8 if r["ratio"] == 1.0 and r["slots_busy"] > 1}
PRE[1] = PRE[2]
EMBED_S = 1.56  # measured upper bound of embedding all chunks of one document

def decode(P, T, k):  # server seconds to generate T tokens after a prompt of P tokens with k busy slots
    return T * step(k, P + T / 2) / k
def prefill(P, k):
    return P / PRE[k]

def norm(s):
    s = s.lower().strip()
    s = "".join(ch for ch in s if ch not in string.punctuation)
    return " ".join(w for w in s.split() if w not in ("a", "an", "the"))
def f1(a, b):
    a, b = norm(a).split(), norm(b).split()
    if not a or not b: return float(a == b)
    common = sum(min(a.count(w), b.count(w)) for w in set(a))
    if not common: return 0.0
    p, r = common / len(a), common / len(b)
    return 2 * p * r / (p + r)

def auc(pos, neg):
    if not pos or not neg: return float("nan")
    w = sum((p > n) + 0.5 * (p == n) for p in pos for n in neg)
    return w / (len(pos) * len(neg))
