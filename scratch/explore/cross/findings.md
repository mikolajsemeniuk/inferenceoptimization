# Cross-configuration mining: findings

Scope: recorded runs under `output/{baseline,quantization,kvcachequant,thinkingbudget,cascade,tracecompress,cachehint,specdecode}`,
Qwen3-8B on llama.cpp, one GB10 box. No GPU was used; everything below is computed from the JSONL rows.
All scripts are in this folder and run with `python3 -I <script>` (stdlib only). `lib.py` is the shared loader (it builds `cache.json`),
`reg.py` the answer-register detector, `sim.py` the batch-decoder simulator.

Conventions: n = 200 questions per task unless stated; brackets are bootstrap 95% CIs of paired per-question differences;
"GPU-s" is depth-aware GPU time per question from the fitted step model (finding 1), in a batch of 12.
"b0 / b128 / ..." are the thinking-budget runs, "full" is uncapped thinking (cap 16384 output tokens).

## A. Findings, ranked by surprise x solidity

### 1. One decode step costs "weights once + every active slot's context": deep tokens are several times more expensive than shallow ones
Scripts: `s5a_speed.py` (timeline reconstruction), `s5b_stepmodel.py`, `s5c_stepcheck.py` (fits), `s5d_sim.py` (validation, counterfactuals).

- The Go worker pool is deterministic, so the start and end of every request can be rebuilt from the rows; the rebuilt wall time equals the recorded `wall_s` in every run.
- Fit on 11 277 requests from 62 Q8_0 runs (1, 4, 8, 12, 16 slots):
  seconds per generated token = **35.8 ms [35.0, 37.3] + 0.87 ms [0.59, 1.06] x active streams + 1.14 ms [1.01, 1.29] per 1000 context tokens held by all active slots**
  (CIs: cluster bootstrap over runs, slot groups weighted equally).
- Adding the context term raises R2 from 0.06 to 0.74. The same slope appears inside single runs (run fixed effects: 1.105 ms per 1000 tokens, within-run R2 0.49). Own context alone explains much less (R2 0.29): what matters is the total in the batch.
- The slope does not shrink with weight precision (Q6_K 0.77, Q4_K_M 0.99, Q3_K_M 0.78, Q2_K 0.80 ms per 1000 tokens), while the fixed part does (47 -> 35 ms).
- A simulator that knows only this law and the recorded (prompt, output) lengths reproduces the wall time of 40 runs with 6.4% mean absolute error (signed -3.6%; thinking runs within +-8%, 16-slot no-think runs under-predicted by 13-18%).

What follows from it:
- GPU time per token in a batch of 12: 4.0 ms at output position 100, 5.0 at 1000, 8.4 at 4000, 13.0 at 8000, 22.1 at 16000 (5.5x).
- In the full-thinking MATH-500 run, 52% of step time is reading thought traces, not the model (MMLU-Pro 49%, GSM8K 30%, no-think GSM8K 8%).
- Token counts understate the tail: MATH-500 full thinking, the 9 truncated runs are 14.9% of tokens but 23.5% of GPU time; the longest 10% of runs are 28.7% of tokens and 41.6% of GPU time. No-think MMLU-Pro with a 16k cap (b0): 7 requests are 55.8% of tokens and 78.2% of GPU time.
- More slots help short-context traffic, not thinking traffic (simulated on recorded requests): no-think GSM8K 283 tok/s at 16 slots (recorded: 246) -> 410 at 32 -> 529 at 64; full-thinking MATH-500 113 at 12 -> 144 at 32 -> 155 at 64.
- Weight quantization cannot speed up the context part, which fits the smaller Q4 gain on the longest workload (median per-stream speed Q4 vs Q8: thinking MMLU-Pro 1.19x, thinking GSM8K 1.47x, no-think 1.31-1.38x). Weak evidence, different n.

Limits: one engine, one machine; per-token timings were not recorded, so the within-request slowdown is inferred from the batch, not seen directly. KV-cache quantization runs exist only for short no-think contexts (40.1 / 40.1 / 40.3 ms per token), where the context term is 2 ms, so they cannot confirm or refute a speed effect.

