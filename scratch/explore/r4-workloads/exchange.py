# Keep or drop earlier reasoning: operation-count model of "Think or Remember" (arXiv 2611.10982: C = c*N + beta*Q,
# N = positions processed, Q = query-key pairs, exchange rate P* = c/beta, 24K tokens for Qwen3-8B, decoding premium w in 1..5)
# against the wall-clock step law of this machine, on the same synthetic transcripts. No GPU. Usage: python3 -I exchange.py
A, B, C = 36.2, 0.32, 0.619
PRE = {1: 2700, 4: 2200, 12: 1500}
KS = [1, 4, 12]
def trace(kind):
    # list of calls: (new input tokens, reasoning tokens, visible tokens)
    if kind == "chat":   return 0,    [(60, 500, 250)] * 10
    if kind == "agent-short": return 2000, [(300, 300, 60)] * 30      # ScienceWorld-like: short observations
    if kind == "agent-long":  return 8000, [(1500, 300, 60)] * 20     # long tool results
def run(kind, keep):
    S, calls = trace(kind)
    hist = S; calls_out = []          # per call: (positions read as input, context before generation, generated)
    for t, (inp, R, V) in enumerate(calls):
        reread = 0 if (keep or t == 0) else calls[t - 1][2]   # dropped reasoning: last visible answer is read again
        first = S if t == 0 else 0
        ctx0 = hist - reread                                   # cached prefix
        calls_out.append((first + reread + inp, ctx0, R + V))
        hist += inp + V + (R if keep else 0)
    return calls_out
def count_cost(calls, Pstar, w):
    N = Q = 0.0
    for read, ctx0, G in calls:
        N += read + w * G
        Q += read * (ctx0 + read / 2) + G * (ctx0 + read + G / 2)
    return N + Q / Pstar               # in units of c
def wall_cost(calls, k):
    s = 0.0
    for read, ctx0, G in calls:
        s += read / PRE[k] + G * (A + B * k + C * k * (ctx0 + read + G / 2) / 1000) / 1000 / k
    return s
print("exchange rate on this machine in wall-clock time: one input position read again costs as much as carrying this many")
print("context tokens for one generated token (prefill ms per token / 0.619e-3):", {k: round(1000 / PRE[k] / (C / 1000)) for k in KS}, "tokens;  count model for Qwen3-8B: 24000")
print("one generated token against one input token (decoding premium w), wall-clock:", {k: round((A / k + B) / (1000 / PRE[k]), 1) for k in KS}, ";  count model sweeps w = 1..5")
print()
print(f"{'transcript':12s} {'count model Drop/Keep':>34s}   {'wall-clock law Drop/Keep':>30s}")
print(f"{'':12s} {'w=1':>10s} {'w=5':>10s} {'w=1,P*=7K':>12s}   {'k=1':>8s} {'k=4':>8s} {'k=12':>8s}   {'abs. saving of Drop at k=12 (s per run)':>40s}")
for kind in ("chat", "agent-short", "agent-long"):
    kp, dp = run(kind, True), run(kind, False)
    c1 = count_cost(dp, 24000, 1) / count_cost(kp, 24000, 1)
    c5 = count_cost(dp, 24000, 5) / count_cost(kp, 24000, 5)
    c7 = count_cost(dp, 7000, 1) / count_cost(kp, 7000, 1)
    ws = [wall_cost(dp, k) / wall_cost(kp, k) for k in KS]
    print(f"{kind:12s} {c1:10.3f} {c5:10.3f} {c7:12.3f}   {ws[0]:8.3f} {ws[1]:8.3f} {ws[2]:8.3f}   {wall_cost(kp, 12) - wall_cost(dp, 12):40.1f}")
print()
print("end of a tool loop when the client returned reasoning_content (template keeps it until the next user message):")
for kind in ("agent-short", "agent-long"):
    S, calls = trace(kind); loop = sum(i + v for i, _, v in calls)
    print(f"  {kind}: {loop} tokens are read again at the next user message ->", [round(loop / PRE[k], 1) for k in KS], "s at k = 1 / 4 / 12")
