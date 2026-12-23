# Trace anatomy: what is inside Qwen3-8B thinking traces

Data: `output/votedata/{gsmsym,mmlupro}` (3000 + 2400 thinking runs, 5 seeds per variant, cap 8192),
`output/baseline/Q8_0` (200 questions per task, cap 16384), `output/quantization/*` (100 questions).
All scripts are in this folder, standard library only, run with `python3 -I <script>.py`.
All confidence intervals are 95% bootstrap over PROBLEMS (100 GSM-Symbolic templates, 120 MMLU-Pro questions).

Terms used below
- **commit**: a place where the trace states an answer in words ("the answer is X", "Answer: X", "go with X",
  "which is option X", `\boxed{X}`). Extracted with regular expressions (`extract.py`). Check of the extractor:
  the last commit equals the final answer in 2903/2909 (GSM) and 2113/2135 (MMLU-Pro) finished runs; 99% / 98% of
  finished runs have at least one commit; 44 of 44 randomly printed commits were real commitments (`valid.py`).
- **pure** trace: all commits name one candidate. **mixed**: two or more candidates. **>8192**: hit the cap
  (in votedata this means "longer than 8192 tokens", not a proven loop).
- **tail**: thinking after the first commit.
- **think+retry**: the fair baseline of the repo (a >8192 run is answered again without thinking).

---

## (a) Findings, ranked by surprise x solidity

### 1. "No commit yet" predicts a very long run; n-gram and gzip features did not  (`checkpoint.py`, `ci.py`, `quant.py`)
Among runs still thinking at token t, split by whether the trace has committed to anything so far:

| task | t | P(>8192) if no commit | P(>8192) if >=1 commit | AUC (count of commits so far) |
|---|---|---|---|---|
| MMLU-Pro | 2000 | 35.8% [22.0, 48.7] (n=601) | 1.8% [0.6, 3.5] (n=666) | 0.795 [0.746, 0.837] |
| MMLU-Pro | 3000 | 55.9% [41.0, 69.6] (n=367) | 4.1% [2.0, 6.8] (n=536) | 0.850 [0.813, 0.890] |
| MMLU-Pro | 4000 | 76.1% (n=251) | 9.2% (n=391) | 0.884 [0.840, 0.922] |
| GSM-Sym | 2000 | 16.3% [3.7, 30.3] (n=368) | 1.0% [0.0, 2.4] (n=411) | 0.758 [0.655, 0.821] |
| GSM-Sym | 3000 | 32.6% [10.3, 53.1] (n=181) | 1.9% [0.3, 3.9] (n=266) | 0.807 [0.713, 0.855] |

- "No commit at t=2000" catches 95% (MMLU-Pro) and 94% (GSM) of all >8192 runs.
- Replicates on the 16k-cap baseline (MMLU-Pro, 200 questions): P(reasoning > 8192) is 23% vs 0% at t=2000,
  44% vs 1.9% at t=3000, 63% vs 3.1% at t=4000 (n=56/49, 27/54, 19/32).
- Same state predicts remaining length: median remaining tokens at t=2000 on MMLU-Pro is 3818 with no commit,
  1534 with one commit, 838 with two or more commits to one candidate (`misc.py`).
- Lexical markers are weak on the same test: counts of "wait", "alternatively", "maybe", problem-doubt words
  ("typo", "ambiguous", ...) give AUC 0.45-0.72. "Let me check" points the other way (AUC 0.29-0.35 for a wrong
  result on MMLU-Pro), because checking happens after a commit.
- Limit: this predicts length, not failure. On the 16k baseline the runs with no commit by 4000 still reach 63%
  accuracy (n=19) when allowed to finish, and 11 of 13 runs longer than 8192 finish by 16384 (54% correct).

### 2. After two commits to a single candidate, more thinking has zero or negative value  (`state.py`, `ci.py`, `csc.py`)
"Value of continuing" table: runs alive at t that already committed at least twice, always to the same candidate.

