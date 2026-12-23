# Variance structure and free signals: findings

Data: `output/votedata/{gsmsym,mmlupro}` (Qwen3-8B Q8_0, 5 thinking seeds, 3 no-think samples at T=0.7, 1-2 greedy
no-think runs per variant) and `output/baseline/Q8_0`. GSM-Symbolic: 600 variants, 100 templates ("problems"),
200 number-instances. MMLU-Pro: 480 variants, 120 questions. All confidence intervals are 95% bootstrap over problems.
Costs are in generated tokens; "wall" is the tokens of the stream we wait for (streams assumed to decode at the same
rate). Recorded latency is not used: it measures server load (89-92% of its variance sits at the problem level only
because variants of one problem ran together).

Caveat that touches several results: thinking runs in votedata were cut at 8192 tokens, and a cut run scores 0.

All scripts: `python3 -I scratch/explore/signals/<name>.py`; output of each run is saved next to it as `out_<name>.txt`.

## (a) Findings, ranked by surprise x solidity

### 1. The right answer is already among a few cheap answers more often than one thinking run finds it (`candidates.py`, `checks.py`)

| candidate set | gold in set, MMLU-Pro | tokens | wall | gold in set, GSM-Sym | tokens |
|---|---|---|---|---|---|
| 1 thinking run | 70.4% | 3230 | 3230 | 92.1% | 2092 |
| 3 thinking seeds | 77.8% | 9690 | 3755 | 93.6% | 6277 |
| 3 no-think samples | 78.8% | 1609 | 676 | 93.5% | 745 |
| greedy + 3 no-think samples | 79.4% | 2259 | 811 | 93.8% | 1010 |

- 4 no-think answers vs 1 thinking run: +9.0 pts, CI [4.6, 13.9] on MMLU-Pro (n=480 variants, 120 problems); +1.8 pts,
  CI [0.2, 3.6] on GSM-Symbolic (n=600, 100 problems). Same on both halves of the problems (79.2 / 79.6 vs 68.3 / 72.5).
- 4 no-think answers cover as much as 3 thinking seeds (+1.5, CI [-2.2, 5.9]) for 4.3x fewer tokens.
- This is not chance: on the 166 MMLU-Pro variants where the 4 cheap answers disagree (34.6%), gold is in the set in
  72.3%; a random set of the same size would hold it 25.9% of the time. One thinking run is right on 49.0% of those
  variants and the plain majority on 38.6%.
- Where thinking fails although gold is on the table (120 variants x 5 seeds = 600 runs): right 63.2%, picked the wrong
  candidate 16.2%, truncated 15.0%, answered outside the set 5.7%.
- Oracle headroom (`pareto.py`): a perfect selector over the 4 cheap answers gives 79.4% at 2259 tokens against 69.3%
  for the best replayable policy at that cost: +10.1 pts on MMLU-Pro (+1.4 on GSM-Symbolic). This is the largest
  headroom of any oracle tested.
- Honest limit: no recorded signal selects well. Majority 67.7%, shortest run 69.2%, "thinking answer if it is in the
  set" 72.4%, runner-up letter by logprob is gold in only 22.4% of greedy errors (chance about 11%). Arithmetic bounds
  for "thinking restricted to the candidates", assuming it discriminates no better than today (79.6% right when it
  answers inside a set that holds gold): 72.4% to 74.3%, against 72.9% for the plain "unanimous, else think" cascade.
  So the gain needs a selector that is better than today's thinking run, and that has to be measured on the GPU.

### 2. Thinking earns its tokens in the long runs; the cap removes exactly those (`extras.py` (d), `checks.py` F2, `race.py`)

Gain of a thinking run over no-think on the same variant, by length of the thinking run:

| thinking tokens | MMLU-Pro gain (n runs) | GSM-Sym gain (n runs) |
|---|---|---|
| 0-2000 | +3.2 [0.2, 6.8] (987) | +1.0 [0.2, 2.0] (2007) |
| 2000-4000 | +7.0 [1.6, 12.5] (681) | +4.6 [0.9, 8.4] (664) |
| 4000-8190 | +11.2 [0.8, 22.9] (505) | +10.9 [1.8, 19.7] (265) |
| cut at 8192 | -26.3 [-40.6, -15.0] (227) | -27.1 [-63.1, -7.8] (64) |