### 2. The value of thinking sits in the long runs; short thinking is redundant, very long thinking is futile
Scripts: `s7_tail.py`, `s7b_survival.py`, `s7c_giveup.py`.

Full-thinking accuracy against no-think on the same questions, by full-run output length:

| task | full-run output | share of questions | GPU time | full | no-think | difference |
|---|---|---|---|---|---|---|
| MATH-500 | < 4000 tok | 54.5% | 17.7% | 91.4 / 85.1 | 91.4 / 82.4 | 0.0 and +2.7 [-4.1, +9.5] |
| MATH-500 | 4000-8192 | 30.0% | 29.2% | 93.3 | 70.0 | +23.3 [+13.3, +35.0] |
| MATH-500 | 8192-16384 | 11.0% | 29.5% | 81.8 | 45.5 | +36.4 [+13.6, +59.1] |
| MATH-500 | hit 16k cap | 4.5% | 23.5% | 0.0 | 33.3 | -33.3 |
| MMLU-Pro | < 4000 tok | 69.0% | 25.0% | 73-76 | 68-72 | +4.0 to +5.9 |
| MMLU-Pro | 4000-8192 | 23.5% | 37.4% | 78.7 | 46.8 | +31.9 [+14.9, +48.9] |
| GSM8K | < 2000 tok | 75.5% | 39.2% | 99.3 | 98.7 | +1 answer |

- MATH-500: runs of 4000 tokens or more win 19 net answers over no-think for 6866 GPU-s; runs below 4000 win 2 for 1482 GPU-s.
- Output length of the full run predicts "thinking helps" (no-think wrong, full right) with AUC 0.80 (MATH), 0.77 (MMLU-Pro), 0.88 (GSM8K, only 6 positives).
- Past about 12 000 tokens continuing is no better than serving the no-think answer (MATH-500, n=14: 35.7% vs 42.9%).
- Consequence, measured: stopping at N tokens and serving the no-think answer buys little. MATH-500: N=12000 +0.5 points and 1.11x less GPU time; N=8192 -3.5 [-7.5, +0.5] and 1.32x; N=4096 -11.0 and 1.94x. MMLU-Pro N=8192: -1.5 and 1.17x.
- Thinking length is a property of the question, not of the sample: Spearman between two full-thinking runs 0.91-0.95, across weight precisions 0.74-0.85, across paraphrases 0.68-0.86 (`s6_misc.py`). So several short attempts cannot replace one long one.

### 3. A cheap two-way agreement marks the questions where thinking has zero net value, but they hold only 59-90% of thinking tokens
Scripts: `s1_matrix.py`, `s4_paradox.py` (b), `s3_agree.py`.

Where the no-think answer (b0) equals the budget-128 answer:

| task | share of questions | full thinking fixes / breaks | paired difference | share of all full-thinking tokens spent there |
|---|---|---|---|---|
| GSM8K | 96.0% | 1 / 0 | +0.5 [0.0, +1.6] | 90% |
| MATH-500 | 77.5% | 1 / 5 | -2.6 [-5.8, 0.0] | 59% |
| MMLU-Pro | 72.5% | 8 / 6 | +1.4 [-3.4, +6.9] | 60% |

Where they disagree, full thinking gains +55.6 [+40.0, +71.1] (MATH-500, n=45) and +40.0 [+25.5, +54.5] (MMLU-Pro, n=55).
- "Thinking helps" is predicted by b0 != b128 with AUC 0.93 (MATH), 0.91 (GSM8K), 0.78 (MMLU-Pro), and by disagreement among six no-think configurations with AUC 0.95 / 0.82 / 0.78. The model's own budget estimate reaches 0.69 / 0.73 / 0.57 and the earlier logprob signal 0.52-0.66 (summary.txt Q4).
- Caveat: budget-128 answers that leaked (finding 4) are close to full-thinking answers, so part of this signal is "no-think disagrees with thinking".

