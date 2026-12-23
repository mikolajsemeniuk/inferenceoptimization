# Temporal and popularity structure of the vCache streams (classes from ID_Set / id_set).
# python3 -I stream_structure.py
import json, math, random, collections, statistics as st

def load(name, key):
    cls = []
    for l in open(f"{name}.meta.jsonl"):
        cls.append(json.loads(l)[key])
    return cls

def gaps(cls):
    last, g = {}, []
    for i, c in enumerate(cls):
        if c in last:
            g.append(i - last[c])
        last[c] = i
    return g

def burst(cls):
    # per-class burstiness B=(sd-mean)/(sd+mean) of inter-arrival gaps, classes with >=10 occurrences
    pos = collections.defaultdict(list)
    for i, c in enumerate(cls):
        pos[c].append(i)
    bs = []
    for c, p in pos.items():
        if len(p) >= 10:
            g = [b - a for a, b in zip(p, p[1:])]
            m, s = st.mean(g), st.pstdev(g)
            bs.append((s - m) / (s + m))
    return st.mean(bs), len(bs)

def lru_hits(cls, M):
    od, hits = collections.OrderedDict(), 0
    for c in cls:
        if c in od:
            hits += 1
            od.move_to_end(c)
        else:
            od[c] = 1
            if len(od) > M:
                od.popitem(last=False)
    return hits / len(cls)

def lfu_static_hits(cls, M):
    # hot set chosen from the first half (top-M classes by count), evaluated on the second half
    h = len(cls) // 2
    cnt = collections.Counter(cls[:h])
    hot = {c for c, _ in cnt.most_common(M)}
    return sum(c in hot for c in cls[h:]) / (len(cls) - h)

for name, key in [("lmarena", "ID_Set"), ("search", "id_set"), ("search", "cluster_id")]:
    cls = load(name, key)
    n = len(cls)
    cnt = collections.Counter(cls)
    sizes = sorted(cnt.values(), reverse=True)
    print(f"\n=== {name} / {key}: n={n} classes={len(cnt)}")
    print("  class size: max", sizes[0], "median", st.median(sizes), "mean %.1f" % st.mean(sizes),
          "singletons", sum(s == 1 for s in sizes), "(%.1f%% of requests)" % (100 * sum(s == 1 for s in sizes) / n))
    for top in (10, 100, 1000):
        print(f"  top-{top} classes cover {100*sum(sizes[:top])/n:.1f}% of requests")
    # Zipf: OLS of log size on log rank over ranks 1..R
    for R in (100, 1000, len(sizes)):
        R = min(R, len(sizes))
        xs = [math.log(r + 1) for r in range(R)]; ys = [math.log(s) for s in sizes[:R]]
        mx, my = st.mean(xs), st.mean(ys)
        b = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sum((x - mx) ** 2 for x in xs)
        print(f"  Zipf slope over top {R} ranks: {-b:.2f}")
    # gini
    s = sorted(sizes); cum = 0; tot = sum(s); g = 0
    for i, x in enumerate(s):
        g += (2 * (i + 1) - len(s) - 1) * x
    print("  Gini of class sizes: %.3f" % (g / (len(s) * tot)))
    # temporal: gaps vs shuffle
    g = gaps(cls)
    rng = random.Random(1)
    sh_meds, sh_short, sh_b = [], [], []
    for _ in range(5):
        s2 = cls[:]; rng.shuffle(s2)
        g2 = gaps(s2)
        sh_meds.append(st.median(g2)); sh_short.append(sum(x <= 100 for x in g2) / len(g2)); sh_b.append(burst(s2)[0])
    b, nb = burst(cls)
    print(f"  repeat gaps: n={len(g)} median {st.median(g)} (shuffled {st.mean(sh_meds):.0f}); share<=100: {100*sum(x<=100 for x in g)/len(g):.2f}% (shuffled {100*st.mean(sh_short):.2f}%)")
    print(f"  burstiness B (classes>=10, n={nb}): {b:.3f} (shuffled {st.mean(sh_b):.3f} +- {st.pstdev(sh_b):.3f}); B=0 is Poisson")
    # new-class rate by decile
    seen, firsts = set(), []
    for c in cls:
        firsts.append(c not in seen); seen.add(c)
    dec = [100 * sum(firsts[k * n // 10:(k + 1) * n // 10]) / (n // 10) for k in range(10)]
    print("  % requests that open a new class, by stream decile:", " ".join(f"{d:.1f}" for d in dec))
    # shuffled expectation of new-class share in the last decile
    s2 = cls[:]; rng.shuffle(s2); seen = set(); f2 = []
    for c in s2:
        f2.append(c not in seen); seen.add(c)
    print("    shuffled last decile: %.1f" % (100 * sum(f2[9 * n // 10:]) / (n // 10)))
    # drift: first vs second half
    h = n // 2
    c1, c2 = collections.Counter(cls[:h]), collections.Counter(cls[h:])
    keys = list(cnt)
    xs = [c1[k] for k in keys]; ys = [c2[k] for k in keys]
    mx, my = st.mean(xs), st.mean(ys)
    r = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / math.sqrt(sum((x - mx) ** 2 for x in xs) * sum((y - my) ** 2 for y in ys))
    print(f"  class count first half vs second half: Pearson r={r:.3f}; second-half requests whose class was seen in first half: {100*sum(c in c1 for c in cls[h:])/(n-h):.1f}%")
    # ceiling and small caches
    print("  oracle (class seen before) hit ceiling: %.1f%%" % (100 * (n - len(cnt)) / n))
    for M in (10, 100, 1000, 10000):
        print(f"  cache of {M} classes: LRU hit {100*lru_hits(cls, M):.1f}%, static hot set from first half (eval second half) {100*lfu_static_hits(cls, M):.1f}%")

# classification: dataset mix over time
rows = [json.loads(l) for l in open("classification.meta.jsonl")]
n = len(rows)
mix = collections.Counter(r["dataset_name"] for r in rows)
print("\n=== classification: n=%d datasets" % n, dict(mix))
for k in range(10):
    c = collections.Counter(r["dataset_name"] for r in rows[k * n // 10:(k + 1) * n // 10])
    print("  decile", k, {d: c[d] for d in mix})
lab = collections.Counter((r["dataset_name"], r["response_llama_3_8b"].strip().lower()[:30]) for r in rows)
print("  labels (llama 8b):", lab.most_common(40))