- Baseline with the 16384 cap agrees: MATH-500 runs of 8192-16380 tokens 82% vs 36% without thinking (n=22),
  4000-8192: 93% vs 77% (n=60); MMLU-Pro 4000-8192: 79% vs 47% (n=47), 8192-16380: 62% vs 46% (n=13).
- On MMLU-Pro, runs over 3000 tokens (33% of runs) carry 61% of the gross gain of thinking, and the cut runs
  (9.5% of runs, 24% of tokens) destroy 44% of it.
- Consequence 1: every "deadline, then fall back to no-think" policy is dominated. Cap 4000: 69.4% at 3174 tokens;
  cap 2000: 66.6% at 2314 (-3.8 pts, CI [-7.9, 0.4]); a cap proportional to probe length is no better (4x probe:
  67.4% at 2578). "2 no-think samples agree, else think" gives 72.7-73.5% at 2524.
- Consequence 2: the "shortest thinking run wins" effect is mostly the cap. First-of-5 seeds beats majority-of-5
  (75.0% vs 73.3% on MMLU-Pro) and accuracy falls with length rank (75.0 -> 66.2), but the truncation rate rises
  5.4% -> 14.4% over the same ranks; among finished runs rank 1 is about 79% and rank 5 about 77%. Within a variant,
  right and wrong finished runs do not differ in length reliably: P(right run is shorter) 0.59, CI [0.49, 0.69]
  (n=302 pairs, 28 problems) on MMLU-Pro and 0.58, CI [0.47, 0.73] (n=79, 13 problems) on GSM-Symbolic.
- Consequence 3: knowing in advance that a run will exceed the cap is worth nothing in accuracy (oracle headroom
  -0.5 / -0.1 pts against the agreement cascade). Cost memory saves tokens, not errors.
- Thinking length is not monotone with correctness on MMLU-Pro: runs under 500 tokens are 59.6% right, 2000-3000
  tokens 84.8%. As a confidence signal, thinking length has AUC 0.89 [0.82, 0.93] on GSM-Symbolic but 0.64
  [0.53, 0.74] on MMLU-Pro (`selective.py`).

### 3. Greedy decoding on a batched server is neither repeatable nor best (`extras.py` (a), (b))

MMLU-Pro has two identical greedy no-think requests (T=0, same seed, same server, same time window) for 474 variants.

- Text differs in 72.6% of pairs; the extracted ANSWER differs in 14.8%, CI [11.0, 18.8]. Two T=0.7 samples differ
  in 23.9%, so batching noise alone reproduces about 60% of sampling diversity. First divergence at a median 28% of
  the text.
- The flip is informative: pair agrees (n=404) -> greedy accuracy 71.0%; pair disagrees (n=70) -> 26.4%. As a ranking
  signal it is weak (AUC 0.63 [0.58, 0.68]) because it fires rarely.
- Greedy is worse than T=0.7 without thinking on MMLU-Pro: -2.8 pts, CI [-5.6, -0.2]; +113 tokens, CI [43, 199];
  4.5% of greedy runs hit the 4096-token cap against 0.5% of sampled runs. No difference on GSM-Symbolic
  (+0.5, CI [-0.6, 1.7]).
- Why it matters: a cache or benchmark that treats the T=0 answer as "the" answer stores one draw of a random
  variable; and probes should be sampled, not greedy.

### 4. Errors and effort belong to the template, not to the numbers; the effort decision transfers where the answer cannot (`variance.py`, `signals.py`, `extras.py` (e))

Variance shares (nested ANOVA):

