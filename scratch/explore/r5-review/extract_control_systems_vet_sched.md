# Extraction of seven agent reports (ideas-control, ideas-systems, vet-configurator, vet-flips, vet-progressive, vet-stopping, sched)

All seven reports and both briefs were read in full; nothing was run against servers and no file was written. Three things you should know before using the tables:

- **Almost nothing here rests on wall-clock.** Every GPU-second, latency and throughput figure is recorded tokens/scores replayed through a cost law or simulator, except the handful marked "wall" in the B tables.
- **Two incompatible step laws are in use.** Six reports use `35.8 + 0.87·k + 1.14·ctx`; `sched` (and BRIEF3) use `36.2 + 0.32·k + 0.619·ctx`. The consolidated table is at the end.
- **Additions beyond the reports are marked.** Section F adds paths I found by grepping the scripts (marked "script grep"); vet-progressive section D takes read levels from `priorart.md`, which I also read.

Conventions: `Lnn` = line number in that report's `findings.md` under `/home/mikolajsemeniuk/Projects/inferenceoptimizationbench/scratch/explore/<report>/`. Model is Qwen3-8B Q8_0 unless stated (from the briefs; the reports rarely restate it). "sim" = recorded runs replayed through a cost law or simulator; "rec" = recorded scores or tokens, no timing; "wall" = measured wall-clock. Numbers are quoted as written.

---

# ideas-control

## A. Ideas / candidates

| idea | verdict | cause class | decisive number / citation | line |
|---|---|---|---|---|
| Cache as stopping evidence: cached answer used as "probe zero", compared with the first forced answer, agreement ends thinking | weak (survives as candidate) | open | Verify at 250: GSM 92.3 / 3.01 GPU-s, d +0.3 [-0.3, +1.0], x0.57 [0.51, 0.60]; MMLU-Pro 70.3 / 6.68, d -0.1 [-1.3, +1.1], x0.75 [0.69, 0.80]; n = 1200 / 1440 true pairs. "With a correct gate the classic cache gives the same accuracy for zero tokens"; saves 15-43% of an early-exit request. Confirm 70%, reads as new about 25% | L30-58 |
| Variant: verify with first probe at 500 | weak | open | GSM 92.1 / 4.48, x0.84; MMLU-Pro 72.7 / 7.55, d +2.3 [+0.9, +3.8], x0.85 [0.78, 0.92] | L44 |
| Variant: no-think answer equals cached answer | weak | open | GSM 92.8 / 2.21, d +0.8 [0.0, +1.8], x0.42; MMLU-Pro 72.5 / 8.10, d +2.1 [+0.4, +3.8], x0.91 | L45 |
| Weight precision x load x early exit map | weak (benchmark only, no original mechanism) | not a paper | GPU-s per correct relative to Q8_0 at 12 slots: Q4_K_M 1.61 [1.29, 2.05] (GSM8K), 1.33 [1.08, 1.63] (MMLU-Pro); n=100 per task. Risk: replication of 2606.00206, 2606.02011, 2612.12491, QServe. Confirm 60% | L60-76 |
| Early exit with hard cap: first probe depth f x cap D | killed as novelty (kept as baseline configuration) | published | "When Does Learning to Stop Help?" 2606.30852; RAPS 2612.12491; LASER 2606.31580. Tuning on half, test half, 40 splits: GSM -0.3 pt (-1.7..0.0) at x0.93; MMLU-Pro +0.4 pt (-3.8..+2.5) at x0.96: "Tuning does not transfer" | L78-87 |
| Joint stop rule: agreement + probe confidence + text commitment | killed | dead in data | "agree or p >= 0.99": -3.7 pt [-6.0, -1.7] (GSM), -4.2 [-7.1, -1.5] (MMLU-Pro). Tuned half / test half: -0.2 pt at x0.96 (GSM), -1.5 pt at x0.77 (MMLU-Pro). Also prior art TRACE, LearnStop | L93 |
| Commit-confirm (text states the answer) as an add-on | weak | inside noise | adds 2-4% saving at +0.0 / +0.2 pt | L93 |
| Depth cache: reuse the neighbour's convergence depth as budget | killed | dead in data | -2.8 pt [-4.5, -1.2] (GSM), -3.9 [-5.9, -1.9] (MMLU-Pro); prior art not found (7 searches). Earlier-round effort cache is better: -0.8..-1.4 pt at x0.32-0.71 | L94 |
| Trajectory as confidence for the served answer | killed | published | Crowded: TRACE, MARS, 2603.18940, 2605.07776. AUC for early-exit answer 0.53 [0.38, 0.71] (GSM), 0.71 [0.63, 0.79] (MMLU-Pro); a second thinking seed gives 0.73 / 0.75 | L95 |
| Cache admission by thought stability | killed | inside noise | 70.0-71.2% vs 70.4% classic and no cache (MMLU-Pro), 92.2-92.9 vs 92.0 (GSM), at 1.2-3.3x the GPU-s of classic. Prior: ConsistencyGate | L96 |
| Vote cache (same row) | killed | inside noise | +1.0 [0.0, +2.0] / +0.7 at 2.2-2.6x. "Wrong cached answers are wrong again when regenerated" | L96 |
| Depth-priced schedule or cap | killed | dead in data | Efficient policy set by tokens = efficient set by GPU-s at 1, 4, 12, 32 streams on both tasks (one exception: no-think drops out at 32 on MMLU-Pro); ms per token differs 1.0-1.5x between policies. Prior: LearnStop, LASER | L97 |
| Checkpoint triage: continue / answer now / restart | killed | published | 2609.03436 (continue beats restart 9 of 9). Data: restart 69% vs continue 79% (GSM, t=1000, n=29); 51% vs 51% at +2 GPU-s (MMLU-Pro, n=51); "answer now" 52% vs continue 56% for +47 GPU-s (n=25). "n too small for a rule" | L98 |
| Cross-request convergence | killed | published | Parallel-Probe, MARS, PeerConf, SABER. Data: GSM +0.2 at x0.55; MMLU-Pro -1.9 [-4.3, +0.5] at x0.48 | L99 |
| Batch-noise flip as uncertainty | killed, not tested here | published | "Non-Deterministic Answer Flips" (NeurIPS 2026), 2408.04667 | L100 |
| Probes capped at 16 tokens | killed | dead in data | never exit on GSM and cost 2x on MMLU-Pro | L17-18 |
| Static thinking budget of 250 (think B tokens, force answer) | killed | dead in data | GSM 250: 87.7% / 469 tok vs no-think 90.5 / 264; MMLU-Pro 250: 62.3 / 515 vs 64.4 / 649 | L19-21 |

Summary line of the report (L3): "10 candidates, 1 weak survivor with an original mechanism, 1 benchmark-only survivor, 8 dead".

## B. Measured facts

Setting for every row unless noted: GSM-Symbolic 600 runs / 100 problems and MMLU-Pro 480 runs / 120 problems, thinking seed 1 only, cap 8192. GPU-s come from the cost law at 12 streams (sim). CIs are 95% cluster bootstrap over problems. The report's general noise statement: every MMLU-Pro accuracy CI is about +-3 pt, differences under 2 pt are not established (L122).

| fact | n | interval | data / mode | replicated? | wall or sim | caveats stated | line |
|---|---|---|---|---|---|---|---|
| Full thinking 92.0% / 2098 tok / 12.24 GPU-s (GSM); 70.6% / 3197 / 22.09 (MMLU-Pro) | 600 / 480 | none | thinking | single seed | rec + law | a cut run scores 0; 41 MMLU-Pro and 10 GSM runs are cut (L123) | L11 |
| Two consecutive probes agree: 92.0% / 1124 / 5.32 and 70.4% / 1628 / 8.89 | same | none | thinking + probes | single seed | sim | probe cost assumes the slot keeps its KV and the stream pauses (L124) | L12 |
| No-think 90.5% / 264 / 1.14 and 64.4% / 649 / 3.38 | same | none | no-thinking | unclear | rec + law | none | L12 |
| Mean probe answer 207-437 tokens (GSM), 265-492 (MMLU-Pro); 97% of GSM probes and about half of MMLU-Pro probes are worked solutions | per checkpoint | none | probes | single seed | rec | none | L16-17 |
| Static budget, GSM: 250 -> 87.7% / 469 tok; 500 -> 88.5 / 702; 1000 -> 90.2 / 1154; no-think 90.5 / 264 | 600 | none | thinking, forced answer | single seed | rec | none | L19-20 |
| Static budget, MMLU-Pro: 250 -> 62.3 / 515; 500 -> 69.0 / 766; 2000 -> 71.2 / 1891; 4000 -> 72.1 / 2658; no-think 64.4 / 649 | 480 | none | same | single seed | rec | none | L20-21 |
| 98% of GSM probes have p >= 0.99; MMLU-Pro p >= 0.99 -> probe equals final answer 82-94%, else 50-67% | n/a | none | probe logprobs | single seed | rec | none | L22 |
| Thinking text states the probe's answer -> probe equals final answer in 93-100%; only 32% of runs have stated anything by 1000 tokens | 30-124 per checkpoint | none | thinking text | single seed | rec | commit positions estimated from character positions (L125) | L23-24 |
| Convergence depth: Spearman across phrasings 0.41 (GSM) / 0.60 (MMLU-Pro), across number instances 0.38; P(sibling converged by 250 given this one did) 91% / 82% against 52% / 29% | problems | none | probes | single seed | rec | none | L25-26 |
| Cache-hit policy table (two-agree, classic, verify 250 / 500, no-think equals cached): see section A rows | 1200 / 1440 true pairs | as in A | ordered pairs of phrasings | fixed rules, no tuning | sim | none | L39-45, L49 |
| False hits: classic 0.2% / 10.7% correct; verify 92.0% / 69.8% at x1.00 / x0.91 of baseline cost | 1784 / 1424 false pairs | none | GSM / MMLU-Pro | fixed rules | sim | none | L47, L49 |
| Per 1% of false-hit share, classic loses 0.9 pt (GSM) / 0.6 pt (MMLU-Pro); verify is flat | same | none | same | same | sim | none | L48 |
| GPU-s per correct relative to Q8_0 at 12 slots: Q4_K_M 1.61 [1.29, 2.05] (GSM8K), 1.33 [1.08, 1.63] (MMLU-Pro); Q3_K_M 1.58 / 1.21 [0.98, 1.49]; Q2_K 1.22 [0.74, 1.90] / 0.82 [0.61, 1.11] | 100 per task | as given | GSM8K, MMLU-Pro thinking, per precision | single run | rec + law | exit is the text rule, not probes; per-precision law not fitted (L126). Direction of the ratio is unclear: the wording says "relative to Q8_0" yet the conclusion is "Q4_K_M is the best", so higher presumably means better than Q8 | L64-67 |
| Same with exit on: Q4_K_M 1.63 / 1.53, Q2_K 1.44 / 0.96 | 100 | none | same | single | rec + law | same | L67 |
| Thinking tokens Q8 -> Q2: 1500 -> 1744 (GSM8K), 3353 -> 4797 (MMLU-Pro); accuracy 97 -> 97 and 80 -> 70 | 100 | none | thinking | single | rec | none | L67-68 |
| Fixed step part per precision is unstable: Q8 45.7 vs 37.8 ms between tasks; Q2_K 19.6 vs 9.9 ms | n/a | none | fits | n/a | fit on recorded timings | "Other loads are extrapolated and NOT reliable" | L70-71 |
| MMLU-Pro vs untuned (f=250, cap 8192): f=250 cap=2000 +0.0 [-0.6, +0.6], x0.79 [0.70, 0.88]; f=500 cap=2000 +1.9 [-0.4, +4.2], x1.00; f=1000 cap=4000 +3.1 [0.0, +6.2], x1.58 | 480 | as given | MMLU-Pro thinking | in-sample | sim | none | L82-83 |
| 73.5% at 14.0 GPU-s (f=1000 cap=4000) against 73.3% at 29.4 for full thinking to 16384 | 480 | none | MMLU-Pro | single | sim | none | L83 |
| GSM f=250 cap=4000: +0.0, x0.96 | 600 | none | GSM | in-sample | sim | none | L84 |
| Held-out tuning (40 splits): GSM -0.3 pt (-1.7..0.0) at x0.93; MMLU-Pro +0.4 pt (-3.8..+2.5) at x0.96 | 100 / 120 problems | 5%..95% over splits | both | held-out | sim | none | L85-86 |
| Full thinking on MMLU-Pro: trajectory AUC 0.83 against 0.76 | 480 | none | MMLU-Pro | single | rec | "then the probes are pure overhead"; the comparator behind 0.76 is unclear | L95 |

## C. Strong signals

| signal | number | n | used in a tested rule? outcome |
|---|---|---|---|
| Thinking text states the probe's answer -> probe equals final answer | 93-100% | 30-124 per checkpoint | Used as "commit-confirm" in the joint stop rule: +2-4% saving at +0.0 / +0.2 pt (L93). Also the text-rule exit in the precision test (L65). Coverage is only 32% by 1000 tokens |
| Probe p >= 0.99 -> equals final (MMLU-Pro) | 82-94% vs 50-67% | n/a | Used in "agree or p >= 0.99": -3.7 [-6.0, -1.7] / -4.2 [-7.1, -1.5] pt, so it hurt |
| Sibling converged by 250 given this one did | 91% / 82% vs 52% / 29% (Spearman only 0.41 / 0.60) | problems | Used in the depth cache: -2.8 [-4.5, -1.2] / -3.9 [-5.9, -1.9] pt, killed |
| Trajectory AUC for full-thinking answers, MMLU-Pro | 0.83 vs 0.76 | 480 | Used in cache admission by thought stability: accuracy 70.0-71.2 vs 70.4, no gain. As a confidence for full thinking it is not used in any accuracy-improving rule |
| Second thinking seed as confidence | AUC 0.73 / 0.75 | n/a | Unused as a rule here (the vote cache is related: +1.0 [0.0, +2.0] / +0.7 at 2.2-2.6x) |
| Verify at 500 on a cache hit, MMLU-Pro | +2.3 [+0.9, +3.8] at x0.85 [0.78, 0.92] | 1440 pairs | It is itself the tested rule (sim only, no GPU run) |
| No-think equals cached answer | +2.1 [+0.4, +3.8] (MMLU-Pro) | 1440 | Tested rule (sim only) |
| Verify at 250 cost | x0.57 [0.51, 0.60] (GSM), x0.75 [0.69, 0.80] (MMLU-Pro) at unchanged accuracy | 1200 / 1440 | Tested rule (sim only) |
| Q4_K_M cost per correct vs Q8_0, 12 slots | 1.61 [1.29, 2.05], 1.33 [1.08, 1.63] | 100 | Descriptive, no rule; direction unclear (see B) |
| f=250 cap=2000 on MMLU-Pro | x0.79 [0.70, 0.88] at +0.0 [-0.6, +0.6] | 480 | In-sample; the held-out version does not transfer (L85-86) |

## D. Prior work (reading level as marked, L104-118)

| paper | arXiv id | takes away | read level |
|---|---|---|---|
| LaCache | 2608.01718 | first k tokens regenerated and compared with the cached response (closest to candidate 1) | abstract + HTML |
| When Does Learning to Stop Help? | 2606.30852 | Qwen3-8B, forced probes, schedules, static budget, priced probes; time tracked tokens on vLLM / H100 | full |
| TRACE (Findings ACL 2026) | no arXiv id given | consistency + confidence exit on Qwen3-8B | pages 1-5 |
| Early Stopping in Large Reasoning Models: survey and audit | 2611.00166 | survey; PUMA (Min et al. 2026) cited there was not found | most |
| Stable Answers, Unfinished Reasoning | 2609.09989 | 1 stop in 9 lands on an answer later abandoned | abstract |
| MARS | 2606.12935 | trajectory confidence / cross-request | HTML |
| Parallel-Probe | 2602.03845 | cross-request convergence | HTML |
| It's the Problem, Not the Path | 2609.03436 | continue beats restart at equal tokens | first 100k chars |
| Quantized Reasoning Models Think They Need to Think Longer | 2606.00206 | precision vs thinking length | first 100k chars |
| Extreme Low-Bit Inference in Reasoning Models | 2606.02011 | Qwen3-8B, 2-bit speed-up 0.23x in the long-trace regime | full |
| RAPS, Shortening Reasoning Traces in Quantized Models via Risk-Adaptive Probe Scheduling | 2612.12491 | W4A4, two probes agree, per-question probe interval | abstract |
| LASER | 2606.31580 | exit threshold and budget adapt to load | abstract |
| QServe | 2405.04532 | 4-bit weights help low-batch inference, little at large batch | search snippet |
| Evaluating Escalation Signals for LLM Routing | 2610.07354 | not described | abstract + part |
| Predictive Scheduling | 2602.01237 | not described | HTML |
| ConsistencyGate | 2607.22962 | cache admission (agent memory) | abstract |
| Synchronous Verified Semantic Caching | 2611.40702 | verifier on cache hits | first 100k chars |
| Non-Deterministic Answer Flips (NeurIPS 2026) | none | batch-noise flips | abstract only |
| 2603.18940, 2605.07776, 2408.04667, PeerConf, SABER, vCache | as written | named in the dead table without titles or reading level | unclear |

Coverage caveat (L102): searches ran out of budget after about 50 queries. A dev.to report of a reasoning verifier erasing cache savings is named as a risk (L58).

## E. Self-corrections and caveats

- A forced answer is "not a read-out, it is a second reasoning channel" (L16). This overturns the assumption of cheap probes.
- "A little thinking is worse than none" (L19): a 250-token budget is below no-think on both tasks.
- The baseline "full thinking 70.6%" scores cut runs as 0 (L123). Full thinking to 16384 is 73.3% at 29.4 GPU-s (L83). So "early exit keeps accuracy" (BRIEF L27) holds only against the 8k-capped baseline. The report does not say this in so many words; vet-stopping and vet-configurator do.
- Precision map: the load axis is extrapolated and "NOT reliable" because the fixed step part per precision is unstable (L70-71).
- Limits: probes for one seed only; n=100 for the precision test with the text rule instead of probes (L122-126).

