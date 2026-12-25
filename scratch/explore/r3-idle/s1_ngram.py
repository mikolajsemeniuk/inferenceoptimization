# Direction (a): model-free self-speculation. Replays recorded thinking and asks: if the server drafted the next
# M tokens by copying what followed the most recent earlier occurrence of the last N tokens (prompt + own output,
# the rule of llama-server `--spec-type ngram-simple`), how many tokens would one decoding step yield?
# The recorded text is one valid sample of the model, so "draft token accepted" = "draft equals the recorded text".
# Tokens are approximated by pieces (a word with its leading space, a single digit, a single punctuation mark);
# the ratio pieces / real completion tokens is printed so N and M can be read in real tokens.
# usage: python3 -I s1_ngram.py [n questions per set]
import json, re, sys, random
sys.path.insert(0, "/home/mikolajsemeniuk/Projects/inferenceoptimizationbench/scratch/explore/route")
from common import ROOT, load, mean
REPO = "/home/mikolajsemeniuk/Projects/inferenceoptimizationbench/"
F, TAU, KAPPA = 36.2, 0.32, 0.619          # step law: ms fixed, ms per token in the batch, ms per 1000 context tokens per stream
PIECE = re.compile(r"\s*(?:[A-Za-z]+|\d|[^\sA-Za-z\d])")
LIMIT = int(sys.argv[1]) if len(sys.argv) > 1 else 10**9
vocab = {}
def pieces(s):
    return [vocab.setdefault(p, len(vocab)) for p in PIECE.findall(s)]

def replay(prompt, out, N, M):
    """returns (steps, drafted, accepted) for generating `out` after `prompt`"""
    hist = prompt + out; idx = {}
    for p in range(N, len(prompt)):                      # keys that end before position p point to p
        idx[tuple(hist[p - N:p])] = p
    i = len(prompt); end = len(hist); steps = drafted = accepted = 0; ins = len(prompt)
    while i < end:
        j = idx.get(tuple(hist[i - N:i])) if i >= N else None
        a = 0
        if j is not None:
            d = hist[j:min(j + M, i)]; drafted += len(d)
            while a < len(d) and i + a < end and d[a] == hist[i + a]: a += 1
        accepted += a; steps += 1
        nxt = i + a + 1
        for p in range(max(ins, N), min(nxt, end)):       # publish the keys that end before each position already passed
            idx[tuple(hist[p - N:p])] = p
        ins = nxt; i = nxt
    return steps, drafted, accepted

def speedup(tok_per_step, draft_per_step, k, C, per_draft):
    base = F + k * (TAU + KAPPA * C)
    return tok_per_step * base / (base + k * draft_per_step * per_draft)

def study(name, items, grid):
    """items: list of (prompt pieces, output pieces, real completion tokens, context in thousands of tokens)"""
    npc = sum(len(o) for _, o, _, _ in items); ntok = sum(t for _, _, t, _ in items)
    C = mean([c for _, _, _, c in items])
    print(f"\n== {name}: {len(items)} traces, {npc/len(items):.0f} pieces per trace = {npc/ntok:.2f} pieces per real token, mean context {C:.1f}k tokens ==")
    print("  N(pieces) M | tokens/step | drafted/step | accepted share of drafted | share of output copied | speedup k=1 / 4 / 12 (draft token = 0.32 ms) | same if a draft token re-read the context")
    rows = []
    for N, M in grid:
        st = dr = ac = 0
        for p, o, _, _ in items:
            s, d, a = replay(p, o, N, M); st += s; dr += d; ac += a
        tps = npc / st; dps = dr / st
        a = [speedup(tps, dps, k, C, TAU) for k in (1, 4, 12)]
        b = [speedup(tps, dps, k, C, TAU + KAPPA * C) for k in (1, 4, 12)]
        rows.append((N, M, tps, dps))
        print(f"  {N:2d} {M:3d}      | {tps:5.3f}       | {dps:5.2f}        | {ac/max(dr,1):5.3f}                     | {ac/npc:5.3f}                  | {a[0]:.3f} / {a[1]:.3f} / {a[2]:.3f}                         | {b[0]:.3f} / {b[1]:.3f} / {b[2]:.3f}")
    return rows

def boot_ci(items, N, M, n=300, seed=5):
    per = [replay(p, o, N, M) + (len(o),) for p, o, _, _ in items]
    rnd = random.Random(seed); v = []
    for _ in range(n):
        s = rnd.choices(per, k=len(per)); v.append(sum(x[3] for x in s) / sum(x[0] for x in s))
    v.sort(); return sum(x[3] for x in per) / sum(x[0] for x in per), v[int(0.025 * n)], v[int(0.975 * n) - 1]

GRID = [(1, 4), (2, 4), (2, 8), (2, 16), (3, 4), (3, 8), (3, 16), (4, 8), (4, 16), (6, 16), (9, 48)]
Q = "Answer the question based on the passages above. Only give me the answer and do not output any other words.\n\nQuestion: %s\nAnswer:"
docs = {}
for nm in ("hotpotqa", "2wikimqa", "musique"):
    for l in open(REPO + f"datasets/zai-org/LongBench/data/{nm}.jsonl"):
        r = json.loads(l); docs[f"longbench-{nm}-{r['_id']}"] = r