| metric | template/question | numbers | phrasing | seed |
|---|---|---|---|---|
| GSM-Sym thinking tokens (log) | 67.4% | 8.1% | 11.7% | 12.8% |
| GSM-Sym thinking correct | 49.7% | 7.6% | 27.5% | 15.2% |
| GSM-Sym no-think correct | 50.1% | 3.9% | 17.8% | 28.2% |
| MMLU-Pro thinking tokens (log) | 86.8% | - | 2.5% | 10.7% |
| MMLU-Pro thinking correct | 71.7% | - | 5.2% | 23.1% |
| MMLU-Pro no-think correct | 60.8% | - | 5.7% | 33.5% |

- On GSM-Symbolic, rewording changes correctness more than resampling does (27.5% vs 15.2%); changing the numbers
  matters least. On MMLU-Pro phrasing barely matters.
- Label-free history from the OTHER number-instance of a template (did no-think and thinking agree there, were the
  no-think answers unanimous) predicts "no-think is wrong here" with AUC 0.865, CI [0.735, 0.944], and thinking
  length with rho 0.80 (pearson of log tokens 0.83, n=200 instances). Neighbours from other templates carry nothing:
  kNN on bge-m3 across problems AUC 0.44 (GSM-Sym), 0.59 (MMLU-Pro).
- Templates judged safe that way are 79.5% of instances; no-think is 98.1% right there and 61.0% on the rest
  (thinking: 97.5% vs 71.1%).
- Replay "history safe -> one greedy no-think run; else agreement cascade": 92.4% at 677 tokens, against always
  thinking 92.7% at 2092 (accuracy -0.4, CI [-1.2, 0.4]; tokens x0.32, CI [0.25, 0.39]) and against the cascade
  without history 92.6% at 917.

### 5. Cheap votes: shortest no-think sample (MMLU-Pro) and votes across phrasings (GSM-Symbolic) reach thinking accuracy (`extras.py` (c), `checks.py` F3, `phrasing_votes.py`)

- MMLU-Pro, 3 no-think samples, take the first to finish: 70.4%, vs one sample 67.2% (+3.2, CI [1.4, 5.1]) and vs
  majority of 3 67.9% (+2.5, CI [0.2, 4.8]). Equal to one thinking run (70.4%; difference 0.0, CI [-4.4, 4.6]) at
  1243 total tokens (2.6x fewer) and 414 wall tokens (7.8x faster). In right/wrong pairs of the same variant the right
  sample is the shorter one with probability 0.62, CI [0.54, 0.69] (n=209 pairs, 50 problems). Tune half +4.7, test
  half +1.7. Not a truncation effect (variants with all samples finished: 70.8% vs 67.9%). No effect on GSM-Symbolic
  (+0.2, CI [-0.9, 1.4]).
- GSM-Symbolic, majority of 3 no-think answers taken from 3 phrasings: 92.6% vs 90.0% from 3 samples of one phrasing
  (+2.6, CI [0.1, 5.5]); equal to one thinking run (92.1% at 2092 tokens) at 746 tokens plus the cost of two
  paraphrases (not charged). No effect on MMLU-Pro (+0.3, CI [-2.7, 3.4]).
- Both effects are single-task and their intervals start near zero.

### 6. Selective prediction: count how many cheap answers match the thinking answer (`selective.py`)

| no-think answers (of 4) that match the served thinking answer | MMLU-Pro share / accuracy | GSM-Sym share / accuracy |
|---|---|---|
| 0 | 8.1% / 37.9% | 1.8% / 38.2% |
| 1 | 11.2% / 43.3% | 2.6% / 54.4% |
| 2 | 8.6% / 50.7% | 2.9% / 67.0% |
| 3 | 13.3% / 67.7% | 4.6% / 77.7% |
| 4 | 58.7% / 86.6% | 88.0% / 96.7% |

- MMLU-Pro (n=2400 run units, base 72.2%): match count AUC 0.74-0.75 [0.67, 0.82]; second thinking seed agrees
  0.71 at twice the cost; a cross-fitted logistic on one run only (tokens + hedge/"wait"/question-mark rates +
  number of committed letters + "first commit = final") reaches 0.79 [0.73, 0.85], accuracy 89.8% on the most
  confident half. With probes: 0.81, 90.2% at 50% coverage, 81.8% at 80%.
