# Context-length-aware admission in front of a batched LLM server: simulation findings

Written 2026-12-23. CPU simulation only; no request was sent to any server.

## Verdict: dead as a method, marginal as gateway hygiene

Ordering the queue by context length is shortest-job-first with the prompt length as a size proxy. Nothing in the gain is specific to the context cost of the step law.

- **Realistic loads, Poisson arrivals (load 0.7-0.8, up to 8-9 of 12 slots busy):** mean latency −0.4% to −2.6%, p95 +0.5% to −5.5%; nothing at all below that. The 20% bar is not reached.
- **Where the 20% appears:** only when queue wait is already more than half of the latency under FCFS: load 0.95 (mean −12% to −20%), finite overload (−26% to −40%), or bursts that overload the server (−12% to −33%). In overload the overall p95 gets 2.4-2.9x worse.
- **Price:** the long class pays 1.4-2.4x in mean latency at load 0.9 and 1.6-3.5x at 0.95 when it is 10-30% of the traffic; its p95 rises up to 7x.
- **Share of the oracle:** 59-71% of the gain of an oracle that knows the output length, in the main workload. It is 78-93% when short requests have short outputs, 9-32% when they think without a cap, and the sign flips after compression.
- **Compression beats it and removes it:** documents cut to ~3000 tokens give −25% to −66% mean latency at the same arrival rate (30/70 mix). Scheduling on top adds 0.0-0.3 points, and shortest-context-first becomes harmful (+5% to +15% on a loaded compressed server), because compressed document questions are the smaller jobs.

What is worth keeping: if a gateway queue is built anyway, rank by expected server time (prefill time + class-mean output length × per-token cost) with ageing, not by raw prompt length. That is classical SEPT and not a novelty.

## What was simulated

**Server model** (`sim.py`), 12 slots:

- Decode step: one token to every generating slot, step time 36.2 + 0.32·k + 0.619·Σ(context of generating slots, thousands of tokens) ms. Context = prompt + tokens generated so far. Between events the step time grows linearly, so runs of steps are advanced in closed form.
- Prefill, default "interleaved" (what llama.cpp does): batches of up to 2048 prompt tokens; a batch takes tokens / rate(busy slots); every generating slot gets exactly one token per batch, so one slot's prefill nearly stalls the others. rate = 2700 tok/s at 1-2 busy slots, 2200 at 4, 1750 at 8, 1500 at 12, linear in between.
- Alternatives tested: prefill rate ×0.7 and ×1.3, batches of 512, "nonblocking" (prefill costs the new slot wall time but does not slow the others), "none" (warm prefix cache).

**Checks** (`test_sim.py`):

- Closed-form stepping equals a per-step brute-force loop: maximum difference 0.000000 ms over 300 requests, 6 configurations.
- Identity: decode time = 36.2·steps + 0.32·tokens + 0.619·Σ T_i·(mean context of request i), residual below 0.001 ms. The context term is identical for every schedule (5035.8 s in the test for all seven policies); only the number of steps moves, by −1.0% to +0.3%.
- Replay of the 15 recorded 12-worker runs (LongBench with thinking, full and compressed): simulated wall time vs recorded.

| documents | recorded s | simulated, interleaved | simulated, nonblocking |
|---|---|---|---|
| full | 5556 | 4912 (−12%) | 2724 (−51%) |
| embedding 50% | 3026 | 2966 (−2%) | 1831 (−39%) |
| budget 3000 | 2122 | 2114 (−0%) | 1529 (−28%) |
| embedding 25% | 2193 | 2161 (−1%) | 1582 (−28%) |
| embedding 10% | 1737 | 1626 (−6%) | 1387 (−20%) |

The interleaved model is the one that matches the server; the nonblocking model is kept only as an optimistic bound.

**Request shapes** (recorded token counts, resampled):

| pool | n | prompt mean | output mean / p50 / p95 | server-s per request | of which prefill |
|---|---|---|---|---|---|
| long: full documents, thinking | 300 | 12 598 | 653 / 323 / 2172 | 16.3 | 8.4 |
| long: compressed to 3000 tokens | 300 | 3271 | 722 / 360 / 2422 | 6.4 | 2.2 |
| short: thinking, cap 4096 (main) | 600 | 131 | 2405 / 2245 / 4096 | 10.7 | 0.1 |
| short: thinking, no cap | 600 | 131 | 3340 / 2225 / 10 413 | 18.2 | 0.1 |
| short: no thinking | 600 | 135 | 545 / 316 / 1931 | 2.2 | 0.1 |

