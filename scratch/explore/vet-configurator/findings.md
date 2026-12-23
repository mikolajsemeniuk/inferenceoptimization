# Vetting: "a cost model that picks the serving configuration for a reasoning model on a memory-bound box"

2026-12-22. CPU only, recorded data only. Scripts are in this folder (`python3 -I <script>`), outputs in `*.out`.

## Verdict in five lines

1. **Not a paper. A section of a paper plus a README calculator.**
2. The law, a simulator built on it, the workload statistic (token-weighted depth) and "batch size from a latency target" are all published. Only the joint slots x precision x cap x early-exit study on reasoning traffic is open, and a fitted law for GB10 / llama.cpp.
3. The open part is open because, inside the law, it is a corollary: **there is no interior sweet spot.** Throughput rises with slots in 110 of 110 simulated rows, p95 latency under Poisson arrivals never gets worse with more slots in 497 of 497 rows, and "early exit + Q4 + as many slots as fit" wins everywhere the accuracy floor allows it.
4. The law fitted on 1-16 slots **does not extrapolate to 40 slots** on recorded runs: step time is 9-21% too high for thinking traffic and 4-16% too low for no-think traffic. The slopes are off by about half (per-stream part 1.35 ms instead of 0.87, context part 0.67 ms per 1000 tokens instead of 1.14).
5. Chance that a live grid confirms the predicted sweet-spot numbers within 10%: **about 25-30%**. Chance that it confirms the directions (monotone in slots, early-exit gain grows with slots, Q4 gain shrinks with slots): about 80%.

## 1. Prior art

Search by a sub-agent: 28 searches, about 40 pages fetched. Read level: [full] = paper body, [abs] = abstract, [snip] = search snippet. I re-read the abstracts of the seven marked with *.

| paper | what it does | what it leaves open for us |
|---|---|---|
| LIMINAL, arXiv 2507.14397 [full] | step time = (model bytes + KV bytes of the whole batch) / bandwidth | hypothetical hardware; no optimum, no reasoning traffic |
| * Analytical Provisioning for Attention-FFN Disaggregated Serving, arXiv 2601.21351 [full] | attention time linear in the total token load of the batch, fitted by regression; stationary per-slot token load by renewal-reward, with a heavy-tail appendix | optimises only the attention / FFN worker ratio; chat traces; data-centre hardware |
| Memory-Bound but Not Bandwidth-Limited, arXiv 2605.30571 [abs] | batch-1 decode against a weights + KV memory floor on four GPUs | no batch, no configuration rules |
| * SLIM, arXiv 2607.29575 [full] | semi-analytical decode model (dense part + KV traffic), about 6 constants from 3-40 profiled points; an advisor picks the batching configuration under a latency target | vLLM, H100; mean lengths only; no reasoning, quantization or edge box |
| Vidur, arXiv 2405.05465 [full] | simulator with decode time from total KV in the batch; search over batch cap, scheduler, hardware | no quantization, caps, reasoning or edge |
| AIConfigurator, arXiv 2601.06288 [full] | step latency as a function of batch and sequence length; Pareto search over batch and parallelism | fixed output length |
| * Queueing Theoretic Perspective, arXiv 2407.05347 [full] | batch time with a batch x length term; optimal max-token limit under M/G/1 | static batching, step cost not context-dependent |
| "Batching Is Free Until It Isn't" (Substack, Nov 2026) [full] | (W + B*S*kappa) / bandwidth; KV traffic equals weight traffic at B = 30 for 4K context; "ridge" batch for FP16 / INT8 / INT4 | model only, spec-sheet numbers |
| Where Activation Sparsity and KV-Cache Sparsity Cross, arXiv 2609.33889 [full] | per-step byte traffic, closed-form crossover context that shrinks with batch | not a serving study |
| * Reasoning LM Inference Serving Unveiled, arXiv 2510.18672 [full] | empirical: KV swings, stragglers; batch 8-64, quantization, budgets, one knob at a time | no cost model, no joint optimum |
| * EdgeReasoning, arXiv 2511.01866 [full] | Jetson: decode latency with an O^2 / 2 term at batch 1; budgets, quantization, parallel scaling, Pareto regimes | batch measured, not modelled; knobs not joint |
| * LASER, arXiv 2606.31580 [full] | load-aware thinking budget and early exit | single-server FIFO; no batch, slots or quantization |
| Queueing-Aware Optimization of Reasoning Tokens, arXiv 2601.10274 [full] | M/G/1, optimal budget per task, Qwen3-8B | service time affine in tokens; batching not modelled |
| * SIMPLE Law, arXiv 2611.03330 [full] | energy per token with a KV term; intelligence per joule peaks at an intermediate budget | batch not in the model |
| Inference Engineering Pareto Atlas, arXiv 2609.17863 [abs] | quantization x GPU x batch simulator | no reasoning budget, no early exit |
| SCOOT 2408.04323, SLO-Tuner 2603.11340 [snip] | black-box tuning of engine parameters under a latency target | no model |
| llama.cpp discussion #16578, NVIDIA forum posts on DGX Spark [full] | depth sweeps and `-np` sweeps on the same box (60.6 -> 40.6 tok/s at depth 32K; 4 slots x 16K context = 6.3 tok/s) | no fitted law, no thinking traffic, no paper |

