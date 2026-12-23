# ideas-control: control of thinking and answer quality (2026-12-22)

Verdict in one line: **10 candidates, 1 weak survivor with an original mechanism, 1 benchmark-only survivor, 8 dead** (taken in the
literature, or null on recorded data). Nothing from this lens clears the "a reviewer accepts it as new" bar on its own.

Data: seed-1 thinking runs of `output/votedata` with probes (`output/explore/trajectory/*/probe.jsonl`): 600 GSM-Symbolic runs
(100 problems), 480 MMLU-Pro runs (120 problems). Probes exist for seed 1 only (not 5 seeds). Cost: every probe pays its answer
tokens at its depth; GPU-seconds by the cost law, 12 streams. CIs: 95% cluster bootstrap over problems.
All scripts in this folder, `python3 -I <script>`; outputs in `<script>.out`.

Baselines reproduced (`s0_facts.py`): full thinking 92.0% / 2098 tok / 12.24 GPU-s (GSM), 70.6% / 3197 / 22.09 (MMLU-Pro);
two consecutive probes agree 92.0% / 1124 / 5.32 and 70.4% / 1628 / 8.89; no-think 90.5% / 264 / 1.14 and 64.4% / 649 / 3.38.

## Facts that change how the probes should be read (`s0_facts.py`)

1. A forced answer is not a read-out, it is a second reasoning channel. Mean probe answer: 207-437 tokens (GSM), 265-492 (MMLU-Pro);
   97% of GSM probes and about half of MMLU-Pro probes are worked solutions. Probes capped at 16 tokens never exit on GSM and cost
   2x on MMLU-Pro (`s1_stop.py`).
2. A little thinking is worse than none. Static budget (think B tokens, force the answer), `s4_price.py`:
   GSM 250: 87.7% / 469 tok, 500: 88.5 / 702, 1000: 90.2 / 1154, against no-think 90.5 / 264. MMLU-Pro 250: 62.3 / 515 against
   no-think 64.4 / 649; 500: 69.0 / 766; 2000: 71.2 / 1891; 4000: 72.1 / 2658.
3. Probe confidence: 98% of GSM probes have p >= 0.99 (useless). MMLU-Pro: p >= 0.99 -> probe equals the final answer 82-94%, else 50-67%.
4. Thinking text states the probe's answer -> the probe equals the final answer in 93-100% (n=30-124 per checkpoint), but only 32% of
   runs have stated anything by 1000 tokens.
5. Convergence depth is partly a property of the question: Spearman across phrasings 0.41 (GSM) / 0.60 (MMLU-Pro), across number
   instances 0.38; P(sibling converged by 250 | this one did) 91% / 82% against 52% / 29%.

## Ranked list

### 1. Cache as stopping evidence (weak survivor)
- **Statement.** On a semantic-cache hit the cached answer is never shown to the model and never served by itself; it is compared with
  the first forced answer of the new request, and agreement ends thinking. The served answer is always one the model just produced for
  this exact request, so a false hit cannot produce a foreign answer.
- **Original element.** The cached answer replaces the second probe of the early-exit rule ("probe zero"). Closest: LaCache compares
  the first k generated tokens with the cached response (not reasoning models, adversarial motive); vCache compares full answers to
  learn thresholds.