"Server-s per request" is the time one request adds to a full batch: prefill at 1500 tok/s + output tokens × (36.2/12 + 0.32 + 0.619 × mean context in thousands) ms. This is the size a size-based scheduler should rank by. Short pools are GSM8K + MMLU-Pro + MATH-500 from `output/baseline/Q8_0/`; long pools are the three LongBench tasks from `output/explore/reread/`.

A long-document question is not a much bigger job than a short thinking question (16.3 vs 10.7 server-s), because it thinks 3.7x less. Half of its size is prefill.

**Traffic:** Poisson arrivals; mixes 10/90, 30/70, 50/50, 100/0 (long/short). Load = arrival rate / FCFS saturation throughput (0.0905, 0.0823, 0.0756, 0.0645 req/s for the four mixes). Loads 0.3 to 0.95, plus a finite overload (1500 requests at 1.2x capacity) and a bursty process (2.5x the mean rate for about 10 minutes, 20% of the time).

**Policies:**

| name | rule | knows |
|---|---|---|
| fcfs | arrival order into any free slot | nothing |
| scf | shortest prompt first | context |
| scf-ageD | scf, but a request counts as arrived D seconds later per 10k prompt tokens (D = 15, 60, 240) | context |
| segM / segsoftM | at most M slots hold prompts ≥ 2000 tokens; "soft" lifts the cap when no short request waits | context |
| ecost | smallest expected server time first, with the class-mean output length | context + class history |
| classsept | class priority only, FCFS inside the class | class |
| lcf, random | longest prompt first; random order (controls) | context; nothing |
| capK | gateway lets in at most K requests | nothing |
| oracle-T | fewest output tokens first | output length |
| oracle-cost | smallest true server time first | output length |
| oracle-srpt | same, preemptive, re-picked at every event (the server cannot do this) | output length |
| las | least generated tokens first, preemptive (blind control) | progress |

**Statistics:** 3000 requests per run, first 10% dropped, 40 seeds, the same arrivals for every policy. Every "change vs FCFS" is a ratio of seed-pooled values with a 95% bootstrap interval over seeds. About 225 000 simulation runs in total. The intervals cover simulation noise only, not model error.

## Results

Negative numbers are improvements. Full tables: `results/curated.md` and `results/tables.md`.

### 1. Gain by load (Poisson, full documents + thinking short requests)

Change vs FCFS, % [95% CI].