Not found: early exit or a thinking cap changing the best batch size (4 searches); a slot-count model for Jetson or Strix Halo (2 searches).

| part of the candidate | status |
|---|---|
| the step law | taken (2507.14397, 2601.21351, Vidur) |
| a simulator that predicts wall time from request lengths | taken (Vidur, SLIM, 2601.21351) |
| token-weighted depth as the workload number, heavy tails | taken in substance (2601.21351, renewal-reward lemma) |
| best slots as a function of depth | partly taken (SLIM advisor, 2407.05347, the Substack "ridge") |
| joint slots x precision x cap x early exit on reasoning traffic | open |
| "correct answers per GPU-hour" to choose the cap | partly taken (2611.03330 per joule, 2601.10274, Cost-of-Pass 2504.13359) |
| a fitted law on GB10 / llama.cpp | open as a paper; forum measurements exist |

## 2. Kill-test (a): out-of-sample validation of the law

Scripts: `v1_oos.py` (`v1_oos.out`), `v1b_scale40.py` (`v1b_scale40.out`). 62 Q8_0 runs, 11 277 requests, slots 1 / 4 / 8 / 12 / 16.

**Half against half (200 random splits by run, balanced fit as in `cross/s5c_stepcheck.py`):**

| quantity | value |
|---|---|
| a | 35.9 ms [34.9, 37.2] |
| b | 0.89 ms per stream [0.58, 1.11] |
| c | 1.14 ms per 1000 context tokens [1.01, 1.30] |
| held-out wall time, mean abs error | 7.2% [5.5, 9.9], signed -4.3%, worst run about 29% |
| held-out per-stream ms / token, mean abs error | 5.1% [4.2, 7.0] |

So the 6.4% in-sample figure holds out of sample (7.2%) inside the fitted range.

**Where it fails:**

| case | result |
|---|---|
| a and b are separated only by 4 one-slot runs (135 requests) | unweighted fit: a = 45.4, b = 0.009; balanced fit: a = 35.8, b = 0.87. Only c and "a + b*k near 8-12 slots" are pinned |
| fit on 12-slot runs only, predict the rest | a = 142, b = -8.0, wall error 101% |
| fit on slots <= 12, predict 16 slots | wall -16.6% (per-stream speed only -5.3%: the slots are not all busy with short requests) |
| fit on no-think, predict thinking | c = 1.39, wall +3.8%, ms / token +9.5% |
| "a few minutes of traffic": one 1-slot run + one no-think run + one thinking run (median 57 min of traffic), 300 draws | held-out wall error 9.5% [6.9, 25.3]; under 10% in 59% of draws; b ranges over [-0.42, 2.39] |
| same without a 1-slot run | 13.8% [7.7, 76.8] |
| new runs, 16 slots, cap 16384 (`window.jsonl` name = full) | wall -7.2% (GSM-Sym), -8.3% (MMLU-Pro); per-stream speed -10% and -12% |
| context shift (w2048, w1024) | wall -19% to -38%: the shift costs time the law does not have |
| deep: 12 streams x 8.5k context | 6.32 tok/s observed, 6.15 predicted (-2.7%) |
| partial load, default KV layout (scattered slots) | 2 scattered 11.9 vs 26.1 predicted; 4 deep scattered 5.2 vs 12.8; ratios down to 0.17 of the prediction in `slots.jsonl` |
| partial load, `--kv-unified` (shared GPU, ratios only) | 12 slots / 2 slots = 0.89 observed, 0.75 predicted |

**40 slots (new, `v1b_scale40.py`).** The votedata runs used 40 concurrent requests (time to first token 0.2-0.8 s, so nothing was queued; server flags were not logged). They were never used for the law.

