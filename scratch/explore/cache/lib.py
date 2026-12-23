# shared helpers (standard library only)
import json, math, random, re, collections

def load_meta(name, fields=None):
    rows = []
    for l in open(f"{name}.meta.jsonl"):
        r = json.loads(l)
        rows.append({k: r.get(k) for k in fields} if fields else r)
    return rows

def load_knn(name):
    return [json.loads(l) for l in open(f"{name}.knn.jsonl")]

def auc(scores, labels):
    """P(score of a positive > score of a negative), ties count half."""
    o = sorted(range(len(scores)), key=lambda i: scores[i])
    rs, i, P = 0.0, 0, sum(labels)
    while i < len(o):
        j = i
        while j < len(o) and scores[o[j]] == scores[o[i]]:
            j += 1
        r = (i + j + 1) / 2
        for k in range(i, j):
            if labels[o[k]]:
                rs += r
        i = j
    N = len(labels) - P
    return (rs - P * (P + 1) / 2) / (P * N) if P and N else float("nan")

def boot(n, fn, B=300, seed=1):
    """bootstrap CI of fn(list of indices)"""
    rng = random.Random(seed); out = []
    for _ in range(B):
        out.append(fn([rng.randrange(n) for _ in range(n)]))
    out.sort()
    return out[int(.025 * B)], out[int(.975 * B) - 1]

def best_threshold(scores, labels, max_err, total=None):
    """largest hit set {score>=t} with wrong/total <= max_err; returns (t, hits, wrong)"""
    total = total or len(scores)
    o = sorted(range(len(scores)), key=lambda i: -scores[i])
    best, hits, wrong, i = (float("inf"), 0, 0), 0, 0, 0
    while i < len(o):
        j = i
        while j < len(o) and scores[o[j]] == scores[o[i]]:
            hits += 1; wrong += (not labels[o[j]]); j += 1
        if wrong / total <= max_err:
            best = (scores[o[i]], hits, wrong)
        i = j
    return best

def apply_threshold(scores, labels, t):
    hits = sum(s >= t for s in scores); wrong = sum(s >= t and not l for s, l in zip(scores, labels))
    return hits, wrong

NUM = re.compile(r"\d+(?:[.,]\d+)*")
def numbers(text):
    return collections.Counter(m.replace(",", "") for m in NUM.findall(text))
WORD = re.compile(r"[A-Za-z][A-Za-z']+|\d+(?:[.,]\d+)*")
def tokens(text):
    return [w.lower() for w in WORD.findall(text)]