| mix | load | busy slots | FCFS mean s | queue wait share | scf mean | scf p95 | oracle-cost mean | scf share of oracle |
|---|---|---|---|---|---|---|---|---|
| 10/90 | 0.70 | 7.4 | 121 | 4% | −0.5 [−0.6, −0.4] | −1.0 [−1.2, −0.7] | −0.8 [−1.0, −0.7] | n/a |
| 10/90 | 0.80 | 8.9 | 138 | 11% | −2.0 [−2.5, −1.5] | −5.5 [−8.7, −3.4] | −3.4 [−4.2, −2.7] | 59% |
| 10/90 | 0.90 | 10.4 | 187 | 31% | −8.3 [−9.5, −7.0] | −12.1 [−17.2, −8.4] | −12.8 [−14.5, −11.0] | 65% |
| 10/90 | 0.95 | 11.2 | 291 | 55% | −19.4 [−22.1, −16.7] | −15.7 [−20.4, −10.7] | −28.7 [−32.5, −24.9] | 68% |
| 10/90 | overload 1.2 | 11.8 | 1553 | 91% | −29.8 [−31.3, −28.4] | +167.8 [+156.0, +177.7] | −47.7 [−48.3, −47.0] | 63% |
| 30/70 | 0.70 | 6.7 | 121 | 3% | −0.6 [−0.8, −0.5] | −1.0 [−1.3, −0.7] | −0.8 [−1.0, −0.7] | n/a |
| 30/70 | 0.80 | 8.3 | 142 | 11% | −2.6 [−3.2, −2.1] | −4.5 [−6.9, −2.8] | −3.7 [−4.7, −2.9] | 70% |
| 30/70 | 0.90 | 10.1 | 199 | 31% | −9.9 [−11.5, −8.4] | −16.5 [−21.7, −12.4] | −14.6 [−17.7, −11.9] | 68% |
| 30/70 | 0.95 | 11.0 | 303 | 53% | −20.4 [−23.0, −17.6] | −27.8 [−32.1, −23.6] | −30.7 [−35.3, −25.9] | 66% |
| 30/70 | overload 1.2 | 11.8 | 1670 | 91% | −40.0 [−40.6, −39.3] | +140.5 [+130.1, +149.4] | −56.1 [−56.8, −55.3] | 71% |
| 50/50 | 0.80 | 7.7 | 141 | 10% | −2.5 [−2.9, −2.1] | −2.8 [−3.6, −2.1] | −3.5 [−4.2, −2.9] | 70% |
| 50/50 | 0.90 | 9.7 | 208 | 31% | −10.0 [−11.5, −8.5] | −13.1 [−16.5, −10.1] | −15.4 [−18.1, −12.7] | 65% |
| 50/50 | 0.95 | 10.8 | 322 | 53% | −19.8 [−22.5, −16.9] | −23.7 [−27.8, −19.8] | −31.7 [−36.5, −26.6] | 63% |
| 100/0 | 0.80 | 5.3 | 111 | 7% | −1.6 [−1.9, −1.2] | +0.5 [−0.7, +1.3] | −2.8 [−3.5, −2.2] | 56% |
| 100/0 | 0.90 | 7.9 | 186 | 26% | −6.6 [−7.8, −5.4] | +0.8 [−1.6, +3.1] | −13.4 [−16.1, −10.8] | 50% |
| 100/0 | 0.95 | 9.6 | 298 | 47% | −12.2 [−13.5, −10.8] | +2.2 [−1.2, +5.6] | −26.8 [−30.5, −23.0] | 46% |

- At loads 0.3 and 0.5 scf, ecost and both oracles are within 0.1% of FCFS: there is no queue to reorder.
- The gain follows the queue-wait share of latency. In this workload scf takes a fifth to two fifths of that share off the mean; the oracle a third to two thirds.
- ecost is within 1 point of scf at every load up to 0.95 (for example 30/70 at 0.9: −10.1% vs −9.9%); in the 10/90 overload it is 3 points better.

### 2. Who pays

Long-class and short-class latency under scf relative to FCFS:

| mix | load | long mean s (FCFS → scf) | long mean | long p95 | short mean |
|---|---|---|---|---|---|
| 10/90 | 0.80 | 64 → 92 | 1.43x | 1.75x | 0.96x |
| 10/90 | 0.90 | 109 → 265 | 2.43x | 4.00x | 0.82x |
| 10/90 | 0.95 | 211 → 729 | 3.46x | 7.00x | 0.59x |
| 30/70 | 0.80 | 73 → 83 | 1.14x | 1.22x | 0.94x |
| 30/70 | 0.90 | 123 → 172 | 1.40x | 1.98x | 0.79x |
| 30/70 | 0.95 | 223 → 351 | 1.57x | 2.89x | 0.57x |
| 30/70 | overload 1.2 | 1580 → 2878 | 1.82x | 4.42x | 0.11x |
| 50/50 | 0.90 | 139 → 153 | 1.10x | 1.28x | 0.80x |
| 50/50 | 0.95 | 247 → 278 | 1.13x | 1.69x | 0.60x |

All policies at mix 30/70, load 0.9 (change vs FCFS, %):