| run (40 slots) | step time observed | law | error |
|---|---|---|---|
| GSM-Sym thinking, seeds 3-5 | 131-137 ms | 148-149 ms | +9 to +13% |
| MMLU-Pro thinking, seeds 3-5 | 160-166 ms | 192-193 ms | +16 to +21% |
| GSM-Sym no-think, seeds 2-3 | 95-97 ms | 81-82 ms | -14 to -16% |
| MMLU-Pro no-think, seeds 1-3 | 113-115 ms | 107-110 ms | -4 to -7% |

* A line through the 12 runs at 40 slots: step = 89.7 ms + 0.67 ms per 1000 context tokens. The law says 70.8 ms + 1.14.
* So at 40 slots the per-stream part is 1.35 ms (law 0.87, +54%) and the context slope 0.67 (law 1.14, -41%). The two errors cancel for medium depth, which is why the totals look acceptable.
* Run-level refit on all 76 runs: a linear law gives a = 39.1, b = 1.13, c = 0.84 with 6-11% error per group. Adding a k x context term (c falls by 0.019 per slot) gives 2.4% at 40 slots, 0.8% at the new 16-slot runs, 5.7% on the old 62.
* Consequence: the earlier statement "more slots do not help thinking traffic" (`cross/findings.md`) is too pessimistic. Recorded GSM-Sym thinking: about 150 tok/s at 16 slots (cap 16384, 200 requests), about 294 tok/s at 40 slots (cap 8192, 600 requests).
* Caution: one slot count, 12 runs, a different day, server flags unknown. It is a pointer, not a result.

## 3. Kill-test (b): the configuration grid in the simulator

Scripts: `v0_extract.py`, `vsim.py` (simulator with segments), `v2a_q4law.py`, `v2_grid.py` (1100 saturated runs, 5500 Poisson runs), `v3_sweet.py` (`v3_sweet.out`).

Inputs: no-think GSM8K (n = 200); thinking GSM-Sym (n = 600, 100 problems) and MMLU-Pro (n = 480, 120 problems) from votedata seed 1, extended to 16k with `continue.jsonl`, probes from `probe.jsonl`; thinking MATH-500 (n = 200) from the baseline with the recorded soft budgets. Q4_K_M law: a = 23.5 ms, c = 1.07 (b held at 0.87 because Q4 runs exist only at 12 and 16 slots). CIs: bootstrap over problems.

**Everything in the saturated case collapses to one formula.** requests / s = 1 / (E[g] (a / k + b) + c E[g] L), with L = token-weighted depth = E[sum of depths] / E[tokens]. On the same request stream the simulator and the formula agree within 0.6-5%. The simulator is needed only for latency under arrivals.

| workload, policy | accuracy | difference to cap 16384 [95% CI] | tokens | L | half-saturation slots a / (b + cL) |
|---|---|---|---|---|---|
| GSM8K no-think | 96.0 | - | 238 | 241 | 31 |
| GSM-Sym, cap 16384 | 93.0 | 0 | 2151 | 1952 | 11.5 |
| GSM-Sym, cap 8192 + no-think fallback | 92.5 | -0.5 [-1.3, 0.0] | 2110 | 1733 | 12.6 |
| GSM-Sym, early exit | 92.2 | -0.8 [-2.3, +0.3] | 1128 | 802 | 20 |
| MMLU-Pro, cap 16384 | 73.8 | 0 | 3672 | 3708 | 7.0 |
| MMLU-Pro, cap 8192 + fallback | 72.1 | -1.7 [-4.0, +0.4] | 3370 | 2630 | 9.2 |
| MMLU-Pro, cap 4096 + fallback | 68.5 | -5.2 [-9.8, -1.5] | 2893 | 1785 | 12.3 |
| MMLU-Pro, forced answer at 2000 | 71.3 | -2.5 [-5.6, +0.6] | 1891 | 1302 | 15 |
| MMLU-Pro, early exit | 71.0 | -2.7 [-6.7, +1.5] | 1758 | 2079 | 11 |
| MATH-500, cap 16384 | 86.0 | 0 | 5044 | 3973 | 6.6 |
| MATH-500, cap 8192 + fallback | 81.0 | -5.0 [-8.5, -2.5] | 4559 | 2793 | 8.8 |
| MATH-500, soft budget 2048 | 85.0 | -1.0 [-4.0, +2.0] | 3942 | 3477 | 7.4 |

