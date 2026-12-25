"""Offline check for candidate "cite-then-evict".

Question: when the model thinks on the full document, does its own thinking name the passages it needs,
how early, how many tokens do those passages hold, and do they contain the gold answer more often than
a question-only retriever at the same token budget?

Data: output/explore/reread/full/think/longbench-*.jsonl (300 grid questions) + LongBench documents.
Usage: python3 -I cite.py [arm]      (arm defaults to full)
"""
import json
import math
import random
import re
import sys
from collections import Counter

ROOT = "/home/mikolajsemeniuk/Projects/inferenceoptimizationbench/"
TASKS = ["hotpotqa", "2wikimqa", "musique"]
CPT = 4.4  # characters per token, LongBench English (same constant as cmd/bench/promptcompress)


def norm(s):
    s = s.lower()
    s = re.sub(r"\b(a|an|the)\b", " ", s)
    s = re.sub(r"[^a-z0-9 ]", " ", s)
    return " ".join(s.split())


def load_docs():
    docs = {}
    for t in TASKS:
        for line in open(ROOT + f"datasets/zai-org/LongBench/data/{t}.jsonl"):
            r = json.loads(line)
            docs[f"longbench-{t}-{r['_id']}"] = r
    return docs


def passages(context):
    """Split a LongBench multi-document context into (number, title, text)."""
    parts = re.split(r"(?m)^Passage (\d+):\n", context)
    out = []
    for i in range(1, len(parts), 2):
        text = parts[i + 1]
        title = text.split("\n", 1)[0].strip()
        out.append((int(parts[i]), title, text))
    return out


def cited(reasoning, ps, upto_chars=None):
    """Passage numbers named in the thinking (by 'Passage N' or by exact title), with first char offset."""
    text = reasoning if upto_chars is None else reasoning[:upto_chars]
    first = {}
    for m in re.finditer(r"[Pp]assages?\s+((?:\d+(?:\s*(?:,|and|or|&|-|to)\s*)?)+)", text):
        for n in re.findall(r"\d+", m.group(1)):
            first.setdefault(int(n), m.start())
    low = text.lower()
    for n, title, _ in ps:
        t = title.lower()
        if len(t) >= 6:
            k = low.find(t)
            if k >= 0:
                first[n] = min(first.get(n, k), k)
    valid = {n for n, _, _ in ps}
    return {n: k for n, k in first.items() if n in valid}


def bm25_chunks(question, chunks):
    toks = [re.findall(r"[a-z0-9]+", c.lower()) for c in chunks]
    q = re.findall(r"[a-z0-9]+", question.lower())
    df = Counter(w for t in toks for w in set(t))
    n, avg = len(chunks), sum(len(t) for t in toks) / max(1, len(chunks))
    out = []
    for t in toks:
        tf = Counter(t)
        s = 0.0
        for w in q:
            if w in tf:
                idf = math.log(1 + (n - df[w] + 0.5) / (df[w] + 0.5))
                s += idf * tf[w] * 2.2 / (tf[w] + 1.2 * (0.25 + 0.75 * len(t) / avg))
        out.append(s)
    return out


def chunks(text, n=100):
    out, cur, words = [], [], 0
    for line in text.split("\n"):
        w = len(line.split())
        if words > 0 and words + w > n:
            out.append("\n".join(cur))
            cur, words = [], 0
        cur.append(line)
        words += w
    if words:
        out.append("\n".join(cur))
    return out


def keep_budget(items, scores, budget_chars):
    order = sorted(range(len(items)), key=lambda i: -scores[i])
    keep = set()
    for i in order:
        if len(items[i]) <= budget_chars:
            keep.add(i)
            budget_chars -= len(items[i])
    return [items[i] for i in sorted(keep)]


def has_answer(texts, answers):
    blob = norm(" ".join(texts))
    return any(norm(a) and norm(a) in blob for a in answers)


def boot(xs, n=2000, seed=1):
    r = random.Random(seed)
    m = len(xs)
    means = sorted(sum(xs[r.randrange(m)] for _ in range(m)) / m for _ in range(n))
    return means[int(0.025 * n)], means[int(0.975 * n)]


def rows(arm):
    out = []
    for t in TASKS:
        for line in open(ROOT + f"output/explore/reread/{arm}/think/longbench-{t}.jsonl"):
            out.append(json.loads(line))
    return out