## F. Data files read

- Named in the report: `output/votedata` (seed-1 thinking runs), `output/explore/trajectory/*/probe.jsonl`.
- From script grep (not in the report): `output/votedata/{task}/variants.jsonl` and `runs.jsonl`; `output/explore/trajectory/{task}/continue.jsonl` and `probe.jsonl`; `output/baseline/Q8_0/think/{task}.jsonl`; `output/quantization/{Q6_K,Q4_K_M,Q3_K_M,Q2_K}/think/{task}.jsonl`.
- The cost law is loaded live from `scratch/explore/cross/stepmodel.json` (`lib.py:10`), the shared file that vet-configurator says was briefly overwritten. This report does not mention pinning it.

---

# ideas-systems

## A. Ideas / candidates

| idea | verdict | cause class | decisive number / citation | line |
|---|---|---|---|---|
| C1 load-priced thinking: exit rule or cap set by queue length or marginal GPU price | killed | published | LASER 2606.31580; 2601.10274; ATEST 2610.25519. Kill-test 1: queue-driven exit 89.5% at 40 s vs fixed no-think 90.9% at 11 s (GSM, 0.25 req/s); 65.6% at 49 s vs 500-token cap 69.1% at 51 s (MMLU-Pro); "differences are inside the CIs" | L23, L163-170 |
| C2 probes in idle slots, probe density by load | killed | published | Dynasor-CoT 2412.20993 (parallel prefix-cached probes, `max_tokens=20`, interval 64). Idle-slot probes cut mean latency 42.3 -> 34.6 s (GSM), 65.4 -> 55.0 s (MMLU-Pro) for 12-16% more tokens; with 20-token probes 32.9 -> 32.1 s and 46.5 -> 45.8 s (1-2%) | L24, L162 |
| Sub-finding: probe length, not placement, is the lever (in-slot probes cut to 20 tokens) | weak (untested assumption) | published | 22-29% lower latency; saturated throughput 0.187 -> 0.246 req/s (GSM). Assumes a 20-token probe returns the same answer, "needs a GPU check"; "Dynasor-CoT already uses 20-token parallel probes" | L162 |
| C3 deferred thinking: short answer under load, finish in idle slots, upgrade cache entry | not tested | open | Mechanism not found (closest: Sleep-time Compute 2504.13171, ConServe 2410.01228, Krites 2602.13165). Ceiling: 3-4 points gap with CIs of the same size | L25, L176 |
| C4 speculative decoding loses on deep thinking traffic under load (draft KV is 78% of target KV) | not tested | published | "crowded; not testable offline": MagicDec 2408.11049, SPIRe 2504.06419, 2601.11580, ASPIRE 2609.17943, Cadence 2612.04294. No recorded run with a draft model and more than one slot | L26, L177 |
| C5 optimal compaction period W* = sqrt(2 s (a/k + b) / c) | killed / not tested | published | Mechanism: InftyThink 2503.06692, Delethink 2510.06557, Accordion 2602.03249; the formula was not found. W* (650-3000 tokens) is below every chunk size shown to keep accuracy; the repo's window test lost 10 points | L27, L178 |
| C6 configuration law: useful slots k_half = a / (b + c x depth), quantization gain decays, early exit raises useful slots | weak (survives, low novelty) | not a paper | Q8_0 vs Q4_K_M speedup observed 1.40 / 1.27 / 1.12 vs predicted 1.39 / 1.28 / 1.12. Confirm 80%; under 20% a reviewer accepts it as new. "One line of algebra on a known law" | L28, L117-144 |
| C7 prompt re-read tax: compression x thinking x slots x prefix cache | survives as candidate (ranked 1) | open | Law-based: share of GPU time that is prompt re-read 78% / 77% / 72% at 300 / 1000 / 3000 generated tokens (12 slots, warm cache); decode slowdown full vs 0.25 prompt 2.45x at 12 slots. Not confirmed on long prompts. Speed side 85%, whole claim 55%, no same-point paper about 50% | L29, L36-79 |
| C8 cost-profile cache: a near miss predicts thinking length, used by a scheduler | weak (survives, narrow) | open | Near miss: Spearman 0.65 [0.55, 0.74], AUC 0.83 [0.77, 0.89]. Scheduler vs FIFO 0.93 (0.82-0.96) at load 0.85, 0.76 (0.56-0.84) at 0.95; vs least-attained-service 0.97 / 0.83; all policies equal at load 0.5-0.7. Predictor 70%, latency gain of at least 15% over LAS live 40% | L30, L81-115 |
| C9 depth-weighted GPU-second accounting of efficient-reasoning methods | killed | published | "taken in substance": Kinetics 2506.05333; Tokenomics 1, 2612.19087 | L31 |
| C10 T=0 twin disagreement as a routing signal in idle slots | killed | dead in data | "dead by BRIEF (no-think probe routing loses 1-4 points)" | L32 |

## B. Measured facts

Setting unless noted: one recorded thinking run per request (seed 1, cap 8192) with probes at 250 / 500 / 1000 / 2000 / 4000; GSM-Symbolic 600 requests / 100 templates; MMLU-Pro 480 / 120 questions. All GPU-s and latency numbers use the hard-coded law `35.8 + 0.87 x streams + 1.14 per 1000 context tokens` (L15), which is sim. CIs are bootstrap over templates or questions.

| fact | n | interval | data / mode | replicated? | wall or sim | caveats stated | line |
|---|---|---|---|---|---|---|---|
| LongBench F1, no thinking, mean of 3 tasks: full 0.431 (12 723 prompt tokens); embedding 0.50 0.470 (6 425); 0.25 0.464 (3 281); 0.10 0.454 (1 370); LLM extract 0.03 0.494 (152) | 50 per task | "not significant at n=50"; earlier report embedding-0.25 +0.033 [-0.023, +0.092] | LongBench, no-thinking | single run | rec | F1 with thinking not measured | L46-50, L54 |
| GPU-s per request at 12 slots, warm prefix cache, 1000 / 3000 generated tokens: full 18.9 / 60.2; emb 0.50 11.7 / 38.7; 0.25 8.2 / 27.9; 0.10 6.0 / 21.4; LLM 0.03 4.6 / 17.2 | n/a | none | law | n/a | sim | not confirmed on long prompts | L46-50 |
| Prompt re-read share of a thinking request's GPU time (12 slots, warm cache): 78% at 300 tokens, 77% at 1000, 72% at 3000 | n/a | none | law | n/a | sim | same | L52 |
| Decode slowdown, full vs 0.25 prompt, per token: 1.27x at 1 slot, 1.81x at 4, 2.45x at 12, 2.62x at 16; 12 full prompts -> 220 ms step (4.5 tokens/s per stream) | n/a | none | law | n/a | sim | same | L53 |
| Recorded `deep` GPU test (12 streams x 8.3k tokens) ran at 158 ms per step; law says 160 | 1 test | none | thinking context | single | wall | confirms the law on thinking context only | L57 |
| In recorded LongBench runs 226 of 237 usable requests overlap another slot's prompt processing (median 114-725 ms per token); 11 clean requests remain | 237 | none | LongBench recorded | single | wall | "The recorded data cannot show the tax" | L58 |
| Thinking-length predictor (Spearman; AUC for "this run > 2000 tokens"): same text other seed 0.84 / -; paraphrase 0.74 / 0.86; near miss 0.65 [0.55, 0.74] / 0.83 [0.77, 0.89]; unrelated -0.01 / 0.51 | GSM-Symbolic 600 / 100 | as given | GSM-Sym thinking | 5 seeds exist | rec | the only data with near misses | L89-94 |
| MMLU-Pro nearest unrelated question: Spearman 0.37, AUC 0.69 | 480 | none | MMLU-Pro | n/a | rec | no near misses in MMLU-Pro | L96 |
| Convergence point across near misses: Spearman 0.38 | GSM-Sym | none | probes | single seed | rec | "not good enough to place probes" | L97 |
| Scheduler by near-miss profile, mean latency ratio: load 0.85 vs FIFO 0.93 (0.82-0.96), vs LAS 0.97 (0.89-0.98), vs oracle 1.03; load 0.95: 0.76 (0.56-0.84), 0.83 (0.58-0.92), 1.09; load 0.5-0.7 all equal (under 2%) | 3000 requests x 10 seeds | min-max over seeds | open system, 12 slots, full thinking | 10 seeds | sim | none | L98-105 |
| Similarity threshold: signal holds from 0.70 to 0.95 (Spearman 0.54-0.75 per bin), weaker at 0.60-0.70 (0.45, n=40) | bins | none | GSM-Sym | n/a | rec | no neighbours between "unrelated" and "near miss" | L109 |
| Q8_0 vs Q4_K_M speedup by batch context (12 and 16 slots): 0-4000 tokens 1.40 observed / 1.39 predicted; 8000-16000 1.27 / 1.28; 32000-64000 1.12 / 1.12 | recorded runs | none | baseline + quantization runs | single runs | wall (observed) vs fit | none | L126-130 |
| Paired by question (thinking, 12 slots): median speedup 1.43 below 500 tokens depth, 1.23 at 2000-4000, 1.14 above 4000 (n=10) | 200 | none | thinking | single | wall | none | L132 |
| Q4_K_M lowers the fixed term from 40.0 to 23.6 ms and leaves the context term alone | fits | none | `speedfit.py` | n/a | fit on wall | the Q8 fixed term here is 40.0, not 35.8 (see consolidated law table) | L132 |
| k_half: GSM-Symbolic no-think 27, early exit 20, full thinking 12; MMLU-Pro 16, 14, 9; 12 -> 16 slots adds 14% req/s (full thinking), 19% (early exit) | n/a | none | law | n/a | sim | beyond 16 slots the law is 9-21% off | L133-134 |
| Under this law more slots never raise mean latency (open system, slot limit 4 to 32) | n/a | none | law | n/a | sim | "no interior optimum" | L134 |
| Static: full thinking (forced answer at 8192 cap) 92.3 / 2106 / 12.3 (GSM), 72.1 / 3255 / 22.9 (MMLU-Pro) | 600 / 480 | none | thinking | single seed | rec + law | none | L156 |
| No thinking 90.5 / 264 / 1.1 (-1.8 [-3.8, 0.0]); 64.4 / 649 / 3.4 (-7.7 [-12.9, -2.9]) | same | as given | no-thinking | n/a | rec + law | none | L157 |
| Think 500 then forced answer: 88.5 / 702 / 3.1 (-3.8 [-6.0, -1.8]); 69.0 / 766 / 3.6 (-3.1 [-7.7, +1.5]) | same | as given | thinking | single seed | sim | none | L158 |
| Early exit two-agree: 92.2 / 1124 / 5.3 (-0.2 [-1.2, +0.8]); 70.6 / 1642 / 9.1 (-1.5 [-5.2, +2.3]) | same | as given | thinking + probes | single seed | sim | none | L159 |
| Probes that do not end the request are 26% (GSM) and 31% (MMLU-Pro) of early-exit tokens; recorded probes are full write-ups (mean 220-490 tokens) | same | none | probes | single seed | rec | none | L161 |
| Idle-slot probe latencies and throughput (see section A rows C2 and sub-finding) | 3 seeds x 3000 requests | none | Poisson, 12 slots | 3 seeds | sim | assumes a 20-token probe returns the same answer | L150, L162 |
| The law is 9-21% off at 40 slots; fitted on 1-16 slots | n/a | none | n/a | n/a | wall vs law | none | L16 |

## C. Strong signals

| signal | number | n | used? outcome |
|---|---|---|---|
| Near-miss neighbour's thinking length predicts "this run > 2000 tokens" | AUC 0.83 [0.77, 0.89]; Spearman 0.65 [0.55, 0.74] | GSM-Sym 600 / 100 | Used in a simulated scheduler (shortest predicted remaining first): 0.76 vs FIFO and 0.83 vs LAS only at load 0.95; nothing at 0.5-0.7. No GPU run |
| Paraphrase neighbour | AUC 0.86; Spearman 0.74 | same | Not used separately (a paraphrase is a cache hit); unused in a rule here |
| Same text, other seed | Spearman 0.84 | same | Unused |
| Quantization speedup decays with batch context | observed 1.40 / 1.27 / 1.12 vs predicted 1.39 / 1.28 / 1.12 | recorded runs | Descriptive; no decision rule tested |
| Law vs measured step on deep thinking context | 158 ms vs 160 ms | 1 test | Used as validation of the law only |
| No-think vs full thinking, MMLU-Pro | -7.7 [-12.9, -2.9] | 480 | Baseline |
| Think 500 + forced answer, GSM | -3.8 [-6.0, -1.8] | 600 | Baseline |

## D. Prior work

| paper | arXiv id | takes away | read level |
|---|---|---|---|
| LASER | 2606.31580 | load-adaptive exit threshold and budget, single-server queue simulation (C1) | abstract by the agent, body by a sub-agent |
| Queueing-aware optimisation of reasoning tokens | 2601.10274 | theory for C1 | abstract |
| ATEST | 2610.25519 | gain-per-joule stopping | not marked |
| Late but Valuable | 2611.11910 | deadlines on single-GPU Qwen3-8B | not marked |
| Dynasor / Certaindex (Dynasor-CoT) | 2412.20993 | parallel 20-token probes, static probe frequency (C2) | body and code |
| SpecExit | 2509.24248 | C2 | not marked |
| Cadence | 2612.04294 | externality accounting for speculative decoding | abstract |
| Sleep-time Compute | 2504.13171 | closest to C3 | not marked |
| ConServe | 2410.01228 | closest to C3 | not marked |
| Krites | 2602.13165 | closest to C3 | not marked |
| MagicDec; SPIRe; (same model pair); ASPIRE | 2408.11049; 2504.06419; 2601.11580; 2609.17943 | C4 is crowded | not marked |
| InftyThink; Delethink; Accordion | 2503.06692; 2510.06557; 2602.03249 | C5 mechanism | not marked |
| Tokenomics 1 | 2612.19087 | roofline with KV-fetch term, critical batch size (C6, C7, C9) | abstract |
| LIMINAL | 2507.14397 | C6 | body |
| Mind the Memory Gap | 2503.08311 | batch-size advisor | body |
| EdgeReasoning | 2511.01866 | one stream, decode time changes 3.1% from 1k to 4k input tokens: counter-evidence at one slot | body |
| Kinetics | 2506.05333 | cost formula has a prompt-KV-read term per generated token (C7, C9) | body |
| Prompt Compression in the Wild | 2604.02985 | batch 1; says decode latency is not affected by compression (the opposite) | sub-agent read the body; agent read the abstract |
| Fast to Start, Slow to Finish | 2611.41720 | first-token gains of KV reuse do not carry to completion time | abstract |
| SCBench | 2412.10319 | KV-centric benchmark, accuracy side | abstract |
| Cache-Aware Prompt Compression | 2607.15516 | complements in API dollars | repo summary only |
| Magnus | 2406.04785 | length from semantic features | abstract |
| PARS | 2510.03243 | trained ranker for reasoning models | abstract |
| TRAIL | 2410.01035 | scheduling by predicted length | not marked |
| learning to rank | 2408.15792 | scheduling | not marked |
| Predictive Scheduling | 2602.01237 | trained predictor of reasoning length | abstract |
| reasoning-strength planning | 2506.08390 | token count predictable from activations by a linear probe | abstract |
| Agentic Plan Caching | 2506.14852 | a near miss reuses a plan | not marked |

Search caveat (L14): the web-search quota was used up; 71 keyword queries went to the arXiv API. Non-arXiv venues, Google Scholar and GitHub issues were not covered. "Not found" means not found on arXiv with these queries.

## E. Self-corrections and caveats

- Kill-tests 1 and 2 first ran reading `cross/stepmodel.json`, then were re-run with hard-coded constants; "outputs differ only in the last printed digit" (L15).
- The law was fitted on 1-16 slots; anything above 16 is extrapolation, 9-21% off at 40 slots (L16).
- C7: the speed side is confirmed only on thinking context (158 vs 160 ms); it is "Not confirmed on long prompts", and F1 or thinking length with thinking on is not measured (L57-59).
- Idle-slot probe gain collapses from about 18% to 1-2% once probes are 20 tokens long (L162).
- The full-thinking baseline here uses a forced answer at the cap (92.3 / 72.1), different from ideas-control (92.0 / 70.6, cut runs score 0).

## F. Data files read

- Named in the report: none by path; it refers to "recorded LongBench runs", the "recorded `deep` GPU test" and "recorded runs (Q8_0 against Q4_K_M)".
- From script grep: `output/votedata/{task}/variants.jsonl`, `runs.jsonl`, `embeddings.jsonl`; `output/explore/trajectory/{task}/probe.jsonl`, `continue.jsonl`; `output/promptcompress/*/nothink/longbench-*.jsonl`; `output/baseline/Q8_0-long/...`; `output/baseline/Q8_0/...`; `output/quantization/{Q6_K,Q4_K_M,Q3_K_M,Q2_K}/...` (`.jsonl` plus `.summary.json`).

---

# vet-configurator

## A. Ideas / candidates