### 4. The rebound is a mixture of two modes: after a forced cut the answer either restarts as a clean write-up or the thinking leaks into the answer
Scripts: `reg.py`, `s2a_register.py` (detector calibration: flags 2-6% of clean answers, 100% of thinking text), `s2b_rebound.py`, `s2c_leakpred.py`, `s2e_within.py`, `peek2.py` / `peek3.py` (raw rows).

- Leak rate among capped requests: MATH-500 42-57% at every budget (942 events), MMLU-Pro 24-28% (829), GSM8K 0-35% (697; the detector has some false positives on GSM8K).
- Leak mode conserves reasoning: (budget + thinking-style tokens in the answer) / thinking tokens of the uncapped run has median 0.91 on MATH-500 (IQR 0.71-1.11, n=422), 0.82 on MMLU-Pro, 0.61 on GSM8K. Total output is 0.92 of the uncapped run in leak mode and 0.33 in restart mode (MATH-500).
- This reproduces the known means: MATH-500 budget 512 = 55.5% x 5726 + 44.5% x 1038 = 3640 tokens.
- Every runaway under a cap is a leak: MATH-500 33 truncations in 463 leak events, 0 in 479 restart events.
- Mode is mostly a property of the cut, not of the question: 73% of MATH-500 questions show both modes across budgets. A cut inside a formula or number leaks more (70% vs 41% MATH, 60% vs 21% MMLU-Pro); a cut at a sentence end does not help (43% vs 50%); a cut after 75% of the natural thinking leaks rarely (15% / 4% / 1%).
- Same question, two budgets, different modes (MATH-500): restart at the lower budget 83.4% vs leak at the higher 82.9% (+0.5 [-4.1, +5.3]) with 3688 fewer tokens [3199, 4244]. Split by difficulty: restart is +4.3 [+1.5, +7.7] better where no-think is right (n=109) and -11.2 [-21.2, -2.4] worse where no-think is wrong (n=35).
- MMLU-Pro is different: a restart is a bare letter (median 8 answer tokens) and loses -16.3 [-26.8, -6.0] against a leak on the same question. Capped thinking helps there only through leaks.
- "Total tokens roughly constant per question" does not hold in general: the within-question variance of log total tokens across six budgets is as large as the between-question variance (ICC 0.36 GSM8K, 0.59 MATH-500, 0.48 MMLU-Pro). Conservation holds only inside leak mode.
- A cap makes the output longer than no cap in 10-25% of MATH-500 questions (2.5-37.5% GSM8K, 7-21% MMLU-Pro) (`s4_paradox.py` c).

### 5. Noise floor: re-running the same configuration flips 5-8% of scores, which is as much as Q8 -> Q4
Script: `s0_noise.py`, `s6_misc.py` (3).

- Same greedy no-think Q8_0 configuration recorded in three benchmarks (same prompts): answers differ on 8.4-11.5% of MATH-500 and MMLU-Pro questions and 1.0-2.0% of GSM8K; scores flip on 10-19 of 200 (MATH-500), 10-16 (MMLU-Pro), 2-3 (GSM8K); accuracy moves by up to 1.6 points.
- Q8 -> Q4_K_M no-think flips 15 (MATH-500), 33 (MMLU-Pro), 7 (GSM8K). On MATH-500 that is inside the rerun band.
- Seeded thinking is not reproducible under parallel slots either: at budget 128 the thinking text is an exact prefix of the full run in 68-79% of questions, at 2048 in 17-28%.
- Correction to summary.txt A2: "Q4_K_M with thinking 80% vs Q8 74.5% on MMLU-Pro" compares 100 questions with 200. On the same 100 questions Q8 is 80.0% and Q4_K_M 80.0% (0.0 [-3.0, +3.0]); thinking tokens -206 [-579, +167]. Q2_K: -10.0 [-18.0, -2.0] and +1445 thinking tokens [+843, +2104].

### 6. No-think runaways are a greedy-decoding artifact and are detectable; thinking runaways are neither
Scripts: `s6_misc.py` (2), `s8_temp.py` (reads stage-B data, read-only).