- **Kill-test** (`s2_cache.py`, `s7_curves.py`; ordered pairs of phrasings of one question, earlier one served by two-agree):

  | policy on a hit | GSM acc / GPU-s | MMLU-Pro acc / GPU-s |
  |---|---|---|
  | two-agree, no cache | 92.0 / 5.32 | 70.4 / 8.89 |
  | classic cache (serve cached answer) | 92.0 / 0 | 70.4 / 0 |
  | verify, first probe at 250 | 92.3 / 3.01; d +0.3 [-0.3, +1.0]; x0.57 [0.51, 0.60] | 70.3 / 6.68; d -0.1 [-1.3, +1.1]; x0.75 [0.69, 0.80] |
  | verify, first probe at 500 | 92.1 / 4.48; x0.84 | 72.7 / 7.55; d +2.3 [+0.9, +3.8]; x0.85 [0.78, 0.92] |
  | no-think answer equals cached answer | 92.8 / 2.21; d +0.8 [0.0, +1.8]; x0.42 | 72.5 / 8.10; d +2.1 [+0.4, +3.8]; x0.91 |

  False hits (cached entry from another problem): classic 0.2% / 10.7% correct; verify 92.0% / 69.8% at x1.00 / x0.91 of baseline cost.
  With a share phi of false hits classic loses 0.9 pt (GSM) / 0.6 pt (MMLU-Pro) per 1% of phi; verify is flat.
  No tuning was involved (fixed rules), n = 1200 / 1440 true pairs, 1784 / 1424 false pairs.
- **Why weak.** With a correct gate the classic cache gives the same accuracy for zero tokens. The method only pays where the gate
  is unreliable (grey-zone hits), and it saves 15-43% of an early-exit request, not the request.
- **Sweet-spot parameter.** Verification depth (0 = no-think, 250, 500, 1000) against the gate's false-hit share. Curve above:
  GSM best at 0-250, MMLU-Pro best at 500.
- **GPU grid.** votedata stream (1080 requests: paraphrases, near-misses, unrelated) x depth {0, 250, 500, 1000} x gate {similarity
  0.80 / 0.90 / 0.95, LLM gate} x probe form {worked, "Answer:" prefill capped at 16 tokens}; baselines classic, vCache, two-agree.
  About 10 configurations x 1.7 h = 15-17 GPU-h, plus a second seed.