Two side results of this table:
* Against the 16k baseline, early exit on MMLU-Pro is -2.7 points (CI includes 0). The "70.4 vs 70.8" in the changelog compared it with the 8k-capped baseline.
* A forced answer after 2000 thinking tokens does as well as the probe rule on MMLU-Pro (71.3 vs 71.0) at similar tokens.

**Predicted throughput (Q8_0, requests / h at 4 / 8 / 16 / 32 / 64 slots):**

| workload, policy | 4 | 8 | 16 | 32 | 64 | per-stream tok/s at 16 / 64 |
|---|---|---|---|---|---|---|
| GSM8K no-think | 1500 | 2687 | 4450 | 6620 | 8758 | 18.5 / 9.2 |
| GSM-Sym, cap 16384 | 141 | 225 | 321 | 407 | 470 | 12.2 / 4.5 |
| GSM-Sym, early exit | 286 | 486 | 742 | 1006 | 1224 | 15.5 / 6.8 |
| MMLU-Pro, cap 16384 | 69 | 100 | 131 | 154 | 169 | 8.8 / 2.9 |
| MMLU-Pro, early exit | 175 | 277 | 391 | 491 | 564 | 12.3 / 4.7 |
| MATH-500, cap 16384 | 51 | 74 | 95 | 112 | 123 | 8.5 / 2.8 |

**Are the interactions real? Yes, but they all point the same way.**

| interaction | 1 slot | 4 | 16 | 64 |
|---|---|---|---|---|
| early exit vs full, GSM-Sym (tokens 1.91x) | 1.89x | 2.03x | 2.31x | 2.61x |
| early exit vs full, MMLU-Pro (tokens 2.09x) | 2.30x | 2.55x | 2.99x | 3.34x |
| cap 8192 vs 16384, MMLU-Pro (tokens 1.09x) | 1.12x | 1.19x | 1.31x | 1.38x |
| Q4_K_M vs Q8_0, no-think GSM8K | 1.50x | 1.44x | 1.30x | 1.14x |
| Q4_K_M vs Q8_0, MMLU-Pro thinking | 1.44x | 1.31x | 1.16x | 1.09x |
| early exit + Q4 vs product of the two, GSM-Sym | 2.82 vs 2.78 | 2.86 vs 2.78 | 2.91 vs 2.79 | 2.94 vs 2.87 |

* Early exit and caps gain more GPU time than tokens, and more so with more slots.
* Weight quantization is a small-batch optimisation: 1.5x at one slot, about 1.1x at 64 slots of thinking traffic.
* Early exit and Q4 combine almost exactly as a product: no interaction between them.

**Does early exit or a lower cap move the best number of slots? There is no best number.**

* Saturated: requests / h rises with slots in all 110 (workload, policy, precision) rows.
* Poisson arrivals: p95 latency gets worse by more than 5% when slots are added in 0 of 497 stable rows. It falls, then stays flat. What moves is the smallest slot count that is enough (within 10% of the best p95):

| workload at load 0.9 of the reference capacity | full, Q8 | full, Q4 | early exit, Q8 | early exit, Q4 |
|---|---|---|---|---|
| GSM-Sym (289 requests / h) | 24 slots, p95 495 s | 16, 325 s | 12, 123 s | 8, 81 s |
| MMLU-Pro (118 requests / h) | 24, 1461 s | 16, 932 s | 8, 267 s | 8, 183 s |

* The only rule with a number is a speed floor. Largest slot count with at least 10 tok/s per stream, (1 / s - a) / (b + cL):

| workload | Q8_0 [range from the CI of the law] | Q4_K_M | same from the two refits that include 40 slots |
|---|---|---|---|
| no-think GSM8K | 56 [43, 79] | 68 | 45, 40 |
| GSM-Sym thinking | 21 [16, 26] | 26 | 21, 19 |
| GSM-Sym early exit | 36 [27, 47] | 44 | 33, 31 |
| MMLU-Pro thinking | 13 [9, 15] | 16 | 14, 11 |
| MMLU-Pro early exit | 20 [15, 24] | 25 | 21, 18 |
| MATH-500 thinking | 12 [9, 14] | 15 | 13, 10 |

* Memory wall: KV is 147 456 bytes per token (f16), so about 766 000 tokens fit. With per-slot reservation a 16k cap allows 45 slots, 8k allows 88, 4k allows 166. With `--kv-unified` the pool matters, not the cap: peak held context at 64 slots is 165k-336k tokens. At 45 slots thinking traffic is already at 80-87% of its ceiling, so the wall costs little.