- Compressibility guard (zlib ratio of the last 4000 characters below 0.10, checked every 1000 characters, threshold fixed in advance): catches 14 of 15 truncated greedy no-think runs (b0, MATH-500 and MMLU-Pro) at a median of 2450-3730 tokens, with 0 false alarms in 385 finished runs. It would save 34-46% of tokens and 58-72% of GPU time of those runs. On lower precisions: Q3_K_M 15 of 20, Q2_K 25 of 31, 0 false alarms.
- The same guard catches 0 of 11 truncated full-thinking runs and 1 of 18 under budgets: sampled thinking wanders, it does not repeat.
- Sampled no-think (T=0.7, 3 seeds) against greedy no-think, paired by question variant, MMLU-Pro (n=480): truncated 0.5% vs 4.5% of requests, accuracy +2.3 [-0.2, +4.9], tokens -114 [-165, -68]. GSM-Symbolic (n=600): 0% vs 0.5% truncated, accuracy -0.5 [-1.7, +0.7].

### 7. Diversity: budgets and paraphrases decorrelate errors, weight precision barely more than a temperature sample
Script: `s3_agree.py`. Error correlation (phi) between two configurations:

| pair | GSM8K | MATH-500 | MMLU-Pro |
|---|---|---|---|
| same configuration re-run | 0.82-0.89 | 0.81-0.87 | 0.83-0.89 |
| two temperature samples (Q3_K_M) | 0.51-0.52 | - | 0.75-0.79 |
| Q8 vs Q4_K_M | 0.52 | 0.80 | 0.65 |
| Q8 vs Q3_K_M | 0.57 | 0.76 | 0.71 |
| no-think vs budget 128 | 0.53 | 0.61 | 0.61 |
| no-think vs full thinking | 0.49 | 0.53 | 0.57 |
| paraphrase | 0.38 | - | 0.57 |
| 8B vs 1.7B | 0.27 | - | 0.42 |

When both are wrong they often give the same wrong answer (MATH-500 Q8/Q4 58%, MMLU-Pro 66%; reruns 72-100%), which caps what voting can fix.

### 8. The model's own budget estimate is a five-level guess, 3-5x too low
Script: `s4_paradox.py` (d). Estimates take almost only the values named in the prompt (GSM8K: 300 or 600; MATH-500: 150/300/600/1000/1500). Real thinking / estimate: median 2.7 (GSM8K), 5.2 (MATH-500), 3.5 (MMLU-Pro); the estimate is below real use in 95% / 100% / 89% of questions. Rank correlation with real thinking tokens 0.44 / 0.62 / 0.25. On MMLU-Pro it carries no information about difficulty (AUC 0.49-0.57).

### 9. Smaller observations
- Anytime curve from clean forks (restart events, `s6_misc.py` 1): on MATH-500 a write-up forced after 20-40% of the natural thinking already gives the full run's answer in 96.8% (no-think: 80.6%; after 0-5%: 83.3%). On MMLU-Pro the bare-letter fork converges slowly: 53% -> 78% -> 94%.
- The first 150 words of a thinking trace are worthless to a no-think writer (MATH-500 77.0% vs 77.5% with no trace; MMLU-Pro 64.1 vs 64.1); the last 150 words give 86.4% vs 88.5% for the whole trace (-2.1 [-5.2, +0.5]), MMLU-Pro 73.7 vs 73.7 (`s5e_prompt.py`).
- The write-up after full thinking is 9-15% of tokens and 12-18% of GPU time, because it is generated at the deepest positions (`s5f_writeup.py`).
- Prompt tokens are processed at 1400-2900 tok/s against 10-28 tok/s generated per stream (`s5e_prompt.py`).

## B. Null results