| idea | verdict | cause class | decisive number / citation | line |
|---|---|---|---|---|
| Whole candidate: a cost model that picks the serving configuration for a reasoning model on a memory-bound box | killed as a paper ("A section of a paper plus a README calculator") | not a paper | No interior sweet spot: throughput rises with slots in 110 of 110 rows; p95 never gets worse in 497 of 497 rows. All sweet spots within 10% on a live grid: about 25-30% | L7-11, L205-233 |
| The step law itself | killed | published | LIMINAL 2507.14397; Analytical Provisioning 2601.21351; Vidur 2405.05465 | L41 |
| Simulator predicting wall time from request lengths | killed | published | Vidur, SLIM 2607.29575, 2601.21351 | L42 |
| Token-weighted depth as the workload number, heavy tails | killed | published | 2601.21351 renewal-reward lemma ("taken in substance") | L43, L183 |
| Best slots as a function of depth | killed | published | "partly taken": SLIM advisor, 2407.05347, Substack "ridge" | L44 |
| Joint slots x precision x cap x early exit on reasoning traffic | weak | not a paper | Literature status "open", but it "has no sweet spot inside it"; one corner dominates | L45, L174, L210 |
| "Correct answers per GPU-hour" to choose the cap | killed | dead in data | Maximised by not thinking: GSM-Sym 6575 / h vs 437 / h; MMLU-Pro 1237 vs 124; MATH-500 1363 vs 107 (64 slots). 93-570 GPU-s per extra correct answer, "no knee". Also partly taken (2611.03330, 2601.10274, Cost-of-Pass 2504.13359) | L46, L172 |
| A fitted law on GB10 / llama.cpp | weak | open | "open as a paper; forum measurements exist" (llama.cpp discussion #16578) | L47 |
| Throughput monotone in slots; knee at a / (b + cL) | killed | published | "obvious; the 'ridge' of the roofline, published" | L180 |
| Latency under load flat beyond "enough slots" | killed | not a paper | "obvious" | L181 |
| Early exit + Q4 + most slots dominates | killed | not a paper | "obvious" | L182 |
| Early exit saves 1.9x tokens but 2.3-2.6x GPU time, growing with slots (MMLU-Pro 2.1x -> 3.0-3.3x) | weak | not a paper | "mildly new as a number; a corollary of the law; good as one table in a paper about early exit" | L184 |
| Q4 worth 1.5x at one slot, about 1.1x at 64 slots of thinking traffic | weak | not a paper | Direction known (QServe, Substack); "README-level" | L185 |
| No cap maximises correct answers per GPU-hour; no knee | weak | not a paper | "a useful negative result, not a contribution" | L186 |
| The 16-slot law breaks at 40 slots: context cost per token falls with batch width, per-stream cost rises | survives as candidate ("the only surprising item") | open | 40 slots: per-stream part 1.35 ms (law 0.87), context slope 0.67 (law 1.14); 12 runs, flags unknown. "Worth the 2 GPU-hours of block B" | L90-94, L187 |
| Slot limit for a speed floor (at least 10 tok/s per stream) | weak | not a paper | "a one-line formula"; within 10% live about 30% | L159-168, L210, L218 |

## B. Measured facts

| fact | n | interval | data / mode | replicated? | wall or sim | caveats stated | line |
|---|---|---|---|---|---|---|---|
| Half-against-half fit (200 random splits by run): a = 35.9 ms [34.9, 37.2]; b = 0.89 ms per stream [0.58, 1.11]; c = 1.14 ms per 1000 context tokens [1.01, 1.30] | 62 Q8_0 runs, 11 277 requests, slots 1 / 4 / 8 / 12 / 16 | as given | mixed recorded runs | held-out | wall | a and b are separated only by 4 one-slot runs | L51-59 |
| Held-out wall time mean abs error 7.2% [5.5, 9.9], signed -4.3%, worst run about 29%; per-stream ms / token 5.1% [4.2, 7.0] | same | as given | same | held-out | wall | inside the fitted range only | L60-63 |
| Unweighted fit a = 45.4, b = 0.009; balanced fit a = 35.8, b = 0.87 (4 one-slot runs, 135 requests) | 62 runs | none | same | n/a | wall | "Only c and 'a + b*k near 8-12 slots' are pinned" | L69 |
| Fit on 12-slot runs only: a = 142, b = -8.0, wall error 101% | n/a | none | same | held-out | wall | none | L70 |
| Fit on slots <= 12, predict 16: wall -16.6% (per-stream speed only -5.3%) | n/a | none | same | held-out | wall | none | L71 |
| Fit on no-think, predict thinking: c = 1.39, wall +3.8%, ms / token +9.5% | n/a | none | same | held-out | wall | none | L72 |
| Minimal calibration (one 1-slot + one no-think + one thinking run, median 57 min traffic, 300 draws): held-out wall error 9.5% [6.9, 25.3]; under 10% in 59% of draws; b ranges [-0.42, 2.39]. Without a 1-slot run: 13.8% [7.7, 76.8] | 300 draws | as given | same | held-out | wall | none | L73-74 |
| New runs, 16 slots, cap 16384 (`window.jsonl` name = full): wall -7.2% (GSM-Sym), -8.3% (MMLU-Pro); per-stream speed -10% and -12% | 2 runs | none | thinking | out-of-sample | wall | none | L75 |
| Context shift (w2048, w1024): wall -19% to -38% | runs | none | thinking | out-of-sample | wall | the shift costs time the law lacks | L76 |
| Deep (12 streams x 8.5k context): 6.32 tok/s observed, 6.15 predicted (-2.7%) | 1 | none | thinking context | single | wall | none | L77 |
| Partial load, default KV layout: 2 scattered 11.9 vs 26.1 predicted; 4 deep scattered 5.2 vs 12.8; ratios down to 0.17 of prediction in `slots.jsonl` | single measurements | none | n/a | single | wall | engine quirk | L78 |
| Partial load, `--kv-unified` (shared GPU, ratios only): 12 slots / 2 slots = 0.89 observed, 0.75 predicted | single | none | n/a | single | wall | shared GPU | L79 |
| 40 slots, step time observed vs law: GSM-Sym thinking seeds 3-5 131-137 ms vs 148-149 (+9 to +13%); MMLU-Pro thinking 160-166 vs 192-193 (+16 to +21%); GSM-Sym no-think seeds 2-3 95-97 vs 81-82 (-14 to -16%); MMLU-Pro no-think seeds 1-3 113-115 vs 107-110 (-4 to -7%) | 12 runs | none | votedata, thinking and no-thinking | one slot count, a different day | wall | server flags not logged; "a pointer, not a result" | L81-88, L94 |
| Line through the 12 runs at 40 slots: step = 89.7 ms + 0.67 ms per 1000 context tokens (law: 70.8 + 1.14); per-stream part 1.35 ms (law 0.87, +54%), context slope 0.67 (law 1.14, -41%) | 12 runs | none | same | single | wall | the two errors cancel at medium depth | L90-91 |
| Refit on all 76 runs: a = 39.1, b = 1.13, c = 0.84, 6-11% error per group. With a k x context term (c falls by 0.019 per slot): 2.4% at 40 slots, 0.8% at the new 16-slot runs, 5.7% on the old 62 | 76 runs | none | all | in-sample | wall | none | L92 |
| Recorded GSM-Sym thinking: about 150 tok/s at 16 slots (cap 16384, 200 requests), about 294 tok/s at 40 slots (cap 8192, 600 requests) | 200 / 600 | none | thinking | single runs | wall | different caps and days | L93 |
| Q4_K_M law: a = 23.5 ms, c = 1.07, b held at 0.87 | Q4 runs at 12 and 16 slots only | none | quantization runs | n/a | fit on wall | b assumed, not measured (L228) | L100 |
| Closed form: requests / s = 1 / (E[g] (a / k + b) + c E[g] L); simulator and formula agree within 0.6-5% | n/a | none | n/a | n/a | sim | up to 5% (19% on one heavy-tailed workload) (L240) | L102 |
| Policy table (accuracy / diff to cap 16384 [CI] / tokens / L / half-saturation slots): GSM8K no-think 96.0 / - / 238 / 241 / 31. GSM-Sym cap 16384 93.0 / 0 / 2151 / 1952 / 11.5; cap 8192 + no-think fallback 92.5 / -0.5 [-1.3, 0.0] / 2110 / 1733 / 12.6; early exit 92.2 / -0.8 [-2.3, +0.3] / 1128 / 802 / 20. MMLU-Pro cap 16384 73.8 / 0 / 3672 / 3708 / 7.0; cap 8192 + fallback 72.1 / -1.7 [-4.0, +0.4] / 3370 / 2630 / 9.2; cap 4096 + fallback 68.5 / -5.2 [-9.8, -1.5] / 2893 / 1785 / 12.3; forced answer at 2000 71.3 / -2.5 [-5.6, +0.6] / 1891 / 1302 / 15; early exit 71.0 / -2.7 [-6.7, +1.5] / 1758 / 2079 / 11. MATH-500 cap 16384 86.0 / 0 / 5044 / 3973 / 6.6; cap 8192 + fallback 81.0 / -5.0 [-8.5, -2.5] / 4559 / 2793 / 8.8; soft budget 2048 85.0 / -1.0 [-4.0, +2.0] / 3942 / 3477 / 7.4 | GSM8K 200; GSM-Sym 600 / 100; MMLU-Pro 480 / 120; MATH-500 200 | as given | no-think GSM8K; thinking seed 1 extended to 16k; MATH-500 baseline | single seed | accuracy and tokens rec / sim; slots from the law | early exit simulated from 8192-capped probes extended by `continue.jsonl`; MATH-500 has no probes (L238) | L104-117 |
| Predicted throughput, Q8_0, requests / h at 4 / 8 / 16 / 32 / 64 slots (per-stream tok/s at 16 / 64): GSM8K no-think 1500 / 2687 / 4450 / 6620 / 8758 (18.5 / 9.2); GSM-Sym cap 16384 141 / 225 / 321 / 407 / 470 (12.2 / 4.5); GSM-Sym early exit 286 / 486 / 742 / 1006 / 1224 (15.5 / 6.8); MMLU-Pro cap 16384 69 / 100 / 131 / 154 / 169 (8.8 / 2.9); MMLU-Pro early exit 175 / 277 / 391 / 491 / 564 (12.3 / 4.7); MATH-500 cap 16384 51 / 74 / 95 / 112 / 123 (8.5 / 2.8) | n/a | none | n/a | n/a | sim | extrapolation above 16 slots | L123-132 |
| Interactions at 1 / 4 / 16 / 64 slots: early exit vs full GSM-Sym (tokens 1.91x) 1.89x / 2.03x / 2.31x / 2.61x; MMLU-Pro (tokens 2.09x) 2.30x / 2.55x / 2.99x / 3.34x; cap 8192 vs 16384 MMLU-Pro (tokens 1.09x) 1.12x / 1.19x / 1.31x / 1.38x; Q4_K_M vs Q8_0 no-think GSM8K 1.50x / 1.44x / 1.30x / 1.14x; Q4 vs Q8 MMLU-Pro thinking 1.44x / 1.31x / 1.16x / 1.09x; early exit + Q4 vs product, GSM-Sym 2.82 vs 2.78 / 2.86 vs 2.78 / 2.91 vs 2.79 / 2.94 vs 2.87 | n/a | none | n/a | n/a | sim | none | L136-147 |
| Saturated: requests / h rises with slots in all 110 rows. Poisson: p95 worse by more than 5% when slots are added in 0 of 497 stable rows | 1100 saturated, 5500 Poisson runs | none | n/a | n/a | sim | "simulator output only. No recorded run has arrivals" (L239) | L151-152 |
| Smallest sufficient slot count at load 0.9 (full Q8 / full Q4 / early-exit Q8 / early-exit Q4): GSM-Sym (289 req / h) 24 slots p95 495 s / 16, 325 s / 12, 123 s / 8, 81 s; MMLU-Pro (118 req / h) 24, 1461 s / 16, 932 s / 8, 267 s / 8, 183 s | n/a | none | n/a | n/a | sim | none | L154-157 |
| Largest slot count with at least 10 tok/s per stream (Q8_0 [CI of law] / Q4_K_M / two refits incl. 40 slots): no-think GSM8K 56 [43, 79] / 68 / 45, 40; GSM-Sym thinking 21 [16, 26] / 26 / 21, 19; GSM-Sym early exit 36 [27, 47] / 44 / 33, 31; MMLU-Pro thinking 13 [9, 15] / 16 / 14, 11; MMLU-Pro early exit 20 [15, 24] / 25 / 21, 18; MATH-500 thinking 12 [9, 14] / 15 / 13, 10 | n/a | as given | n/a | n/a | sim | none | L161-168 |
| Memory wall: KV 147 456 bytes per token (f16), about 766 000 tokens fit; a 16k cap allows 45 slots, 8k allows 88, 4k allows 166; peak held context at 64 slots 165k-336k tokens; at 45 slots thinking traffic is at 80-87% of its ceiling | n/a | none | n/a | n/a | computed | none | L170 |
| Best joint configuration (floor 1 pt below cap 16384): GSM-Sym early exit + Q4 1480 correct / h at 64 slots vs 292 (cap 16384, Q8_0, 16 slots); MMLU-Pro Q4 + more slots 138 vs 98; MATH-500 soft budget 2048 + Q4 156 vs 80 | n/a | none | n/a | n/a | sim | none | L174 |
| Heavy tails: L is 1.6-2.0x the depth of a fixed-length workload with the same mean | n/a | none | n/a | n/a | computed | none | L183 |
| A forced answer after 2000 thinking tokens does as well as the probe rule on MMLU-Pro (71.3 vs 71.0) at similar tokens | 480 | none | MMLU-Pro thinking | single seed | rec / sim | none | L121 |
| votedata runs: 40 workers, time to first token 0.2-0.8 s, 39.4 average concurrency | 12 runs | none | n/a | n/a | wall | flags not logged | L81, L237 |

## C. Strong signals

No AUC or correlation predictors in this report. Effects with an interval clear of zero:

| effect | number | n | used? |
|---|---|---|---|
| Law holds out of sample inside 1-16 slots | wall error 7.2% [5.5, 9.9] | 62 runs | Used as the basis of every simulated number; no live policy test |
| MMLU-Pro cap 4096 + fallback vs cap 16384 | -5.2 [-9.8, -1.5] | 480 / 120 | Simulated policy row |
| MATH-500 cap 8192 + fallback vs cap 16384 | -5.0 [-8.5, -2.5] | 200 | Simulated policy row |
| Law breaks at 40 slots | +9 to +21% (thinking), -4 to -16% (no-think) | 12 runs | Unused in any rule; proposed as GPU block B (1.8 h) |
| Early-exit GPU-time gain grows with slots | 1.89x -> 2.61x (GSM-Sym), 2.30x -> 3.34x (MMLU-Pro) | sim | Not tested live |

## D. Prior work

Search by a sub-agent: 28 searches, about 40 pages fetched. The agent re-read the abstracts of the seven marked * (L15).

| paper | arXiv id | takes away | read level |
|---|---|---|---|
| LIMINAL | 2507.14397 | step time = (model bytes + KV bytes of the whole batch) / bandwidth: the law | full |
| * Analytical Provisioning for Attention-FFN Disaggregated Serving | 2601.21351 | attention time linear in total token load, fitted by regression; renewal-reward per-slot load with heavy-tail appendix: the law and the workload statistic | full |
| Memory-Bound but Not Bandwidth-Limited | 2605.30571 | batch-1 decode against a weights + KV memory floor | abstract |
| * SLIM | 2607.29575 | semi-analytical decode model, about 6 constants from 3-40 profiled points; an advisor picks the batching configuration under a latency target | full |
| Vidur | 2405.05465 | simulator with decode time from total KV in the batch; search over batch cap, scheduler, hardware | full |
| AIConfigurator | 2601.06288 | step latency as a function of batch and sequence length; Pareto search | full |
| * Queueing Theoretic Perspective | 2407.05347 | optimal max-token limit under M/G/1 | full |
| "Batching Is Free Until It Isn't" (Substack, Nov 2026) | none | (W + B*S*kappa) / bandwidth; "ridge" batch for FP16 / INT8 / INT4 | full |
| Where Activation Sparsity and KV-Cache Sparsity Cross | 2609.33889 | per-step byte traffic, crossover context that shrinks with batch | full |
| * Reasoning LM Inference Serving Unveiled | 2510.18672 | empirical: batch 8-64, quantization, budgets, one knob at a time | full |
| * EdgeReasoning | 2511.01866 | Jetson: budgets, quantization, parallel scaling, Pareto regimes | full |
| * LASER | 2606.31580 | load-aware thinking budget and early exit | full |
| Queueing-Aware Optimization of Reasoning Tokens | 2601.10274 | M/G/1 optimal budget per task, Qwen3-8B | full |
| * SIMPLE Law | 2611.03330 | energy per token with a KV term; intelligence per joule peaks at an intermediate budget | full |
| Inference Engineering Pareto Atlas | 2609.17863 | quantization x GPU x batch simulator | abstract |
| SCOOT; SLO-Tuner | 2408.04323; 2603.11340 | black-box tuning of engine parameters | snippet |
| llama.cpp discussion #16578, NVIDIA forum posts on DGX Spark | none | depth and `-np` sweeps on the same box (60.6 -> 40.6 tok/s at depth 32K; 4 slots x 16K context = 6.3 tok/s) | full |
| Cost-of-Pass | 2504.13359 | "correct answers per cost" partly taken | not marked |
| QServe | no id here | Q4 direction known | not marked |

Not found: early exit or a thinking cap changing the best batch size (4 searches); a slot-count model for Jetson or Strix Halo (2 searches) (L37).

## E. Self-corrections and caveats

- The law (fitted on 1-16 slots) "does not extrapolate to 40 slots": 9-21% too high for thinking, 4-16% too low for no-think; "slopes are off by about half" (L10, L83-92).
- It overturns `cross/findings.md`: "more slots do not help thinking traffic" is "too pessimistic" (L93).
- It overturns the changelog: early exit on MMLU-Pro is -2.7 points against the 16k baseline (CI includes 0); "The '70.4 vs 70.8' in the changelog compared it with the 8k-capped baseline" (L120).
- "The 6.4% in-sample figure holds out of sample (7.2%) inside the fitted range" (L63).
- The split between a and b rests on 4 one-slot runs; the Q4 law has b assumed (L226-228).
- Shared-file incident (L241): `cross/stepmodel.json` is rewritten with an unweighted fit (a = 45.4, b = 0.009) whenever `cross/s5b_stepmodel.py` is imported. The agent triggered it once, and the file changed again at 16:03 UTC without them. It was restored to 0.0358012, 0.000873860, 1.14054e-06. "Any agent that imported `cross/sim.py` between about 16:00 and 16:05 UTC may have used the wrong law." Running `cross/s5a_speed.py` also rewrote `cross/speed_recs.json`.
- Poisson results are simulator output only (L239). `v3_sweet.py` S2 / S3 and S5 differ by up to 5% (19% on one workload) (L240).

## F. Data files read

- Named in the report: votedata (seed 1; 40-worker runs), `probe.jsonl`, `continue.jsonl`, `window.jsonl` (name = full, w2048, w1024), `slots.jsonl`, the baseline (MATH-500, GSM8K), "62 Q8_0 runs".
- From script grep: `output/votedata/{task}/variants.jsonl`, `runs.jsonl`; `output/explore/trajectory/{task}/probe.jsonl`, `continue.jsonl`, `window.jsonl`; `output/explore/slots.jsonl`; `output/explore/scale.jsonl`; `output/baseline/Q8_0/`; `output/thinkingbudget/budget*`; `output/tracecompress/{none,head,tail,full}`; `output/kvcachequant/f16/nothink/...`; `output/specdecode/none`; `output/cachehint/plain-1slot/nohint`, `cachehint/plain/{nohint,wrong,hint-qa-*}`; `output/quantization/<Q>/`.

---

# vet-flips

## A. Ideas / candidates

| idea | verdict | cause class | decisive number / citation | line |
|---|---|---|---|---|
| Whole candidate: "batch noise as a free ensemble" (T=0 rerun disagreement as signal) | killed | dead in data | AUC greedy pair minus sampled pair -0.068 [-0.102, -0.036] (MMLU-Pro, 474 variants, 119 problems). Reviewer accepts as new about 10% | L3, L43, L111-113 |
| Claim A: T=0 rerun disagreement as a correctness signal or gate | killed | published | "partly published, one unread kill candidate": Tan et al., "Detecting and Mitigating Non-Deterministic Answer Flips for Reliable LLM Inference", NeurIPS 2026 workshop (abstract only) | L13, L20 |
| Claim B: comparison with sampled self-consistency at equal cost | confirmed as a negative result ("a paragraph in another paper") | not a paper | Not found in the literature (Khan & T 2611.16478 "was not completed"). Greedy flag has the same likelihood ratio at about 60% of the recall; "thinking helps" 0.53 vs 0.72 | L14, L44, L111 |
| Claim C: flip rate vs load, slots, KV, quantization | weak | published | Mostly published on vLLM (Ronan 2612.01085; Patodiya 2609.04748, llama.cpp one slot). Own data: "no dependence is visible", load not identifiable | L15, L77 |
| Claim D: noise floor of a single greedy run | confirmed in repo data, not novel | published | Ronan 2612.01085; Rane 2611.29663; Yuan et al. 2506.09501. 27 of 34 no-think and 32 of 39 thinking comparisons are inside the rerun band | L16, L98-102 |
| Policy: greedy pair agrees -> serve no-think, else one thinking run | killed | dead in data | 67.9% / 2086 tok / 12.99 GPU-s vs sampled gate 71.3% / 2222 / 13.90: -3.4 [-6.5, -0.4] points | L48-59 |
| Sampled (T=0.7) pair as the gate | weak (better than greedy, known family) | published | 71.3% at 13.90 GPU-s vs always think 72.4% at 22.34; +3.2 [+1.6, +4.6] over random escalation. It is sampled self-consistency | L55-59, L106 |
| Three runs instead of two | weak | inside noise | Sampled: AUC 0.747, policy 72.6% at 19.6 GPU-s vs always think 72.4% at 22.3: "the third probe buys almost nothing". Greedy 2 to 3: AUC +0.015 to +0.026 | L45, L106 |
| Divergence position as error predictor | killed | dead in data | AUC 0.528 [0.473, 0.580] (tokens), 0.572 (relative); best greedy score 0.617, -0.073 [-0.135, -0.017] below the sampled pair | L85 |
| Greedy flip as predictor of "thinking helps" | killed | dead in data | AUC 0.529 [0.481, 0.573] vs sampled pair 0.719 [0.643, 0.797] | L86 |
| Greedy-pair gate vs random mix in GPU-seconds (200-question sets) | killed | inside noise | MATH-500 82.0% at 18.2 GPU-s (random mix about 81.0%); MMLU-Pro 68.4% at 17.2 GPU-s (random mix about 69.6%) | L76 |
| "No-think answer differs from the budget-128 answer" gate (mentioned as a known cheap gate) | not tested as a policy here | published | "A known cheap gate": AUC for wrong answer 0.856 / 0.714 / 0.828; for "thinking helps" 0.945 / 0.785 / 0.909 | L75 |
| Grid mapping flip rate against load | not recommended | not a paper | 20 cells, roughly 40-60 GPU-hours; "GPU runs: none recommended" | L107, L114 |

## B. Measured facts

| fact | n | interval | data / mode | replicated? | wall or sim | caveats stated | line |
|---|---|---|---|---|---|---|---|
| Two greedy runs (T=0): agree 85.2%; accuracy when agree 71.0%, when differ 26.4%; errors flagged 30.6%; right answers flagged 6.1%; AUC "served answer wrong" 0.623 [0.583, 0.667] | 474 variants, 119 problems | as given | MMLU-Pro stage B, no-thinking | 2 runs | rec | both runs shared the server with thinking jobs: "14.8% is a mixed-load number" (L80) | L39 |
| Two sampled runs (T=0.7): 76.1%; 77.9%; 31.5%; 49.4%; 11.3%; AUC 0.691 [0.649, 0.735] | same | as given | no-thinking | seeds | rec | none | L40 |
| Greedy served, one sample as probe: 76.6%; 75.8%; 27.3%; 47.9%; 9.9%; AUC 0.690 [0.648, 0.735] | same | as given | same | n/a | rec | none | L41 |
| AUC greedy minus sampled pair -0.068 [-0.102, -0.036]; without pairs with a run truncated at 4096: -0.089 [-0.125, -0.057] | same | as given | same | n/a | rec | none | L43 |
| Positive likelihood ratio 5.05 vs 4.38 (difference +0.66 [-0.74, +2.84]); about 60% of the recall | same | as given | same | n/a | rec | none | L44 |
| Three runs: greedy, greedy, sample 0.711 vs three samples 0.747 (-0.036 [-0.066, -0.007]) | same | as given | same | n/a | rec | none | L45 |
| Brief's "22.9% when different" is one serving order; averaged over both orders it is 26.4% | same | none | same | n/a | rec | none | L46 |
| Policy table (accuracy / tokens / GPU-s): one greedy run 64.5% / 653 / 3.41; one sampled run 66.8% / 538 / 2.59; two greedy as gate 67.9% / 2086 / 12.99; two sampled as gate 71.3% / 2222 / 13.90; always think 72.4% / 3226 / 22.34 | 474 | none per row | MMLU-Pro | n/a | rec + law at 12 slots | truncated thinking falls back to the no-think answer | L50-56 |
| Greedy gate minus sampled gate: accuracy -3.4 [-6.5, -0.4]; tokens -136 [-367, +119]; GPU-s -0.91 [-2.67, +0.94]. Gain over random escalation: greedy +2.3 [+0.8, +3.8], sampled +3.2 [+1.6, +4.6] | 474 / 119 | as given | same | n/a | sim | none | L58-59 |
| Q3_K_M weights, AUC greedy minus sampled pair: GSM8K -0.133 [-0.287, -0.005]; MMLU -0.066 [-0.112, -0.025]; MMLU-Pro -0.052 [-0.097, -0.004] | 200 per task | as given | Q3_K_M, no-thinking | second model | rec | caps 4096 vs 1024; greedy from the quantization run, samples from the cascade run | L61 |
| Greedy Q8_0 replicates: GSM8K (n=200) differ 1.0-2.0%, agree accuracy 96.0-96.4%, differ 37.5-50.0% (2-4 pairs), AUC 0.589 (2 runs) / 0.606 (3). MATH-500 (n=191-200) 8.4-11.5%, 79.1-81.1%, 27.8-43.2%, 0.596 [0.557, 0.640] / 0.611. MMLU-Pro (n=198-200) 9.5-11.6%, 66.3-68.0%, 26.3-40.0%, 0.569 [0.541, 0.598] / 0.595. MMLU (n=100) 9.0%, 75.8%, 44.4% (9 pairs), 0.565 | as given | as given | Q8_0 greedy; slots 16 / 12 / 8 / 4 | replicated across benchmark runs | rec | `cachehint` runs are not replicates and are excluded | L65-72 |
| "No-think differs from budget-128 answer": AUC wrong answer 0.856 (MATH-500), 0.714 (MMLU-Pro), 0.828 (GSM8K); AUC "thinking helps" 0.945 / 0.785 / 0.909 vs 0.685 / 0.646 / 0.635 for the greedy pair | 200 per task | none | no-think + budget-128 thinking | single | rec | none | L75 |
| Load: flip rates for slot pairs 16 vs 12, 16 vs 8, 12 vs 8: 9.0 / 8.4 / 11.5% (MATH-500), 9.5 / 10.1 / 11.6% (MMLU-Pro), CIs overlapping | about 200 | "all CIs overlapping" | Q8_0 greedy | n/a | rec | "load is not identifiable from this data" | L77 |
| Text divergence hazard 1.0-2.8 splits per 1000 generated tokens (GSM8K, MATH-500, MMLU-Pro, 4-16 slots; half-life 250-670 tokens), 6.6 on MMLU; once split, the answer flips in 2-5% (GSM8K), 19-23% (MATH-500), 19-25% (MMLU-Pro) | n/a | none | greedy | n/a | rec | none | L78 |
| One slot: plain vs n-gram speculation that almost never fired: 97.5% identical texts (GSM8K, n=40); with n-gram or draft-model speculation active 40-45% of greedy texts change; long-context QA at 4 slots 98-100% identical | 40 | none | Q8_0, 1 slot | n/a | rec | "no clean one-slot pair without speculation in the repo" | L79 |
| Stage B flip rate by phrasing 13.6-16.0%; median time to first token 8.8 s and 20.8 s | 474 | none | MMLU-Pro stage B | n/a | rec / wall (TTFT) | mixed load | L80 |
| Greedy texts differ in 72.6% of pairs; first difference at median token 90 (quartiles 42 and 215), 28% into the shorter text; sampled pairs split at token 3 | 474 | none | MMLU-Pro | n/a | rec | none | L84 |
| Among diverged pairs an early split predicts an answer flip (0.688) but not an error (0.494) | n/a | none | same | n/a | rec | none | L85 |
| Greedy flip rate 19.7% where thinking helps vs 12.3% where not; sampled pair 62.1% vs 16.9% | n/a | AUCs as in section A | same | n/a | rec | none | L86 |
| Mean greedy length 1568 tokens when the pair flips, 495 when it agrees; 16.4% vs 2.5% of runs at the cap; length predicts the flip with AUC 0.808 [0.732, 0.875] but a wrong answer with only 0.575 | 474 | as given | same | n/a | rec | Rane reports 0.88 | L87 |
| Rerun score flips and 95% band at n=200: GSM8K 1.2% (11/900), +-1.5 pts; MATH-500 7.2% (42/582), +-3.7; MMLU 8.0% (8/100), +-3.9; MMLU-Pro 6.5% (39/596), +-3.5 | as given | bands as given | Q8_0 no-thinking | replicated | rec | none | L91-96 |
| No-think comparisons in the repo: 27 of 34 accuracy differences inside the rerun band; 15 of 34 have no more score flips than a rerun. Outside: Q2_K on GSM8K, MATH-500, MMLU-Pro; Q3_K_M on MATH-500 (-5.0); Q4 to Q3 on MATH-500; Q3 to Q2 on GSM8K and MMLU-Pro | 34 | none | quantization / KV-quant runs | n/a | rec | none | L98 |
| Thinking comparisons: 32 of 39 inside (band from stage-B seed-to-seed flips: 2.2% GSM-Symbolic, 9.6% MMLU-Pro). Outside: cap 4096 vs 16384, budget 128 vs full, estimate vs full on MMLU-Pro, Q2_K | 39 | none | thinking | n/a | rec | MATH-500 and MMLU borrow the MMLU-Pro rate | L99 |
| Thinking with a fixed seed is not repeatable: two runs (cap 4096) differ in 8.5% / 13.5% / 30.5% of answers (GSM8K / MMLU / MMLU-Pro) | 200 | none | thinking | 2 runs | rec | most differing pairs contain a truncated run; the older run's settings are not fully documented | L100 |
| Band under +-2 points needs about 1000 questions, or 3 runs per configuration at n=200 | n/a | none | n/a | n/a | computed | none | L101 |

## C. Strong signals

| signal | number | n | used? outcome |
|---|---|---|---|
| No-think answer differs from budget-128 answer -> "thinking helps" | AUC 0.945 (MATH-500), 0.785 (MMLU-Pro), 0.909 (GSM8K) | 200 per task | Unused in this report: only AUCs are compared, no policy is simulated. BRIEF.md L39 lists "no-think probe routing as the whole method (-1..-4 pts)" as dead; whether that test used this exact signal is unclear |
| Same signal -> served answer wrong | AUC 0.856 (MATH-500), 0.828 (GSM8K); 0.714 (MMLU-Pro, below 0.75) | 200 | Unused here |
| Length of one greedy run -> the pair flips | AUC 0.808 [0.732, 0.875] | 474 | Unused; predicts a wrong answer with only 0.575 |
| Three sampled runs -> served answer wrong | AUC 0.747 (just under 0.75) | 474 | Used: policy 72.6% at 19.6 GPU-s vs always think 72.4% at 22.3 |
| Sampled pair -> "thinking helps" | AUC 0.719 [0.643, 0.797] (under 0.75; interval clear of 0.5) | 474 | Used as the gate "two sampled runs": 71.3% at 13.90 GPU-s; +3.2 [+1.6, +4.6] over random escalation |
| Greedy vs sampled AUC gap | -0.068 [-0.102, -0.036]; gate -3.4 [-6.5, -0.4] pts | 474 / 119 | It is the kill number |
| Gain of the greedy gate over random escalation | +2.3 [+0.8, +3.8] | 474 | Used (gate), but below the sampled gate |
| Accuracy when the greedy pair agrees vs differs | 71.0% vs 26.4% | 474 | Used as the gate; weak because flips are rare (AUC 0.623) |

## D. Prior work

One search agent ran 39 queries; the agent re-opened three abstracts (2612.01085, 2611.29663, NeurIPS page 178257).

| paper | arXiv id | takes away | read level |
|---|---|---|---|
| Tan et al., "Detecting and Mitigating Non-Deterministic Answer Flips for Reliable LLM Inference" (NeurIPS 2026 workshop) | none (neurips.cc/virtual/2026/178257) | greedy answers flip under dynamic batching (Gemma-4-E4B, MMLU-Pro: 29% of questions have more than one answer); single-run flip predictor; three uses incl. accuracy at fixed compute. Possible kill of claim A | abstract only (OpenReview blocked); "Someone must read the full text before any novelty claim on A" |
| Ronan | 2612.01085 | Qwen3-1.7B / 4B on vLLM; identical greedy rerun about 8.3% graded flips on MMLU-Pro; 96 concurrent 4.7-6.1%; concurrency 1 reproduces every text. Owns D and most of C | full paper by the sub-agent, abstract by the agent |
| Rane | 2611.29663 | Qwen3-4B on vLLM, 3,380 items; restart floor 1.38%, reorder floor 1.72%, FP8 KV 3.36%; min top-1/top-2 margin predicts a flip AUC 0.89, output length 0.88 | "same reading" (full by sub-agent, abstract by agent) |
| Khan & T | 2611.16478 | disagreement between an 8-bit and a 3-6-bit copy as abstention signal: AUROC 0.684 vs 0.682; says self-consistency "was not completed" | abstract + rendering |
| Mehta | 2602.11619 | run-to-run consistency of agents at T=0.7 as uncertainty (AUROC 0.62-0.78) | not marked |
| Fu et al. | 2601.06118 | mechanism, content-agnostic measure | not marked |
| Messina & Scotta ("background temperature") | 2604.22411 | same | not marked |
| Atil et al. | 2408.04667 | model-level stability-accuracy correlation; item level is future work | not marked |
| Yuan et al. (NeurIPS 2025) | 2506.09501 | confirms D | not marked |
| Patodiya | 2609.04748 | llama.cpp, one slot only | not marked |
| Du et al.; Chu et al.; Pape et al.; Chen et al.; Thinking Machines post | 2609.26621; 2605.30218; 2605.19537; 2608.22331; none | confirm D or C | not marked |
| Two blog posts (256.one, memx.app) | none | state idea A without evidence | not marked |

## E. Self-corrections and caveats

- It corrects the brief: "22.9% when different" is one serving order; 26.4% averaged (L46). BRIEF.md L34 says 23%.
- The 14.8% stage-B flip rate is "a mixed-load number" (L80).
- It corrects `cross/s0_noise.py`: "the pair listed ... is not a rerun"; `cachehint` runs answer paraphrases and are not replicates (L65, L115).
- Load dependence cannot be identified from the recorded data (L77).
- Recommendation for the repo: report every single-run comparison with the rerun band; use a T=0.7 sample as a probe, not a second greedy run (L115).
- Novelty of A is unresolved: Tan et al. was read at abstract level only (L20, L112).

## F. Data files read

- Named in the report: stage B (votedata) MMLU-Pro and GSM-Symbolic; baseline (16 slots, cap 4096); budget-0 (12 slots, cap 16384); tracecompress/none (8 slots); kvcachequant/f16 (4 slots, n=100); `cachehint` (excluded); the quantization run (Q3_K_M); the cascade run; budget-128.
- From script grep: `output/votedata/{task}/variants.jsonl`, `runs.jsonl`; `output/baseline/Q8_0/nothink/{task}.jsonl`; `output/baseline/Q8_0/think/{task}.jsonl`; `output/baseline/Q8_0-long/nothink/`; `output/thinkingbudget/budget-0/think/`, `budget-128/think/`; `output/tracecompress/none/nothink/`; `output/kvcachequant/f16/nothink/`; `output/cachehint/plain-1slot/nohint-nothink/nothink/`, `cachehint/ngram-1slot/...`; `output/specdecode/{none,ngram-simple,draft0.6B-n8,draft1.7B-n8}/nothink/`; `output/quantization/Q3_K_M/nothink/`; `output/cascade/{model}/{task}.jsonl`. It also imports `scratch/explore/cross/lib.py` (reads `cross/cache.json`). The law constants are hard-coded in `common.py`.

---

# vet-progressive

## A. Ideas / candidates

| idea | verdict | cause class | decisive number / citation | line |
|---|---|---|---|---|
| Literal candidate `prog1` / `prog0`: no-think answer first, background deepening of the cache entry | killed ("reject") | dead in data | MMLU-Pro prog1 - early: -2.4 pts [-4.6, -0.5] at 9 repeats, -3.5 [-6.5, -0.7] at 3 repeats; prog1 - nothink +2.8 [-0.3, +6.1] / +3.8 [-0.3, +8.1] (not significant). Only edge: time to first answer 0.38-0.41x | L7, L79-80 |
| Priority rule for idle compute (11 rules x 10 settings: LIFO, popularity, shortest / longest no-think answer, cheap-answer disagreement charged and free, least-deepened-first, disagreeing-probe-first, screen-then-deepen, popularity x disagreement) | killed | inside noise | "no practical rule beats first-in-first-out with a CI that excludes 0". Largest: free disagreement +1.0 [-0.2, +2.5]; paid +0.2 [-1.4, +1.6]. Oracle +6.1 [+3.4, +9.0] (rho 2.5), +5.7 [+2.7, +8.8] (rho 4.0) | L8, L106-107 |
| Least-deepened-first | killed | dead in data | hurts on GSM-Sym at rho 4: -2.0 [-4.2, 0.0] | L106 |
| Popularity rule on a Zipf stream | killed | inside noise | +0.1 to +0.4 | L106 |
| `short`: cache + think 500 tokens then forced answer, no background (trivial baseline) | confirmed as the baseline that beats the candidate on MMLU-Pro | not a paper | 69.3% at 6.5 s vs candidate 68.5% at 8.8 s (9 repeats, full load), 1/3 of the tokens. Worse than no-think on GSM-Sym (88.3; short - prog1 -2.6 [-4.7, -0.6]) | L9, L72, L91 |
| `progshort`: forced answer after 500 thinking tokens, the same stream continues in the background until two probes agree | weak (the only form that works) | inside noise | 71.5 vs early 71.0, +0.6 [-1.9, +3.1], at 0.38x mean time to answer; progshort - nothink +6.3 [+1.0, +11.7] / +6.9 [+1.9, +12.6]. Gain over `short` +1.7 [-0.8, +4.4] / +2.2 [-1.3, +5.2], CIs include 0. Loses to early exit on GSM-Sym (-1.8 [-2.9, -0.8]) | L10, L84-86, L91 |
| `adapt`: load shedding (early exit if a slot is free and nobody waits, else no-think) | confirmed as more accurate than the candidate on stationary streams | published | prog1 - adapt: -3.4 [-6.3, -0.5] (3 repeats, rho 1.0), -2.4 [-4.5, -0.5] (9, rho 1.0), -3.1 [-6.8, +0.3] (9, rho 2.5); candidate is 2.3-2.6x faster. "Switch arm by load" is LASER per ideas-systems; this report gives no citation for `adapt` | L100 |
| `hybrid`: adapt + background deepening of shed entries | killed | inside noise | +0.5 to +3.8 pts vs adapt, "every CI includes 0" | L102 |
| Allowance per repeat ("compute proportional to popularity") | killed | dead in data | "never better than unlimited deepening"; deepening only after the second request: 648 vs 1795-2260 tokens per request at 1 repeat, costs 1.0-1.5 pts at 3 repeats | L108 |
| Idle-time votes (more thinking seeds per entry) | killed ("Dead.") | inside noise | -1.4 to +0.9 pts across loads, no CI above 0, at 4-7x the tokens | L109 |
| Continue to 16384 in the background | killed | inside noise | +0.0 to +0.2 pts | L110 |
| Background work only on an empty server | killed | dead in data | leaves 14% / 51% / 58% of answers stale; gain falls to +3.0 / +0.4 / +0.1 pts | L146 |
| Composition as a whole (cache + answer-first + background deepening + priority) | killed as a standalone paper | published | "partly taken, every component has an owner" (sleep-time compute, Krites, Cambazoglu WWW 2010, ConServe, Stint, Dynasor, ThinkJev, CLEAR) | L11, L15-27 |
| Supporting observations: 250-token trap; task-dependent first-answer depth; foreground tax of background streams (+15% to +58%) | weak ("supporting observations for another paper") | not a paper | see section B | L159 |

## B. Measured facts

Simulator: 12 slots, law `35.8 + 0.87 per stream + 1.14 per 1000 context tokens` pinned in the local `stepmodel.json`. Assumes `--kv-unified`, prompt processing ignored, a paused slot costs nothing, resume costs 0.5 ms per context token, lookup 2.0 s. 20 seeds per cell. Paired bootstrap over problems (400 replicates; 120 problems MMLU-Pro, 100 GSM-Sym). The report's general noise statement: "every accuracy difference under about 4 pts is inside the noise" (L175). Everything except the static table is sim.

| fact | n | interval | data / mode | replicated? | wall or sim | caveats stated | line |
|---|---|---|---|---|---|---|---|
| Static: no-think 90.5 / 264 tokens (GSM-Sym), 64.4 / 649 (MMLU-Pro) | 600 / 100; 480 / 120 | none | no-thinking | n/a | rec | none | L48 |
| Think, 8192 + forced answer: 92.3 / 2106; 72.1 / 3255 | same | none | thinking seed 1 | single seed | rec | none | L49 |
| Early exit (c): 92.2 / 1124; 70.6 / 1612 | same | none | probes | single seed | sim | none | L50 |
| Think - no-think: +1.8 [-0.2, +4.0]; +7.7 [+2.3, +13.5] | same | as given | n/a | n/a | rec | none | L51 |
| Forced answer after 250: 87.7 / 469; 62.3 / 515. After 500: 88.5 / 702; 69.0 / 766 | same | none | thinking | single seed | rec | none | L52-53 |
| Deepened entry with probe zero (prog0): 92.2 / 652 extra; 69.0 / 1144 extra. Without (prog1): 92.2 / 1124 extra; 70.6 / 1612 extra | same | none | n/a | n/a | sim | none | L54-55 |
| Vote of 5 thinking seeds minus one seed: +1.2 [+0.3, +2.0]; +2.7 [+0.2, +5.2] | same | as given | thinking, 5 seeds | 5 seeds | rec | none | L56 |
| A forced answer after 250 thinking tokens is worse than no-think on both tasks (-2.8, -2.1) | same | none | n/a | n/a | rec | none | L58 |
| Headline, MMLU-Pro, rho 1.0, 3 repeats (accuracy [CI] / mean s / p95 s / tokens per request): think 72.4 [66.4, 78.8] / 323 / 934 / 1153; early 70.9 [63.5, 77.9] / 40.1 / 181 / 564; adapt 70.8 / 39.7 / 180 / 562; nothink 64.6 [56.6, 71.9] / 12.2 / 46 / 226; prog0 66.7 / 15.0 / 60 / 626; prog1 67.4 [60.5, 74.2] / 16.3 / 67 / 790; short 69.3 [62.1, 76.4] / 13.3 / 54 / 270; progshort 70.9 [64.2, 76.9] / 17.8 / 71 / 712 | 120 problems, 360 question instances | as given | MMLU-Pro stationary stream | 20 seeds | sim | none | L64-73 |
| Same, 9 repeats: think 72.5 [65.5, 78.9] / 298 / 926 / 393; early 71.0 [63.7, 77.7] / 23.8 / 125 / 192; adapt 70.9 / 23.5 / 123 / 191; nothink 64.7 [56.5, 71.6] / 6.5 / 26 / 76; prog0 67.3 / 8.0 / 33 / 212; prog1 68.5 [60.6, 75.0] / 8.8 / 37 / 268; short 69.3 [61.5, 76.3] / 6.5 / 33 / 92; progshort 71.5 [63.9, 77.6] / 8.6 / 47 / 242 | same | as given | same | same | sim | none | L64-73 |
| Paired differences (3 repeats / 9 repeats; accuracy [CI], time ratio): prog1 - nothink +2.8 [-0.3, +6.1] 1.33x / +3.8 [-0.3, +8.1] 1.34x; prog1 - early -3.5 [-6.5, -0.7] 0.41x / -2.4 [-4.6, -0.5] 0.38x; prog1 - think -5.0 [-9.6, -0.5] 0.07x / -4.0 [-8.1, +0.3] 0.05x; short - nothink +4.7 [-0.8, +10.7] 1.10x / +4.6 [-1.5, +10.5] 1.00x; short - prog1 +1.9 [-1.9, +5.4] 0.83x / +0.8 [-2.1, +3.8] 0.76x; progshort - short +1.7 [-0.8, +4.4] 1.34x / +2.2 [-1.3, +5.2] 1.33x; progshort - nothink +6.3 [+1.0, +11.7] 1.47x / +6.9 [+1.9, +12.6] 1.33x; progshort - early +0.1 [-2.1, +2.3] 0.45x / +0.6 [-1.9, +3.1] 0.38x; progshort - think -1.5 [-5.8, +2.2] 0.07x / -1.0 [-4.6, +2.3] 0.05x | 120 problems | as given | MMLU-Pro | paired bootstrap | sim | none | L77-87 |
| GPU busy seconds per request (3 repeats, rho 1.0): think 8.89, early 8.00, nothink 5.40, prog0 8.12, prog1 8.38; the candidate uses 2.8-3.5x the tokens of no-think and 1.1-1.4x those of early exit | n/a | none | MMLU-Pro | n/a | sim | tokens per request is the cleaner cost | L89 |
| GSM-Sym, same setting: think 92.2, early 91.8-91.9, nothink 90.2-90.3, prog1 90.9-91.2; prog1 - nothink +0.7 [-0.7, +2.2] / +0.9 [-0.8, +2.8]; prog1 - early -0.9 [-2.1, 0.0] / -0.7 [-1.3, -0.1]; short 88.3 | 100 problems | as given | GSM-Sym | n/a | sim | no headroom | L91 |
| Overload, stationary, 9 repeats, rho 2.5 (accuracy / mean time): early 71.0 / 164 s; adapt 69.1 / 26.7 s; nothink 64.7 / 7.2 s; prog1 66.0 / 11.3 s; short 69.3 / 7.0 s; progshort 70.1 / 10.9 s | 120 | none | MMLU-Pro | n/a | sim | none | L97 |
| Cold-start burst (shuffled, 12 repeats, rho 1.0): early 70.9 / 65.5 s; adapt 66.8 / 12.1 s; nothink 64.5 / 6.0 s; prog1 68.5 / 6.9 s; short 69.2 / 7.6 s; progshort 71.5 / 8.4 s; candidate vs adapt +1.7 [-2.9, +6.2], 0.59x time | 120 | as given | MMLU-Pro | n/a | sim | none | L98, L101 |
| Disagreement signal: entries whose two cheap answers differ gain +21.4 pts from deepening (n=70) vs +3.7 (n=410); they need 3119 vs 1355 background tokens; the second cheap run costs 649 tokens per entry | 70 / 410 | none | MMLU-Pro | n/a | rec / sim | none | L107 |
| At rho <= 1 the free rules are within 0.1 pts of FIFO; paying for the second cheap run costs 0.6-0.8 pts | n/a | none | n/a | n/a | sim | none | L106 |
| First-answer depth, MMLU-Pro, 9 repeats, rho 1.0 (no background / + background; accuracy / mean s): 0 -> 64.6 / 6.6, 68.3 / 8.7; 250 -> 62.0 / 4.8, 68.5 / 5.7; 500 -> 69.1 / 6.5, 71.6 / 8.5; 1000 -> 69.1 / 10.2, 71.5 / 16.5; 2000 -> 71.4 / 19.2, 71.5 / 35.9 | 120 | none ("gaps are inside the CIs") | MMLU-Pro | n/a | sim | none | L116-124 |
| Same, GSM-Sym: 0 -> 90.3 / 3.3, 91.5 / 3.7; 250 -> 87.9 / 4.3, 91.0 / 4.8; 500 -> 88.4 / 5.8, 91.0 / 6.9; 1000 -> 90.1 / 9.6, 91.3 / 12.8; 2000 -> 91.2 / 16.5, 91.6 / 23.4. Knee at 500 on MMLU-Pro; 0 is best on GSM-Sym; 250 is a trap on both | 100 | none | GSM-Sym | n/a | sim | none | L116-124 |
| Idle budget per entry (9 repeats, rho 0.5), budgets 250 / 500 / 1000 / 2000 / 4000 / 8192 / 16384: prog0 62.1 / 67.5 / 66.6 / 67.3 / 67.3 / 67.4 / 67.4; prog1 62.1 / 67.5 / 67.6 / 68.4 / 68.5 / 68.6 / 68.6; prog1 tokens per request 137 / 199 / 228 / 246 / 260 / 267 / 274 | 120 | none | MMLU-Pro | n/a | sim | plateau, no knee | L128-134 |
| Slots open to background (prog1, 9 repeats; accuracy / stale %) at 1 / 2 / 3 / 4 / 6 / 8 / 12 slots. rho 0.5: 64.8/77, 67.9/20, 68.5/11, 68.6/9, 68.6/9, 68.6/9, 68.6/9. rho 1.5: 64.6/81, 64.8/77, 65.1/71, 65.5/62, 67.0/36, 67.6/23, 67.9/19. rho 4.0: 64.6/81, 64.7/79, 64.7/77, 64.8/76, 64.9/73, 65.0/72, 65.0/72 | 120 | none | MMLU-Pro | n/a | sim | the knee moves with load | L138-144 |
| Foreground tax: background streams lengthen the foreground no-think run from 25.2 / 26.0 / 26.9 s to 29.0 / 35.0 / 42.5 s at rho 0.5 / 1.0 / 1.5 (+15%, +35%, +58%) | 3 repeats | none | MMLU-Pro | n/a | sim | law validated at full load only | L146 |
| Load (9 repeats; prog1 - nothink pts, stale %): rho 0.25 +4.1, 8%; 0.5 +4.0, 9%; 0.75 +3.9, 9%; 1.0 +3.7, 10%; 1.5 +3.3, 19%; 2.5 +1.1, 59%; 4.0 +0.4, 72% | 120 | none | MMLU-Pro | n/a | sim | none | L148 |
| Repetition (rho 1.0; prog1 - nothink): 1 repeat 0.0 (and 3.5x the tokens); 2 +2.4; 3 +3.3; 5 +3.4; 9 +3.7; 12 +3.8; gap to early exit -4.1 at 2 repeats, -2.3 at 12 | 120 | none | MMLU-Pro | n/a | sim | none | L150 |
| Gap between repeats (9 repeats, rho 0.5; prog1 - nothink): mean gap 10 s -0.2; 30 s 0.0; 120 s +1.3; 600 s +4.0; 3600 s +5.2 | 120 | none | MMLU-Pro | n/a | sim | none | L152 |
| Sensitivity to the wrong law (a = 45.4 ms, b = 0): accuracies move by at most 0.2 pts, times by 5-18%; no ordering changes | n/a | none | n/a | n/a | sim | none | L154 |
| An oracle gate changes accuracy by at most 0.2 pts | n/a | none | n/a | n/a | sim | none | L35 |
| Always-think capacity 0.0412 questions/s MMLU-Pro, 0.0750 GSM-Sym | n/a | none | n/a | n/a | sim | none | L38 |
| Shuffled stream: about 65% of the misses fall in the first 11% of the time at k=9 | n/a | none | n/a | n/a | sim | none | L37 |

## C. Strong signals

| signal | number | n | used? outcome |
|---|---|---|---|
| Two cheap (no-think) answers differ -> gain from deepening | +21.4 pts vs +3.7 pts | 70 / 410 entries, MMLU-Pro | Used as a priority rule: free signal +1.0 [-0.2, +2.5] (rho 2.5); when the second cheap run is paid +0.2 [-1.4, +1.6]. Null: these entries need 3119 vs 1355 background tokens |
| Oracle priority (knows which entries thinking will fix) | +6.1 [+3.4, +9.0] (rho 2.5), +5.7 [+2.7, +8.8] (rho 4.0) | 120 problems | Oracle only; headroom exists under overload, no practical rule captures it |
| Thinking minus no-think, MMLU-Pro | +7.7 [+2.3, +13.5] | 480 / 120 | Baseline fact |
| Vote of 5 thinking seeds minus one seed | +1.2 [+0.3, +2.0] (GSM-Sym), +2.7 [+0.2, +5.2] (MMLU-Pro) | 600 / 480 | Used as idle-time votes: -1.4 to +0.9 pts, no CI above 0, at 4-7x tokens. Dead |
| progshort minus nothink | +6.3 [+1.0, +11.7], +6.9 [+1.9, +12.6] | 120 | Tested policy (sim); not better than `short` or `early` with a CI clear of 0 |
| prog1 minus early | -3.5 [-6.5, -0.7], -2.4 [-4.6, -0.5] | 120 | The kill number |
| short minus prog1 on GSM-Sym | -2.6 [-4.7, -0.6] | 100 | Shows `short` is task-dependent |

## D. Prior work

41 searches, 22 abstracts read, 1 paper text. Reading levels below come from `priorart.md` in the same folder (A = abstract page, P = paper text, S = snippet). `findings.md` itself says results "were read at abstract level except Cambazoglu 2010" (L179), and that the agent spot-checked the abstract pages of Krites, ThinkJev and ConServe (L15).

| paper | arXiv id | takes away | read level |
|---|---|---|---|
| A Refreshing Perspective of Search Engine Caching, Cambazoglu et al., WWW 2010 | none (dl.acm.org/doi/10.1145/1772690.1772710) | result cache serves stale entries, refresh uses idle back-end cycles, rate follows load, priority hot x old: "same architecture as the candidate" | P (grep of full text) |
| Krites: Asynchronous Verified Semantic Caching for Tiered LLM Architectures | 2602.13165 | off-path LLM judge promotes better answers, never regenerates | A (spot-checked) |
| Asynchronous Reasoning: Training-Free Interactive Thinking LLMs | 2512.10931 | answer before thinking finishes, training-free | A |
| ThinkJev: One Thought, Every Budget | 2610.37732 | no-think answer, then thinking on the same cached prompt, answer readable at every budget, confidence stop | A (spot-checked) |
| ConServe | 2410.01228 | preempt and resume from KV; idle work must not slow foreground | A (spot-checked; venue not on the arXiv page per `findings.md` L15, though `priorart.md` writes "ICML 2026") |
| Stint | 2611.20106 | preempted reasoning requests resume from KV snapshots | A |
| Dynasor / Certaindex | 2412.20993 | convergence stop | A |
| Answer Convergence as a Signal for Early Stopping | 2506.02536 | convergence stop | S |
| HyGen; Valve | 2501.14808; 2604.07874 | online / offline co-location | S |
| CLEAR (The Shadow Price of Reasoning) | 2606.03092 | marginal-utility allocation across queries: the priority rule | A |
| Re-FORC | 2511.02130 | expected gain of more thinking | A |
| DART | 2606.23181 | disagreement of cheap drafts decides thinking | S |
| Whittle-index cache refresh | 1908.10438, 2410.18627 | index policies for cache refresh | S |
| Sleep-time Compute | 2504.13171 | precompute in idle time over contexts | A |

`priorart.md` lists about 40 more papers that `findings.md` does not name: 2605.26099 (S), 2605.25971 (A), 2612.00191 (A), StorInfer 2509.25919 (A), InstCache 2411.13820 (S), 2611.40702 (A), FreshCache 2607.04281 (S), MemBoost 2603.26557 (A), TweakLLM 2507.23674 (S), PASCAL 2602.11530 (A), LASER 2606.31580 (S), 2601.10274 (S), ATEST 2610.25519 (A), 2605.03314 (A), 2601.03672 (A), Talker-Reasoner 2410.08328 (S), MIRROR 2506.00430 (S), PMFR 2510.08175 (S), FlashThink 2505.13949 (S), AnytimeReasoner 2505.13438 (A), 2601.11038 (S), 2510.11713 (S), SSR 2608.20359 (A), 2502.05449 (S), MEMENTO 2604.09852 (S), SpeedupLLM 2505.20643 (A), 2509.21743 / 2601.16286 / 2507.21433 / 2611.09891 (S), 2611.41720 (A), 2506.12721 / 2601.03822 / 2602.01237 / 2605.26849 (S), 2410.05563 (S).

Not found (L27): a reasoning-model answer cache whose entries are deepened after serving; popularity-weighted test-time compute; a published continue-vs-restart number.

## E. Self-corrections and caveats

- Cost law pinned locally: the shared file "was overwritten around 16:03 UTC; I pinned the law at 16:04:29 and regenerated every result file after that (16:04-16:20)"; the first bootstrap, started before the overwrite, and its rerun are identical (L33).
- Sensitivity with the wrong law (a = 45.4, b = 0): at most 0.2 pts, 5-18% on times, no ordering changes (L154).
- "Idle slots are not idle compute on this box": background streams slow the foreground +15% / +35% / +58% (L146). This overturns the "free idle compute" premise.
- Oracle headroom (+3 to +6 pts) is not captured by any practical signal (L8).
- A forced answer after 250 tokens is worse than no-think (L58).
- Limits (L175-179): differences under about 4 pts are noise; one model, two tasks, one thinking seed with probes; gate latency (2.0 s) and the probe cost model are assumptions; the law is validated at full load only (L161).

## F. Data files read

- Named in the report: `output/votedata`, `output/explore/trajectory` (via `prep.py`), `gate.jsonl`.
- From script grep: `output/votedata/{task}/variants.jsonl`, `runs.jsonl`, `gate.jsonl`; `output/explore/trajectory/{task}/probe.jsonl`, `continue.jsonl`.

---

# vet-stopping

## A. Ideas / candidates

| idea | verdict | cause class | decisive number / citation | line |
|---|---|---|---|---|
| (i) Cost-derived probe schedule (405 policies) | killed | dead in data | The densest recorded schedule is cheapest at equal accuracy for every billed probe length from 5 to 400 tokens, on both tasks, in tokens and GPU-s at 1 and 12 slots. Held-out MMLU-Pro x1.32 [0.82, 2.40] at -1.9 pts [-5.4, +0.4]. Also published: 2606.30852, RAPS 2612.12491. Live confirm 10% | L30-38, L86 |
| No-think answer as probe zero added to the untuned schedule | weak (the only held-out gain, on GSM-Sym) | inside noise | GSM-Sym held-out x1.36 fewer tokens [1.07, 1.55], x1.40 GPU-s at 12 slots, accuracy -0.2 [-3.3, +0.7]; picked in 144-148 of 300 splits. "Nothing from the schedule." | L37 |
| Logprob-margin stop | killed | dead in data | Stop at .99 loses -4.5 [-7.2, -2.0] (GSM-Sym), -4.8 [-8.8, -0.8] (MMLU-Pro); 98% of GSM-Sym probes have p >= .99 | L39 |
| agree3 instead of agree2 | weak | inside noise | accuracy -0.7 / 0.0, only x1.13 fewer tokens; "frontier, no optimum" | L40, L74 |
| (ii) Give-up point / three-way decision (force / continue / no-think restart) | weak, small | inside noise | No give-up depth below 8192; crossing at 10-14k "never significant"; worth at most 1.05-1.11x GPU time. Framing published (FPI NeurIPS 2026 poster 149605; Re-FORC 2511.02130; 2604.18419; 2604.10739) | L9, L42-57 |
| Terminal rule (rank 3): never force an answer at the cap; continue to about 12k, then answer without thinking | weak (survives as candidate) | open | Cap 12000 + no-think fallback: MATH-500 85.0 vs 84.5 at x1.11 less GPU time; MMLU-Pro 74.5 vs 74.5 at x1.05. 35% that the crossing is significant with 32k runs; 5-14 problems | L55, L85 |
| (iii) Ranking changes between tokens and GPU-seconds | killed ("NOT SUPPORTED") | dead in data | Robust swaps (at least 95% of bootstrap resamples): 0, over 136 simulated pairs per task and 66 recorded pairs. Robust rank swap live 15% | L59-65, L83 |
| Depth premium (rank 1): GPU-second saving of tail-cutting methods grows with slots; shallow-token methods do not | survives as candidate | open | Early exit agree2: x1.91 tokens, x1.97 / x2.14 / x2.43 / x2.77 GPU-s at 1 / 4 / 12 / 32 slots (GSM-Sym); x2.08, x2.18 / x2.41 / x2.72 / x2.99 (MMLU-Pro); no-think gate x2.62 -> x2.64 / x2.76 / x2.83. Law-based. 70% for the magnitude at 12 slots within +-15%. Risk: "a corollary" | L9, L65, L83 |
| (iv) Joint sweet spot schedule x cap x slots | weak | not a paper | "open only as a configuration study"; closest LASER 2606.31580, 2601.10274, 2510.18672 | L9, L26 |
| Probe as intervention (rank 2): probe answer cap, free vs forced-prefix probe | survives as candidate | open | MMLU-Pro: cap 8-512 -> accuracy = full (+0.4 [-2.7, +3.8]) at x1.2; cap 1024 -> -2.5 at x2.08. GSM-Sym: cap <= 64 no saving, 256 x1.17, 512 x1.71 at -0.7, 1024 x1.91 at -0.8. 50%. "Not searched specifically" | L72, L77, L84 |
| First probe depth | weak | inside noise | MMLU-Pro 250 / 500 / 1000: -2.5 / -0.6 / 0.0 pts at x2.08 / x1.67 / x1.27; "edge of the grid; MMLU-Pro hints at 500 (x1.67 at -0.6 [-4.0, +2.3])" | L35, L71 |
| Thinking cap | weak | inside noise | "'do not cap below 12k' is the only recommendation; n too small" | L73 |
| Slots as a sweet spot | weak | open | Slots needed for 90% of the throughput limit: full thinking 63-104, early exit 99-180, no-think 145-244; "unvalidated beyond 16 slots" | L75 |

## B. Measured facts

All policy numbers are simulations on recorded runs (seed 1 of votedata, probes replayed, continuation to 16k from `continue.jsonl`). GPU-s come from the step law in `cross/stepmodel.json`; k=32 is extrapolation (L4-5). n = 600 runs / 100 problems (GSM-Sym), 480 / 120 (MMLU-Pro) unless noted.

| fact | n | interval | data / mode | replicated? | wall or sim | caveats stated | line |
|---|---|---|---|---|---|---|---|
| Real full thinking to 16k: GSM-Sym 93.0, MMLU-Pro 73.3; untuned early exit is -0.8 [-2.3, +0.3] and -2.5 [-6.7, +1.7] points | 600 / 480 | as given | thinking seed 1 + continuation | single seed | rec / sim | none | L13 |
| Early exit reproduced exactly: 92.0% / 1124 tokens / 5.3 GPU-s and 70.4% / 1629 / 8.9 | same | none | same | n/a | sim | against the 8192 cap baseline | L13 |
| Probe answers (free answer after `</think>`, limit 1024): MMLU-Pro mean 265-492 tokens, median 20 at cut 250 but 415-521 at cuts 2000-4000; 10-15% hit the 1024 limit; GSM-Sym mean 207-437 | probes | none | probes | single seed | rec | none | L14 |
| Probe tokens are paid at depth, measured: 2.7-2.8 ms per token per 1000 tokens of own depth at 16 busy slots (law: 1.14) | n/a | none | recorded timings | n/a | wall | "confounded by the other slots" | L15 |
| First probe at 250 / 500 / 1000: MMLU-Pro -2.5 / -0.6 / 0.0 points at x2.08 / x1.67 / x1.27 fewer tokens | 480 | x1.67 at -0.6 [-4.0, +2.3] (L71) | MMLU-Pro | in-sample | sim | none | L35 |
| Held-out schedule (300 half-splits): GSM-Sym x1.36 [1.07, 1.55] fewer tokens, x1.40 GPU-s at 12 slots, accuracy -0.2 [-3.3, +0.7], pick = untuned + no-think probe zero (144-148 of 300); MMLU-Pro x1.32 [0.82, 2.40] at -1.9 [-5.4, +0.4], top pick 94-110 of 300 is the untuned rule | 100 / 120 problems | as given | both | held-out | sim | none | L36-38 |
| Logprob stop at .99: -4.5 [-7.2, -2.0] (GSM-Sym), -4.8 [-8.8, -0.8] (MMLU-Pro) | 600 / 480 | as given | probes with logprobs | n/a | sim | none | L39 |
| Best schedule does not move with billed probe length 5-400 tokens; at 800 it starts to move on GSM-Sym | n/a | none | n/a | n/a | sim | the optimum is on the edge of the grid; denser probing untested | L34 |
| Give-up table (runs still thinking at depth d; force / continue / restart). GSM-Sym: d=1000 n=392 85.5 / 89.8 / 86.0; 2000 n=156 69.9 / 76.9 / 68.6; 4000 n=55 54.5 / 63.6 / 52.7; 8192 n=10 20.0 / 60.0 / 30.0. MMLU-Pro: 1000 n=380 65.5 / 71.3 / 60.8; 2000 n=259 63.7 / 67.6 / 56.4; 4000 n=126 51.6 / 56.3 / 43.7; 8192 n=41 17.1 / 31.7 / 17.1 | as given | none | thinking seed 1 | single seed | rec | none | L46-51 |
| Points gained per GPU-s of continuing do not fall with depth: GSM-Sym at 12 slots 0.23 at 250 -> 0.32 at 1000 -> 0.37 at 2000 -> 0.33 at 4000; MATH-500 16k baseline 0.25 -> 0.43 at 4000 -> 0.36 at 8192 | n/a | none | GSM-Sym; MATH-500 baseline | n/a | sim | none | L53 |
| Past 8192, continue minus restart: GSM-Sym +9.4 [-8.3, +37.5] at 8192 (n=64, 11 problems), +2.1 at 9000, -2.6 at 10000, 0.0 at 12000 (n=20, 5 problems); MMLU-Pro +19.5 [+2.4, +37.5] at 8192 (n=159, 22 problems), +16.8 at 10000, +4.0 [-9.1, +21.3] at 12000 (n=75, 12 problems), -6.1 [-21.8, +7.3] at 14000; MATH-500 0.0 at 12000 (n=14) | as given | as given | all seeds of `continue.jsonl` | multi-seed, few problems | rec | MMLU-Pro continuation still growing (159 rows); crossing "never significant" | L54 |
| Cap 12000 + no-think fallback: MATH-500 85.0 vs 84.5 at x1.11 less GPU time (12 slots); MMLU-Pro 74.5 vs 74.5 at x1.05 | 200 (MATH-500); MMLU-Pro n unclear | none | thinking | n/a | sim | none | L55 |
| At 8192, continuing earns 2.0-2.2x the points per GPU-s of fresh thinking at 1 slot, 0.9-1.0x at 12, 0.8x at 32 | n/a | none | n/a | n/a | sim | "the numerator is the noisy +9.4 / +19.5" | L56 |
| A forced answer at the 8192 cap is no better than a no-think restart (20.0 vs 30.0, 17.1 vs 17.1); raising the cap 8192 -> 16384 gives +0.7 [0.0, +1.5] and +1.2 [0.0, +2.9] points | 10 / 41 runs; 600 / 480 | as given | thinking | n/a | rec | none | L57 |
| Rank swaps: 17 simulated policies per task (136 pairs) and 12 recorded configurations on gsm8k / math500 / mmlupro (66 pairs); out-of-order pairs per data set 0-2 at 1 slot, 0-9 at 12, 1-13 at 32; robust swaps 0 | as given | bootstrap over problems | n/a | n/a | sim | none | L61 |
| Best case: "two no-think answers agree, else full thinking" has 10.3% fewer tokens but 13% (12 slots) / 29% (32 slots) more GPU-s than early exit with probe zero, same accuracy 92.2 (GSM-Sym), in 62-75% of resamples; MATH-500 budget-256 has 10% fewer tokens but 28-46% more GPU-s than cap 4096 + no-think (93-95% of resamples), accuracy 83.5 vs 73.5 | n/a | resample shares | GSM-Sym; MATH-500 | n/a | sim | "not a fair pair" | L62 |
| Measured wall time of recorded budget runs (single runs, 12 workers): 5, 5 and 11 of 36 pairs swap; the forward simulation misses single runs by -17% to +8% | 36 pairs x 3 tasks | none | thinkingbudget runs | single runs | wall | the law predicts the opposite sign for several; the error is as large as the differences | L64 |
| Saving factors: early exit agree2 x1.91 tokens, x1.97 / x2.14 / x2.43 / x2.77 GPU-s at 1 / 4 / 12 / 32 slots (GSM-Sym); x2.08, x2.18 / x2.41 / x2.72 / x2.99 (MMLU-Pro); cap 4000 x1.33 -> x1.39 / x1.71 / x1.87; no-think gate + full x2.62 -> x2.64 / x2.76 / x2.83 | 600 / 480 | none | n/a | n/a | sim | k=32 is extrapolation | L65 |
| First probe depth 250 / 500 / 1000 / 2000: GSM-Sym -0.8 / -0.8 / -0.7 / -0.3 pt at x1.91 / x1.42 / x1.13 / x1.01; MMLU-Pro -2.5 / -0.6 / 0.0 / -1.2 at x2.08 / x1.67 / x1.27 / x1.04 | same | none | n/a | in-sample | sim | none | L71 |
| Probe answer cap: see section A row "Probe as intervention" | same | as given | probes | in-sample | sim | none | L72 |
| Cap 8192 + forced answer loses 0.7-1.2 pt; marginal points per GPU-s positive up to 16k | same | none | n/a | n/a | sim | none | L73 |
| Agreement count: 2 -> x1.9-2.1 at -0.8 / -2.5; 3 -> x1.13 at -0.7 / 0.0 | same | none | n/a | n/a | sim | none | L74 |
| Slots needed for 90% of the throughput limit: full thinking 63-104, early exit 99-180, no-think 145-244 (mean token depth 3731 / 2076 / 1181 on MMLU-Pro); early exit moves the useful slot count up about 1.6x | n/a | none | n/a | n/a | sim | unvalidated beyond 16 slots | L75 |
| Smoke-test prediction: wall-time saving x2.7 vs token saving x2.1 | n/a | none | n/a | n/a | sim | go if measured wall-time saving >= 1.2x the token saving | L90 |

## C. Strong signals

No AUC or correlation predictors. Effects with an interval clear of zero (or of 1 for ratios):

| effect | number | n | used? outcome |
|---|---|---|---|
| No-think answer as probe zero on top of two-agree (GSM-Sym, held-out) | x1.36 fewer tokens [1.07, 1.55], accuracy -0.2 [-3.3, +0.7] | 100 problems, 300 splits | It is the tested rule (sim, held-out). The same idea appears as "no-think equals cached answer" in ideas-control and as prog0 in vet-progressive. Not confirmed on MMLU-Pro |
| Continue minus no-think restart at 8192 (MMLU-Pro) | +19.5 [+2.4, +37.5] | 159 rows, 22 problems | Used in the terminal rule (cap 12000 + no-think fallback): worth x1.05-1.11 GPU time |
| Logprob stop at .99 | -4.5 [-7.2, -2.0], -4.8 [-8.8, -0.8] | 600 / 480 | Tested; killed |
| Early-exit saving factor grows with slots | x1.91 -> x2.77 (GSM-Sym), x2.08 -> x2.99 (MMLU-Pro) | sim | No interval given; not tested live. The wall-time check on recorded budget runs was inconclusive (law error -17% to +8%) |
| Probe answer length drives saving and loss (MMLU-Pro cap <= 512 vs 1024) | +0.4 [-2.7, +3.8] at x1.2 vs -2.5 at x2.08 | 480 | Simulated by capping; no live forced-prefix probe was tested |

## D. Prior work

Two search agents ran 26 + 31 queries (budget ran out; 5 refused), reading through a summarising fetch tool. The agent re-opened four abstract pages ("checked"); the rest is "as reported by the agents and not re-checked by me" (L19).

| paper | arXiv id | takes away | read level |
|---|---|---|---|
| When Does Learning to Stop Help? | 2606.30852 | Qwen3-8B on vLLM picks the cheapest certified early-exit policy at the serving price; 14 near-geometric checkpoints, 14/7/4/2-point schedules, probe cost with a price for the re-read prefix, probes capped at 48 tokens. Also counter-evidence for (iii): "mean response time fell in proportion to generated tokens" (H100, concurrency 16) | checked (abstract) + agent report |
| RAPS | 2612.12491 | per-question probe interval from a risk estimator, stop when two probes agree, probe outputs counted | checked |
| (untitled: "probe tax") | 2609.09989 | fixed intervals 64-512 | agent report |
| (untitled) | 2610.25212 | probe overhead 0.43-0.83 of trace cost | agent report |
| Dynasor | 2412.20993 | interval swept 32-320, default 64, probe max 20 tokens, not derived | agent report |
| DEER | 2504.15895 | probes at transition words | agent report |
| "Stop or Restart?" FPI, NeurIPS 2026 poster 149605 | no arXiv id found | stop / continue / "diversified restart" from marginal gain vs cost | checked (poster page; restart type and cost unit not stated) |
| Re-FORC | 2511.02130 | Pandora's box: continue / terminate / switch | agent report |
| Knowing When to Quit | 2604.18419 | mid-reasoning abstention to a fallback | agent report |
| When More Thinking Hurts | 2604.10739 | marginal utility negative beyond 12K tokens (R1-32B) | agent report |
| (It's the Problem, Not the Path, per ideas-control) | 2609.03436 | continue beats empty-prefix restart | agent report |
| (untitled) | 2504.09858 | no-think beats budget forcing under about 3k | agent report |
| Kinetics | 2506.05333 | scaling law with memory-access cost; KV term quadratic in length | checked + agent |
| (untitled) | 2505.19634 | token budget does not capture latency | agent report |
| (untitled) | 2604.06787, 2605.17672 | DEER / Dynasor slower than full CoT in wall-clock (probing overhead) | agent report |
| EdgeReasoning | 2511.01866 | per-token time = m x context + n on Jetson; m small | agent report |
| LASER | 2606.31580 | exit threshold as a function of load; simulation | agent report |
| (untitled) | 2601.10274 | optimal thinking budget under M/G/1, Qwen3-8B | agent report |
| (untitled) | 2510.18672 | budget and batch studied separately | agent report |
| Thinking Inertia, ThinkDial ("rebound" work) | none | closeness risk for probe-as-intervention | not marked |

## E. Self-corrections and caveats

- Correction to the brief: "'Early exit keeps accuracy' holds only against the baseline capped at 8192 (truncated runs scored 0)." Against 16k it is -0.8 [-2.3, +0.3] and -2.5 [-6.7, +1.7] (L13).
- Correction to the brief: "'A multiple-choice probe costs ~5 tokens' is false for the recorded probes" (mean 265-492 tokens, 10-15% hit the 1024 limit) (L14).
- Measured probe-token depth cost 2.7-2.8 ms per token per 1000 tokens of own depth at 16 busy slots, against the law's 1.14 (confounded) (L15).
- Why the cost-derived schedule fails: probe and saved thinking are priced at the same depth, so the depth factor cancels (L35).
- The forward simulation misses single recorded runs by -17% to +8%, as large as the differences that would make swaps (L64).
- "A free probe is a shorter second attempt, not a read-out" (L77).
- A forced answer at the 8192 cap is no better than a no-think restart (L57). This puts BRIEF.md L32 ("continue instead of restart at 8k: 40.6% vs 27.1%") in context: here it is 60.0 vs 30.0 (n=10) and 31.7 vs 17.1 (n=41) for seed 1.
- Prior art for rank 2 was "not searched specifically" (L84).

## F. Data files read

- Named in the report: `output/votedata` (seed 1), `continue.jsonl`, the "16k baselines" (MATH-500), "recorded budget runs" on gsm8k / math500 / mmlupro; law from `cross/stepmodel.json`.
- From script grep: `output/votedata/{task}/variants.jsonl`, `runs.jsonl`; `output/explore/trajectory/{task}/continue.jsonl`, `probe.jsonl`; `output/baseline/Q8_0/{nothink,think,think-cap4096}/{task}.jsonl` (+ `.summary.json`); `output/thinkingbudget/{budget-0,budget-128,budget-256,budget-512,budget-1024,budget-2048,estimate,route}/think/{task}.jsonl`.
- `lib.py:8` loads `scratch/explore/cross/stepmodel.json` live; no pinning is mentioned.

---

# sched

## A. Ideas / candidates

| idea | verdict | cause class | decisive number / citation | line |
|---|---|---|---|---|
| Context-length-aware admission (shortest context first, `scf`) | killed ("dead as a method, marginal as gateway hygiene") | dead in data | Load 0.7-0.8: mean -0.4% to -2.6%, p95 +0.5% to -5.5%; the 20% bar is reached only at load 0.95, overload or bursts. With c = 0 scf keeps about 73% of its gain: it is shortest-job-first with prompt length as a proxy | L5-13, L174-182 |
| scf with ageing (`scf-age15/60/240`) | weak | not a paper | 30/70, load 0.9: scf-age240 -6.4 [-6.8, -5.9] mean, worst request +19.0 (vs +427.2 for scf); scf-age60 -2.5 [-2.6, -2.4]. "Ageing trades the gain away in proportion" | L128-129, L141 |
| Segregation (`segM`, `segsoftM`) | killed | dead in data | seg4 / 6 / 8 almost never bind (0.0%); seg2 +1.9% [+1.4, +2.4]; seg1 +148%; segsoft1 -3.9 [-4.8, -3.1] | L130-131, L142 |
| Expected-cost ordering (`ecost`, SEPT with class-mean output length + ageing) | weak (recommended only as gateway hygiene) | published | "classical SEPT and not a novelty"; within 1 point of scf up to load 0.95 (30/70 at 0.9: -10.1% vs -9.9%); on a loaded compressed server -5% to -11% while scf is harmful | L15, L105, L238-240 |
| Class priority (`classsept`) | weak | not a paper | -6.0 [-7.2, -5.0] mean, p95 -0.5 [-7.0, +6.8], long mean +60.0 | L133 |
| Gateway concurrency cap (`capK`) | killed | dead in data | cap8 at 30/70, load 0.8: +161% mean. Artefact for all-long traffic: cap 8 gives -4% mean; with a flat 1500 tok/s prefill rate it costs +14% / +107% | L143, L271 |
| Longest context first, random (controls) | n/a | dead in data | lcf +4.6 [+3.7, +5.5]; random +0.2 [-0.2, +0.6] | L134-135 |
| Least-attained-service (`las`, preemptive blind control) | killed | dead in data | +75.2 [+63.4, +87.9] mean, +287.1 p95 | L139 |
| Output-length oracles (`oracle-T`, `oracle-cost`, `oracle-srpt`) | upper bound | open | oracle-cost -14.6 [-17.7, -11.9] at 30/70 load 0.9; after compression still -11% to -24% at high load: "What remains to gain needs the output length, not the context length" | L136-138, L254 |
| Scheduling on top of compression | killed | dead in data | adds 0.0-0.3 points at the same arrival rate; scf becomes harmful (+5% to +15%) on a loaded compressed server | L13, L253-254 |
| Compression of long documents to about 3000 tokens as the latency lever | confirmed in simulation (not this report's candidate) | confirmed | -25% to -66% mean latency at the same arrival rate (30/70 mix); beats the output-length oracle on full documents in every row. Accuracy is not in this study | L13, L252, L276 |

## B. Measured facts

Everything is simulation (`sim.py`): 12 slots, decode step `36.2 + 0.32·k + 0.619·Σ(context of generating slots, thousands of tokens)` ms, interleaved prefill in batches of up to 2048 tokens at 2700 / 2200 / 1750 / 1500 tok/s for 1-2 / 4 / 8 / 12 busy slots. 3000 requests per run, first 10% dropped, 40 seeds, same arrivals for every policy; about 225 000 runs. Intervals are 95% bootstrap over seeds and "cover simulation noise only, not model error" (L74). Negative numbers are improvements against FCFS.

| fact | n | interval | data / mode | replicated? | wall or sim | caveats stated | line |
|---|---|---|---|---|---|---|---|
| Closed-form stepping equals brute force: maximum difference 0.000000 ms over 300 requests, 6 configurations | 300 | n/a | n/a | n/a | sim self-check | none | L27 |
| Identity: decode time = 36.2·steps + 0.32·tokens + 0.619·Σ T_i·(mean context of request i), residual below 0.001 ms; the context term is identical for every schedule (5035.8 s for all seven policies); steps move by -1.0% to +0.3% | test | n/a | n/a | n/a | sim | none | L28 |
| Replay of 15 recorded 12-worker runs (recorded s / interleaved / nonblocking): full 5556 / 4912 (-12%) / 2724 (-51%); embedding 50% 3026 / 2966 (-2%) / 1831 (-39%); budget 3000 2122 / 2114 (-0%) / 1529 (-28%); embedding 25% 2193 / 2161 (-1%) / 1582 (-28%); embedding 10% 1737 / 1626 (-6%) / 1387 (-20%) | 15 runs | none | LongBench with thinking, full and compressed | single runs | wall (recorded) vs sim | 12% too fast on full documents: long prefill is probably slower than modelled (L270) | L29-39 |
| Request shapes (n / prompt mean / output mean, p50, p95 / server-s per request / of which prefill): long full documents thinking 300 / 12 598 / 653, 323, 2172 / 16.3 / 8.4; long compressed to 3000 300 / 3271 / 722, 360, 2422 / 6.4 / 2.2; short thinking cap 4096 600 / 131 / 2405, 2245, 4096 / 10.7 / 0.1; short thinking no cap 600 / 131 / 3340, 2225, 10 413 / 18.2 / 0.1; short no thinking 600 / 135 / 545, 316, 1931 / 2.2 / 0.1 | 300 / 600 | none | LongBench (reread); GSM8K + MMLU-Pro + MATH-500 baseline | recorded once, resampled | token counts rec; server-s from the law | benchmark recordings, not real traffic (L272) | L43-51 |
| A long-document question thinks 3.7x less than a short thinking question; half of its size is prefill (16.3 vs 10.7 server-s) | same | none | same | n/a | rec + law | none | L53 |
| FCFS saturation throughput 0.0905, 0.0823, 0.0756, 0.0645 req/s for mixes 10/90, 30/70, 50/50, 100/0 | n/a | none | n/a | n/a | sim | none | L55 |
| Gain by load, mix 10/90 (load: busy slots, FCFS mean s, queue-wait share, scf mean, scf p95, oracle-cost mean, share of oracle). 0.70: 7.4, 121, 4%, -0.5 [-0.6, -0.4], -1.0 [-1.2, -0.7], -0.8 [-1.0, -0.7], n/a. 0.80: 8.9, 138, 11%, -2.0 [-2.5, -1.5], -5.5 [-8.7, -3.4], -3.4 [-4.2, -2.7], 59%. 0.90: 10.4, 187, 31%, -8.3 [-9.5, -7.0], -12.1 [-17.2, -8.4], -12.8 [-14.5, -11.0], 65%. 0.95: 11.2, 291, 55%, -19.4 [-22.1, -16.7], -15.7 [-20.4, -10.7], -28.7 [-32.5, -24.9], 68%. Overload 1.2: 11.8, 1553, 91%, -29.8 [-31.3, -28.4], +167.8 [+156.0, +177.7], -47.7 [-48.3, -47.0], 63% | 40 seeds x 3000 | as given | full documents + thinking short | 40 seeds | sim | none | L86-90 |
| Same, mix 30/70. 0.70: 6.7, 121, 3%, -0.6 [-0.8, -0.5], -1.0 [-1.3, -0.7], -0.8 [-1.0, -0.7], n/a. 0.80: 8.3, 142, 11%, -2.6 [-3.2, -2.1], -4.5 [-6.9, -2.8], -3.7 [-4.7, -2.9], 70%. 0.90: 10.1, 199, 31%, -9.9 [-11.5, -8.4], -16.5 [-21.7, -12.4], -14.6 [-17.7, -11.9], 68%. 0.95: 11.0, 303, 53%, -20.4 [-23.0, -17.6], -27.8 [-32.1, -23.6], -30.7 [-35.3, -25.9], 66%. Overload 1.2: 11.8, 1670, 91%, -40.0 [-40.6, -39.3], +140.5 [+130.1, +149.4], -56.1 [-56.8, -55.3], 71% | same | as given | same | same | sim | none | L91-95 |
| Same, mix 50/50. 0.80: 7.7, 141, 10%, -2.5 [-2.9, -2.1], -2.8 [-3.6, -2.1], -3.5 [-4.2, -2.9], 70%. 0.90: 9.7, 208, 31%, -10.0 [-11.5, -8.5], -13.1 [-16.5, -10.1], -15.4 [-18.1, -12.7], 65%. 0.95: 10.8, 322, 53%, -19.8 [-22.5, -16.9], -23.7 [-27.8, -19.8], -31.7 [-36.5, -26.6], 63% | same | as given | same | same | sim | none | L96-98 |
| Same, mix 100/0. 0.80: 5.3, 111, 7%, -1.6 [-1.9, -1.2], +0.5 [-0.7, +1.3], -2.8 [-3.5, -2.2], 56%. 0.90: 7.9, 186, 26%, -6.6 [-7.8, -5.4], +0.8 [-1.6, +3.1], -13.4 [-16.1, -10.8], 50%. 0.95: 9.6, 298, 47%, -12.2 [-13.5, -10.8], +2.2 [-1.2, +5.6], -26.8 [-30.5, -23.0], 46% | same | as given | same | same | sim | none | L99-101 |
| At loads 0.3 and 0.5 scf, ecost and both oracles are within 0.1% of FCFS | same | none | n/a | n/a | sim | none | L103 |
| Who pays under scf (long mean s FCFS -> scf; long mean; long p95; short mean). 10/90 @0.80: 64 -> 92, 1.43x, 1.75x, 0.96x; @0.90: 109 -> 265, 2.43x, 4.00x, 0.82x; @0.95: 211 -> 729, 3.46x, 7.00x, 0.59x. 30/70 @0.80: 73 -> 83, 1.14x, 1.22x, 0.94x; @0.90: 123 -> 172, 1.40x, 1.98x, 0.79x; @0.95: 223 -> 351, 1.57x, 2.89x, 0.57x; overload 1.2: 1580 -> 2878, 1.82x, 4.42x, 0.11x. 50/50 @0.90: 139 -> 153, 1.10x, 1.28x, 0.80x; @0.95: 247 -> 278, 1.13x, 1.69x, 0.60x | same | none | n/a | n/a | sim | none | L111-121 |
| All policies, 30/70 load 0.9 (mean; p95; long mean; worst request, % vs FCFS): scf -9.9 [-11.5, -8.4]; -16.5 [-21.7, -12.4]; +39.8; +427.2. scf-age240 -6.4 [-6.8, -5.9]; -6.6 [-7.4, -5.8]; +34.7; +19.0. scf-age60 -2.5 [-2.6, -2.4]; -4.7 [-5.1, -4.3]; +13.9; -4.2. segsoft1 -3.9 [-4.8, -3.1]; -3.4 [-6.5, +0.3]; +41.1; +25.0. seg2 +1.9 [+1.4, +2.4]; -0.4 [-1.1, +0.4]; +15.7; +0.8. ecost -10.1 [-11.7, -8.6]; -15.6 [-20.9, -11.4]; +34.7; +424.5. classsept -6.0 [-7.2, -5.0]; -0.5 [-7.0, +6.8]; +60.0; +44.6. lcf +4.6 [+3.7, +5.5]; +18.9 [+12.4, +24.8]; -38.8; +482.8. random +0.2 [-0.2, +0.6]; +2.7 [-1.0, +6.9]; +0.9; +475.3. oracle-T -8.0 [-9.6, -6.5]; +20.0 [+14.2, +26.8]; -38.6; +88.2. oracle-cost -14.6 [-17.7, -11.9]; -9.3 [-15.0, -5.2]; -6.1; +306.6. oracle-srpt -17.1 [-20.1, -14.4]; -8.1 [-14.2, -3.5]; -6.3; +392.0. las +75.2 [+63.4, +87.9]; +287.1 [+230.3, +346.9]; -31.6; +666.8 | same | as given | n/a | same | sim | short-mean, long-p95 and TTFT columns are at L127-139 | L125-139 |
| Sensitivity (30/70, scf @0.90, mean vs FCFS %): base -9.9 [-11.5, -8.4]; fixed term x0.7 -12.5 [-14.5, -10.5], x1.3 -7.9 [-9.2, -6.7]; per-slot term x0.7 -10.2, x1.3 -9.7; context term x0.7 -9.2, x1.3 -10.6; prefill rate x0.7 -12.2, x1.3 -8.5; prefill batches of 512 -9.1; 8 slots -8.7; 24 slots -7.0; prefill nonblocking -1.5 [-2.0, -0.9]; no prefill (warm cache) -0.3 [-0.8, +0.2]; no context cost (c = 0) -7.2 [-8.3, -6.1]; c = 0 and no prefill +25.1 [+20.7, +30.1] | same | as given | n/a | same | sim | each variant re-calibrated to the same relative load; other columns (scf @0.80 and @0.95, ecost, lcf, oracle-cost, scf p95) at L152-167 | L150-167 |
| Summary of sensitivity: +-30% on any coefficient, prefill rate, batch size or slot count keeps scf at load 0.9 between -7.0% and -12.5% and at 0.8 between -1.1% and -3.4%; with a warm prefix cache scf is -0.3% at 0.9 and -3.1% at 0.95 | n/a | none | n/a | n/a | sim | none | L169-170 |
| SJF evidence: throughput with 1500 requests queued at t=0 differs from FCFS by -0.3% to +1.7% for every non-preemptive ordering policy; with c = 0 scf keeps about 73% (-7.2% vs -9.9% at 0.9; -14.8% vs -20.4% at 0.95); with a warm cache 3-15% is left; with c = 0 and no prefill scf is +25% at 0.9 and +50% at 0.95, lcf -5.8% and -11.8% | n/a | none | n/a | n/a | sim | none | L176-180 |
| Short requests without thinking (2.2 server-s): scf mean; p95; long mean; oracle-cost; share. 10/90 @0.70: -4.8 [-5.6, -4.1]; -2.0 [-3.5, -0.8]; +2.9; -5.4 [-6.3, -4.6]; 89%. 10/90 @0.80: -14.6 [-16.3, -12.7]; -5.7 [-8.1, -3.5]; +9.3; -15.9 [-17.7, -13.9]; 91%. 10/90 @0.90: -39.3 [-42.7, -35.7]; -20.0 [-23.8, -15.9]; +25.9; -42.4 [-46.0, -38.5]; 93%. 30/70 @0.80: -10.4 [-12.2, -8.7]; -2.8 [-5.6, -0.9]; +0.2; -11.7 [-13.8, -9.6]; 89%. 30/70 @0.90: -30.0 [-33.3, -26.3]; -10.7 [-16.5, -6.2]; -0.8; -34.3 [-38.4, -29.8]; 87%. 50/50 @0.90: -22.3 [-24.8, -19.5]; -5.9 [-9.4, -2.2]; -5.4; -28.2 [-31.8, -24.4]; 79% | same | as given | no-thinking short + long thinking | same | sim | none | L186-193 |
| Short requests thinking without cap (18.2 server-s). 10/90 @0.90: -5.2 [-6.6, -3.8]; +19.3 [+13.9, +24.9]; +333.8; -32.5 [-37.7, -27.4]; 16%. 30/70 @0.90: -5.5 [-6.2, -4.7]; +13.6 [+8.4, +19.9]; +106.5; -27.8 [-31.5, -23.8]; 20%. 30/70 @0.95: -11.7 [-13.6, -10.0]; +27.6 [+17.6, +37.8]; +130.6; -48.1 [-52.1, -43.6]; 24% | same | as given | uncapped thinking | same | sim | none | L194-196 |
| Bursty arrivals (mean load: FCFS mean s; queue-wait share; scf mean; scf p95; long mean; scf-age240; oracle-cost). Thinking 30/70 @0.40: 131; 17%; -5.2 [-6.7, -4.0]; -12.4 [-16.8, -8.1]; +25.0; -3.5; -7.8 [-10.2, -5.7]. @0.50: 220; 47%; -17.1 [-19.6, -14.4]; -26.4 [-32.5, -20.1]; +59.7; -6.7; -24.3 [-27.6, -20.8]. @0.70: 478; 73%; -25.6 [-27.3, -23.8]; +15.1 [+8.4, +21.8]; +81.4; -6.4; -38.8 [-40.7, -36.6]. @0.90: 1357; 90%; -33.1 [-34.8, -31.4]; +49.9 [+32.7, +66.6]; +85.9; -3.7; -50.0 [-51.6, -48.3]. Thinking 10/90 @0.50: 212; 46%; -12.0 [-13.4, -10.6]; -12.3 [-19.2, -5.5]; +190.5; -3.4; -21.3 [-23.7, -19.0]. @0.70: 546; 78%; -20.8 [-23.0, -18.7]; +38.1 [+28.7, +47.7]; +223.6; -2.5; -38.3 [-40.4, -35.9]. No thinking 30/70 @0.40: 69; 30%; -18.2 [-20.4, -15.7]; -15.1 [-17.7, -12.5]; +0.8; -17.6; -20.6 [-23.3, -17.6]. @0.50: 158; 67%; -46.0 [-50.0, -40.4]; -47.0 [-51.4, -41.7]; -2.1; -28.5; -52.6 [-57.7, -45.8]. @0.70: 421; 86%; -61.1 [-63.1, -58.6]; -37.3 [-44.9, -30.2]; -3.6; -25.6; -68.3 [-70.9, -65.0] | same | as given | bursty (2.5x mean rate for about 10 min, 20% of the time) | same | sim | one bursty pattern only | L205-217 |
| Compression at the same arrival rate, mean / p95 change vs full + FCFS: 30/70 @0.70 3000 tok + FCFS -24.7 / -28.7 (50% + FCFS -18.9 / -22.1; compressed server load 0.53); @0.80 -33.1 / -36.7 (-26.3 / -29.2; 0.61); @0.90 -49.6 / -50.9 (-42.6 / -43.2; 0.69); @0.95 -65.8 / -64.7 (-59.9 / -57.8; 0.72). 50/50 @0.80 -45.2 / -47.1 (0.51); @0.90 -61.3 / -59.8 (0.58). 100/0 @0.80 -66.2 / -67.4 (0.32); @0.90 -79.2 / -78.5 (0.36). "3000 tok + scf" and "+ oracle-cost" differ from "3000 tok + FCFS" by 0.0-0.3 points | same | none | compressed LongBench token counts | same | sim | compressed requests carry 1.56 s of compression time; compression accuracy is not in this study | L221-232, L276 |
| Compressed server at its own high load (mean vs own FCFS): 30/70 @0.90 scf +7.0 [+5.5, +8.4], lcf -2.3 [-2.7, -1.9], ecost -5.4 [-6.6, -4.4], oracle-cost -11.4 [-13.2, -9.8]. 30/70 @0.95: +14.8 [+12.7, +16.8], -5.9 [-6.7, -5.0], -11.4 [-12.8, -10.0], -24.1 [-26.4, -21.6]. 50/50 @0.95: +10.8 [+8.9, +12.7], -7.8 [-8.9, -6.8], -11.2 [-12.5, -9.8], -23.1 [-26.1, -20.3]. 100/0 @0.95: -1.2 [-2.5, +0.0], +13.5 [+10.9, +15.8], -1.2 [-2.5, +0.0], -27.3 [-30.0, -24.0] | same | as given | same | same | sim | none | L236-241 |
| Bursty + compression (mean / p95 vs full + FCFS): 30/70 @0.50 full + scf -17.1 / -26.4; 3000 tok + FCFS -51.3 / -61.6; + scf -50.1 / -62.1; + ecost -52.3 / -62.6; + oracle-cost -53.6 / -63.0. @0.70: -25.6 / +15.1; -57.3 / -57.2; -52.2 / -27.9; -62.7 / -53.3; -68.3 / -66.9. @0.90: -33.1 / +49.9; -66.7 / -57.8; -62.0 / -13.0; -73.2 / -39.6; -80.0 / -57.8. 50/50 @0.70: -29.3 / +8.3; -77.4 / -78.6; -75.7 / -76.0; -79.2 / -80.8; -81.1 / -82.3 | same | none | same | same | sim | none | L245-250 |
| Summary answers: share of oracle 59-71% main workload (43-56% all-long); 78-93% with no-thinking short requests; 9-32% with uncapped thinking; negative after compression. Long class pays mean 1.0-1.4x at 0.8, 1.1-2.4x at 0.9, 1.1-3.5x at 0.95; p95 up to 7x; worst request +115% to +900% at 30/70 | n/a | none | n/a | n/a | sim | none | L260-262 |

## C. Strong signals

No AUC or correlation predictors. Effects with intervals clear of zero (all simulation, none run on a server):

| effect | number | n | used? outcome |
|---|---|---|---|
| Prompt length as a job-size proxy when short requests do not think | scf mean -39.3% [-42.7, -35.7] at 10/90 load 0.9; 78-93% of the oracle | 40 seeds | It is the tested rule (sim). The best case is "the textbook case of small jobs stuck behind big ones" |
| scf in the main workload at load 0.9-0.95 | -9.9% [-11.5, -8.4]; -20.4% [-23.0, -17.6] | 40 seeds | Tested; needs load 0.9 or higher and the long class pays 1.4-3.5x |
| Compression to about 3000 tokens vs full documents at the same arrival rate | mean -24.7% to -79.2% | 40 seeds | Tested in sim; dominates every scheduler. No GPU run and no accuracy in this study |
| Output-length oracle | -14.6% [-17.7, -11.9] (30/70, 0.9); -24.1% [-26.4, -21.6] on a compressed server at 0.95 | 40 seeds | Oracle only. No practical output-length predictor was tested here (ecost uses a class mean) |
| Context cost is schedule-invariant | context term 5035.8 s for all seven policies; throughput -0.3% to +1.7% | test | Used as the argument that the gain is plain SJF |
| Warm prefix cache removes the gain | -0.3% [-0.8, +0.2] at 0.9 | 40 seeds | Tested sensitivity |

## D. Prior work

None searched. "Prior work was not searched here. Queue ordering by predicted request size for LLM serving is an existing line of work (output-length predictors, learning-to-rank schedulers); this is from memory and unverified." (L277). "Classical SEPT" is named without a citation (L15). No arXiv ids appear in this report.

## E. Self-corrections and caveats

- The step law used here is the BRIEF3 one (36.2, 0.32, 0.619), not the 35.8 / 0.87 / 1.14 law of the other six reports.
- "The step law was fitted on batches where all slots hold the same context; that the cost is additive for mixed batches is an extrapolation" (L269).
- The prefill model "is the weak part and the result depends on it": the replay is 12% too fast on full documents (L270). BRIEF3 L14 states the same replay accuracy as "-12%..0%".
- Artefact: for all-long traffic a concurrency cap of 8 gives -4% mean and -8% to -12% p95 only because the prefill-rate table is faster with fewer busy slots; with a flat 1500 tok/s it costs +14% / +107% (L271).
- The oracle is a heuristic, not a proven optimum (L274). KV memory is not modelled (L275). Compression accuracy is not in this study (L276).
- Three request shapes gave three different answers (L272).
- It agrees with the ideas-systems note: "cost-profile cache as a scheduler: 0.76x mean latency only at load 0.95, nothing below 0.7" (L277).
- The intervals cover simulation noise only (L74).

## F. Data files read

- Named in the report: `output/baseline/Q8_0/` (GSM8K + MMLU-Pro + MATH-500 short pools), `output/explore/reread/` (three LongBench tasks; the 15 recorded 12-worker runs for the replay).
- From script grep: `output/explore/reread/<tag>/think/longbench-*.jsonl` (+ `.summary.json`); `output/baseline/Q8_0/think-cap4096/{task}.jsonl`, `baseline/Q8_0/think/{task}.jsonl`, `baseline/Q8_0/nothink/{task}.jsonl`.
- Its own outputs: `scratch/explore/sched/results/*.jsonl` (236 MB, git-ignored).

---

# Consolidated: every step law in the briefs and the seven reports

| # | law (ms per step) | fitted on | stated error | where |
|---|---|---|---|---|
| 1 | 35.8 + 0.87 per active stream + 1.14-1.5 per 1000 context tokens held by active slots | unclear (brief only) | "simulator reproduces wall time of 40 runs within 6.4%" | BRIEF.md L28 |
| 2 | 36.2 + 0.32·k + 0.619·k·C (C = mean context of generating slots, thousands) | "fitted on 1-12 slots"; data set unclear. sched L269: batches where all slots hold the same context | mean error 1.1% | BRIEF3.md L12; sched L21 (written as 0.619·Σ context) |
| 3 | 35.8 + 0.87 x streams + 1.14 per 1000 context tokens (hard-coded) | 1-16 slots | 9-21% off at 40 slots | ideas-systems L15-16; vet-progressive L33; vet-flips `common.py`; via `cross/stepmodel.json` in ideas-control and vet-stopping |
| 4 | Stored values: 0.0358012, 0.000873860, 1.14054e-06 (balanced fit) | 62 Q8_0 runs, 11 277 requests, slots 1 / 4 / 8 / 12 / 16 | in-sample 6.4% | vet-configurator L51, L63, L241 |
| 5 | Half-against-half: a = 35.9 [34.9, 37.2], b = 0.89 [0.58, 1.11], c = 1.14 [1.01, 1.30] | same 62 runs, 200 splits by run | held-out wall 7.2% [5.5, 9.9], signed -4.3%, worst run about 29%; ms / token 5.1% [4.2, 7.0] | vet-configurator L57-61 |
| 6 | Unweighted fit: a = 45.4, b = 0.009 (the "wrong fit" that was briefly in the shared file; vet-progressive writes a = 45.4, b = 0) | same 62 runs | none stated; vet-progressive sensitivity: times move 5-18% | vet-configurator L69, L241; vet-progressive L154 |
| 7 | 12-slot runs only: a = 142, b = -8.0 | 12-slot runs | wall error 101% | vet-configurator L70 |
| 8 | No-think only: c = 1.39 | no-think runs | wall +3.8%, ms / token +9.5% on thinking | vet-configurator L72 |
| 9 | 40 slots: step = 89.7 + 0.67 per 1000 context tokens (law #3 gives 70.8 + 1.14); per-stream part 1.35 ms | 12 votedata runs at 40 workers, flags not logged | none; "a pointer, not a result" | vet-configurator L90-94 |
| 10 | Refit on 76 runs: a = 39.1, b = 1.13, c = 0.84 | 62 + 2 window runs + 12 votedata runs | 6-11% per group | vet-configurator L92 |
| 11 | #10 plus a k x context term (c falls by 0.019 per slot) | same 76 runs | 2.4% at 40 slots, 0.8% at new 16-slot runs, 5.7% on the old 62 | vet-configurator L92 |
| 12 | Q4_K_M: a = 23.5, c = 1.07, b held at 0.87 | Q4 runs at 12 and 16 slots only | none; "b assumed, not measured" | vet-configurator L100, L228 |
| 13 | Q4_K_M lowers the fixed term from 40.0 to 23.6 ms, context term unchanged | `speedfit.py`, recorded Q8 / Q4 runs at 12 and 16 slots | none; predicted speedups match observed within 0.01 | ideas-systems L132 |
| 14 | Per-precision fixed part "unstable": Q8 45.7 vs 37.8 ms between tasks; Q2_K 19.6 vs 9.9 ms | n=100 per task, 12-slot runs | "NOT reliable" | ideas-control L70-71 |
| 15 | Measured depth cost of probe tokens: 2.7-2.8 ms per token per 1000 tokens of own depth at 16 busy slots (law: 1.14) | recorded probes | "confounded by the other slots" | vet-stopping L15 |

Points to carry into the review:

- The two laws differ by roughly 2x on the context slope (1.14 vs 0.619) and almost 3x on the per-stream term (0.87 vs 0.32). None of the seven reports reconciles them.
- vet-configurator's 40-slot evidence (context slope 0.67, refit c = 0.84) sits closer to law #2 on the context term but contradicts its small per-stream term (1.35 observed at 40 slots).
- Direct physical checks of law #3 are only two single measurements: 158 vs 160 ms per step (ideas-systems L57) and 6.32 vs 6.15 tok/s (vet-configurator L77). Both are the `deep` test of 12 streams at 8.3-8.5k context.
- ideas-control and vet-stopping load `cross/stepmodel.json` live and do not mention the 16:00-16:05 UTC overwrite. Their headline GPU-s (5.32 / 8.89 and 5.3 / 8.9) match the reports that pinned the constants, so the headline numbers look unaffected. That is my inference; I did not check their `.out` files.

# Consolidated: same quantity, different numbers across reports

| quantity | values | why (where stated) |
|---|---|---|
| MMLU-Pro full thinking accuracy | 70.6 (ideas-control L11); 72.1 (ideas-systems L156, vet-progressive L49); 72.4 (vet-flips L56, 474 variants); 73.3 (vet-stopping L13, ideas-control L83); 73.8 (vet-configurator L110) | cap 8192 with cut runs scored 0; cap 8192 + forced answer; fall back to no-think; extended to 16k. The 73.3 vs 73.8 gap is unexplained |
| GSM-Sym full thinking accuracy | 92.0 (ideas-control L11); 92.3 (ideas-systems, vet-progressive); 93.0 (vet-stopping, vet-configurator, 16k) | same reasons |
| MMLU-Pro early exit (two-agree) accuracy / tokens | 70.4 / 1628 (ideas-control L12); 70.4 / 1629 (vet-stopping L13); 70.6 / 1642 (ideas-systems L159); 70.6 / 1612 (vet-progressive L50); 71.0 / 1758 (vet-configurator L114) | terminal rule differs; the token differences are unexplained |
| Early exit vs 16k baseline, MMLU-Pro | -2.5 [-6.7, +1.7] (vet-stopping L13); -2.7 [-6.7, +1.5] (vet-configurator L114) | different 16k baseline (73.3 vs 73.8) |
| Accuracy when two greedy runs differ (MMLU-Pro) | 23% (BRIEF.md L34); 22.9% one serving order vs 26.4% averaged (vet-flips L46) | serving order |
| Early-exit GPU-time gain at 1 slot, MMLU-Pro | x2.18 (vet-stopping L65); 2.30x (vet-configurator L139) | different baselines (8192 vs 16384 cap) |
| Slots that matter | k_half 9-27 (ideas-systems L133); half-saturation 6.6-31 (vet-configurator L106-117); "slots needed for 90% of the throughput limit" 63-244 (vet-stopping L75) | different definitions; all law-based |
| Thinking minus no-think, MMLU-Pro | -7.7 [-12.9, -2.9] (ideas-systems L157); +7.7 [+2.3, +13.5] (vet-progressive L51) | same point estimate, different intervals; unexplained |

Scratch scripts: none were written.