- GSM-Symbolic (n=3000, base 92.7%): thinking tokens alone AUC 0.885 [0.82, 0.93], 99.1% at 50% coverage, 98.4% at
  80%. Template history from the other instance: 0.83 [0.72, 0.91].
- Spending 2 more thinking seeds only on answers with fewer than 2 matches: +1.4 pts for +33% tokens on MMLU-Pro,
  +0.5 for +14% on GSM-Symbolic. Weak.

### 7. Smaller observations

- Inside the trace (`trace.py`): on GSM-Symbolic the run's final answer first appears at a median 46% of the
  reasoning (n=2849 finished runs); the reasoning after that plus the post-thinking restatement is 65% of the output.
  Text written after thinking ends is 14.7% (GSM-Sym) and 10.3% (MMLU-Pro) of output tokens of finished runs.
- MMLU-Pro traces: the first "the answer is X" equals the final answer in 89.5% of runs and is itself 74.5% right
  vs 77.4% for the final answer; 29.9% of wrong or truncated runs committed to gold at some point (n=710).
  GSM-Symbolic: the gold number appears in 81% of truncated traces (n=64) and 49% of wrong finished ones (n=174).
- Agreement signal by category (MMLU-Pro): unanimous cheap answers are 88.8% right in computational categories
  (73 problems) but 73.7% in knowledge categories (47 problems): confident and wrong. Truncation is a computational
  problem: 14.4% vs 1.8%.
- Shortest-job-first on 8 slots with probe length as the predictor cuts mean completion by 18% (GSM-Sym) and 26%
  (MMLU-Pro); the oracle gives 35% / 38%, another seed's length 32% / 35% (`extras.py` (i)).

## (b) Null results

- Rewriting the question: no systematic effect of original vs paraphrase on thinking tokens or accuracy (all CIs
  include 0; e.g. GSM-Sym formal paraphrase +130 tokens, CI [-9, 266]). A per-question cheap phrasing does exist
  (picked on seeds 1-2, measured on seeds 3-5: tokens x0.89, CI [0.85, 0.92] and +2.0 pts, CI [0.2, 3.8] on GSM-Sym;
  x0.955 and +2.7 pts, CI [0.1, 5.6] on MMLU-Pro) but no text feature predicts it (|r| <= 0.21; no rule carries from
  the tune half to the test half). `variance.py`
- Racing thinking seeds: gain is the avoided truncation (see 2). Racing phrasings instead of seeds: +1.2 pts on
  GSM-Sym at first-of-3, nothing on MMLU-Pro; 3x tokens either way. `race.py`
