# Step-law estimates for the three new workloads. No GPU, no server. Usage: python3 -I model.py > out_model.txt
# Law (measured, BRIEF3): step_ms = 36.2 + 0.32*k + 0.619*k*C ; C in thousands of tokens, k generating slots.
# Prefill of the whole server (tokens/s) at k busy slots: 2700 / 2700 / 2200 / 1750 / 1500.
A, B, C = 36.2, 0.32, 0.619
PRE = {1: 2700, 2: 2700, 4: 2200, 8: 1750, 12: 1500}
KS = [1, 4, 12]

def step_rows(k, ctx):            # every slot reads its own context (default path, measured law); ctx in tokens
    return A + B * k + C * k * ctx / 1000
def step_pool(k, shared, private):  # hypothesis: shared cells are read once per step for the whole batch
    return A + B * k + C * (shared + k * private) / 1000
def pre(tokens, k):               # server seconds to read `tokens` when k slots are busy
    return tokens / PRE[k]
def row(name, vals, fmt="{:7.2f}"):
    print(f"{name:58s}" + " ".join(fmt.format(v) for v in vals))

print("=== Workload 2: k users ask different questions about one document ===")
D, Q, T = 12600, 100, 670          # document, question, thinking+answer (full arm: 639 + ~30)
print(f"document {D} tokens, question {Q}, generated {T}; server seconds per question at k = 1 / 4 / 12")
row("separate copies, cold (each slot reads the document)", [pre(D + Q, k) + T * step_rows(k, D + Q + T / 2) / 1000 / k for k in KS])
row("separate copies, warm (document already in every slot)", [pre(Q, k) + T * step_rows(k, D + Q + T / 2) / 1000 / k for k in KS])
row("fork, default rows path (read once, stored once)", [pre(D, k) / k + pre(Q, k) + T * step_rows(k, D + Q + T / 2) / 1000 / k for k in KS])
row("fork, dense pool path IF shared cells are read once", [pre(D, k) / k + pre(Q, k) + T * step_pool(k, D, Q + T / 2) / 1000 / k for k in KS])
T3 = 800                            # b3000 thinks longer (764 + answer)
row("text budget 3000 (no sharing possible)", [pre(3280, k) + T3 * step_rows(k, 3280 + T3 / 2) / 1000 / k for k in KS])
row("notes, document cached (changelog: measured arm self-w150)", [18.6, 5.8, 3.0])
print("decode step in ms (all k slots generating):")
row("  separate / fork-rows", [step_rows(k, D + Q + T / 2) for k in KS], "{:7.1f}")
row("  fork + dense pool (hypothesis)", [step_pool(k, D, Q + T / 2) for k in KS], "{:7.1f}")
row("  ratio", [step_rows(k, D + Q + T / 2) / step_pool(k, D, Q + T / 2) for k in KS], "{:7.2f}")
print("time to first generated token for a burst of k questions on a NEW document (s):")
row("  stock server (k cold reads at once)", [k * (D + Q) / PRE[k] for k in KS], "{:7.1f}")
row("  fork (one read, then k short suffixes)", [D / PRE[1] + k * Q / PRE[k] for k in KS], "{:7.1f}")
print("KV cells held (thousands): separate", [round(k * (D + Q + T) / 1000, 1) for k in KS], " fork", [round((D + k * (Q + T)) / 1000, 1) for k in KS])
print("sensitivity of the hypothesis: only a fraction f of the 0.619 term is bytes read once per pool (rest is per-query work)")
for f in (1.0, 0.75, 0.5, 0.25, 0.0):
    vals = []
    for k in KS:
        s = A + B * k + C * (f * (D + k * (Q + T / 2)) + (1 - f) * k * (D + Q + T / 2)) / 1000
        vals.append(step_rows(k, D + Q + T / 2) / s)
    row(f"  f = {f:.2f}: decode speed-up of fork+dense over separate", vals, "{:7.2f}")

print()
print("=== Workload 1a: multi-turn chat, thinking model; reasoning dropped from history by the chat template ===")
U, R, Ans, N = 60, 500, 250, 10
def chat(k, keep, S=0, pool=False):
    tot_pre = tot_dec = 0.0; hist = S
    for t in range(N):
        new = U if (keep or t == 0) else U + Ans          # dropped reasoning: last answer is evaluated again
        if t == 0: new += S if not pool else 0
        tot_pre += pre(new, k)
        ctx = hist + U
        G = R + Ans
        if pool: st = step_pool(k, S, ctx - S + G / 2)
        else:    st = step_rows(k, ctx + G / 2)
        tot_dec += G * st / 1000 / k
        hist += U + Ans + (R if keep else 0)
    return tot_pre, tot_dec
print(f"{N} turns, user {U}, reasoning {R}, answer {Ans}; server seconds per conversation at k = 1 / 4 / 12")
for name, keep in (("drop reasoning (template default)", False), ("keep reasoning in history", True)):
    r = [chat(k, keep) for k in KS]
    row(f"  {name}: read", [x[0] for x in r]); row(f"  {name}: generate", [x[1] for x in r])
