# Vetting "batch noise as a free ensemble": findings (2026-12-22)

Verdict in one line: **the observation is real and replicates on four tasks and two weight precisions, but the candidate has no edge.** Disagreement of two greedy runs is a weaker error detector than disagreement of two T=0.7 samples at the same cost, on every data set where both exist; the evaluation-noise angle is already published, on the same model family and tasks. Do not make this the paper topic.

CPU only, recorded rows only. Scripts and their outputs are in this folder (`python3 -I <script>`): `a_pairs.py`, `b_cross.py`, `c_diverge.py`, `d_noise.py`, `e_extra.py`, `common.py`. Brackets are 95% bootstrap CIs, resampling problems (stage B) or questions (200-question sets).

## 1. Prior art

One search agent ran 39 queries and read the papers below; I re-opened the three closest abstracts myself (arXiv 2612.01085, 2611.29663, NeurIPS page 178257) and they match.

| claim | status | closest paper |
|---|---|---|
| A. T=0 rerun disagreement as a correctness signal / gate | partly published, one unread kill candidate | Tan et al., "Detecting and Mitigating Non-Deterministic Answer Flips for Reliable LLM Inference", NeurIPS 2026 workshop "Can We Trust AI Evaluation?", https://neurips.cc/virtual/2026/178257 (abstract only; OpenReview blocked) |
| B. comparison with sampled self-consistency at equal cost | not found | Khan & T, arXiv 2611.16478 (says self-consistency "was not completed") |
| C. flip rate vs load, slots, KV, quantization | mostly published on vLLM; llama.cpp slots x GGUF precision not found | Ronan, arXiv 2612.01085; Patodiya, arXiv 2609.04748 (llama.cpp, one slot only) |
| D. noise floor of a single greedy run | published | Ronan, arXiv 2612.01085; Rane, arXiv 2611.29663; Yuan et al., arXiv 2506.09501 |

What each close paper does and leaves open:

* **Tan et al.** (abstract only): greedy answers flip under dynamic batching (Gemma-4-E4B on MMLU-Pro: 29% of questions have more than one answer across reruns); a single-run flip predictor; three uses, including "raising accuracy at a fixed compute budget" and estimating run-to-run SD from one run. The abstract does not name self-consistency and frames the target as flip likelihood, not correctness. Someone must read the full text before any novelty claim on A.
* **Ronan, 2612.01085** (full paper by the agent, abstract by me): Qwen3-1.7B / 4B on vLLM, GSM8K, MATH-500, MMLU-Pro. Identical greedy rerun: about 8.3% graded flips on MMLU-Pro; flips by request order, compile cache, concurrency (96 concurrent: 4.7-6.1%; concurrency 1 reproduces every text), FP8 KV cache, device. States which score differences fall inside rerun noise. No accuracy of flipped items, no signal use.
* **Rane, 2611.29663** (same reading): Qwen3-4B on vLLM, 3,380 items. Restart floor 1.38%, reorder floor 1.72%; speculative decoding, prefix cache, chunked prefill all at the floor; FP8 KV 3.36%. Flip direction balanced (63 vs 61). Minimum top-1/top-2 margin predicts a flip with AUC 0.89, output length alone 0.88. No signal use.
* **Khan & T, 2611.16478** (abstract + rendering): disagreement between an 8-bit and a 3-6-bit copy as an abstention signal: AUROC 0.684 vs 0.682 for plain answer entropy. Negative result for the nearest "numerical perturbation" signal.
* **Mehta, 2602.11619**: run-to-run consistency of agents at T=0.7 as uncertainty (AUROC 0.62-0.78); notes T=0 still diverges, no T=0 accuracy split.
* **Fu et al., 2601.06118** and **Messina & Scotta, 2604.22411** ("background temperature"): mechanism and a content-agnostic measure; no accuracy, no signal. **Atil et al., 2408.04667**: only a model-level correlation between stability and accuracy; item-level analysis listed as future work.
* Others confirming D or C: Yuan et al. 2506.09501 (NeurIPS 2025), Patodiya 2609.04748, Du et al. 2609.26621, Chu et al. 2605.30218, Pape et al. 2605.19537, Chen et al. 2608.22331, Thinking Machines post.
* Two blog posts state idea A without evidence (256.one, memx.app).

What is left after the search: only B, and our recorded data answers B against the candidate (section 2a).

## 2. Kill-tests

### a. Greedy pair vs sampled pair: the greedy pair loses (`a_pairs.py`, `e_extra.py`)

MMLU-Pro stage B, 474 variants, 119 problems. Served answer = first run of the pair; signal = the two answers differ.

| pair | agree share | accuracy when agree | when differ | errors flagged | right answers flagged | AUC for "served answer wrong" |
|---|---|---|---|---|---|---|
| two greedy runs (T=0) | 85.2% | 71.0% | 26.4% | 30.6% | 6.1% | 0.623 [0.583, 0.667] |
| two sampled runs (T=0.7) | 76.1% | 77.9% | 31.5% | 49.4% | 11.3% | 0.691 [0.649, 0.735] |
| greedy served, one sample as probe | 76.6% | 75.8% | 27.3% | 47.9% | 9.9% | 0.690 [0.648, 0.735] |