**"Correct answers per GPU-hour" is not a usable objective.** It is maximised by not thinking: GSM-Sym 6575 / h without thinking vs 437 / h at cap 16384 (64 slots); MMLU-Pro 1237 vs 124; MATH-500 1363 vs 107. Raising the cap one step costs 93-570 GPU-seconds per extra correct answer with no pattern across steps (each accuracy step is inside its CI). There is no knee to recommend.

**Best joint configuration.** With an accuracy floor of 1 point below cap 16384: GSM-Sym: early exit + Q4 (1480 correct / h at 64 slots against 292 for cap 16384, Q8_0, 16 slots); MMLU-Pro: only cap 16384 passes, so Q4 + more slots (138 vs 98); MATH-500: soft budget 2048 + Q4 (156 vs 80). In every case the winner is "the shortest policy the floor allows, Q4, most slots". One corner dominates.

## 4. Which predictions are worth a paper

| prediction | judgement |
|---|---|
| throughput is monotone in slots; knee at a / (b + cL) | obvious; the "ridge" of the roofline, published |
| latency under load is flat beyond "enough slots" | obvious |
| early exit + Q4 + most slots dominates | obvious |
| heavy tails raise the effective depth (L is 1.6-2.0x the depth of a fixed-length workload with the same mean) | known (renewal-reward in 2601.21351) |
| early exit saves 1.9x tokens but 2.3-2.6x GPU time, growing with slots (MMLU-Pro 2.1x -> 3.0-3.3x) | mildly new as a number; a corollary of the law; good as one table in a paper about early exit |
| Q4 is worth 1.5x at one slot and about 1.1x at 64 slots of thinking traffic | direction known (QServe, the Substack post); the numbers for a reasoning model are new; README-level |
| no cap maximises correct answers per GPU-hour; the price of an extra correct answer has no knee | a useful negative result, not a contribution |
| the 16-slot law breaks at 40 slots: context cost per token falls with batch width, per-stream cost rises | the only surprising item. Engine- and box-specific, thin evidence (12 runs). Worth the 2 GPU-hours of block B below before anything else |

## 5. Smallest GPU grid

`v4_gridplan.py` (`v4_gridplan.out`), times from the simulator, expect +-20%. All with `--kv-unified` unless stated.

| block | cells | what it decides | time |
|---|---|---|---|
| B. step-time surface: k in {1, 4, 12, 24, 40, 64} streams prefilled to depth {300, 2000, 8000}, 384 new tokens each (the existing `-step deep`, extended); Q8_0 and Q4_K_M; Q8_0 again with the default KV layout | 54 | the law itself up to 64 slots, a / b / c per precision, the k x context term, the 10 tok/s limits | 1.8 h |
| A. slot sweep, closed loop: slots {1, 4, 8, 16, 32, 48, 64} x {no-think GSM8K, thinking GSM-Sym, thinking MMLU-Pro}, cap 16384 | 21 | monotone throughput, knee, simulator error on real request mixes | 7.9 h |
| C. early exit and cap replayed as per-request token limits from the recorded stop depths: slots {4, 16, 48} x {GSM-Sym exit, MMLU-Pro exit, MMLU-Pro cap 8192} | 9 | "the gain grows with slots" (2.0x -> 2.3x -> 2.6x) | 3.1 h |
| D. Q4_K_M: slots {1, 16, 48} x {no-think GSM8K, thinking GSM-Sym}, {16, 48} x MMLU-Pro | 8 | "the Q4 gain falls from 1.5x to 1.1x" | 2.2 h |
| E. Poisson arrivals, 40 min per cell: loads {0.3, 0.9} x slots {8, 24, 48} x {`--kv-unified`, default} x {thinking GSM-Sym, no-think GSM8K} | 24 | "p95 never rises with slots" (model) against the slot trap (default layout) | 16 h |

Total about 31 h. Minimum that settles the claim: B (1.8 h), then A at slots {4, 16, 48} (about 3.2 h), C at {16, 48} (about 2.2 h), D (2.2 h), E for thinking traffic at load 0.9 only (4 h): **about 13 h**. Block B alone decides whether the law is worth anything beyond 16 slots.

Harness work needed: `--kv-unified` in docker-compose, an arrival-driven load generator, per-request token limits for the replay, logging of server flags with every run.

## 6. Verdict