- Cheap ensembles do not beat full thinking at a fraction of the cost on MATH-500 or MMLU-Pro (`s3b_policy.py`). Fixed rule "no-think Q8 and Q4 agree, else full thinking": MATH-500 83.0% vs 84.5% (-1.5 [-5.0, +2.0]) at 1.6x fewer tokens and 1.7x less GPU time; MMLU-Pro 72.0 vs 74.5 (-2.5 [-6.5, +1.5]) at 1.4x; GSM8K 97.5 vs 98.0 at 3.0x / 3.6x. "b0 and b128 agree, else full": MATH-500 87.0% (+2.5 [+0.5, +5.0]) but no saving. A plain vote of three no-think precisions loses 9 points on MATH-500 and 8.5 on MMLU-Pro.
- Selecting a policy on half of the questions does not transfer: among 164-317 candidates, the one picked on the selection half lost 12 points (MATH-500) and 17 points (MMLU-Pro) to full thinking on the held-out half. With n=100 per half this search overfits; only pre-specified rules are reported above.
- Weight-precision diversity is not a better error signal than temperature samples of one model (finding 7). Unanimity of Q8+Q4+Q3 covers 74% of MATH-500 at 87.2% accuracy, where full thinking also scores 87.2%.
- Leak versus restart is not a usable difficulty signal: AUC for "thinking helps" 0.52 (GSM8K), 0.60 (MATH-500), 0.61 (MMLU-Pro) (`s5f_writeup.py`).
- Output caps with a no-think fallback buy at most 1.1-1.3x before accuracy drops (finding 2).
- More slots do not help thinking traffic (finding 1). Least-attained-service scheduling on the recorded thinking workloads lowers the simulated mean time in system by 11% (MATH-500) and 18% (MMLU-Pro) at 12 slots and leaves throughput unchanged.
- There is no budget that minimizes total tokens predictably per question: the cheapest correct configuration is no-think for 139 of 179 solvable MATH-500 questions and 174 of 199 on GSM8K, and the rest scatter over all budgets.
- Accuracy is flat in the budget between 128 and 2048 on MATH-500 (b128 -> b512: 7 fixed, 8 broken; b2048 -> full: 5 fixed, 6 broken); none of the neighbouring-budget differences is outside the rerun noise.

## C. Method ideas the data supports

### C1. Depth-bounded thinking: keep only the question and the last W thinking tokens in the KV cache
Why: finding 1 (context is half the step time for thinking traffic) plus finding 2 (the long runs are the productive ones, so they cannot simply be cut) plus finding 9 (only the tail of a trace is needed to write the answer).
Simulated gain on the recorded full-thinking requests, same tokens generated (`s5d_sim.py` 4): window 2048 -> 1.42x throughput on MATH-500 (113 -> 161 tok/s), 1.31x on MMLU-Pro, 1.08x on GSM8K; window 1024 -> 1.63x / 1.49x / 1.17x; window 512 -> 1.80x / 1.63x / 1.25x.
Part already backed by recorded accuracy: evicting the trace down to its last 150 words before the write-up is what the tail-150 runs did; it cuts the write-up cost roughly in half and total GPU time by 4.6-9.1% at -0.5 (GSM8K), -2.1 [-5.2, +0.5] (MATH-500), -1.5 (MMLU-Pro) points.
Main risk: accuracy when the model keeps thinking without its earlier steps is unmeasured. KV-cache compression for reasoning traces exists in the literature (R-KV, ThinKV); what is new here is the measured batch-throughput law on memory-bound hardware and the gain it implies, not the idea of dropping thought tokens.

### C2. Tail-first control: skip thinking where two cheap answers agree, think long where they disagree, stop near 12k
Why: findings 2, 3, 6. Parts, each exactly simulable from recorded rows: agreement gate (zero net loss on 72-96% of questions), give-up at 12 000 tokens with the no-think answer (+0.5 points, 1.11x on MATH-500), sampled instead of greedy no-think with a loop guard.
Simulated gain of the gate alone: 1.4-1.7x less GPU time on MMLU-Pro / MATH-500 at -1.5 to -2.5 points (not separable from zero at n=200), 3.6x on GSM8K.
Main risk: this is a self-consistency cascade, a known family, and its ceiling is low because 59% (MATH-500) and 67% (MMLU-Pro) of GPU time sits in runs of 4000-16384 tokens, which need the thinking. It is worth having as the control layer on top of C1, not as the contribution.

