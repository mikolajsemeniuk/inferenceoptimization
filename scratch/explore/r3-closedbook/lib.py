# Shared loading for the closed-book study: grid rows joined with the LongBench documents, step-law cost.
import json, glob, re, string, random, os
REPO = "/home/mikolajsemeniuk/Projects/inferenceoptimizationbench/"
OUT = REPO + "output/explore/"
TASKS = ["hotpotqa", "2wikimqa", "musique"]
mean = lambda x: sum(x) / len(x) if x else float("nan")

def load(tag, mode="think", base="reread"):
    rows = {}
    for f in glob.glob(f"{OUT}{base}/{tag}/{mode}/longbench-*.jsonl"):
        for l in open(f):
            r = json.loads(l); rows[r["id"]] = r
    return rows

def docs():
    d = {}
    for t in TASKS:
        for l in open(f"{REPO}datasets/zai-org/LongBench/data/{t}.jsonl"):
            r = json.loads(l)
            d[f"longbench-{t}-{r['_id']}"] = {"context": r["context"], "question": r["input"], "answers": r["answers"]}
    return d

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

# Step law (BRIEF3): step_ms = 36.2 + 0.32 k + 0.619 k C ; one step gives one token to each of k slots.
def tok_ms(k, C):  # server milliseconds charged to ONE generated token of a stream with context C (thousand tokens), k busy slots
    return 36.2 / k + 0.32 + 0.619 * C
PREFILL = {1: 2700, 2: 2700, 4: 2200, 8: 1750, 12: 1500}  # tokens/s of the whole server
def prefill_s(P, k): return P / PREFILL[k]
def decode_s(P, T, k):  # T tokens after a prompt of P tokens; context grows from P to P+T
    return T * tok_ms(k, (P + T / 2) / 1000) / 1000

def boot(vals, n=2000, seed=1):
    rnd = random.Random(seed); m = len(vals); out = []
    for _ in range(n):
        out.append(sum(vals[rnd.randrange(m)] for _ in range(m)) / m)
    out.sort(); return out[int(0.025 * n)], out[int(0.975 * n)]

def kind(q, answers):
    ql, a = q.lower(), answers[0].lower().strip()
    if a in ("yes", "no"): return "yes/no"
    if re.search(r"\b(or)\b", ql) and re.match(r"^(which|who|what|where|are|is|was|were|did|do|does)\b", ql) and any(norm(a) in norm(q) for a in answers): return "A or B"
    if re.search(r"\d", a): return "date/number"
    if ql.startswith("when") or "what year" in ql or "what date" in ql: return "date/number"
    if ql.startswith("where") or "place of" in ql or "country" in ql: return "place"
    if ql.startswith("who") or "father" in ql or "mother" in ql or "director" in ql or "spouse" in ql: return "person"
    return "other"
