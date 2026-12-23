# Classification stream: the "ground truth" of a cache hit is the small model's own answer (llama-3-8b).
# Use llama-3-70b as a proxy for the truth: when the cache "errs" (neighbour's 8b answer != own 8b answer),
# who is right according to 70b, the cache or the model? Is a k-nearest vote over cached answers better than the model?
# python3 -I classif_noise.py
import sys, os, json, re, collections, random, statistics as st
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lib import *
def norm(s):
    s = "".join(ch.lower() for ch in s if ch.isalnum() or ch.isspace())
    return " ".join(re.sub(r"\b(a|an|the)\b", " ", s).split())
meta = load_meta("classification", ["dataset_name", "prompt", "response_llama_3_8b", "response_llama_3_70b", "response_llama_3_70b_vllm",
                                    "response_llama_3_8b_lat", "response_llama_3_70b_lat"])
n = len(meta)
a8 = [norm(m["response_llama_3_8b"]) for m in meta]; a70 = [norm(m["response_llama_3_70b"]) for m in meta]; a70v = [norm(m["response_llama_3_70b_vllm"]) for m in meta]
ds = [m["dataset_name"] for m in meta]
print(f"n={n}")
for d in ["ALL"] + sorted(set(ds)):
    idx = [i for i in range(n) if d == "ALL" or ds[i] == d]
    print(f"  {d:22s} n={len(idx):5d} | 8b == 70b: {100*sum(a8[i]==a70[i] for i in idx)/len(idx):5.1f}% | 70b == 70b(vllm rerun): {100*sum(a70[i]==a70v[i] for i in idx)/len(idx):5.1f}% | 8b == 70b(vllm): {100*sum(a8[i]==a70v[i] for i in idx)/len(idx):5.1f}% | distinct 8b answers {len(set(a8[i] for i in idx))}, 70b {len(set(a70[i] for i in idx))}")
# exact duplicate prompts with different answers (model inconsistency on identical input)
by = collections.defaultdict(list)
for i, m in enumerate(meta): by[m["prompt"]].append(i)
dup = [v for v in by.values() if len(v) > 1]
pairs = sum(len(v) - 1 for v in dup); incons = sum(a8[v[0]] != a8[k] for v in dup for k in v[1:])
print(f"  exact duplicate prompts: {len(dup)} texts, {pairs} repeats; repeats whose 8b answer differs from the first occurrence: {incons} ({100*incons/max(1,pairs):.1f}%)")

knn = load_knn("classification")
half = n // 2
rows = []
for k in knn:
    i = k["i"]
    if i < half or not k["all"]: continue
    nb = k["all"]
    j1, s1 = nb[0]
    votes = collections.Counter(a8[j] for j, _ in nb[:5]); v5, c5 = votes.most_common(1)[0]
    votes11 = collections.Counter(a8[j] for j, _ in nb[:11]); v11, c11 = votes11.most_common(1)[0]
    rows.append(dict(i=i, s1=s1, s5=nb[min(4, len(nb)-1)][1], nn=a8[j1], v5=v5, c5=c5, v11=v11, c11=c11, own=a8[i], ref=a70[i], ref2=a70v[i], d=ds[i]))
N = len(rows)
print(f"\nsecond half, cache = every earlier request (n={N}); proxy truth = llama-3-70b")
print(f"  model (8b) agrees with 70b: {100*sum(r['own']==r['ref'] for r in rows)/N:.2f}%")
print("  nearest-neighbour similarity bin | n | vCache-style error (nn answer != own 8b) | own 8b == 70b | nn answer == 70b | 5-NN majority == 70b | when nn != own: nn right / own right / neither (per 70b)")
for lo, hi in [(0, .7), (.7, .75), (.75, .8), (.8, .85), (.85, .9), (.9, .95), (.95, 1.01)]:
    s = [r for r in rows if lo <= r["s1"] < hi]
    if not s: continue
    dis = [r for r in s if r["nn"] != r["own"]]
    nr = sum(r["nn"] == r["ref"] for r in dis); orr = sum(r["own"] == r["ref"] for r in dis)
    print(f"    {lo:.2f}-{hi:.2f} | {len(s):5d} | {100*len(dis)/len(s):5.1f}% | {100*sum(r['own']==r['ref'] for r in s)/len(s):5.1f}% | {100*sum(r['nn']==r['ref'] for r in s)/len(s):5.1f}% | {100*sum(r['v5']==r['ref'] for r in s)/len(s):5.1f}% | {nr}/{orr}/{len(dis)-nr-orr} of {len(dis)}")
dis = [r for r in rows if r["nn"] != r["own"]]
print(f"  all cache 'errors' (nn != own): {len(dis)} = {100*len(dis)/N:.1f}%; per 70b the CACHE was right in {100*sum(r['nn']==r['ref'] for r in dis)/len(dis):.1f}%, the MODEL in {100*sum(r['own']==r['ref'] for r in dis)/len(dis):.1f}%")
# agreement-gated serving: serve the 5-NN majority only if >=c of 5 neighbours agree and s5 >= t
print("  rule: serve the majority answer of the 5 nearest cached requests when at least c agree and the 5th similarity >= t")
print("     c  t    | served % | disagrees with own 8b (vCache error, % of stream) | accuracy vs 70b on served: cache / model on the same requests")
for c in (4, 5):
    for t in (0.0, 0.7, 0.75, 0.8, 0.85):
        s = [r for r in rows if r["c5"] >= c and r["s5"] >= t]
        if len(s) < 200: continue
        print(f"     {c}  {t:.2f} | {100*len(s)/N:5.1f}    | {100*sum(r['v5']!=r['own'] for r in s)/N:5.2f} | {100*sum(r['v5']==r['ref'] for r in s)/len(s):5.2f} / {100*sum(r['own']==r['ref'] for r in s)/len(s):5.2f}")
# same against the second 70b run (independent proxy)
s = [r for r in rows if r["c5"] >= 5 and r["s5"] >= 0.75]
if s:
    f = lambda idx: sum(s[k]["v5"] == s[k]["ref"] for k in idx) / len(idx) - sum(s[k]["own"] == s[k]["ref"] for k in idx) / len(idx)
    lo, hi = boot(len(s), f, B=500)
    print(f"  c=5,t=0.75: accuracy(cache vote) - accuracy(model) vs 70b = {100*f(range(len(s))):+.2f} pts [{100*lo:+.2f},{100*hi:+.2f}] n={len(s)}; vs the 70b vllm rerun: {100*(sum(r['v5']==r['ref2'] for r in s)-sum(r['own']==r['ref2'] for r in s))/len(s):+.2f} pts")
for d in sorted(set(ds)):
    s = [r for r in rows if r["d"] == d]
    s5 = [r for r in s if r["c5"] >= 5 and r["s5"] >= 0.75]
    print(f"  {d:22s} n={len(s)}: 1-NN 'error' {100*sum(r['nn']!=r['own'] for r in s)/len(s):.1f}% | model==70b {100*sum(r['own']==r['ref'] for r in s)/len(s):.1f}% | 5/5 vote (t=.75) served {100*len(s5)/len(s):.1f}% with cache==70b {100*sum(r['v5']==r['ref'] for r in s5)/max(1,len(s5)):.1f}% vs model==70b {100*sum(r['own']==r['ref'] for r in s5)/max(1,len(s5)):.1f}%")
