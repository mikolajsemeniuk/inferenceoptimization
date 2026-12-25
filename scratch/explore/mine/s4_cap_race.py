# Own candidates built on thinking LENGTH (most of the server time at low load is thinking tokens, and 30% of
# the questions spend 70% of them):
#  cap     : stop thinking after L tokens and give the no-thinking answer (taken from the no-thinking arm on the
#            same context; for budget arms a no-thinking arm of similar size is used as a PROXY)
#  hedge   : if arm A has not finished after L tokens, start arm B next to it; the first to finish answers
#  restart : if arm A has not finished after L tokens, kill it and run arm B
#  race    : hedge with L = 0
# usage: python3 -I s4_cap_race.py
import sys; sys.path.insert(0, "/home/mikolajsemeniuk/Projects/inferenceoptimizationbench/scratch/explore/mine")
from lib import *
import lib, itertools
SAME = {"full": "full", "embedding-0.50": "embedding-0.50", "embedding-0.25": "embedding-0.25", "embedding-0.10": "embedding-0.10", "embedding-0.05": "embedding-0.05"}
PROXY = {"embedding-b4500": "embedding-0.50", "embedding-b3000": "embedding-0.25", "embedding-b2000": "embedding-0.25", "embedding-b1000": "embedding-0.10"}
CAPS = [150, 250, 350, 450, 600, 800, 1000, 1500, 2000, 3000]
def cap(t, nt, L):
    pol = {}
    for k in KS:
        p = {}
        for i in IDS:
            r = T[t][i]; base = (EMBED_S if t != "full" else 0) + prefill(r["prompt_tokens"], k)
            if r["reasoning_tokens"] <= L: p[i] = (base + decode(r["prompt_tokens"], r["completion_tokens"], k), r["score"])
            else: p[i] = (base + decode(r["prompt_tokens"], L + N[nt][i]["completion_tokens"], k), N[nt][i]["score"])
        pol[k] = p
    return pol
def hedge(a, b, L, kill=False):
    pol = {}
    for k in KS:
        p = {}
        for i in IDS:
            ra, rb = T[a][i], T[b][i]; ca, cb = ra["completion_tokens"], rb["completion_tokens"]
            base = EMBED_S + prefill(ra["prompt_tokens"], k)
            if ca <= L: p[i] = (base + decode(ra["prompt_tokens"], ca, k), ra["score"]); continue
            base += prefill(rb["prompt_tokens"], k)
            if kill: p[i] = (base + decode(ra["prompt_tokens"], L, k) + decode(rb["prompt_tokens"], cb, k), rb["score"])
            elif ca <= L + cb: p[i] = (base + decode(ra["prompt_tokens"], ca, k) + decode(rb["prompt_tokens"], ca - L, k), ra["score"])
            else: p[i] = (base + decode(ra["prompt_tokens"], L + cb, k) + decode(rb["prompt_tokens"], cb, k), rb["score"])
        pol[k] = p
    return pol

print("== where the thinking tokens go (b3000) ==")
R = sorted(T["embedding-b3000"][i]["reasoning_tokens"] for i in IDS); tot = sum(R)
for L in (300, 450, 700, 1200, 2000):
    S = [i for i in IDS if T["embedding-b3000"][i]["reasoning_tokens"] > L]
    print(f"  runs longer than {L:4d} tokens: {len(S):3d} questions, {100*sum(T['embedding-b3000'][i]['reasoning_tokens'] for i in S)/tot:3.0f}% of all thinking tokens, F1 there: b3000 {mean([T['embedding-b3000'][i]['score'] for i in S]):.3f}"
          f"  b4500 {mean([T['embedding-b4500'][i]['score'] for i in S]):.3f}  full {mean([T['full'][i]['score'] for i in S]):.3f}  no-think 0.25 {mean([N['embedding-0.25'][i]['score'] for i in S]):.3f}; F1 of the rest: {mean([T['embedding-b3000'][i]['score'] for i in IDS if i not in set(S)]):.3f}")

for strict in (False, True):
    lib.STRICT[0] = strict
    print(f"\n################ hull = {'thinking AND no-thinking fixed arms (strict)' if strict else 'thinking fixed arms (route.py standard)'} ################")
    report("thinking cap with no-thinking fallback, SAME context in both modes (clean)", [(f"cap {SHORT(t)} L={L}", cap(t, nt, L)) for t, nt in SAME.items() for L in CAPS], top=4)
    report("thinking cap on budget arms, fallback = no-thinking answer of a ratio arm of similar size (PROXY)", [(f"cap {SHORT(t)} L={L} (nothink {SHORT(nt)})", cap(t, nt, L)) for t, nt in PROXY.items() for L in CAPS], top=4)
    big = ["embedding-b2000", "embedding-0.25", "embedding-b3000", "embedding-b4500", "embedding-0.50", "full"]
    hs = [(f"hedge {SHORT(a)}->{SHORT(b)} after {L}", hedge(a, b, L)) for a in big for b in big if a != b for L in (0, 300, 450, 700, 1200)]
    report("hedge: start a second context when the first is still thinking after L tokens; first finished answers", hs, top=4)
    rs = [(f"restart {SHORT(a)}->{SHORT(b)} after {L}", hedge(a, b, L, kill=True)) for a in big for b in big if a != b for L in (300, 450, 700, 1200, 2000)]
    report("restart: kill the first run after L tokens and run another context", rs, top=4)
lib.STRICT[0] = False
print("\n== pre-specified (not selected) hedges among the three best arms, paired with b3000 alone ==")
rnd = random.Random(5)
for a, b in (("embedding-b3000", "embedding-b4500"), ("embedding-b4500", "embedding-b3000"), ("embedding-b3000", "full"), ("embedding-b3000", "embedding-0.50"), ("embedding-b4500", "full"), ("embedding-b4500", "embedding-0.50")):
    for L in (0, 450):
        pol = hedge(a, b, L); d = [pol[1][i][1] - T["embedding-b3000"][i]["score"] for i in IDS]
        bs = sorted(mean(rnd.choices(d, k=len(d))) for _ in range(2000))
        print(f"  hedge {SHORT(a)}->{SHORT(b)} after {L:3d}: F1 {mean([pol[1][i][1] for i in IDS]):.3f}  vs b3000 {100*mean(d):+4.1f} [{100*bs[50]:+4.1f},{100*bs[1949]:+4.1f}]  cost x b3000: "
              + " ".join(f"k={k} {mean([pol[k][i][0] for i in IDS])/mean([run_cost('embedding-b3000', i, k) for i in IDS]):.2f}" for k in KS))