def main():
    arm = sys.argv[1] if len(sys.argv) > 1 else "full"
    docs = load_docs()
    data = rows(arm)
    recs = []
    for r in data:
        d = docs[r["id"]]
        ps = passages(d["context"])
        reasoning = r.get("reasoning") or ""
        rt = max(1, r.get("reasoning_tokens") or 1)
        cpt_think = len(reasoning) / rt if reasoning else 4.0
        c = cited(reasoning, ps)
        by_n = {n: text for n, _, text in ps}
        kept_chars = sum(len(by_n[n]) for n in c)
        yesno = all(norm(a) in ("yes", "no") for a in d["answers"])
        rec = {
            "id": r["id"], "task": r["task"], "score": r["score"], "rt": rt, "n_pass": len(ps),
            "doc_tok": len(d["context"]) / CPT, "n_cited": len(c), "kept_tok": kept_chars / CPT,
            "yesno": yesno, "ans_in_doc": has_answer([d["context"]], d["answers"]),
            "ans_in_cited": has_answer([by_n[n] for n in c], d["answers"]),
            "first_tok": {n: k / cpt_think for n, k in c.items()},
        }
        # question-only BM25 over ~100-word chunks at the same budget as the cited passages, and at fixed budgets
        ch = chunks(d["context"])
        sc = bm25_chunks(d["input"], ch)
        rec["ans_in_bm25_same"] = has_answer(keep_budget(ch, sc, max(kept_chars, 1)), d["answers"])
        for b in (1000, 2000, 3000):
            rec[f"ans_in_bm25_{b}"] = has_answer(keep_budget(ch, sc, int(b * CPT)), d["answers"])
        # BM25 over whole passages at the same budget
        pt = [text for _, _, text in ps]
        scp = bm25_chunks(d["input"], pt)
        rec["ans_in_bm25pass_same"] = has_answer(keep_budget(pt, scp, max(kept_chars, 1)), d["answers"])
        for cut in (100, 150, 200, 300, 500):
            cc = {n for n, k in rec["first_tok"].items() if k <= cut}
            rec[f"cited_{cut}"] = len(cc)
            rec[f"kept_{cut}"] = sum(len(by_n[n]) for n in cc) / CPT
            rec[f"ans_{cut}"] = has_answer([by_n[n] for n in cc], d["answers"])
            rec[f"frac_{cut}"] = len(cc) / len(c) if c else None
        recs.append(rec)
    json.dump(recs, open(ROOT + f"scratch/explore/r3-gaps/cite_{arm}.json", "w"))

    def mean(xs):
        xs = [x for x in xs if x is not None]
        return sum(xs) / len(xs) if xs else float("nan")

    print(f"arm={arm} n={len(recs)}")
    for task in ["all"] + ["longbench-" + t for t in TASKS]:
        rs = [x for x in recs if task == "all" or x["task"] == task]
        print(f"\n== {task} n={len(rs)}")
        print(f"passages per doc {mean([x['n_pass'] for x in rs]):.1f}, doc tokens {mean([x['doc_tok'] for x in rs]):.0f}, thinking tokens {mean([x['rt'] for x in rs]):.0f}")
        print(f"questions whose thinking names >=1 passage: {mean([x['n_cited'] > 0 for x in rs]):.3f}")
        print(f"passages named (all thinking): mean {mean([x['n_cited'] for x in rs]):.2f}, tokens in them {mean([x['kept_tok'] for x in rs]):.0f} "
              f"(median {sorted(x['kept_tok'] for x in rs)[len(rs)//2]:.0f}), share of doc {mean([x['kept_tok']/x['doc_tok'] for x in rs]):.3f}")
        for cut in (100, 150, 200, 300, 500):
            print(f"  by thinking token {cut}: named {mean([x[f'cited_{cut}'] for x in rs]):.2f} passages, {mean([x[f'kept_{cut}'] for x in rs]):.0f} tokens, "
                  f"share of final named set {mean([x[f'frac_{cut}'] for x in rs]):.2f}, >=1 named {mean([x[f'cited_{cut}']>0 for x in rs]):.2f}")
        span = [x for x in rs if not x["yesno"] and x["ans_in_doc"]]
        print(f"span questions with the gold answer string somewhere in the document: n={len(span)}")
        for key, label in [("ans_in_cited", "named passages (all thinking)"), ("ans_in_bm25_same", "BM25 chunks, same tokens"),
                           ("ans_in_bm25pass_same", "BM25 whole passages, same tokens"), ("ans_in_bm25_1000", "BM25 chunks 1000 tok"),
                           ("ans_in_bm25_2000", "BM25 chunks 2000 tok"), ("ans_in_bm25_3000", "BM25 chunks 3000 tok"),
                           ("ans_150", "named by token 150"), ("ans_300", "named by token 300"), ("ans_500", "named by token 500")]:
            xs = [float(x[key]) for x in span]
            lo, hi = boot(xs)
            print(f"  answer string inside {label:34s}: {mean(xs):.3f} [{lo:.3f}, {hi:.3f}]")
        d = [float(x["ans_in_cited"]) - float(x["ans_in_bm25_same"]) for x in span]
        lo, hi = boot(d)
        print(f"  named minus BM25 chunks at the same tokens: {mean(d):+.3f} [{lo:+.3f}, {hi:+.3f}]")
        good = [x for x in span if x["score"] >= 0.5]
        bad = [x for x in span if x["score"] < 0.5]
        print(f"  when the answer was right (n={len(good)}): answer in named passages {mean([x['ans_in_cited'] for x in good]):.3f}; when wrong (n={len(bad)}): {mean([x['ans_in_cited'] for x in bad]):.3f}")


if __name__ == "__main__":
    main()