| policy | mean | p95 | short mean | long mean | long p95 | TTFT mean | worst request |
|---|---|---|---|---|---|---|---|
| scf | −9.9 [−11.5, −8.4] | −16.5 [−21.7, −12.4] | −21.4 | +39.8 | +97.9 | −30.6 | +427.2 |
| scf-age240 | −6.4 [−6.8, −5.9] | −6.6 [−7.4, −5.8] | −15.9 | +34.7 | +52.8 | −19.7 | +19.0 |
| scf-age60 | −2.5 [−2.6, −2.4] | −4.7 [−5.1, −4.3] | −6.3 | +13.9 | +12.1 | −7.7 | −4.2 |
| segsoft1 | −3.9 [−4.8, −3.1] | −3.4 [−6.5, +0.3] | −14.3 | +41.1 | +61.6 | −12.2 | +25.0 |
| seg2 | +1.9 [+1.4, +2.4] | −0.4 [−1.1, +0.4] | −1.3 | +15.7 | +13.4 | +7.7 | +0.8 |
| ecost | −10.1 [−11.7, −8.6] | −15.6 [−20.9, −11.4] | −20.5 | +34.7 | +96.1 | −31.3 | +424.5 |
| classsept | −6.0 [−7.2, −5.0] | −0.5 [−7.0, +6.8] | −21.3 | +60.0 | +85.3 | −18.6 | +44.6 |
| lcf | +4.6 [+3.7, +5.5] | +18.9 [+12.4, +24.8] | +14.6 | −38.8 | −32.6 | +14.2 | +482.8 |
| random | +0.2 [−0.2, +0.6] | +2.7 [−1.0, +6.9] | −0.0 | +0.9 | +14.4 | +0.5 | +475.3 |
| oracle-T | −8.0 [−9.6, −6.5] | +20.0 [+14.2, +26.8] | −0.9 | −38.6 | −28.9 | −24.6 | +88.2 |
| oracle-cost | −14.6 [−17.7, −11.9] | −9.3 [−15.0, −5.2] | −16.6 | −6.1 | +14.9 | −45.0 | +306.6 |
| oracle-srpt | −17.1 [−20.1, −14.4] | −8.1 [−14.2, −3.5] | −19.6 | −6.3 | +33.9 | −68.4 | +392.0 |
| las | +75.2 [+63.4, +87.9] | +287.1 [+230.3, +346.9] | +99.9 | −31.6 | −28.4 | −94.4 | +666.8 |

- Ageing trades the gain away in proportion: scf-age240 keeps two thirds of the mean gain and cuts the worst-request penalty from +427% to +19%; scf-age60 keeps a quarter.
- Segregation does nothing or hurts. seg4, seg6, seg8 almost never bind at this mix (0.0%); seg2 costs +1.9%; seg1 costs +148%. Only the soft version helps, and it is partial priority, not segregation.
- A gateway concurrency cap is a disaster for mixed traffic (cap8 at 30/70, load 0.8: +161% mean).
- The oracle improves the mean without making the long class pay (−6.1% long mean): what scf lacks is the output length, not a better use of the context length.

### 3. Sensitivity (mix 30/70, change of mean latency vs FCFS, %)

Each variant is re-calibrated to the same relative load.

| variant | scf @0.80 | scf @0.90 | scf @0.95 | ecost @0.90 | lcf @0.90 | oracle-cost @0.90 | scf p95 @0.90 |
|---|---|---|---|---|---|---|---|
| base | −2.6 | −9.9 [−11.5, −8.4] | −20.4 | −10.1 | +4.6 | −14.6 | −16.5 |
| fixed term ×0.7 | −3.4 | −12.5 [−14.5, −10.5] | −24.6 | −12.6 | +7.3 | −17.0 | −18.8 |
| fixed term ×1.3 | −2.0 | −7.9 [−9.2, −6.7] | −17.0 | −8.2 | +2.7 | −13.4 | −14.6 |
| per-slot term ×0.7 | −2.7 | −10.2 [−11.8, −8.6] | −20.8 | −10.4 | +4.7 | −14.8 | −16.6 |
| per-slot term ×1.3 | −2.5 | −9.7 [−11.3, −8.2] | −19.9 | −9.9 | +4.3 | −14.4 | −16.3 |
| context term ×0.7 | −2.4 | −9.2 [−10.6, −7.8] | −19.1 | −9.4 | +4.0 | −13.4 | −15.5 |
| context term ×1.3 | −2.8 | −10.6 [−12.3, −8.9] | −21.6 | −10.8 | +4.8 | −15.8 | −17.2 |
| prefill rate ×0.7 | −3.3 | −12.2 [−14.1, −10.3] | −24.1 | −12.3 | +7.4 | −16.2 | −18.5 |
| prefill rate ×1.3 | −2.1 | −8.5 [−9.8, −7.1] | −17.9 | −8.8 | +3.1 | −14.2 | −14.9 |
| prefill batches of 512 | −2.3 | −9.1 [−10.6, −7.7] | −19.4 | −9.4 | +2.2 | −14.1 | −15.6 |
| 8 slots | −2.8 | −8.7 [−9.8, −7.5] | −16.8 | −9.4 | +2.0 | −18.5 | −14.5 |
| 24 slots | −1.1 | −7.0 [−8.7, −5.4] | −17.4 | −7.0 | +4.7 | −9.2 | −9.9 |
| prefill nonblocking | −0.3 | −1.5 [−2.0, −0.9] | −5.0 | −2.6 | −1.3 | −13.9 | −4.1 |
| no prefill (warm cache) | −0.1 | −0.3 [−0.8, +0.2] | −3.1 | −4.6 | −1.4 | −14.9 | −2.4 |
| no context cost (c = 0) | −2.0 | −7.2 [−8.3, −6.1] | −14.8 | −7.3 | +2.7 | −9.4 | −13.1 |
| c = 0 and no prefill | +5.7 | +25.1 [+20.7, +30.1] | +49.6 | −5.6 | −5.8 | −12.7 | +68.7 |