print("  tokens evaluated again per turn because reasoning was dropped:", Ans, "=", [round(pre(Ans, k), 3) for k in KS], "s; one turn of generation:",
      [round((R + Ans) * step_rows(k, 1500) / 1000 / k, 1) for k in KS], "s")
print("  context length where the context term equals the weight term (a/k + b)/c, tokens:", [round((A / k + B) / C * 1000) for k in KS])
S = 8000
print(f"same chat behind a shared system prompt + tool list of {S} tokens:")
r0 = [chat(k, False, S) for k in KS]; r1 = [chat(k, False, S, True) for k in KS]
row("  every slot has its own copy: generate", [x[1] for x in r0]); row("  shared cells read once (hypothesis): generate", [x[1] for x in r1])
row("  ratio", [a[1] / b[1] for a, b in zip(r0, r1)])

print()
print("=== Workload 1b: tool-calling agent loop; long tool results read once ===")
S, R, Act, Obs, STEPS, STUB = 8000, 300, 60, 1500, 20, 20
def agent(k, mask, pool=False):
    tot_pre = tot_dec = 0.0; hist = 0; last_obs = 0
    for t in range(STEPS):
        new = (S if (t == 0 and not pool) else 0) + (Act if t else 0) + (Obs if t else 200)
        if mask and t >= 2: new += STUB                   # stub of the observation before last; cache already ends at the last assistant header
        tot_pre += pre(new, k)
        ctx_priv = hist + (Obs if t else 200)
        G = R + Act
        st = step_pool(k, S, ctx_priv + G / 2) if pool else step_rows(k, S + ctx_priv + G / 2)
        tot_dec += G * st / 1000 / k
        hist += Act + ((STUB if mask else Obs) if t else 200)
    return tot_pre, tot_dec, hist
print(f"system+tools {S}, per step: reasoning {R}, action {Act}, tool result {Obs}; {STEPS} steps; server seconds per task at k = 1 / 4 / 12")
for name, m, p in (("keep every tool result", False, False), ("mask results older than one step (published idea)", True, False),
                   ("keep all + shared system cells (hypothesis)", False, True), ("mask + shared system cells (hypothesis)", True, True)):
    r = [agent(k, m, p) for k in KS]
    row(f"  {name}: read / generate", [x[0] for x in r] + [x[1] for x in r])
print("  extra tokens read per step caused by masking at lag 1:", STUB, "(the dropped reasoning already ends the cached prefix at the last assistant turn)")
print("  save + restore of an idle agent slot at every other launch (default --cache-idle-slots with --kv-unified): 147 KB per token ->",
      [round(c * 147e3 / 1e9, 2) for c in (10000, 20000, 38000)], "GB per copy at 10k / 20k / 38k tokens")

print()
print("=== Workload 3: long outputs (the answer itself is long) ===")
P, G = 500, 3000
print(f"prompt {P}, output {G}; server seconds per request at k = 1 / 4 / 12 busy slots")
row("  one stream", [G * step_rows(k, P + G / 2) / 1000 / k for k in KS])
row("  share of the context term in the step", [C * k * (P + G / 2) / 1000 / step_rows(k, P + G / 2) for k in KS])
print("  outline first, then m sections in parallel on free slots (Skeleton-of-Thought), wall seconds for ONE request on a 12-slot server:")
for others in (0, 3, 11):
    free = 12 - others
    m = min(8, free)
    serial = G * step_rows(others + 1, P + G / 2) / 1000
    par = 200 * step_rows(others + 1, P + 100) / 1000 + (G / m) * step_rows(others + m, P + 200 + G / m / 2) / 1000 if m > 1 else serial
    print(f"    {others} other busy slots: serial {serial:6.1f} s, parallel with m={m}: {par:6.1f} s, ratio {serial / par:4.2f}x")

print()
print("=== Workload 1b extra: what the Qwen3 template does with reasoning inside and after a tool loop ===")
S, R, Act, Obs, STEPS = 8000, 300, 60, 1500, 20
loop_tokens = STEPS * (Act + Obs)
print(f"client returns reasoning_content inside the loop: the template keeps it until the next user message, context grows by {R} more per step")
row("  extra step time at the middle of the loop (ms), k = 1 / 4 / 12", [C * k * R * (STEPS / 2) / 1000 for k in KS], "{:7.1f}")
print(f"  when the next user message arrives all {STEPS} reasoning blocks leave the prompt at once, the cached prefix ends at the first")
print(f"  assistant turn of the loop and the server reads the loop again: {loop_tokens} tokens ->", [round(pre(loop_tokens, k), 1) for k in KS], "s at k = 1 / 4 / 12")
print("state copy to the host prompt cache, estimated from recorded runs (gap.py): about 0.05 s per 1000 tokens, all slots wait meanwhile")