| task | t | n | answer if stopped now | answer if left to run | difference | tokens still to come |
|---|---|---|---|---|---|---|
| MMLU-Pro | 2000 | 267 | 84.3% | 84.6% | -0.4 [-3.6, +2.3] | 1289 |
| MMLU-Pro | 3000 | 224 | 83.0% | 79.0% | +4.0 [+0.9, +7.8] | 1269 |
| MMLU-Pro | 4000 | 170 | 84.7% | 79.4% | +5.3 [+1.4, +10.3] | 1309 |
| GSM-Sym | 2000 | 250 | 85.6% | 84.8% | +0.8 [-1.7, +2.9] | 803 |
| GSM-Sym | 3000 | 153 | 72.5% | 72.5% | 0.0 [-3.6, +3.1] | 930 |
| GSM-Sym | 4000 | 87 | 72.4% | 69.0% | +3.4 [-2.3, +9.0] | 1191 |

(The positive differences at t>=3000 come partly from runs that later exceed 8192 and score 0.)
Policy "stop at the second commit while the trace is pure", no tuned threshold, all runs, vs think+retry:

| data | accuracy change | total tokens saved |
|---|---|---|
| votedata GSM-Sym (3000 runs) | +0.0 pt [-0.3, +0.3] | 14.2% (thinking only 15.7% [13.0, 18.3]) |
| votedata MMLU-Pro (2400 runs) | +0.4 pt [-0.8, +1.6] | 20.4% (thinking only 22.3% [19.1, 25.8]) |
| baseline GSM8K (200) | 98.0 -> 98.0 | 12.5% of thinking |
| baseline MMLU (200) | 79.0 -> 80.0 | 18.8% of thinking |
| baseline MMLU-Pro (200) | 74.5 -> 72.5 (4 questions, inside noise) | 20.6% of thinking |

82% (GSM) and 72% (MMLU-Pro) of runs exit early under this rule.
Stopping at the very FIRST commit is too greedy: on finished runs it costs -0.9 pt [-1.8, -0.2] (GSM) and
-3.1 pt [-5.8, -0.8] (MMLU-Pro), although the first commit already equals the final answer in 97.9% / 89.1% of runs
and the tail is 31.0% [27.5, 34.3] / 46.1% [42.6, 49.5] of thinking tokens (`anat2.py`, `ci.py`).

### 3. One trace shows the answers other seeds will give  (`ens.py`)
- When another seed of the same text ends on a different answer, that answer appears as a commit inside this
  trace in 66.3% [57.1, 73.6] of cases on MMLU-Pro (n=852 ordered pairs; chance about 14%) and 38.4% [23.6, 55.1]
  on GSM (n=198; answers are free numbers).
- Pure trace: another seed disagrees in 7.5% of cases, accuracy 88.2% (n=1437). Mixed trace: 45.8%, accuracy 55.2%
  (n=690). GSM: 2.1% / 95.4% (n=2788) vs 39.3% / 61.5% (n=117).
- As a predictor of "this run is wrong" on MMLU-Pro: number of candidates AUC 0.715 [0.648, 0.776], thinking length
  0.551 [0.441, 0.650] (the summary reports about 0.5 for no-think logprob). On GSM length is better (0.858 vs 0.614).
- Held-out combined model (length + mixed + switches, logistic, split by problem, `certify.py`): instability AUC
  0.897 on GSM (length alone 0.894) and 0.785 on MMLU-Pro (length alone 0.730). Still below the 0.8 bar of Q4 on
  MMLU-Pro.

### 4. The tail works like a vote: it halves disagreement between seeds  (`ens.py`)
Seed pairs of the same text, both finished: disagreement at the first commit vs at the final answer is
17.8% -> 10.4% on MMLU-Pro (difference 7.4 pt [5.0, 9.7], n=4096 pairs) and 3.3% -> 1.7% on GSM
(1.5 pt [0.5, 2.7], n=5725). I expected the opposite (that long deliberation creates disagreement); it does not.

### 5. A >8192 trace usually already contains an answer; reading it out is free  (`corr.py`, `softvote.py`)
- 80% (GSM) and 52% (MMLU-Pro) of >8192 traces contain a commit; the correct answer was committed in 33% of all >8192
  runs on both tasks.