for arm in ("full", "embedding-b3000"):
    rows = load(arm, "think"); items = []
    for i in sorted(rows)[:LIMIT]:
        r = rows[i]
        if not r["reasoning"]: continue
        d = docs[i]
        # the compressed arm saw a subset of the document; looking its thinking up in the whole document is an upper bound
        items.append((pieces(d["context"] + "\n\n" + Q % d["input"]), pieces(r["reasoning"]), r["reasoning_tokens"], (r["prompt_tokens"] + r["completion_tokens"] / 2) / 1000))
    study(f"LongBench thinking, arm {arm}" + (" (looked up in the whole document: upper bound)" if arm != "full" else ""), items, GRID)
    if arm == "full":
        for N, M in ((2, 8), (3, 8)):
            m, lo, hi = boot_ci(items, N, M); print(f"  tokens/step N={N} M={M}: {m:.3f} [{lo:.3f}, {hi:.3f}] (bootstrap over questions)")
        # where the copying sits: long thinkers vs short thinkers
        for lab, sel in (("thinking <= 700 tokens", lambda t: t <= 700), ("thinking > 700 tokens", lambda t: t > 700)):
            sub = [x for x in items if sel(x[2])]; st = dr = ac = 0
            for p, o, _, _ in sub:
                s, d, a = replay(p, o, 2, 8); st += s; dr += d; ac += a
            print(f"  {lab}: {len(sub)} traces, tokens/step {sum(len(o) for _, o, _, _ in sub)/st:.3f} (N=2, M=8)")

# short-context thinking (GSM-Symbolic, MMLU-Pro), for comparison with the measured `ngram-simple` run on GSM8K thinking
for task in ("gsmsym", "mmlupro"):
    var = {}
    for l in open(REPO + f"output/votedata/{task}/variants.jsonl"):
        v = json.loads(l); var[v["id"]] = v["text"]
    items = []
    for l in open(REPO + f"output/votedata/{task}/runs.jsonl"):
        r = json.loads(l)
        if r["mode"] != "think" or r["seed"] != 1 or not r["reasoning"] or r["variant"] not in var: continue
        items.append((pieces(var[r["variant"]]), pieces(r["reasoning"]), r["reasoning_tokens"], (r["prompt_tokens"] + r["completion_tokens"] / 2) / 1000))
        if len(items) >= min(LIMIT, 300): break
    study(f"{task} thinking, seed 1", items, GRID)

# The load rule. For every busy-slot count choose (N, M) on one half of the questions and score it on the other half.
# Server-time speedup = tokens per step x step / (step + k x drafted per step x cost of a draft token).
def rule(name, items, per_draft_ctx):
    grid = [(N, M) for N in (2, 3, 4, 6) for M in (1, 2, 3, 4, 6, 8, 12, 16)]
    per = {g: [replay(p, o, *g) + (len(o),) for p, o, _, _ in items] for g in grid}
    C = mean([c for _, _, _, c in items]); n = len(items); rnd = random.Random(9)
    cost = TAU + (KAPPA * C if per_draft_ctx else 0)
    def sp(g, sel, k):
        st = sum(per[g][i][0] for i in sel); dr = sum(per[g][i][1] for i in sel); ln = sum(per[g][i][3] for i in sel)
        return speedup(ln / st, dr / st, k, C, cost)
    print(f"\n== rule, {name}; a draft token costs {'0.32 ms + its context' if per_draft_ctx else '0.32 ms'}; context {C:.1f}k ==")
    for k in (1, 2, 4, 8, 12):
        held = []; picks = {}
        for _ in range(40):
            ids = list(range(n)); rnd.shuffle(ids); a, b = ids[:n // 2], ids[n // 2:]
            g = max(grid, key=lambda g: sp(g, a, k)); picks[g] = picks.get(g, 0) + 1
            held.append(max(1.0, sp(g, b, k)) if sp(g, a, k) > 1 else 1.0)       # the rule may also switch drafting off
        g = max(picks, key=picks.get); bs = sorted(sp(g, rnd.choices(range(n), k=n), k) for _ in range(300))
        print(f"  k={k:2d}: most often chosen N={g[0]} M={g[1]} ({picks[g]}/40); held-out speedup mean {mean(held):.3f} (min {min(held):.3f}, max {max(held):.3f}); that setting on all questions {sp(g, range(n), k):.3f} [{bs[7]:.3f}, {bs[292]:.3f}]")
for label, arm in (("LongBench full", "full"), ("LongBench b3000 (upper bound)", "embedding-b3000")):
    rows = load(arm, "think"); items = []
    for i in sorted(rows)[:LIMIT]:
        r = rows[i]
        if r["reasoning"]:
            d = docs[i]; items.append((pieces(d["context"] + "\n\n" + Q % d["input"]), pieces(r["reasoning"]), r["reasoning_tokens"], (r["prompt_tokens"] + r["completion_tokens"] / 2) / 1000))
    rule(label, items, False); rule(label, items, True)