- Confirm-and-exit (cut thinking when its text reaches the probe's answer): GSM-Sym 92.0% at 1245 tokens, MMLU-Pro
  72.4% at 2452; both dominated by the plain agreement cascade (92.6% at 867; 73.5% at 2524). `trace.py`
- Pre-request signals for "thinking is needed": prompt features AUC 0.48-0.57; kNN over other problems 0.48-0.49;
  MMLU-Pro category 0.47; option count 0.43. Only probe disagreement works: AUC 0.90 [0.81, 0.97] on GSM-Sym, 0.72
  [0.64, 0.80] on MMLU-Pro. `signals.py`
- Answer-token logprob, margin and top-5 entropy: AUC 0.52-0.53 for a wrong greedy answer on MMLU-Pro (0.76 on
  GSM-Sym, but the margin is over 10 nats for about 98% of answers there, so it cannot gate anything). `signals.py`
- No signal predicts "thinking hurts" (AUC 0.44-0.61 on MMLU-Pro).
- Early detection of a runaway run from the trace (counts of "wait", "maybe", hedges, question marks, zlib
  repetition) at 1000 / 2000 / 4000 tokens: AUC at most 0.71 and falling; no-think probe length does it before the run
  starts (0.90 on MMLU-Pro). `extras.py` (f)
- Probe-length gate ("do not think if the probe is long"): saves 24% tokens, loses 2.9 pts on MMLU-Pro. `pareto.py`
- Salvage of truncated MMLU-Pro runs by reading the last committed letter: 32.0% vs 26.3% for a no-think sample,
  on 9.5% of runs: about +0.5 pts overall. `extras.py` (g)
- Letter-position bias on MMLU-Pro: none visible. `checks.py`

## (c) Method ideas the data supports

1. Agree, or adjudicate among the cheap answers. Run 2-3 sampled no-think answers in parallel. Unanimous -> serve
   (65% of MMLU-Pro, 90% of GSM-Sym requests). Disagree -> thinking is asked to choose among those candidates only,
   with no cap below 16k. Replayable part (plain thinking on disagreement, shorter sample as fallback):
   MMLU-Pro 73.5% at 2524 tokens, wall 2077, vs one thinking run 70.4% at 3230 (+3.1, CI [0.4, 5.9]; tokens x0.78);
   GSM-Sym 92.6% at 867 vs 92.1% at 2092 (+0.6, CI [-0.4, 1.6]; tokens x0.41). Not replayable: the restricted
   adjudication; ceiling 79.4% / 93.8%, arithmetic estimate 72.4-74.3% on MMLU-Pro if discrimination stays at today's
   level. Main risk: the model follows hints rather than judging them (summary A8), and gold is absent from the
   candidate set in 27.7% of disagreements.
2. Effort cache: reuse the effort decision, not the answer, on near-miss hits. A near-miss (same template, other
   numbers) cannot serve its answer but tells whether no-think is safe, without gold labels. GSM-Sym replay: 92.4%
   at 677 tokens (x0.32 of always thinking, -0.4 pts, CI [-1.2, 0.4]); flagged templates are where both modes fail
   (61% / 71%), so the same flag is an abstain or escalate signal. A wrong hit costs tokens, not a wrong answer.
   Main risk: shown only on synthetic templates; neighbours from different problems carry no signal, so it needs
   traffic with real near-miss structure.
3. Cheap race instead of thinking. Three sampled no-think runs, serve the first to finish: MMLU-Pro 70.4% = one
   thinking run, 2.6x fewer tokens, 7.8x lower wall. With paraphrases as the three voters on GSM-Sym: 92.6% = one
   thinking run at about 0.4x tokens. Main risk: each effect appears on one task only, intervals start near zero,
   test-half gain of the race is +1.7.

Operational points that cost nothing: sample probes at T=0.7 rather than greedy; do not cap disagreeing requests at
8k; stop generation after the answer line (10-15% of tokens); order the queue by probe length.

## (d) GPU data that would settle the open questions

1. Adjudication runs on the 166 MMLU-Pro and 63 GSM-Sym disagreeing variants: thinking with the options pruned to the
   candidates (and a variant that also shows each candidate's working), 3 seeds, cap 16384; plus the same without
   thinking. About 700 thinking calls. Decides idea 1.
2. Re-run the 291 truncated thinking runs with cap 16384. Removes the censoring behind finding 2 and the race results.
3. Greedy repeated 3-5 times on GSM-Symbolic and with one slot (NP=1). Confirms batching as the cause in finding 3.
4. 5-8 no-think samples per variant (T=0.7 and 1.0), also on MATH-500: coverage curve and the first-finisher effect at
   larger k, on the task where thinking helps most.
5. A second model family for findings 1, 2 and 5.
6. A knowledge task with near-miss structure (same stem, changed detail) to test the effort cache beyond templates.
7. Forced conclusion at the cap for long runs (the trace already holds gold in 81% of cut GSM-Sym runs).

## Files

- `common.py` loaders and statistics; `features.py` -> `feats_*.json` trace features; `cats/main.go` ->
  `mmlupro_cats.jsonl` MMLU-Pro categories.
- `variance.py`, `race.py`, `signals.py`, `trace.py`, `pareto.py`, `candidates.py`, `selective.py`, `extras.py`,
  `checks.py`, `phrasing_votes.py`, each with `out_<name>.txt`.