- Taking the most-committed candidate of a >8192 trace: 54.7% correct vs 35.9% for a no-think retry on the same
  runs (MMLU-Pro, n=117); 37.3% vs 24.8% on GSM (n=51). Runs with no commit: no-think gets 16.1% (n=110) / 35.9% (n=13).
- Overall single-run accuracy with this read-out and zero extra tokens: MMLU-Pro +2.7 pt [+1.4, +4.2]
  (70.4 -> 73.1, the same as think+retry at 72.9), GSM +0.6 pt [+0.2, +1.1]. A no-think retry of a >8192 MMLU-Pro
  run costs 1545 extra tokens (these questions also run long without thinking).
- >8192 runs sit in few problems: 64 runs in 11 GSM templates, 227 runs in 24 MMLU-Pro questions, so all CIs on this
  subset are wide (combined read-out + no-think: 36.0% [21.0, 52.8] vs no-think only 26.3% [15.2, 40.2]).

### 6. Oscillation: the first candidate is right far more often than the second, and late switches are a coin flip  (`longwrong.py`, `oscill.py`, `ci.py`)
MMLU-Pro, finished traces with exactly two candidates (n=464, 76 problems):
- first candidate correct 53.4% [43.8, 63.5], second 28.7% [20.7, 37.5], difference 24.8 pt [9.3, 40.1];
- the model returns to the first candidate in 71.1% [64.7, 77.2]; final accuracy 59.7%.
- By order of the switch: switch #1 fixes 28.1% and breaks 45.8% (n=690); #2 fixes 47.9%, breaks 26.4% (n=643);
  #3 27.4 / 41.1; #4 43.4 / 25.8; switches #5 and later: 34.7% fix vs 33.7% break over 3250 switches.
- Tokens after the first switch are 12.9% of all MMLU-Pro thinking tokens (3.3% on GSM).
- On GSM the two candidates are equally often right (41.2% vs 40.2%, n=97): the asymmetry is MMLU-Pro only.
- No free rule beats the model's own final choice in mixed traces: final 55.4%, first candidate 45.8%,
  most-committed 51.9%, greedy no-think 52.8% (n=690, `mixed.py`).

### 7. Wrong answers often had the right one on the table  (`mixed.py`, `ci.py`)
In 39.5% [29.5, 50.9] of wrong finished MMLU-Pro runs (n=479) the gold option was committed at some point of the
trace (GSM: 13.8% [7.7, 26.3], n=174). A perfect chooser among the candidates of mixed traces would score 82.3%
instead of 55.4% (n=690; GSM 81.7% vs 62.6%, n=115). That is up to +7.7 pt overall on MMLU-Pro, but nothing in the
recorded data reaches it (see 6).

### 8. Thinking beats no-think clearly only in pure traces (weak, not replicated)  (`where_helps.py`, `csc.py`)
| state (MMLU-Pro) | share of runs | share of tokens | think | no-think | difference |
|---|---|---|---|---|---|
| pure | 60.2% | 46.2% | 88.2% | 79.8% | +8.4 [+4.4, +12.6] |
| mixed | 28.7% | 29.4% | 55.4% | 53.4% | +2.0 [-5.5, +9.4] |
| >8192 | 9.5% | 24.0% | 2.2% | 26.3% | -24.1 [-36.6, -13.2] |

GSM: pure +2.8 [+1.1, +4.6]; mixed +1.7 [-8.5, +12.9] (n=115).
Honest status: the difference between pure and mixed is not significant (+6.4 pt [-1.5, +14.5]) and the 16k baseline
shows +9.7 pt [-3.2, +22.6] for thinking in mixed traces (n=62). Treat as a hypothesis.

### 9. Lower-precision weights: the extra thinking is mostly tail  (`quant.py`, `quant2.py`; n=100, weak)
MMLU-Pro, Q2_K vs Q8_0 on the same questions: tokens before the first commit +567 [+185, +995], tail +911
[+499, +1406]; switches per trace 8.5 vs 3.5. GSM8K: before -91 [-260, +80], tail +184 [-15, +361].
First-commit accuracy barely moves with precision (MMLU-Pro 75.3% at Q8 vs 71.7% at Q2; GSM8K 94.9% vs 95.9%).
Stopping Q2_K at the first commit gives 71% at 2593 thinking tokens vs 70% at 4797 for the full run.

