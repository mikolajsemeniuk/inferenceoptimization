# Can a cheap lexical check replace the LLM yes/no gate ("same problem reworded?") on recorded pairs?
# Data: output/votedata/{gsmsym,mmlupro}/gate.jsonl (pairs judged by Qwen3-8B, truth = same class) + variants.jsonl.
# python3 -I gate_lexical.py
import json, re, random, collections, statistics as st
R = "../../../output/votedata/"
WORDNUM = {w: i for i, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty".split())}
WORDNUM.update({"thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90, "hundred": 100, "thousand": 1000, "half": 0.5, "twice": 2, "double": 2, "triple": 3, "dozen": 12, "quarter": 0.25, "thrice": 3})
STOP = set("a an the of to in on at for and or is are was were be been it its that this which what how many much does do did with by from as each every per total combined if then than has have had will would can their his her they he she you your there who whose whom".split())

def body(text):
    return text.split("\n\nSolve the problem")[0].split("\n\nFinish with")[0]

def nums(text, words=False):
    out = collections.Counter()
    for m in re.findall(r"\d[\d,]*(?:\.\d+)?", text):
        x = m.replace(",", "").rstrip(".")
        try:
            out[float(x)] += 1
        except ValueError:
            pass
    if words:
        for w in re.findall(r"[a-z]+", text.lower()):
            if w in WORDNUM:
                out[float(WORDNUM[w])] += 1
    return out

def caps(text):
    # capitalised tokens not at sentence start = names/entities (crude)
    toks = re.findall(r"[A-Za-z][A-Za-z'\-]+", text)
    ent = set()
    for m in re.finditer(r"(?<![.?!]\s)(?<!^)\b([A-Z][a-z]+)\b", text):
        ent.add(m.group(1))
    first = re.match(r"\s*([A-Z][a-z]+)", text)
    if first and first.group(1).lower() not in STOP:
        ent.add(first.group(1))
    return ent

def content(text):
    return {w for w in re.findall(r"[a-z]+", text.lower()) if w not in STOP and len(w) > 2}

def jac(a, b):
    return len(a & b) / max(1, len(a | b))

def auc(pos, neg):
    allv = sorted([(v, 1) for v in pos] + [(v, 0) for v in neg])
    # rank-sum with ties
    ranks, i = {}, 0
    rs = 0.0
    while i < len(allv):
        j = i
        while j < len(allv) and allv[j][0] == allv[i][0]:
            j += 1
        r = (i + j + 1) / 2
        rs += r * sum(l for _, l in allv[i:j])
        i = j
    return (rs - len(pos) * (len(pos) + 1) / 2) / (len(pos) * len(neg))

def boot(pairs, fn, B=1000, seed=1):
    rng = random.Random(seed); vals = []
    for _ in range(B):
        s = [pairs[rng.randrange(len(pairs))] for _ in pairs]
        vals.append(fn(s))
    vals.sort()
    return vals[int(.025 * B)], vals[int(.975 * B)]

for task in ("gsmsym", "mmlupro"):
    V = {}
    for l in open(R + task + "/variants.jsonl"):
        v = json.loads(l); V[v["id"]] = v
    G = [json.loads(l) for l in open(R + task + "/gate.jsonl")]
    rows = []
    for g in G:
        a, b = V[g["query"]], V[g["candidate"]]
        ta, tb = body(a["text"]), body(b["text"])
        kind = "paraphrase" if g["truth"] else ("nearmiss" if a["problem"] == b["problem"] else "unrelated")
        na, nb = nums(ta), nums(tb)
        nwa, nwb = nums(ta, True), nums(tb, True)
        rows.append(dict(kind=kind, truth=g["truth"], gate=g["same"], sim=g["similarity"], lat=g["latency_s"],
                         numeq=na == nb, numeq_w=nwa == nwb, numset=set(na) == set(nb),
                         numjac=jac(set(na), set(nb)), enteq=caps(ta) == caps(tb), entjac=jac(caps(ta), caps(tb)),
                         cjac=jac(content(ta), content(tb)), nnum=len(na), a=ta, b=tb))
    n = len(rows)
    kinds = collections.Counter(r["kind"] for r in rows)
    print(f"\n=== {task}: pairs n={n} {dict(kinds)}; gate latency mean {st.mean(r['lat'] for r in rows):.2f}s")
    def report(name, pred):
        tp = sum(pred(r) and r["truth"] for r in rows); fp = sum(pred(r) and not r["truth"] for r in rows)
        P = sum(r["truth"] for r in rows); N = n - P
        fpk = {k: sum(pred(r) for r in rows if r["kind"] == k) / max(1, kinds[k]) for k in kinds}
        acc_fn = lambda s: sum(pred(r) == r["truth"] for r in s) / len(s)
        lo, hi = boot(rows, acc_fn, 400)
        print(f"  {name:38s} accept paraphrase {100*tp/P:5.1f}% (n={P}) | accept nearmiss {100*fpk.get('nearmiss',0):5.2f}% (n={kinds.get('nearmiss',0)}) | accept unrelated {100*fpk.get('unrelated',0):5.2f}% (n={kinds.get('unrelated',0)}) | acc {100*acc_fn(rows):.2f} [{100*lo:.2f},{100*hi:.2f}]")
    report("LLM gate (Qwen3-8B nothink)", lambda r: r["gate"])
    for t in (0.90, 0.93, 0.95):
        report(f"similarity >= {t}", lambda r, t=t: r["sim"] >= t)
    report("number multiset equal (digits)", lambda r: r["numeq"])
    report("number multiset equal (+number words)", lambda r: r["numeq_w"])
    report("number set equal", lambda r: r["numset"])
    report("number set equal AND sim>=0.80", lambda r: r["numset"] and r["sim"] >= 0.80)
    report("number set equal AND sim>=0.85", lambda r: r["numset"] and r["sim"] >= 0.85)
    report("numjac>=0.6 AND sim>=0.85", lambda r: r["numjac"] >= 0.6 and r["sim"] >= 0.85)
    report("entities equal AND sim>=0.85", lambda r: r["enteq"] and r["sim"] >= 0.85)
    report("numset equal AND entjac>=0.5 AND sim>=.8", lambda r: r["numset"] and r["entjac"] >= 0.5 and r["sim"] >= 0.8)
    for feat in ("sim", "numjac", "entjac", "cjac"):
        pos = [r[feat] for r in rows if r["kind"] == "paraphrase"]
        for nk in ("nearmiss", "unrelated"):
            neg = [r[feat] for r in rows if r["kind"] == nk]
            if neg:
                print(f"    AUC {feat} paraphrase vs {nk}: {auc(pos, neg):.4f}")
    # what the lexical check gets wrong
    bad = [r for r in rows if r["truth"] and not r["numset"]]
    print(f"  paraphrases with a different digit-number set: {len(bad)}; examples:")
    for r in bad[:3]:
        print("     A:", r["a"][:230].replace("\n", " ")); print("     B:", r["b"][:230].replace("\n", " "))
    bad = [r for r in rows if not r["truth"] and r["numset"] and r["sim"] >= 0.8]
    print(f"  non-equivalent pairs with equal number set and sim>=0.8: {len(bad)}")
    for r in bad[:3]:
        print("     A:", r["a"][:230].replace("\n", " ")); print("     B:", r["b"][:230].replace("\n", " "))
    gbad = [r for r in rows if r["gate"] != r["truth"]]
    print(f"  LLM gate mistakes: {len(gbad)} (false accept {sum(r['gate'] for r in gbad)}, false reject {sum(not r['gate'] for r in gbad)}); of the false rejects, numset-equal: {sum(r['numset'] for r in gbad if not r['gate'])}")