- ±30% on any coefficient, on the prefill rate, the prefill batch size or the slot count: the picture does not change (scf at load 0.9 stays between −7.0% and −12.5%, at 0.8 between −1.1% and −3.4%).
- The gain does not survive a change of the prefill model. With a warm prefix cache scf is worth −0.3% at 0.9 and −3.1% at 0.95.

### 4. Is it shortest-job-first, or something about the context externality?

It is shortest-job-first. Five pieces of evidence:

1. **The identity.** The context cost summed over requests is the same for every schedule (verified exactly). Throughput with 1500 requests queued at t=0 differs from FCFS by −0.3% to +1.7% for every non-preemptive ordering policy (scf, lcf, ecost, oracle-T, oracle-cost).
2. **Remove the context cost, the gain stays.** With c = 0, scf keeps about 73% of its gain (−7.2% vs −9.9% at 0.9; −14.8% vs −20.4% at 0.95).
3. **Remove the prefill, the gain goes.** With a warm cache, 3-15% of it is left. scf works here because the prompt length is the prefill time, a part of the job size known exactly at admission.
4. **Remove both, the sign flips.** With c = 0 and no prefill, a short prompt means a long job (thinking), so scf is +25% at 0.9 and +50% at 0.95, and longest-context-first is −5.8% and −11.8%.
5. **Policies that act on the externality instead of the order gain nothing:** segregation with a cap of 2 or more slots 0% to +1.9% (cap of 1: +148%); random order ±0.3%; and no ordering policy does anything at loads without a queue.

A size-based policy that ignores the context (oracle-T, pure output length) gets −8.0% at load 0.9, similar to scf (−9.9%); the one that uses both gets −14.6%. The context term matters only as one component of the job size.

How good the prompt length is as a size proxy decides everything (Poisson, change of mean vs FCFS, %):

| short requests | mix | load | scf mean | scf p95 | scf long mean | oracle-cost mean | scf share of oracle |
|---|---|---|---|---|---|---|---|
| no thinking (2.2 server-s) | 10/90 | 0.70 | −4.8 [−5.6, −4.1] | −2.0 [−3.5, −0.8] | +2.9 | −5.4 [−6.3, −4.6] | 89% |
| no thinking | 10/90 | 0.80 | −14.6 [−16.3, −12.7] | −5.7 [−8.1, −3.5] | +9.3 | −15.9 [−17.7, −13.9] | 91% |
| no thinking | 10/90 | 0.90 | −39.3 [−42.7, −35.7] | −20.0 [−23.8, −15.9] | +25.9 | −42.4 [−46.0, −38.5] | 93% |
| no thinking | 30/70 | 0.80 | −10.4 [−12.2, −8.7] | −2.8 [−5.6, −0.9] | +0.2 | −11.7 [−13.8, −9.6] | 89% |
| no thinking | 30/70 | 0.90 | −30.0 [−33.3, −26.3] | −10.7 [−16.5, −6.2] | −0.8 | −34.3 [−38.4, −29.8] | 87% |
| no thinking | 50/50 | 0.90 | −22.3 [−24.8, −19.5] | −5.9 [−9.4, −2.2] | −5.4 | −28.2 [−31.8, −24.4] | 79% |
| thinking, no cap (18.2 server-s) | 10/90 | 0.90 | −5.2 [−6.6, −3.8] | +19.3 [+13.9, +24.9] | +333.8 | −32.5 [−37.7, −27.4] | 16% |
| thinking, no cap | 30/70 | 0.90 | −5.5 [−6.2, −4.7] | +13.6 [+8.4, +19.9] | +106.5 | −27.8 [−31.5, −23.8] | 20% |
| thinking, no cap | 30/70 | 0.95 | −11.7 [−13.6, −10.0] | +27.6 [+17.6, +37.8] | +130.6 | −48.1 [−52.1, −43.6] | 24% |