---

## (b) Null results
- **Doubt words** (wait / hmm / alternatively / maybe / "typo" / "ambiguous"): AUC 0.45-0.72 for >8192, lower for
  wrong answers; spread evenly over the trace (each decile holds 7-12% of them). (`checkpoint.py`, `misc.py`)
- **Divergence point between seeds**: traces share a median of 12 words and then differ; the length of the shared
  opening does not predict different final answers (AUC 0.575 [0.487, 0.650] GSM, 0.528 [0.463, 0.587] MMLU-Pro). (`misc.py`)
- **Restating the question** is small: 9.4% (GSM) and 7.2% (MMLU-Pro) of trace words sit in a 4-gram copied from the
  question. (`misc.py`)
- **Tail length is not seed noise**: Spearman between seeds is 0.64 / 0.71 for tail tokens vs 0.74 / 0.73 for tokens
  before the first commit. (`corr.py`)
- **No-think answer as a paid second opinion** ("stop at the first commit if it equals the no-think answer"):
  the signal is real (the tail changes the answer in 0.4% of agreeing GSM runs vs 25.3% of disagreeing ones;
  5.0% vs 31.2% on MMLU-Pro), but the no-think call costs more than it saves: 10.5% / 8.4% tokens saved vs
  14.2% / 20.4% for the free two-commit rule. (`mixed.py`, `gate.py`)
- **Weighting votes by purity**: -0.2 to +0.2 pt over plain majority at k=2,3,5. All of the "soft vote" gain is the
  read-out of >8192 traces (finding 5). (`softvote.py`)
- **Exit on a repeated number without the word "answer"** (GSM): accuracy drops by 22-53 pt; intermediate values
  repeat too. Explicit commitments are needed. (`recur.py`)
- **Abort when no commit by T and answer without thinking**: T=4000 costs -0.5 pt (GSM) and -1.4 pt (MMLU-Pro) for
  4-9% more tokens saved; runs that commit after 4000 tokens and still finish are 87% (MMLU-Pro) / 68% (GSM) correct. (`sim2.py`, `csc.py`)
- **Abort at the first switch and answer without thinking**: accuracy on those runs equals think+retry
  (MMLU-Pro 52.6% vs 54.4%, difference -1.9 [-9.4, +5.0], n=736), but it adds only 2-5 points of saving on top of the
  two-commit rule. (`oscill.py`, `csc.py`)
- **What separates long-correct from long-wrong** (finished, >=3000 tokens): on GSM nothing does (all AUC < 0.66);
  on MMLU-Pro only the number of candidates (0.750) and disagreement with no-think samples (0.729). (`longwrong.py`)

---

## (c) Method ideas the data supports

### M1. Commit-state control: a regex monitor on the thinking stream (no logits, no extra calls)
Three actions from one observable:
1. exit at the second commit while the trace is pure and emit that answer;
2. when a run hits the cap, read the most-committed candidate out of the trace instead of retrying;
3. use "no commit yet" as the length predictor (scheduling, per-request budgets, cost memory).

Simulated gain: (1) 14.2% / 20.4% of all generated tokens at +0.0 / +0.4 pt (CIs in finding 2); with thresholds
picked on half of the problems and tested on the other half (40 splits, `sim2.py`) the fuller controller saves
18.1% / 30.9% at -0.5 pt (5th-95th percentile over splits -1.5 to +0.1) / -0.7 pt (-3.4 to +1.3) and beats a flat
token cap at equal tokens by +0.9 pt (0.0 to +1.8) / +2.7 pt (+0.8 to +4.3). (2) +2.7 pt on MMLU-Pro and +0.6 pt on GSM over no retry, for zero tokens.
Emitting the answer directly would also drop the answer text, 13.5% (GSM) / 8.0% (MMLU-Pro) of generated tokens.
Main risk: early exit on answer convergence is a known family (probing for answer convergence, confidence-based
exit at "wait" tokens, budget forcing). What is new here is that it needs no probe and no logits, plus the
state-value table and the cap read-out. The regex is English and tuned on one model; MATH-500 and free-form
answers are untested. Savings are moderate.