* AUC, greedy pair minus sampled pair: **-0.068 [-0.102, -0.036]**. Without pairs that contain a run truncated at 4096 tokens: -0.089 [-0.125, -0.057].
* The greedy flip is the same kind of evidence at about 60% of the recall: positive likelihood ratio 5.05 vs 4.38 (difference +0.66 [-0.74, +2.84]). It is sampling disagreement at a lower effective temperature, not a different signal.
* Three runs: greedy, greedy, sample 0.711 vs three samples 0.747 (-0.036 [-0.066, -0.007]).
* (The brief's "22.9% when different" is one serving order; averaged over both orders it is 26.4%.)

Policy "pair agrees: serve the no-think answer, else one thinking run" (truncated thinking falls back to the no-think answer):

| policy | accuracy | tokens | GPU-s (cost law, 12 slots) |
|---|---|---|---|
| one greedy run | 64.5% | 653 | 3.41 |
| one sampled run | 66.8% | 538 | 2.59 |
| two greedy runs as gate | 67.9% | 2086 | 12.99 |
| two sampled runs as gate | 71.3% | 2222 | 13.90 |
| always think | 72.4% | 3226 | 22.34 |

* Greedy gate minus sampled gate: accuracy **-3.4 [-6.5, -0.4]** points, tokens -136 [-367, +119], GPU-s -0.91 [-2.67, +0.94].
* Gain over escalating the same share at random: greedy gate +2.3 [+0.8, +3.8], sampled gate +3.2 [+1.6, +4.6].

Second model, Q3_K_M weights, 200 questions per task (greedy replicate from the quantization run, samples from the cascade run; caps 4096 vs 1024), AUC greedy pair minus sampled pair: GSM8K -0.133 [-0.287, -0.005], MMLU -0.066 [-0.112, -0.025], MMLU-Pro -0.052 [-0.097, -0.004]. Same direction on all four data sets.

### b. More tasks and server load (`b_cross.py`)

Greedy Q8_0 replicates with identical prompts: baseline (16 slots, cap 4096), budget-0 (12 slots, cap 16384), tracecompress/none (8 slots, cap 4096), kvcachequant/f16 (4 slots, n=100). `cachehint` runs answer paraphrases, so they are not replicates and are excluded (the pair listed in `cross/s0_noise.py` is not a rerun).

| task | answer differs between two runs | accuracy when agree | when differ | AUC (2 runs) | AUC (3 runs) |
|---|---|---|---|---|---|
| GSM8K (n=200) | 1.0-2.0% | 96.0-96.4% | 37.5-50.0% (2-4 pairs) | 0.589 | 0.606 |
| MATH-500 (n=191-200) | 8.4-11.5% | 79.1-81.1% | 27.8-43.2% | 0.596 [0.557, 0.640] | 0.611 |
| MMLU-Pro (n=198-200) | 9.5-11.6% | 66.3-68.0% | 26.3-40.0% | 0.569 [0.541, 0.598] | 0.595 |
| MMLU (n=100) | 9.0% | 75.8% | 44.4% (9 pairs) | 0.565 | - |

* The observation replicates: flipped questions are right about half as often. As a detector it stays weak, because flips are rare.
* A known cheap gate beats it on the same questions. "No-think answer differs from the budget-128 answer": AUC for a wrong answer 0.856 (MATH-500), 0.714 (MMLU-Pro), 0.828 (GSM8K); AUC for "thinking helps" 0.945 / 0.785 / 0.909, against 0.685 / 0.646 / 0.635 for the greedy pair.
* The greedy-pair gate is no better than mixing no-think and thinking at random in GPU-seconds: MATH-500 82.0% at 18.2 GPU-s (random mix at that cost: about 81.0%); MMLU-Pro 68.4% at 17.2 GPU-s (random mix: about 69.6%).
* **Load:** no dependence is visible. Answer-flip rates for slot pairs 16 vs 12, 16 vs 8, 12 vs 8 are 9.0 / 8.4 / 11.5% (MATH-500) and 9.5 / 10.1 / 11.6% (MMLU-Pro), all CIs overlapping. Every recorded pair mixes two slot counts, so load is not identifiable from this data.
* Text divergence behaves like a per-token hazard: 1.0-2.8 splits per 1000 generated tokens on GSM8K, MATH-500, MMLU-Pro at 4-16 slots (half-life 250-670 tokens), 6.6 on MMLU. Once texts split, the answer flips in 2-5% (GSM8K), 19-23% (MATH-500), 19-25% (MMLU-Pro).
* One slot: plain vs n-gram speculation that almost never fired gives 97.5% identical texts (GSM8K, n=40); with n-gram or draft-model speculation active, 40-45% of greedy texts change. Long-context QA with short answers at 4 slots: 98-100% identical. There is no clean one-slot pair without speculation in the repo.
* Stage B flip rate does not depend on phrasing (13.6-16.0% over the four phrasings). Both stage-B greedy runs shared the server with thinking jobs (median time to first token 8.8 s and 20.8 s), so that 14.8% is a mixed-load number.

### c. Where the runs diverge (`c_diverge.py`, `e_extra.py`)

* Greedy texts differ in 72.6% of pairs; first difference at a median of token 90 (quartiles 42 and 215), 28% into the shorter text. Sampled pairs split at token 3.
* Divergence position does not predict a wrong answer: AUC 0.528 [0.473, 0.580] (tokens), 0.572 (relative). Among diverged pairs an early split predicts an answer flip (0.688) but not an error (0.494). Best greedy score (flip, then position) 0.617, still -0.073 [-0.135, -0.017] below the sampled pair.
* Thinking: greedy flip rate is 19.7% where thinking helps against 12.3% where it does not; AUC for "thinking helps" **0.529 [0.481, 0.573]**. The sampled pair: 62.1% against 16.9%, AUC **0.719 [0.643, 0.797]**.
* Flips sit on long outputs: mean greedy length 1568 tokens when the pair flips, 495 when it agrees; 16.4% vs 2.5% of runs at the cap. Length of one run predicts the flip with AUC 0.808 [0.732, 0.875] (Rane reports 0.88), but predicts a wrong answer with only 0.575.

### d. Evaluation noise floor (`d_noise.py`)

| task | score flips between two reruns | 95% band for an accuracy difference between two single runs, n=200 |
|---|---|---|
| GSM8K | 1.2% (11/900) | +-1.5 points |
| MATH-500 | 7.2% (42/582) | +-3.7 points |
| MMLU | 8.0% (8/100) | +-3.9 points |
| MMLU-Pro | 6.5% (39/596) | +-3.5 points |

* No-think comparisons in this repo (Q8 against Q6 / Q4 / Q3 / Q2, neighbouring precisions, KV f16 / q8_0 / q4_0): **27 of 34** accuracy differences are inside the rerun band; 15 of 34 have no more score flips than a rerun. Outside: Q2_K on GSM8K, MATH-500 and MMLU-Pro; Q3_K_M on MATH-500 (-5.0); Q4 to Q3 on MATH-500; Q3 to Q2 on GSM8K and MMLU-Pro.
* Thinking comparisons (band from stage-B seed-to-seed flips: 2.2% GSM-Symbolic, 9.6% MMLU-Pro; MATH-500 and MMLU borrow the MMLU-Pro rate): **32 of 39** inside. Outside: cap 4096 vs 16384, budget 128 vs full and estimate vs full on MMLU-Pro, Q2_K.
* Thinking with a fixed seed is not repeatable: two runs of the same request (cap 4096) differ in 8.5% / 13.5% / 30.5% of answers (GSM8K / MMLU / MMLU-Pro); most differing pairs contain a truncated run, and the older run's settings are not fully documented.
* To bring the band under +-2 points: about 1000 questions, or 3 runs per configuration at n=200.
* This is useful for the repo's own tables, but it is finding D, already published by Ronan on Qwen3 with GSM8K, MATH-500 and MMLU-Pro.

## 3. Sweet spot

* Repeats, sampled runs on MMLU-Pro: 2 runs AUC 0.691, policy 71.3% at 13.9 GPU-s; 3 runs AUC 0.747, policy 72.6% at 19.6 GPU-s. Always thinking is 72.4% at 22.3 GPU-s, so the third probe buys almost nothing. Greedy repeats 2 to 3: AUC +0.015 to +0.026. Two is the only defensible number, and the probe should be a T=0.7 sample.
* A grid that would map flip rate and signal quality against load, if anyone still wants it: one server with 12 slots; 1, 2, 4, 8, 12 busy slots held by filler traffic; `--kv-unified` on / off; Q8_0 and Q4_K_M; MMLU-Pro and MATH-500, 200 questions, cap 2048; per cell 3 greedy runs plus samples at T = 0.1, 0.3, 0.7 to place batch noise on the temperature curve. 20 cells, roughly 40-60 GPU-hours, dominated by the low-occupancy cells.

## 4. Verdict

* **Original element that survives:** none as a method. What is not in the literature I could read is the negative result B: a T=0 rerun flag has the same likelihood ratio as a T=0.7 disagreement at about 60% of its recall, and predicts "thinking helps" at chance (0.53 vs 0.72). That is a paragraph in another paper, not a topic.
* **Probability a live run confirms:** "flipped questions are less often right" on a new task: about 90% (already seen on 4 tasks, 2 precisions). "Greedy pair matches or beats a sampled pair": about 5%. Probability a reviewer accepts the candidate as new: about 10%, less if Tan et al. covers correctness.
* **Main risk, now measured:** it is weak sampling and loses to T=0.7 agreement by 0.05-0.13 AUC and 3.4 accuracy points in the gate, at equal tokens.
* **GPU runs:** none recommended for this candidate. If the mechanism must be confirmed for the changelog: MMLU-Pro, 50 questions, greedy, twice at one slot and twice at 12 slots, cap 2048, about 1 GPU-hour; expected zero flips at one slot.
* **Worth keeping for the repo:** report every single-run comparison with the rerun band above; use a T=0.7 sample, not a second greedy run, wherever a probe is needed; `cachehint` runs are not replicates of the baseline.