- Best case for the idea: short chat-like requests without thinking next to long-document reasoning. scf is then nearly the oracle and reaches −7% to −15% at load 0.8 and −22% to −39% at 0.9. This is the textbook case of small jobs stuck behind big ones.
- Worst case: short prompts with uncapped thinking. scf gets a fifth of the oracle, worsens p95 and makes the long class wait 2-4x longer at load 0.9.

### 5. Bursty arrivals

2.5x the mean rate for about 10 minutes, 20% of the time. Change vs FCFS, %.

| short requests | mix | mean load | FCFS mean s | queue wait share | scf mean | scf p95 | scf long mean | scf-age240 mean | oracle-cost mean |
|---|---|---|---|---|---|---|---|---|---|
| thinking | 30/70 | 0.40 | 131 | 17% | −5.2 [−6.7, −4.0] | −12.4 [−16.8, −8.1] | +25.0 | −3.5 | −7.8 [−10.2, −5.7] |
| thinking | 30/70 | 0.50 | 220 | 47% | −17.1 [−19.6, −14.4] | −26.4 [−32.5, −20.1] | +59.7 | −6.7 | −24.3 [−27.6, −20.8] |
| thinking | 30/70 | 0.70 | 478 | 73% | −25.6 [−27.3, −23.8] | +15.1 [+8.4, +21.8] | +81.4 | −6.4 | −38.8 [−40.7, −36.6] |
| thinking | 30/70 | 0.90 | 1357 | 90% | −33.1 [−34.8, −31.4] | +49.9 [+32.7, +66.6] | +85.9 | −3.7 | −50.0 [−51.6, −48.3] |
| thinking | 10/90 | 0.50 | 212 | 46% | −12.0 [−13.4, −10.6] | −12.3 [−19.2, −5.5] | +190.5 | −3.4 | −21.3 [−23.7, −19.0] |
| thinking | 10/90 | 0.70 | 546 | 78% | −20.8 [−23.0, −18.7] | +38.1 [+28.7, +47.7] | +223.6 | −2.5 | −38.3 [−40.4, −35.9] |
| no thinking | 30/70 | 0.40 | 69 | 30% | −18.2 [−20.4, −15.7] | −15.1 [−17.7, −12.5] | +0.8 | −17.6 | −20.6 [−23.3, −17.6] |
| no thinking | 30/70 | 0.50 | 158 | 67% | −46.0 [−50.0, −40.4] | −47.0 [−51.4, −41.7] | −2.1 | −28.5 | −52.6 [−57.7, −45.8] |
| no thinking | 30/70 | 0.70 | 421 | 86% | −61.1 [−63.1, −58.6] | −37.3 [−44.9, −30.2] | −3.6 | −25.6 | −68.3 [−70.9, −65.0] |

Bursts move the queueing regime down to a mean load of 0.4-0.5, and the same rule holds: the gain appears when the FCFS queue wait is a large share of latency. With thinking short requests the mean improves by 12-33% from mean load 0.5 up, the p95 worsens from 0.6-0.7 up, and the long class waits 1.6-3.4x longer. With no-thinking short requests the mean improves by 18-74% and the p95 by 15-64% up to mean load 0.7 (at 30/70 the p95 gain fades to −5% at 0.9); the long class is not hurt at 30/70 and waits 1.2-1.7x longer at 10/90.

### 6. Combined with compression of long documents

Same questions and arrival times; compressed requests carry 1.56 s of compression time. Poisson, mean / p95 latency, change vs full documents + FCFS, %.