### M2. Trace-certified voting and caching (for the vote cache)
Use the first trace as its own stability test: pure -> serve and cache it; mixed or >8192 -> buy more votes.
Simulated (`certify.py`): MMLU-Pro keeps 95% of the majority-of-3 gain (72.9 vs 73.0, single run 70.6) with 1.76
calls and 67% of the tokens; a length-based certificate needs 86% of the tokens for the same accuracy.
GSM: 80% of the gain with 1.12 calls and 44% of the tokens.
Main risk: the ceiling is what voting gives at all (+2.3 pt MMLU-Pro, +0.9 pt GSM), so this is a cost cut on a
small gain; purity as a vote weight adds nothing.

### M3. State memory per question class instead of length memory
If an earlier request of the same class produced a mixed or >8192 trace, answer the next one without thinking.
The state persists across phrasings: P(mixed or >8192 | sibling was) = 72.1% vs 17.2% otherwise (MMLU-Pro),
37.9% vs 3.9% (GSM). Simulated (`csc.py`): MMLU-Pro 43.9% of tokens saved at -1.3 pt [-3.5, +0.9]; length memory at
the same saving (sibling > 4000 tokens, 44.5%) costs -2.4 pt [-4.7, -0.3]; paired difference +1.1 pt [-0.8, +3.3],
not significant. With M1 on the remaining requests: 54.8% saved at -0.9 pt [-3.0, +1.3] (MMLU-Pro), 24.5% at
-0.2 pt [-0.6, +0.2] (GSM).
Main risk: it rests on finding 8, which did not replicate on the 16k baseline; the edge over length memory is
inside noise.

---

## (d) GPU runs that would settle the open questions
1. **Live early exit**: really stop at the second commit (close the thinking block, prefill "Answer: X") on both
   votedata sets, 1 seed. Confirms the simulated accuracy and gives real latency. Add MATH-500 and one free-form
   task to test the commit regex outside numbers and letters.
2. **Re-run the >8192 runs with a 16k or 32k cap** (64 GSM + 227 MMLU-Pro): do they finish, and is the finished
   answer better than the read-out at 8192 (54.7% on runs with a commit)? Settles finding 5 and the cap caveat in 2.
3. **Forced commit probe** on no-commit runs: at t=2000 and t=4000 inject "So the answer is" and read one answer.
   Tells whether the no-commit branch can be cut (finishing costs about 3700-5700 more tokens per run).
4. **Two-option forced choice** on mixed traces: ask without thinking, answer only, restricted to the candidates the
   trace committed to. Measures how much of the 55% -> 82% chooser gap (finding 7) is reachable for about 10 tokens.
5. **Think vs no-think on mixed traces with more data** (3 no-think seeds on the 200 baseline questions, or a 16k
   cap on votedata) to settle finding 8 and M3.
6. **A second model family** (any other open reasoning model on llama.cpp), 100 questions per task: do the commit
   phrases, the two-commit rule and the no-commit predictor carry over?
7. **Quantization with 300+ questions** for Q4_K_M and Q2_K: is the extra thinking really tail (finding 9)?

## Script index
`common.py`, `extract.py` (commit extractor), `feats.py` (builds `cache_*.json`), `anat1.py`, `anat2.py` (first
commit, tail), `sim1.py` (simple stop rules), `state.py` (value-of-continuing table), `sim2.py` (held-out
controller), `checkpoint.py` (prefix predictors), `ens.py` (cross-seed), `mixed.py` (mixed traces, no-think
relation), `gate.py` (second-opinion gate), `quant.py`, `quant2.py`, `corr.py` (tail vs seed noise, read-out),
`certify.py`, `softvote.py`, `longwrong.py`, `oscill.py`, `where_helps.py`, `csc.py` (combined control + memory +
baseline replication), `misc.py` (divergence, phases, remaining length), `recur.py`, `ci.py` (headline CIs),
`valid.py`, `peek.py`, `peek2.py`, `ctx.py` (reading raw traces).