**What survives as an original element**
* Not the law, not the simulator, not the workload statistic, not "slots from a latency target".
* Left: (1) the joint table of slots x precision x cap x early exit for a reasoning model on a unified-memory box; (2) a fitted and validated law for GB10 / llama.cpp including the departure from linearity at wide batches; (3) GPU-time accounting for efficient-reasoning methods (early exit saves 2.3-3.3x GPU time where tokens say 1.9-2.1x).
* (1) has no sweet spot inside it, so requirement 3 of the brief (a parameter whose best value nobody has characterised) is not met. The only number is the slot limit for a speed floor, which is a one-line formula.

**Probability that a live grid confirms the predictions**

| claim | probability |
|---|---|
| throughput per cell within 10% at 4-16 slots, full load | about 70% (held-out error 7.2%, worst run 29%) |
| throughput per cell within 10% at 32-64 slots | about 25% (recorded 40-slot runs are 9-21% off) |
| slot limit for 10 tok/s within 10% | about 30% (three versions of the law give 55 / 45 / 40 for no-think, 13 / 14 / 11 for MMLU-Pro) |
| p95 latency under Poisson arrivals within 10% | about 35% with `--kv-unified` (never measured at partial load on an idle GPU); near 0% with the default layout |
| all sweet spots within 10% | **about 25-30%** |
| directions and ordering of configurations | about 80% |

**Main risks**
* The law is published (2507.14397, 2601.21351, Vidur, SLIM); a reviewer will ask what is new beyond a refit.
* One engine, one box, one model. Partial-load behaviour is dominated by an engine quirk that a flag removes.
* The fit rests on 4 one-slot runs for the split between a and b, and has no data above 16 slots except the 12 unlogged votedata runs, which contradict it.
* No interior optimum: "recommend a sweet spot" becomes "use every knob and the most slots".
* The Q4 law has b assumed, not measured.

**Format**
* README + `pkg/costmodel`: fit (a, b, c, optional k x context term) from block B, print the slot limit for a speed floor and the expected capacity. About 2 GPU-hours and one day of work.
* One section in a paper whose contribution is something else (the stopping rule, or the progressive cache): "cost in depth-aware GPU-seconds instead of tokens", with the early-exit and Q4 tables above and the calibration protocol.
* Not a paper on its own.

## 7. Caveats and one incident

* Server flags of the votedata runs (40 workers) were not logged; "40 busy slots" is inferred from 0.2-0.8 s time to first token and 39.4 average concurrency.
* Early exit is simulated from probes of seed-1 runs capped at 8192 tokens, extended by `continue.jsonl`; MATH-500 has no probes, so no early-exit row there.
* The Poisson results are simulator output only. No recorded run has arrivals.
* `v3_sweet.py` S2 / S3 numbers come from a resampled stream of 3000 requests; S5 uses the closed form. They differ by up to 5% (19% on one heavy-tailed soft-budget workload).
* **Shared file.** `cross/stepmodel.json` is rewritten with an unweighted fit (a = 45.4, b = 0.009) every time `cross/s5b_stepmodel.py` is imported, and only `s5c_stepcheck.py` run to the end writes the published values back. I triggered this once (`s5c_stepcheck.py | head`), and the file changed again at 16:03 UTC without me, so another agent runs these scripts too. I restored it by running `s5c_stepcheck.py` to completion (values identical to the original: 0.0358012, 0.000873860, 1.14054e-06) and made this folder independent of it (`law_q8.json`). Any agent that imported `cross/sim.py` between about 16:00 and 16:05 UTC may have used the wrong law. Running `cross/s5a_speed.py` also rewrote `cross/speed_recs.json` (same size, regenerated from the same data).

## 8. Script index

| script | output | what it does |
|---|---|---|
| `v0_extract.py` | `slim.json` | slim rows from votedata, probe, continue, window |
| `vsim.py`, `law_q8.json` | - | simulator: segments per request, arrivals, start / end per request |
| `v1_oos.py` | `v1_oos.out`, `feat.json` | half-against-half, structured splits, minimal calibration sets, new runs, direct probes of the law |
| `v1b_scale40.py` | `v1b_scale40.out` | run-level view, 40-slot runs, refits, effect on the rules |
| `v2a_q4law.py` | `v2a_q4law.out`, `laws.json` | law per weight precision |
| `v2_grid.py` | `grid.json` | policies (caps, forced answer, early exit, soft budgets) x slots x precision; saturated and Poisson |
| `v3_sweet.py` | `v3_sweet.out` | closed form, throughput tables, interactions, slot rules, joint best, cap objective, memory wall, sensitivity |
| `v4_gridplan.py` | `v4_gridplan.out` | GPU grid with run times |