| mix | load (full server) | full + FCFS mean / p95 s | full + scf | full + oracle-cost | 50% + FCFS | 3000 tok + FCFS | 3000 tok + scf | 3000 tok + oracle-cost | load of the 3000-tok server |
|---|---|---|---|---|---|---|---|---|---|
| 30/70 | 0.70 | 121 / 285 | −0.6 / −1.0 | −0.8 / −0.4 | −18.9 / −22.1 | −24.7 / −28.7 | −24.7 / −28.7 | −24.8 / −28.7 | 0.53 |
| 30/70 | 0.80 | 142 / 336 | −2.6 / −4.5 | −3.7 / −2.2 | −26.3 / −29.2 | −33.1 / −36.7 | −33.1 / −36.7 | −33.2 / −36.7 | 0.61 |
| 30/70 | 0.90 | 199 / 456 | −9.9 / −16.5 | −14.6 / −9.3 | −42.6 / −43.2 | −49.6 / −50.9 | −49.5 / −51.0 | −49.9 / −51.0 | 0.69 |
| 30/70 | 0.95 | 303 / 653 | −20.4 / −27.8 | −30.7 / −23.9 | −59.9 / −57.8 | −65.8 / −64.7 | −65.6 / −64.9 | −66.1 / −64.8 | 0.72 |
| 50/50 | 0.80 | 141 / 383 | −2.5 / −2.8 | −3.5 / −1.2 | −37.1 / −38.7 | −45.2 / −47.1 | −45.2 / −47.1 | −45.2 / −47.1 | 0.51 |
| 50/50 | 0.90 | 208 / 526 | −10.0 / −13.1 | −15.4 / −8.2 | −54.1 / −51.8 | −61.3 / −59.8 | −61.3 / −59.8 | −61.4 / −59.8 | 0.58 |
| 100/0 | 0.80 | 111 / 364 | −1.6 / +0.5 | −2.8 / −1.2 | −58.1 / −60.6 | −66.2 / −67.4 | −66.2 / −67.4 | −66.2 / −67.4 | 0.32 |
| 100/0 | 0.90 | 186 / 568 | −6.6 / +0.8 | −13.4 / −4.6 | −73.1 / −72.8 | −79.2 / −78.5 | −79.2 / −78.5 | −79.2 / −78.5 | 0.36 |

The compressed server pushed to its own high load (change of mean vs its own FCFS, %):

| mix | own load | scf | lcf | ecost | oracle-cost |
|---|---|---|---|---|---|
| 30/70 | 0.90 | +7.0 [+5.5, +8.4] | −2.3 [−2.7, −1.9] | −5.4 [−6.6, −4.4] | −11.4 [−13.2, −9.8] |
| 30/70 | 0.95 | +14.8 [+12.7, +16.8] | −5.9 [−6.7, −5.0] | −11.4 [−12.8, −10.0] | −24.1 [−26.4, −21.6] |
| 50/50 | 0.95 | +10.8 [+8.9, +12.7] | −7.8 [−8.9, −6.8] | −11.2 [−12.5, −9.8] | −23.1 [−26.1, −20.3] |
| 100/0 | 0.95 | −1.2 [−2.5, +0.0] | +13.5 [+10.9, +15.8] | −1.2 [−2.5, +0.0] | −27.3 [−30.0, −24.0] |

Bursty arrivals + compression (mean / p95, change vs full + FCFS, %):

| mix | mean load (full server) | full + scf | 3000 tok + FCFS | 3000 tok + scf | 3000 tok + ecost | 3000 tok + oracle-cost |
|---|---|---|---|---|---|---|
| 30/70 | 0.50 | −17.1 / −26.4 | −51.3 / −61.6 | −50.1 / −62.1 | −52.3 / −62.6 | −53.6 / −63.0 |
| 30/70 | 0.70 | −25.6 / +15.1 | −57.3 / −57.2 | −52.2 / −27.9 | −62.7 / −53.3 | −68.3 / −66.9 |
| 30/70 | 0.90 | −33.1 / +49.9 | −66.7 / −57.8 | −62.0 / −13.0 | −73.2 / −39.6 | −80.0 / −57.8 |
| 50/50 | 0.70 | −29.3 / +8.3 | −77.4 / −78.6 | −75.7 / −76.0 | −79.2 / −80.8 | −81.1 / −82.3 |

- Compression alone beats the output-length oracle on full documents in every row of the first table, on the mean and on the p95, and it does not make any class wait longer.
- At the same arrival rate the compressed server sits at load 0.3-0.7, below the queueing regime, so scheduling has nothing left to reorder (0.0-0.3 points with Poisson arrivals).
- After compression the context-length rule points the wrong way: a compressed document question (6.4 server-s) is a smaller job than a short thinking question (10.7 server-s). At own load 0.9-0.95 with mixed traffic scf costs +5% to +15%; the expected-cost rule, which now prefers the document questions, gives −5% to −11%; the oracle −11% to −24%. What remains to gain needs the output length, not the context length.

