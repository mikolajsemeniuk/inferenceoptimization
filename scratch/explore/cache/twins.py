# Label noise in the vCache streams: identical prompts that carry DIFFERENT equivalence-class ids ("twin classes").
# Writes <stream>.merged.json: class id -> merged class id for three merge levels (norm, norm_or_knn, bag).
# python3 -I twins.py
import sys, os, json, re, collections, random, statistics as st
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lib import *

def norm(s):
    s = s.lower().replace("&gt;", " ")
    return " ".join(re.sub(r"[^a-z0-9\u00c0-\uffff]+", " ", s).split())

STOP = set("a an the of to in on at for and or is are do does can you i my me your with by from near how what s".split())
def stem(w):
    for suf in ("ies", "es", "s", "ing", "ed"):
        if len(w) > len(suf) + 2 and w.endswith(suf):
            return w[:-len(suf)]
    return w
def bag(s):
    # same content words in any order, plural/stop-word variants ignored ("chess against computer free download")
    return " ".join(sorted(stem(w) for w in norm(s).split() if w not in STOP))

class UF:
    def __init__(self): self.p = {}
    def find(self, x):
        self.p.setdefault(x, x)
        while self.p[x] != x:
            self.p[x] = self.p[self.p[x]]; x = self.p[x]
        return x
    def union(self, a, b):
        a, b = self.find(a), self.find(b)
        if a != b: self.p[max(a, b)] = min(a, b)

for name, key in [("lmarena", "ID_Set"), ("search", "id_set")]:
    meta = load_meta(name, ["prompt", key, "plen"])
    n = len(meta); cls = [m[key] for m in meta]
    sizes = collections.Counter(cls)
    print(f"\n=== {name}: n={n} classes={len(sizes)}")
    # level 0: exact string; level 1: normalised string (case, punctuation, the '>' quoting artefact)
    for lvl, f in [("exact string", lambda s: s.strip()), ("normalised string", norm), ("stemmed bag of words", bag)]:
        by = collections.defaultdict(set); cnt = collections.Counter()
        for m in meta:
            t = f(m["prompt"]); by[t].add(m[key]); cnt[t] += 1
        multi = {t for t, c in by.items() if len(c) > 1}
        req = sum(cnt[t] for t in multi)
        uf = UF()
        for c in sizes: uf.find(c)
        for t in multi:
            cs = sorted(by[t])
            for c in cs[1:]: uf.union(cs[0], c)
        comp = collections.defaultdict(list)
        for c in sizes: comp[uf.find(c)].append(c)
        twin_classes = sum(len(v) for v in comp.values() if len(v) > 1)
        twin_req = sum(sizes[c] for v in comp.values() if len(v) > 1 for c in v)
        big = sorted((len(v) for v in comp.values()), reverse=True)[:8]
        print(f"  [{lvl}] distinct texts {len(by)}; texts found in >=2 classes: {len(multi)} ({req} requests = {100*req/n:.2f}%)")
        print(f"      classes with at least one twin: {twin_classes} of {len(sizes)} ({100*twin_classes/len(sizes):.1f}%), holding {twin_req} requests ({100*twin_req/n:.1f}%); merged classes: {len(comp)}; largest merged groups (classes): {big}")
        if lvl == "stemmed bag of words":
            mergedb = {c: uf.find(c) for c in sizes}
        if lvl == "normalised string":
            merged0 = {c: uf.find(c) for c in sizes}
            ex = sorted(multi, key=lambda t: -len(by[t]))[:6]
            for t in ex:
                print(f"      e.g. {len(by[t])} classes share: {t[:110]!r}")
            # repeated identical text inside the same class (true exact repeats)
            same = sum(c - 1 for t, c in cnt.items())
            print(f"      requests that repeat an earlier normalised text exactly (any class): {same} ({100*same/n:.1f}%)")
    # level 2 (embedding): classes linked by >=3 causal kNN pairs with cosine >= 0.97 (near-identical wording); needs knn
    if os.path.exists(f"{name}.knn.jsonl"):
        links = collections.Counter(); hi = collections.Counter()
        nk = 0
        for l in open(f"{name}.knn.jsonl"):
            k = json.loads(l); nk += 1; i = k["i"]
            for j, s in k["all"]:
                if cls[j] != cls[i]:
                    if s >= 0.97: links[(min(cls[i], cls[j]), max(cls[i], cls[j]))] += 1
        uf2 = UF()
        for c in sizes: uf2.find(merged0[c])
        for c in sizes: uf2.union(c, merged0[c])
        for (a, b), c in links.items():
            if c >= 3: uf2.union(a, b)
        comp = collections.defaultdict(list)
        for c in sizes: comp[uf2.find(c)].append(c)
        twin_classes = sum(len(v) for v in comp.values() if len(v) > 1)
        twin_req = sum(sizes[c] for v in comp.values() if len(v) > 1 for c in v)
        print(f"  [normalised string OR >=3 cross-class pairs with cosine>=0.97] (kNN rows read: {nk}) classes with a twin: {twin_classes} ({100*twin_classes/len(sizes):.1f}%), requests {100*twin_req/n:.1f}%; merged classes {len(comp)}; largest {sorted((len(v) for v in comp.values()), reverse=True)[:8]}")
        merged2 = {c: uf2.find(c) for c in sizes}
    else:
        merged2 = merged0
    json.dump({"norm": {str(c): m for c, m in merged0.items()}, "norm_or_knn": {str(c): m for c, m in merged2.items()}, "bag": {str(c): m for c, m in mergedb.items()}}, open(f"{name}.merged.json", "w"))
