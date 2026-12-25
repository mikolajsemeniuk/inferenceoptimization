# Candidate 2: several budgets run in parallel, one answer chosen among them. Every stream pays its own
# prefill and decode; the embedding is paid once. usage: python3 -I s2_vote.py
import sys; sys.path.insert(0, "/home/mikolajsemeniuk/Projects/inferenceoptimizationbench/scratch/explore/mine")
from lib import *
import itertools
POOL = ["embedding-0.10", "embedding-b1000", "embedding-b2000", "embedding-0.25", "embedding-b3000", "embedding-b4500", "embedding-0.50", "full"]
MISS = re.compile(r"not mention|no mention|doesn't mention|does not mention|not provided|no information|not stated|isn't mention|not explicitly|don't see|do not see|not enough|insufficient|doesn't say|does not say|doesn't specify|does not specify|no direct|not given")
SIM = {}
def sim(a, b, i):
    key = (a, b, i) if a < b else (b, a, i)
    if key not in SIM: SIM[key] = f1(T[a][i]["content"], T[b][i]["content"])
    return SIM[key]
def pick(rule, S, i):
    if rule == "medoid":      # answer closest to the others, ties to the larger context (S is ordered small -> large)
        return max(reversed(S), key=lambda t: sum(sim(t, u, i) for u in S if u != t))
    if rule == "majority":    # largest cluster of mutually agreeing answers (overlap), ties to the larger context
        return max(reversed(S), key=lambda t: sum(agree(T[t][i]["content"], T[u][i]["content"], "overlap", 0.6) for u in S if u != t))
    if rule == "short-think": return min(reversed(S), key=lambda t: T[t][i]["reasoning_tokens"])
    if rule == "long-think":  return max(reversed(S), key=lambda t: T[t][i]["reasoning_tokens"])
    if rule == "no-missing":  return min(reversed(S), key=lambda t: len(MISS.findall(T[t][i]["reasoning"].lower())))
    if rule == "short-answer": return min(reversed(S), key=lambda t: len(T[t][i]["content"]))
    if rule == "first-done":  return min(reversed(S), key=lambda t: T[t][i]["prompt_tokens"] * 0.05 + T[t][i]["completion_tokens"])  # race: first stream to finish wins (rough)
RULES = ["medoid", "majority", "short-think", "long-think", "no-missing", "short-answer", "first-done"]
def vote(S, rule):
    pol = {}
    for k in KS:
        p = {}
        for i in IDS:
            cost = sum(run_cost(t, i, k, embed=False) for t in S) + EMBED_S
            p[i] = (cost, T[pick(rule, S, i)][i]["score"])
        pol[k] = p
    return pol
print("== selection rules on fixed sets, F1 (oracle = best answer in the set; single = best single arm of the set) ==")
print(f"{'set':28} {'single':>6} {'oracle':>6} " + " ".join(f"{r:>12}" for r in RULES))
for S in (["embedding-b1000", "embedding-b2000"], ["embedding-b2000", "embedding-b3000"], ["embedding-b3000", "embedding-b4500"], ["embedding-b3000", "full"],
          ["embedding-b1000", "embedding-b2000", "embedding-b3000"], ["embedding-b2000", "embedding-b3000", "embedding-b4500"],
          ["embedding-b3000", "embedding-b4500", "full"], ["embedding-b3000", "embedding-b4500", "embedding-0.50"],
          ["embedding-b1000", "embedding-b2000", "embedding-b3000", "embedding-b4500"], ["embedding-b2000", "embedding-b3000", "embedding-b4500", "full"],
          ["embedding-0.25", "embedding-b3000", "embedding-b4500", "embedding-0.50", "full"], POOL):
    print(f"{'+'.join(SHORT(t) for t in S):28.28} {max(mean([T[t][i]['score'] for i in IDS]) for t in S):6.3f} {mean([max(T[t][i]['score'] for t in S) for i in IDS]):6.3f} "
          + " ".join(f"{mean([T[pick(r, S, i)][i]['score'] for i in IDS]):12.3f}" for r in RULES))
configs = [(f"{'+'.join(SHORT(t) for t in S)} {rule}", vote(list(S), rule)) for n in (2, 3, 4) for S in itertools.combinations(POOL, n) for rule in RULES
           if not (n == 2 and rule in ("medoid", "majority"))]
report("parallel budgets, one answer selected", configs, splits=10)
# early stop version of the race: the first finished stream answers and the others are cancelled at that moment,
# so the others pay only the tokens generated until then (time = same number of steps for every stream in a batch).
def race(S):
    pol = {}
    for k in KS:
        p = {}
        for i in IDS:
            w = min(reversed(S), key=lambda t: T[t][i]["completion_tokens"]); n = T[w][i]["completion_tokens"]
            cost = EMBED_S + sum(prefill(T[t][i]["prompt_tokens"], k) + decode(T[t][i]["prompt_tokens"], n, k) for t in S)
            p[i] = (cost, T[w][i]["score"])
        pol[k] = p
    return pol
configs = [(f"race {'+'.join(SHORT(t) for t in S)}", race(list(S))) for n in (2, 3) for S in itertools.combinations(POOL, n)]
report("race: the stream with the shortest output answers, the rest are cancelled", configs, splits=10)