### C3. Register-forced cut: after the budget, force the answer to start as a write-up
Why: finding 4. Counterfactual from recorded restart events (`s2d_cleancut.py`; leaked answers replaced by the same question's restart at the nearest budget, or by the no-think result when none exists):
GSM8K budget 256: 97.5% at 405 tokens and 1.7 GPU-s against 98.0% at 1718 and 9.7 (-0.5 [-2.0, +1.0]).
MATH-500 budget 256: 81.5-84.5% at 1056 tokens and 5.2 GPU-s against 84.5% at 4943 and 41.7 (pessimistic bound -3.0 [-7.5, +1.0]; on a random half -6.0).
MMLU-Pro: loses 6.5-9.5 points, because a restart there is a bare letter; it would need a forced reasoning write-up.
Main risk: this estimate is probably optimistic. Restarts are not random (they are rarer on long, hard questions), and the first 150 words of a trace add nothing for a no-think writer (finding 9), so a forced restart at a small budget may land at no-think accuracy. On the hard quarter of MATH-500 restarts are already 11 points worse than leaks. Qwen's own budget mechanism and s1-style budget forcing are close prior art.

## D. GPU data that would settle the open questions

1. Slot sweep with per-token timings (1, 4, 8, 16, 32, 64 slots; short no-think and long thinking). The harness already asks for `timings_per_token`; storing the cumulative time per token would show the slowdown with depth inside one request and test the 2x headroom predicted for no-think traffic.
2. Full thinking with a quantized KV cache (`-ctk q8_0 -ctv q8_0`) on MATH-500: does the context slope halve?
3. Thought window: thinking with the middle of the trace evicted at W = 512 / 1024 / 2048 on MATH-500 and MMLU-Pro (n=200): accuracy and throughput. This decides C1.
4. Forced write-up opener after a cut at 128 / 256 / 512 on MATH-500, and a forced short reasoning write-up on MMLU-Pro (n=200 each). This decides C3 and is about 30 minutes of GPU time.
5. No-think at T=0.6 on MATH-500 (n=200), to separate "sampling instead of greedy" from "128 thinking tokens" in the +6.0 [+0.9, +12.1] of restart over no-think.
6. Three seeds of full thinking and budget 128 on MATH-500 and MMLU-Pro, to replace single-run comparisons with seed-averaged ones (rerun noise is 5-8% of questions).

## Script index

| script | what it does |
|---|---|
| `lib.py`, `inventory.py` | loader, answer extraction as in the Go grader, stats helpers; table of all runs |
| `s0_noise.py` | rerun noise floor, prefix reproducibility of thinking |
| `s1_matrix.py` | question x configuration matrix, question types, cheap predictors |
| `reg.py`, `s2a_register.py` | leak / restart detector and its calibration |
| `s2b_rebound.py`, `s2c_leakpred.py`, `s2e_within.py` | rebound as leak + restart, predictors, within-question comparison |
| `s2d_cleancut.py` | counterfactual register-forced cut with bounds |
| `s3_agree.py`, `s3b_policy.py` | error correlation, unanimity, selective-thinking policies with held-out check |
| `s4_paradox.py` | cost table, fix/break counts, caps that lengthen, budget self-estimate |
| `s5a_speed.py`, `s5b_stepmodel.py`, `s5c_stepcheck.py` | timeline reconstruction, step-time model and robustness |
| `sim.py`, `s5d_sim.py` | batch simulator, validation, slots / KV window / caps / scheduling counterfactuals |
| `s5e_prompt.py`, `s5f_writeup.py` | prompt vs generation speed, tail-of-trace sufficiency, write-up cost, leak as a signal |
| `s6_misc.py` | anytime curve, loop guard, precision on the same questions, length stability |
| `s7_tail.py`, `s7b_survival.py`, `s7c_giveup.py` | where the value of thinking sits, survival view, give-up point |
| `s8_temp.py` | sampled vs greedy no-think (stage-B data) |
