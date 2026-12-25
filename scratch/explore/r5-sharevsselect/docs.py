# Document statistics for the two tasks of the running test, and a BM25 proxy for the size of the union
# of the passages retrieved for m questions (the real arms use bge-m3; no server was contacted here).
# usage: python3 -I docs.py
import json, collections, math, random, re, statistics as st
ROOT = "/home/mikolajsemeniuk/Projects/inferenceoptimizationbench/datasets/zai-org/LongBench/data/"
CPT = 4.4          # characters per token, as in cmd/research/fork
BUDGET = 3000

def chunks(text, n=100):  # port of pkg/promptcompress.Chunks
    out, cur, words = [], [], 0
    for line in text.split("\n"):
        w = len(line.split())
        if words > 0 and words + w > n:
            out.append("\n".join(cur)); cur, words = [], 0
        cur.append(line); words += w
    if words > 0: out.append("\n".join(cur))
    return out

def kept(ch, scores, budget):  # port of promptcompress.Kept
    order = sorted(range(len(ch)), key=lambda i: -scores[i])
    keep = [False] * len(ch)
    for i in order:
        if len(ch[i]) <= budget: keep[i] = True; budget -= len(ch[i])
    return keep

tok = lambda s: re.findall(r"[a-z0-9]+", s.lower())
def bm25(q, ch, k1=1.5, b=0.75):
    docs = [tok(c) for c in ch]; n = len(docs); avg = sum(map(len, docs)) / max(n, 1)
    df = collections.Counter(w for d in docs for w in set(d))
    out = []
    for d in docs:
        tf = collections.Counter(d); s = 0.0
        for w in set(tok(q)):
            if w in tf:
                idf = math.log(1 + (n - df[w] + 0.5) / (df[w] + 0.5))
                s += idf * tf[w] * (k1 + 1) / (tf[w] + k1 * (1 - b + b * len(d) / avg))
        out.append(s)
    return out

def load(sub):
    rows = [json.loads(l) for l in open(ROOT + sub + ".jsonl")]
    docs = collections.OrderedDict()
    for r in rows:
        if len(r["context"]) <= 100_000: docs.setdefault(r["context"], []).append(r["input"])
    return list(docs.items())

if __name__ == "__main__":
    random.seed(1)
    for sub in ["narrativeqa", "qmsum"]:
        docs = load(sub)
        print(f"== {sub}: {len(docs)} documents, {sum(len(q) for _, q in docs)} questions")
        print(" doc  tokens~  m  chunks  maxchunk_tok  select_tok  union_tok(all m)  union/doc   union by m' (random subsets): 2 3 4 6 8 12")
        agg = collections.defaultdict(list)
        for d, (text, qs) in enumerate(docs):
            ch = chunks(text); D = len(text) / CPT
            keeps = [kept(ch, bm25(q, ch), int(BUDGET * CPT)) for q in qs]
            size = lambda keep: sum(len(c) for c, k in zip(ch, keep) if k) / CPT
            sel = st.mean(size(k) for k in keeps)
            union = lambda ks: size([any(k[i] for k in ks) for i in range(len(ch))])
            bym = []
            for mm in (2, 3, 4, 6, 8, 12):
                if mm <= len(qs):
                    u = st.mean(union(random.sample(keeps, mm)) for _ in range(20)); bym.append(f"{u:6.0f}"); agg[(sub, mm)].append(u / min(D, 1e9))
                else: bym.append("     -")
            print(f" {d:3d} {D:8.0f} {len(qs):3d} {len(ch):6d} {max(len(c) for c in ch)/CPT:10.0f} {sel:10.0f} {union(keeps):12.0f} {union(keeps)/D:12.2f}      {' '.join(bym)}")
        for mm in (2, 3, 4, 6, 8, 12):
            v = agg[(sub, mm)]
            if v: print(f"  union / document at m'={mm}: mean {st.mean(v):.2f} over {len(v)} documents")