## Answers to the questions

| question | answer |
|---|---|
| Robust gain ≥ 20% in mean or p95 at realistic loads? | No. Load 0.7-0.8: mean −0.4% to −2.6%, p95 +0.5% to −5.5%; below that nothing. Load 0.9: mean −7% to −10%, p95 −12% to −17% (0% for all-long traffic). 20% needs load 0.95, overload or bursts. |
| Share of the oracle's gain captured by context only? | 59-71% in the main workload (43-56% for all-long traffic); 78-93% with no-thinking short requests; 9-32% with uncapped thinking; negative after compression. |
| What does the long class pay? | Mean 1.0-1.4x at load 0.8, 1.1-2.4x at 0.9, 1.1-3.5x at 0.95 (the smaller its share, the more it pays); p95 up to 7x; worst request +115% to +900% at 30/70. Ageing limits this and gives back the gain in proportion. |
| Survives ±30% on the step law and the prefill model? | Coefficients, prefill rate, batch size, slot count: yes, the small picture is stable. Prefill removed (warm cache) or nonblocking: the gain is gone (−0.3% to −1.5% at 0.9). |
| Just shortest-job-first? | Yes. See section 4: 73% of the gain remains with no context cost at all, the sign follows the job size, segregation gains nothing. |
| Anything left after compression to ~3000 tokens? | Not for the context rule: 0.0-0.3 points at the same arrival rate, and harmful (+5% to +15%) on a loaded compressed server. An output-length oracle still gets −11% to −24% at high load. |

## Weaknesses

- **Simulation only.** Nothing was run on the server. The step law was fitted on batches where all slots hold the same context; that the cost is additive for mixed batches is an extrapolation.
- **Prefill model is the weak part and the result depends on it.** The replay is 12% too fast on full documents, so long prefill is probably slower than modelled. The "prefill rate ×0.7" row shows what that does: scf −12% instead of −10% at load 0.9. It does not change the verdict.
- **The prefill rate table creates one artefact:** for all-long traffic a concurrency cap of 8 gives −4% mean and −8% to −12% p95 at loads 0.8-0.9. With a flat 1500 tok/s the same cap costs +14% (load 0.8) and +107% (load 0.9) in the mean. It rests entirely on "prefill is faster with fewer busy slots"; not checked on the server.
- **Request shapes are benchmark recordings** (300 long, 600 short questions, resampled). The conclusion depends on how prompt length relates to output length, and three shapes gave three different answers. Real traffic may be a fourth.
- **Arrivals:** Poisson and one bursty pattern. No daily cycle, no client timeouts, no deadline metrics, no partial prefix-cache hits (warm cache is all or nothing).
- **The oracle is a heuristic** (smallest attributable server time first), not a proven optimum. A better oracle would make the context-only share smaller, not larger.
- **KV memory is not modelled.** Twelve 17k-token prompts must fit in the shared pool. If they do not, context-aware admission is needed as a constraint; that is a different question from latency.
- **Compression accuracy is not in this study.** The compressed runs supply token counts only; what compression costs in answer quality is in `changelog.md`.
- **Prior work was not searched here.** Queue ordering by predicted request size for LLM serving is an existing line of work (output-length predictors, learning-to-rank schedulers); this is from memory and unverified. The repo's own earlier note (cost-profile cache as a scheduler: 0.76x mean latency only at load 0.95, nothing below 0.7) agrees with these numbers.

## Files

| file | content |
|---|---|
| `sim.py` | simulator, policies, workload generator, metrics |
| `test_sim.py` | closed form vs brute force, identity, replay of recorded runs |
| `run.py` | experiments (main, shapes, sens, compress, bursty, burstcomp, batch), 12 processes |
| `report.py`, `curated.py` | tables: `results/tables.md` (all), `results/curated.md` (compact) |
| `results/*.jsonl` | one row per scenario, seed and policy (236 MB, ignored by git) |

Reproduce (about 5 minutes on 12 cores):

    nice -n 19 python3 -I test_sim.py
    nice -n 19 python3 -I run.py
    python3 -I report.py > results/tables.md
    python3 -I curated.py > results/curated.md