- **Probability a full run confirms the numbers:** 70%. Probability it reads as new to a reviewer: about 25% ("LaCache with an answer
  probe"). **Main risk:** dominated by a good gate; dev.to report of a reasoning verifier erasing cache savings.

### 2. Weight precision x load x early exit map (benchmark only)
- **Statement.** The cheapest GGUF precision per correct answer depends on batch occupancy and on whether early exit is on, because
  weights are read once per step and shared by all streams while the KV read is per stream and low-bit models think longer.
- **Original element.** None in mechanism. Open piece: the map itself (GGUF Q8..Q2 x slots x exit, GPU-s per correct answer).
- **Kill-test** (`s6_quant.py`, `s7_curves.py`; n=100 questions per task, same questions at every precision; exit = second statement
  of the same answer in the text, because probes exist for Q8 only). GPU-s per correct relative to Q8_0 at 12 slots (the load the runs
  were recorded at): Q4_K_M 1.61 [1.29, 2.05] (GSM8K), 1.33 [1.08, 1.63] (MMLU-Pro); Q3_K_M 1.58 / 1.21 [0.98, 1.49];
  Q2_K 1.22 [0.74, 1.90] / 0.82 [0.61, 1.11]. With exit on: Q4_K_M 1.63 / 1.53, Q2_K 1.44 / 0.96. Thinking tokens Q8 -> Q2:
  1500 -> 1744 (GSM8K), 3353 -> 4797 (MMLU-Pro); accuracy 97 -> 97 and 80 -> 70.
  Result: Q4_K_M is the best precision at 12 slots on both tasks with and without exit; exit changes the winner only on GSM8K
  (Q4 -> Q3). Other loads are extrapolated and NOT reliable: the fixed step part per precision came out unstable (Q8 45.7 vs 37.8 ms
  between tasks; Q2_K 19.6 vs 9.9 ms).
- **Sweet-spot parameter.** Bit-width as a function of slots and exit rule; curve at 12 slots exists, the load axis does not.
- **GPU grid.** {Q8, Q6, Q4, Q3, Q2} x slots {1, 4, 12, 32, `--kv-unified`} x exit {off, probes, text rule} x 2 tasks, 300 questions.
  Tokens once per precision x exit (about 2 h each), plus short timing runs per slot count: 40-60 GPU-h.
- **Probability a full run confirms "Q4_K_M is the sweet spot at >= 12 slots, Q2/Q3 lose to Q8 on long-thinking tasks":** 60%.
  **Main risk:** a reviewer reads it as a replication of 2606.00206, 2606.02011, 2612.12491 and QServe on another runtime.

### 3. Early exit with a hard cap: first probe depth f x cap D (known family, baseline configuration)
- Taken: "When Does Learning to Stop Help?" configures early exit on Qwen3-8B with schedules and static budgets; RAPS schedules probes
  per question; LASER adapts the exit to load.
- Numbers (`s4_price.py`, `s7_curves.py`), difference to the untuned baseline (f=250, cap 8192):
  MMLU-Pro f=250 cap=2000: +0.0 [-0.6, +0.6], GPU-s x0.79 [0.70, 0.88]; f=500 cap=2000: +1.9 [-0.4, +4.2], x1.00;
  f=1000 cap=4000: +3.1 [0.0, +6.2], x1.58 (73.5% at 14.0 GPU-s against 73.3% at 29.4 for full thinking to 16384).
  GSM f=250 cap=4000: +0.0, x0.96; later first probes only cost more.
  Configuration picked on half of the problems, test half, 40 splits: GSM -0.3 pt (-1.7..0.0) at x0.93; MMLU-Pro +0.4 pt
  (-3.8..+2.5) at x0.96. Tuning does not transfer.
- Sweet-spot parameters: f and D. Missing for the curve: probes between the recorded cuts, a terse probe format, seed 2.

## Dead, with the number that killed it

| candidate | prior art | recorded-data result |
|---|---|---|
| Joint stop rule: agreement + probe confidence + text commitment (`s1_stop.py`) | TRACE, LearnStop (same model, 8 features) | "agree or p >= 0.99": -3.7 pt [-6.0, -1.7] (GSM), -4.2 [-7.1, -1.5] (MMLU-Pro). Commit-confirm adds 2-4% saving at +0.0 / +0.2 pt. Tuned on half, test half: -0.2 pt at x0.96 (GSM), -1.5 pt at x0.77 (MMLU-Pro): a move along the same frontier |
| Depth cache: reuse the neighbour's convergence depth as budget (`s2_cache.py`) | not found (7 searches) | -2.8 pt [-4.5, -1.2] (GSM, paraphrase and near-miss), -3.9 [-5.9, -1.9] (MMLU-Pro). Effort cache of the earlier round is better: -0.8..-1.4 pt at x0.32-0.71 |
| Trajectory as confidence for the served answer (`s3_conf.py`) | crowded (TRACE, MARS, 2603.18940, 2605.07776) | for the early-exit answer AUC 0.53 [0.38, 0.71] (GSM), 0.71 [0.63, 0.79] (MMLU-Pro); a second thinking seed gives 0.73 / 0.75. For full thinking on MMLU-Pro 0.83 against 0.76, but then the probes are pure overhead |
| Cache admission by thought stability (`s3_conf.py`) | ConsistencyGate (agent memory) | accuracy over the stream 70.0-71.2% against 70.4% classic and no cache (MMLU-Pro), 92.2-92.9 against 92.0 (GSM), at 1.2-3.3x the GPU-s of classic. Vote cache: +1.0 [0.0, +2.0] / +0.7 at 2.2-2.6x. Wrong cached answers are wrong again when regenerated |
| Depth-priced schedule or cap (`s4_price.py`) | LearnStop prices probes; LASER | efficient policy set by tokens = efficient set by GPU-s at 1, 4, 12 and 32 streams on both tasks (one exception: no-think drops out at 32 on MMLU-Pro). ms per token differs 1.0-1.5x between policies. Depth pricing scales savings, it does not change a recommendation |
| Checkpoint triage: continue / answer now / restart (`s5_triage.py`) | 2609.03436 (continue beats restart 9 of 9) | restart never beats continue: 69% vs 79% (GSM, t=1000, n=29), 51% vs 51% at +2 GPU-s (MMLU-Pro, n=51). From 2000 tokens on MMLU-Pro "answer now" 52% vs continue 56% for +47 GPU-s (n=25). n too small for a rule |
| Cross-request convergence (`s5_triage.py`) | Parallel-Probe, MARS, PeerConf, SABER | GSM +0.2 at x0.55; MMLU-Pro -1.9 [-4.3, +0.5] at x0.48 |
| Batch-noise flip as uncertainty | "Non-Deterministic Answer Flips" (NeurIPS 2026), 2408.04667 | not tested here (single probe per checkpoint) |

## Prior art (reading level in brackets; searches ran out of budget after about 50 queries, so "not found" is within that coverage)

- LaCache, 2608.01718, https://arxiv.org/abs/2608.01718 [abstract + HTML]: first k tokens regenerated and compared with the cached response.
- When Does Learning to Stop Help?, 2606.30852, https://arxiv.org/abs/2606.30852 [full]: Qwen3-8B, forced probes, schedules, static budget, priced probes; time tracked tokens on vLLM / H100.
- TRACE, Findings ACL 2026, https://aclanthology.org/2026.findings-acl.651.pdf [pages 1-5]: consistency + confidence exit on Qwen3-8B.
- Early Stopping in Large Reasoning Models: survey and audit, 2611.00166, https://arxiv.org/abs/2611.00166 [most]. PUMA (Min et al. 2026), cited there, was not found.
- Stable Answers, Unfinished Reasoning, 2609.09989, https://arxiv.org/abs/2609.09989 [abstract]: 1 stop in 9 lands on an answer later abandoned.
- MARS, 2606.12935, https://arxiv.org/abs/2606.12935 [HTML]; Parallel-Probe, 2602.03845, https://arxiv.org/abs/2602.03845 [HTML].
- It's the Problem, Not the Path, 2609.03436, https://arxiv.org/abs/2609.03436 [first 100k chars]: continue beats restart at equal tokens.
- Quantized Reasoning Models Think They Need to Think Longer, 2606.00206, https://arxiv.org/abs/2606.00206 [first 100k chars].
- Extreme Low-Bit Inference in Reasoning Models, 2606.02011, https://arxiv.org/abs/2606.02011 [full]: Qwen3-8B, 2-bit speed-up 0.23x in the long-trace regime.
- RAPS, Shortening Reasoning Traces in Quantized Models via Risk-Adaptive Probe Scheduling, 2612.12491, https://arxiv.org/abs/2612.12491 [abstract]: W4A4, two probes agree, per-question probe interval.
- LASER, 2606.31580, https://arxiv.org/abs/2606.31580 [abstract]: exit threshold and budget adapt to load.
- QServe, 2405.04532, https://arxiv.org/abs/2405.04532 [search snippet]: 4-bit weights help low-batch inference, little at large batch.
- Evaluating Escalation Signals for LLM Routing, 2610.07354, https://arxiv.org/abs/2610.07354 [abstract + part]; Predictive Scheduling, 2602.01237, https://arxiv.org/abs/2602.01237 [HTML].
- ConsistencyGate, 2607.22962, https://arxiv.org/abs/2607.22962 [abstract]; Synchronous Verified Semantic Caching, 2611.40702, https://arxiv.org/abs/2611.40702 [first 100k chars].
- Non-Deterministic Answer Flips, NeurIPS 2026, https://neurips.cc/virtual/2026/178257 [abstract only].

## Limits

- Probes for one seed only; every MMLU-Pro CI on accuracy is about +-3 pt, so differences under 2 pt are not established.
- Thinking runs are capped at 8192; a cut run scores 0 unless a policy forces an answer. 41 MMLU-Pro and 10 GSM seed-1 runs are cut.
- Probe cost assumes the slot keeps its KV (no prefix re-encoding) and that the stream pauses for the probe.
- Commit positions in tokens are estimated from character positions.
- Precision test: n=100, text-rule exit instead of probes, per-precision cost law not fitted.
