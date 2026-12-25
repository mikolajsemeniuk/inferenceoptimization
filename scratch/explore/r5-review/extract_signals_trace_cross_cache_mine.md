# Extraction of five agent reports (signals, trace, cross, cache, mine)

All five reports and both briefs were read in full. Nothing in the repo was edited or created, no servers were contacted, and no scratch files were written. Section F also includes a grep of each folder's scripts for `output/` and `datasets/` paths, marked "(scripts)".

Conventions:
- `L123` is a line number in that report's `findings.md`.
- **Cause class is my mapping** of the report's own stated reason onto your seven classes. Where a report keeps an idea as a candidate I use "open" and note any later status from `BRIEF.md` / `BRIEF3.md`.
- Dataset codes:
  - VD-G = `output/votedata/gsmsym` (600 variants, 100 templates, 200 number-instances).
  - VD-M = `output/votedata/mmlupro` (480 variants, 120 questions).
  - BL = `output/baseline/Q8_0` (200 questions per task, thinking cap 16384).
- Model is Qwen3-8B Q8_0 unless stated.
- Basis codes:
  - TOK = token counts replayed from recorded runs, no wall-clock.
  - SIM = step-law simulator or cost model.
  - WALL = recorded wall-clock.
  - REPLAY = exact replay of a cache policy on a recorded stream.
  - STAT = a statistic on recorded answers, with no cost claim.

## Cross-report discrepancies

| quantity | value 1 | value 2 | note |
|---|---|---|---|
| Greedy vs T=0.7 no-think, MMLU-Pro accuracy | signals L80: greedy −2.8, CI [−5.6, −0.2] | cross L96: sampled +2.3 [−0.2, +4.9] (n=480) | Same data, different pairing; one interval excludes zero, the other does not |
| Same comparison, tokens | signals L80: greedy +113, CI [43, 199] | cross L96: sampled −114 [−165, −68] | Consistent in sign |
| Accuracy when two T=0 answers differ | signals L78: 26.4% (n=70) | BRIEF.md L34: 23% | Report and brief disagree |
| One thinking run, MMLU-Pro | 70.4% (signals L20, trace L95) | 72.2% "base" (signals L134); 70.6 "single run" (trace L183) | Why they differ is unclear |
| One thinking run, GSM-Sym | 92.1% (signals L20, L120, L188) | 92.7% (signals L108 "always thinking", L138 "base") | Unclear |
| Agreement cascade, GSM-Sym tokens | 92.6% at 867 (signals L167, L188) | 92.6% at 917 (signals L109, "cascade without history") | Possibly different cascade variants; unclear |
| Agreement cascade, MMLU-Pro | 72.9% (signals L39) | 72.7-73.5% at 2524 (L59); 73.5% at 2524 (L167, L187) | Three statements |
| Thinking-length AUC, GSM-Sym | 0.89 [0.82, 0.93] (signals L68) | 0.885 [0.82, 0.93] (signals L138); 0.858 (trace L79); 0.894 held-out (trace L81) | Different scripts |
| Text after thinking, share of tokens | signals L147: 14.7% (GSM) / 10.3% (MMLU-Pro) of output tokens of finished runs | trace L175: 13.5% / 8.0% of generated tokens | Different denominators |
| Step law | cross L19: 35.8 ms + 0.87 ms × active streams + 1.14 ms per 1000 context tokens | BRIEF3 L12: `36.2 + 0.32*k + 0.619*k*C`, mean error 1.1% | BRIEF.md L28 quotes "1.14-1.5 ms"; the BRIEF3 version is a later re-fit |
| Thinking-length stability across seeds | cross L53: Spearman 0.91-0.95 (BL) | BRIEF.md L37 and mine L112: 0.88-0.90 | Cross-paraphrase: 0.68-0.86 (cross) vs 0.76-0.88 (BRIEF.md) |
| kNN over other problems | signals L104: AUC 0.44 (GSM) / 0.59 (MMLU-Pro), "no-think is wrong here" | signals L168: 0.48-0.49, "thinking is needed" | Different targets |
| Rerun noise | cross L83 header: "flips 5-8% of scores" | cross L86: 10-19 of 200 (MATH-500), 10-16 (MMLU-Pro) | That is up to 9.5% |

---

# 1. signals/findings.md

## A. Ideas / candidates

| # | idea | verdict | cause class | decisive number | where |
|---|---|---|---|---|---|
| S1 | Agree-or-adjudicate: 2-3 sampled no-think answers; unanimous → serve; disagree → thinking chooses among those candidates only | survives-as-candidate (restricted adjudication not replayable) | open | Ceiling 79.4% / 93.8%; arithmetic estimate 72.4-74.3% (MMLU-Pro) vs 72.9% plain cascade. Later: BRIEF.md L35 "showing candidates to the model did NOT help", L39 lists "adjudication among cheap candidates" as dead | L33-40, L184-191 |
| S2 | Agreement cascade, replayable part (unanimous → serve, else plain thinking) | survives-as-candidate | open (cross L145 calls the family "self-consistency cascade, a known family") | MMLU-Pro 73.5% at 2524 tokens vs 70.4% at 3230 (+3.1, CI [0.4, 5.9]; tokens ×0.78); GSM-Sym 92.6% at 867 vs 92.1% at 2092 (+0.6, CI [−0.4, 1.6]; ×0.41) | L186-188 |
| S3 | Perfect selector over 4 cheap answers (oracle) | oracle only; no selector found | dead in data | 79.4% at 2259 tokens vs 69.3% best replayable: +10.1 (MMLU-Pro), +1.4 (GSM). Selectors: majority 67.7%, shortest run 69.2%, "thinking answer if in the set" 72.4% | L33-37 |
| S4 | Runner-up letter by logprob as a second candidate | killed | dead in data | Gold in only 22.4% of greedy errors (chance about 11%) | L37 |
| S5 | Deadline, then fall back to no-think (cap 4000 / 2000 / proportional to probe length) | killed ("dominated") | dead in data | Cap 4000: 69.4% at 3174; cap 2000: 66.6% at 2314 (−3.8, CI [−7.9, 0.4]); 4× probe: 67.4% at 2578 | L57-59 |
| S6 | "Shortest thinking run wins" / racing thinking seeds | killed (mostly a cap artefact) | dead in data | First-of-5 75.0% vs majority-of-5 73.3%, but truncation rises 5.4% → 14.4% across ranks. P(right run is shorter) 0.59, CI [0.49, 0.69] (n=302 pairs, 28 problems) MMLU-Pro; 0.58, CI [0.47, 0.73] (n=79, 13 problems) GSM | L60-64, L164 |
| S7 | Cost memory: know in advance a run will exceed the cap | killed for accuracy | dead in data | Oracle headroom −0.5 / −0.1 pts against the agreement cascade | L65-66 |
| S8 | Thinking length as a confidence signal | weak (task-dependent) | dead in data | AUC 0.89 [0.82, 0.93] GSM-Sym, 0.64 [0.53, 0.74] MMLU-Pro | L67-69 |
| S9 | T=0 pair flip as an error signal | weak | dead in data | AUC 0.63 [0.58, 0.68], "fires rarely"; agree (n=404) → 71.0%, disagree (n=70) → 26.4% | L78-79 |
| S10 | Sample probes at T=0.7 instead of greedy | confirmed on MMLU-Pro only | not a paper (operational point) | Greedy −2.8 pts, CI [−5.6, −0.2]; +113 tokens, CI [43, 199]; 4.5% vs 0.5% hit the 4096 cap; GSM +0.5, CI [−0.6, 1.7] | L80-84, L203 |
| S11 | Effort cache: reuse the effort decision from a near miss (same template, other numbers) | survives-as-candidate | open | History AUC 0.865, CI [0.735, 0.944]; replay 92.4% at 677 tokens vs 92.7% at 2092 (−0.4, CI [−1.2, 0.4]; tokens ×0.32, CI [0.25, 0.39]); cascade without history 92.6% at 917. Risk: synthetic templates only | L101-109, L192-197 |
| S12 | kNN on bge-m3 across different problems as an effort predictor | killed | dead in data | AUC 0.44 (GSM-Sym), 0.59 (MMLU-Pro); also 0.48-0.49 (L168) | L103-104 |
| S13 | Cheap race: 3 sampled no-think runs, serve the first to finish | weak (single task) | open | MMLU-Pro 70.4% vs one sample 67.2% (+3.2, CI [1.4, 5.1]) and majority of 3 67.9% (+2.5, CI [0.2, 4.8]); equals one thinking run (0.0, CI [−4.4, 4.6]) at 1243 tokens. Tune half +4.7, test half +1.7. GSM +0.2, CI [−0.9, 1.4] | L113-118, L198-201 |
| S14 | Majority of 3 no-think answers from 3 phrasings | weak (single task) | open | GSM-Sym 92.6% vs 90.0% (+2.6, CI [0.1, 5.5]) at 746 tokens, paraphrase cost not charged; MMLU-Pro +0.3, CI [−2.7, 3.4] | L119-122 |
| S15 | Selective prediction by count of cheap answers matching the thinking answer; buy 2 more thinking seeds when fewer than 2 match | weak (report's word) | dead in data | AUC 0.74-0.75 [0.67, 0.82]; +1.4 pts for +33% tokens (MMLU-Pro), +0.5 for +14% (GSM) | L134-141 |
| S16 | Stop generation after the answer line | proposed, operational | not a paper | Text after thinking is 14.7% (GSM) / 10.3% (MMLU-Pro) of output tokens; "10-15% of tokens" | L147, L204 |
| S17 | Order the queue by probe length (shortest-job-first on 8 slots) | proposed, operational | not a paper | Mean completion −18% (GSM) / −26% (MMLU-Pro); oracle 35% / 38%; another seed's length 32% / 35% | L154-155, L204 |
| S18 | Rewrite the question | killed | inside noise | All CIs include 0, e.g. GSM formal paraphrase +130 tokens, CI [−9, 266] | L159-160 |
| S19 | Pick a per-question cheap phrasing | killed (exists but unpredictable) | dead in data | Tokens ×0.89, CI [0.85, 0.92] and +2.0 pts, CI [0.2, 3.8] GSM; ×0.955 and +2.7 pts, CI [0.1, 5.6] MMLU-Pro; no text feature predicts it (\|r\| ≤ 0.21) | L160-163 |
| S20 | Race phrasings instead of seeds | killed | dead in data | +1.2 pts on GSM at first-of-3, nothing on MMLU-Pro; 3× tokens | L164-165 |
| S21 | Confirm-and-exit (cut thinking when its text reaches the probe's answer) | killed (dominated by the cascade) | dead in data | GSM 92.0% at 1245 tokens, MMLU-Pro 72.4% at 2452 vs cascade 92.6% at 867; 73.5% at 2524 | L166-167 |
| S22 | Pre-request signals for "thinking is needed" | killed | dead in data | Prompt features AUC 0.48-0.57; kNN 0.48-0.49; category 0.47; option count 0.43 | L168-170 |
| S23 | Answer-token logprob / margin / entropy as a gate | killed | dead in data | AUC 0.52-0.53 MMLU-Pro; 0.76 GSM, but margin over 10 nats for about 98% of answers | L171-172 |
| S24 | Predict "thinking hurts" | killed | dead in data | AUC 0.44-0.61 (MMLU-Pro) | L173 |
| S25 | Early runaway detection from trace words and zlib at 1000 / 2000 / 4000 tokens | killed | dead in data | AUC at most 0.71 and falling; no-think probe length gives 0.90 before the run | L174-176 |
| S26 | Probe-length gate ("do not think if the probe is long") | killed | dead in data | Saves 24% tokens, loses 2.9 pts (MMLU-Pro) | L177 |
| S27 | Salvage truncated runs by the last committed letter | weak | dead in data | 32.0% vs 26.3% for a no-think sample on 9.5% of runs: about +0.5 pts overall | L178-179 |
| S28 | Letter-position bias | none visible | dead in data | No number given | L180 |
| S29 | Do not cap disagreeing requests at 8k | proposed, operational | not a paper | Cut runs (9.5% of runs, 24% of tokens) destroy 44% of thinking's gross gain | L55-56, L203-204 |
| S30 | Forced conclusion at the cap for long runs | proposed GPU test | open | Gold number appears in 81% of cut GSM-Sym traces (n=64) | L150, L217 |

## B. Measured facts

Defaults: Qwen3-8B Q8_0; thinking = 5 seeds with cap 8192; no-think = 3 samples at T=0.7 plus 1-2 greedy runs. All CIs are 95% bootstrap over problems. One recorded dataset, no GPU replication. Basis is TOK throughout: costs are generated tokens, and "wall" is the token count of the stream waited for, with all streams assumed to decode at the same rate (L6-8). Global caveat (L10): thinking runs were cut at 8192 and a cut run scores 0.

| fact | n | interval | data / mode | replication | caveats | line |
|---|---|---|---|---|---|---|
| Gold in set, 1 thinking run: 70.4% at 3230 tokens (MMLU-Pro), 92.1% at 2092 (GSM) | 480 / 600 variants | none | VD-M, VD-G think | single dataset | cap 8192 | L20 |
| 3 thinking seeds: 77.8% at 9690 tokens, wall 3755; GSM 93.6% at 6277 | same | none | think | same | | L21 |
| 3 no-think samples: 78.8% at 1609, wall 676; GSM 93.5% at 745 | same | none | no-think T=0.7 | same | | L22 |
| Greedy + 3 no-think: 79.4% at 2259, wall 811; GSM 93.8% at 1010 | same | none | no-think | same | | L23 |
| 4 no-think vs 1 thinking run: +9.0 pts (MMLU-Pro); +1.8 (GSM) | 480 var / 120 prob; 600 / 100 | [4.6, 13.9]; [0.2, 3.6] | both modes | same on both halves (79.2 / 79.6 vs 68.3 / 72.5) | coverage, not accuracy of a served answer | L25-26 |
| 4 no-think cover as much as 3 thinking seeds: +1.5, 4.3× fewer tokens | 480 | [−2.2, 5.9] | VD-M | single | | L27 |
| Cheap answers disagree on 166 variants (34.6%); gold in set 72.3% vs 25.9% random; one thinking run 49.0%, majority 38.6% | 166 | none | VD-M | single | | L28-30 |
| Thinking where gold is on the table: right 63.2%, wrong candidate 16.2%, truncated 15.0%, outside set 5.7% | 120 variants × 5 seeds = 600 runs | none | VD-M think | single | | L31-32 |
| Oracle selector 79.4% at 2259 vs 69.3% best replayable: +10.1 (MMLU-Pro), +1.4 (GSM) | 480 / 600 | none | | single | oracle | L33-35 |
| Thinking answers right 79.6% of the time when it answers inside a set that holds gold | unclear | none | VD-M | | basis of the 72.4-74.3% bound | L38-39 |
| Thinking gain over no-think by run length, MMLU-Pro: 0-2000 +3.2; 2000-4000 +7.0; 4000-8190 +11.2; cut −26.3 | 987 / 681 / 505 / 227 runs | [0.2, 6.8]; [1.6, 12.5]; [0.8, 22.9]; [−40.6, −15.0] | VD-M | single | cut runs score 0 | L48-51 |
| Same, GSM-Sym: +1.0; +4.6; +10.9; cut −27.1 | 2007 / 664 / 265 / 64 runs | [0.2, 2.0]; [0.9, 8.4]; [1.8, 19.7]; [−63.1, −7.8] | VD-G | single | | L48-51 |
| 16k baseline: MATH-500 runs of 8192-16380 tokens 82% vs 36% without thinking; 4000-8192: 93% vs 77% | n=22; n=60 | none | BL MATH-500 | replicates the direction on a second dataset | small n | L53-54 |
| 16k baseline: MMLU-Pro 4000-8192: 79% vs 47%; 8192-16380: 62% vs 46% | n=47; n=13 | none | BL MMLU-Pro | same | small n | L54 |
| Runs over 3000 tokens (33% of runs) carry 61% of thinking's gross gain; cut runs (9.5% of runs, 24% of tokens) destroy 44% | 2400 runs | none | VD-M | single | | L55-56 |
| "2 no-think samples agree, else think": 72.7-73.5% at 2524 | 480 | none | VD-M | single | | L59 |
| Accuracy falls with length rank 75.0 → 66.2; among finished runs rank 1 about 79%, rank 5 about 77% | 480 × 5 | none | VD-M think | single | cap artefact | L61-62 |
| Runs under 500 thinking tokens 59.6% right; 2000-3000 tokens 84.8% | unclear | none | VD-M | single | | L67-68 |
| Two identical greedy requests: text differs 72.6%; answer differs 14.8% | 474 variants | [11.0, 18.8] | VD-M greedy no-think | single; batching as cause not confirmed (L212) | one server, one time window | L73-75 |
| Two T=0.7 samples differ 23.9%; batching noise is about 60% of sampling diversity; first divergence at median 28% of text | 474 | none | VD-M | single | | L75-77 |
| Pair agrees → 71.0%; disagrees → 26.4% | 404 / 70 | none | VD-M | single | | L78 |
| Variance share of thinking tokens (log): GSM template 67.4%, numbers 8.1%, phrasing 11.7%, seed 12.8%; MMLU-Pro question 86.8%, phrasing 2.5%, seed 10.7% | 3000 / 2400 runs | none | think | single | nested ANOVA | L92, L95 |
| Variance share of thinking correct: GSM 49.7 / 7.6 / 27.5 / 15.2%; MMLU-Pro 71.7 / – / 5.2 / 23.1% | same | none | think | single | | L93, L96 |
| Variance share of no-think correct: GSM 50.1 / 3.9 / 17.8 / 28.2%; MMLU-Pro 60.8 / – / 5.7 / 33.5% | | none | no-think | single | | L94, L97 |
| History from the other number-instance predicts "no-think is wrong": AUC 0.865; predicts thinking length rho 0.80 (pearson of log tokens 0.83) | 200 instances | [0.735, 0.944] | VD-G | single | synthetic templates | L101-103 |
| Templates judged safe = 79.5% of instances; no-think 98.1% right there vs 61.0% elsewhere; thinking 97.5% vs 71.1% | 200 instances | none | VD-G | single | | L105-106 |
| First-finisher of 3 no-think: wall 414 tokens (7.8× faster), 1243 total tokens (2.6× fewer); P(right sample is shorter) 0.62 | 209 pairs, 50 problems | [0.54, 0.69] | VD-M no-think | tune half +4.7, test half +1.7 | not a truncation effect (70.8% vs 67.9% with all finished) | L113-118 |
| Match-count table, MMLU-Pro: 0 → 8.1% / 37.9%; 1 → 11.2% / 43.3%; 2 → 8.6% / 50.7%; 3 → 13.3% / 67.7%; 4 → 58.7% / 86.6% | 2400 run units | none | VD-M | single | | L128-132 |
| Match-count table, GSM: 0 → 1.8% / 38.2%; 1 → 2.6% / 54.4%; 2 → 2.9% / 67.0%; 3 → 4.6% / 77.7%; 4 → 88.0% / 96.7% | 3000 | none | VD-G | single | | L128-132 |
| Cross-fitted one-run logistic AUC 0.79, 89.8% on the most confident half; with probes 0.81, 90.2% at 50% coverage, 81.8% at 80% | 2400, base 72.2% | [0.73, 0.85] | VD-M | cross-fitted | "probes" presumably no-think probes; unclear | L134-137 |
| Second thinking seed agrees: AUC 0.71 at twice the cost | 2400 | none | VD-M | | | L135 |
| GSM: thinking tokens alone AUC 0.885, 99.1% at 50% coverage, 98.4% at 80%; template history 0.83 | 3000, base 92.7% | [0.82, 0.93]; [0.72, 0.91] | VD-G | single | | L138-139 |
| Final answer first appears at median 46% of the reasoning; later reasoning plus restatement = 65% of output | 2849 finished runs | none | VD-G think | single | | L145-146 |
| First "the answer is X" equals the final answer in 89.5% of runs; 74.5% right vs 77.4% for the final; 29.9% of wrong or truncated runs committed to gold | n=710 (wrong or truncated) | none | VD-M think | single | | L148-149 |
| Gold number appears in 81% of truncated traces and 49% of wrong finished ones | 64; 174 | none | VD-G | single | | L150 |
| Unanimous cheap answers 88.8% right in computational categories (73 problems) vs 73.7% in knowledge (47); truncation 14.4% vs 1.8% | 120 problems | none | VD-M | single | | L151-153 |
| Probe disagreement predicts "thinking is needed": AUC 0.90 GSM, 0.72 MMLU-Pro | | [0.81, 0.97]; [0.64, 0.80] | no-think probes | single | | L169-170 |
| No-think probe length predicts a runaway before the run: AUC 0.90 | | none | VD-M | single | | L176 |
| Cascade serves unanimous answers on 65% of MMLU-Pro and 90% of GSM requests; gold absent from the candidate set in 27.7% of disagreements; wall 2077 | 480 / 600 | none | | single | | L185-191 |

## C. Strong signals

| signal → target | number | n | used in a tested rule? |
|---|---|---|---|
| Other-instance template history → "no-think is wrong here" | AUC 0.865 [0.735, 0.944] | 200 instances | **Used** (effort cache replay): 92.4% at 677 tokens, −0.4 [−1.2, 0.4], tokens ×0.32. GSM-Sym only |
| Other-instance history → thinking length | rho 0.80, pearson 0.83 | 200 | **Unused** as a policy; the oracle "knows the cap is exceeded" is worth −0.5 / −0.1 pts |
| Template history → thinking answer correct | AUC 0.83 [0.72, 0.91] | 3000 | **Unused** |
| No-think probe disagreement → thinking needed | AUC 0.90 [0.81, 0.97] GSM; 0.72 [0.64, 0.80] MMLU-Pro | | **Used** (agreement cascade): MMLU-Pro +3.1 [0.4, 5.9] at ×0.78 tokens; GSM +0.6 [−0.4, 1.6] at ×0.41 |
| No-think probe length → run will truncate | AUC 0.90 (MMLU-Pro) | | **Used** three ways: probe-length gate (−2.9 pts for −24% tokens, killed); cap proportional to probe (67.4% at 2578, dominated); shortest-job-first ordering (−18% / −26% mean completion, token-time simulation) |
| Thinking tokens → correct (GSM) | AUC 0.89 / 0.885 [0.82, 0.93] | 3000 | **Unused** in a cost policy; only coverage numbers (99.1% at 50%) |
| One-run logistic (tokens, hedges, commits) → correct (MMLU-Pro) | AUC 0.79 [0.73, 0.85]; 0.81 with probes | 2400 | **Unused** |
| Match count of cheap answers → correct (MMLU-Pro) | AUC 0.74-0.75 [0.67, 0.82] | 2400 | **Used**: 2 more thinking seeds when fewer than 2 match: +1.4 pts for +33% tokens. Weak |
| Answer-token logprob → wrong (GSM) | AUC 0.76 | | **Unused**; cannot gate, margin over 10 nats for about 98% |
| T=0 pair disagreement → wrong | 71.0% vs 26.4%; AUC only 0.63 | 404 / 70 | **Unused** |
| Question explains thinking length | 86.8% (MMLU-Pro) / 67.4% (GSM) of log-token variance | | **Unused** directly |

Effects with intervals clear of zero and no tested policy:
- 4 cheap answers hold gold more often than one thinking run: +9.0 [4.6, 13.9] and +1.8 [0.2, 3.6].
- Thinking gain in every length band (table above); cut runs −26.3 / −27.1.
- T=0 answers differ in 14.8% [11.0, 18.8] of pairs.
- Per-question cheap phrasing: ×0.89 [0.85, 0.92], +2.0 [0.2, 3.8], +2.7 [0.1, 5.6]; no predictor exists.

Effects with intervals clear of zero that were tested: first-finisher +3.2 [1.4, 5.1] and phrasing votes +2.6 [0.1, 5.5]. Both are single-task.

## D. Prior work named

None. No paper titles or arXiv ids appear. The only internal reference is "summary A8" (L190: the model follows hints rather than judging them).

## E. Self-corrections and caveats

- L10: votedata thinking runs were cut at 8192 and a cut run scores 0; this touches several results.
- L60-64: the "shortest thinking run wins" effect is mostly the cap. Within a variant, right and wrong finished runs do not differ reliably in length. This overturns the earlier racing conclusion.
- L65-66: knowing a run will exceed the cap is worth nothing in accuracy: "Cost memory saves tokens, not errors."
- L7-8: recorded latency is not used. It measures server load, and 89-92% of its variance sits at the problem level only because variants of one problem ran together.
- L36-40: "Honest limit: no recorded signal selects well." The +10.1 oracle headroom is not reachable with recorded signals.
- L122, L200-201: the race and phrasing-vote effects are single-task, intervals start near zero, test-half gain is +1.7.
- After the report: BRIEF.md L35 and L39 record that showing candidates to the model did not help and that adjudication is dead, which closes idea S1.

## F. Data files read

- As named in the report: `output/votedata/{gsmsym,mmlupro}` and `output/baseline/Q8_0` (L3-4).
- (scripts) `common.py` opens `output/votedata/<task>/variants.jsonl`, `runs.jsonl` and `embeddings.jsonl`; `extras.py` opens `output/baseline/Q8_0/{think,nothink}/<task>.jsonl`.
- No script in the folder reads `output/explore/trajectory/`.
- Derived local files: `feats_*.json`, `mmlupro_cats.jsonl`.

---

# 2. trace/findings.md

## A. Ideas / candidates

| # | idea | verdict | cause class | decisive number | where |
|---|---|---|---|---|---|
| T1 | "No commit yet at token t" predicts a >8192 run | confirmed as a length predictor, not a failure predictor | confirmed | AUC 0.795 [0.746, 0.837] at t=2000, 0.850 [0.813, 0.890] at 3000, 0.884 [0.840, 0.922] at 4000 (MMLU-Pro); GSM 0.758 [0.655, 0.821], 0.807 [0.713, 0.855]. Replicates on the 16k baseline | L22-42 |
| T2 | M1(1): stop at the second commit while the trace is pure | survives-as-candidate (simulation only) | open (report flags a known family: answer-convergence probing, exit at "wait" tokens, budget forcing; no ids) | GSM +0.0 pt [−0.3, +0.3], 14.2% tokens saved (3000 runs); MMLU-Pro +0.4 pt [−0.8, +1.6], 20.4% saved (2400 runs). 16k baseline: GSM8K 98.0 → 98.0, MMLU 79.0 → 80.0, MMLU-Pro 74.5 → 72.5 | L57-67, L165-179 |
| T3 | Stop at the very first commit | killed ("too greedy") | dead in data | −0.9 pt [−1.8, −0.2] (GSM), −3.1 pt [−5.8, −0.8] (MMLU-Pro) on finished runs | L68-70 |
| T4 | M1(2): at the cap, read out the most-committed candidate instead of retrying | survives-as-candidate | open | 54.7% vs 35.9% for a no-think retry (MMLU-Pro, n=117); 37.3% vs 24.8% (GSM, n=51). Overall +2.7 pt [+1.4, +4.2] (70.4 → 73.1, same as think+retry 72.9); GSM +0.6 pt [+0.2, +1.1]; a retry costs 1545 tokens | L89-98 |
| T5 | M1(3): "no commit yet" for scheduling, per-request budgets, cost memory | proposed, untested | open | No policy number | L169 |
| T6 | Held-out "fuller controller" (thresholds picked on half the problems, 40 splits) | survives-as-candidate | open | Saves 18.1% / 30.9% at −0.5 pt (−1.5 to +0.1) / −0.7 pt (−3.4 to +1.3); beats a flat cap at equal tokens by +0.9 pt (0.0 to +1.8) / +2.7 pt (+0.8 to +4.3) | L171-174 |
| T7 | M2: trace-certified voting and caching (pure → serve, else buy votes) | weak ("a cost cut on a small gain") | not a paper | MMLU-Pro keeps 95% of the majority-of-3 gain (72.9 vs 73.0, single run 70.6) with 1.76 calls and 67% of tokens; a length certificate needs 86%. GSM: 80% of the gain, 1.12 calls, 44% of tokens. Ceiling +2.3 / +0.9 pt | L181-187 |
| T8 | M3: state memory per question class (sibling mixed or >8192 → no thinking) | weak | inside noise | MMLU-Pro 43.9% tokens saved at −1.3 pt [−3.5, +0.9]; length memory at 44.5% costs −2.4 pt [−4.7, −0.3]; paired difference +1.1 pt [−0.8, +3.3]. With M1: 54.8% saved at −0.9 pt [−3.0, +1.3]; GSM 24.5% at −0.2 pt [−0.6, +0.2] | L189-197 |
| T9 | Finding 8: thinking beats no-think only in pure traces | hypothesis, not replicated | inside noise | Pure +8.4 [+4.4, +12.6]; mixed +2.0 [−5.5, +9.4]; pure-minus-mixed +6.4 pt [−1.5, +14.5]. 16k baseline shows +9.7 pt [−3.2, +22.6] for mixed (n=62) | L117-126 |
| T10 | Purity / candidate count as an error predictor | weak | dead in data | Candidate count AUC 0.715 [0.648, 0.776] (MMLU-Pro); held-out combined model 0.785 (MMLU-Pro), 0.897 (GSM); "still below the 0.8 bar of Q4" | L78-82 |
| T11 | Doubt words as predictors | killed | dead in data | AUC 0.45-0.72 for >8192; "let me check" 0.29-0.35 | L38-40, L137-138 |
| T12 | Divergence point between seeds predicts different answers | killed | dead in data | AUC 0.575 [0.487, 0.650] GSM, 0.528 [0.463, 0.587] MMLU-Pro | L139-140 |
| T13 | Cut question restating | killed (too small) | dead in data | 9.4% (GSM) / 7.2% (MMLU-Pro) of trace words | L141-142 |
| T14 | "Tail length is seed noise" | killed | dead in data | Spearman between seeds 0.64 / 0.71 for the tail vs 0.74 / 0.73 before the first commit | L143-144 |
| T15 | No-think answer as a paid second opinion | killed (costs more than it saves) | dead in data | 10.5% / 8.4% tokens saved vs 14.2% / 20.4% for the free two-commit rule | L145-148 |
| T16 | Weight votes by purity | killed | inside noise | −0.2 to +0.2 pt over plain majority at k=2, 3, 5 | L149-150 |
| T17 | Exit on a repeated number without the word "answer" (GSM) | killed | dead in data | Accuracy drops 22-53 pt | L151-152 |
| T18 | Abort when no commit by T, answer without thinking | killed | dead in data | T=4000: −0.5 pt (GSM), −1.4 pt (MMLU-Pro) for 4-9% more tokens saved; late committers are 87% / 68% correct | L153-154 |
| T19 | Abort at the first switch, answer without thinking | killed (small extra saving) | dead in data | 52.6% vs 54.4%, −1.9 [−9.4, +5.0], n=736; only 2-5 points more saving | L155-157 |
| T20 | Separate long-correct from long-wrong runs | killed | dead in data | GSM all AUC < 0.66; MMLU-Pro candidate count 0.750, disagreement with no-think 0.729 | L158-159 |
| T21 | A free rule that beats the model's own final choice in mixed traces | killed | dead in data | Final 55.4%, first candidate 45.8%, most-committed 51.9%, greedy no-think 52.8% (n=690) | L108-109 |
| T22 | Perfect chooser among candidates of mixed traces (oracle) | oracle only | dead in data | 82.3% vs 55.4% (n=690; GSM 81.7% vs 62.6%, n=115): up to +7.7 pt overall, unreached | L113-115 |
| T23 | Emit the answer directly, dropping the answer text | proposed | not a paper | 13.5% (GSM) / 8.0% (MMLU-Pro) of generated tokens | L175 |
| T24 | Stop Q2_K at the first commit | weak (n=100) | open | 71% at 2593 thinking tokens vs 70% at 4797 | L128-132 |
| T25 | Forced commit probe on no-commit runs at t=2000 / 4000 | proposed GPU test | open | Finishing costs about 3700-5700 more tokens per run | L207-208 |
| T26 | Two-option forced choice on mixed traces | proposed GPU test | open | Targets the 55% → 82% gap for about 10 tokens | L209-210 |

## B. Measured facts

Defaults: votedata, 3000 (GSM) + 2400 (MMLU-Pro) thinking runs, 5 seeds, cap 8192; BL = 16k baseline. CIs are 95% bootstrap over problems. Basis is TOK / STAT throughout: every policy is simulated on recorded traces with a regex commit extractor, nothing was run live (L202), and no wall-clock is used.

| fact | n | interval | data | replication | caveats | line |
|---|---|---|---|---|---|---|
| Extractor check: last commit equals the final answer in 2903/2909 (GSM), 2113/2135 (MMLU-Pro) finished runs; 99% / 98% have a commit; 44 of 44 sampled commits real | as stated | none | VD | | English regex, one model | L11-12 |
| P(>8192) at t=2000, MMLU-Pro: 35.8% with no commit vs 1.8% with a commit | 601 / 666 | [22.0, 48.7] / [0.6, 3.5] | VD-M | replicated on BL | | L27 |
| Same at t=3000: 55.9% vs 4.1% | 367 / 536 | [41.0, 69.6] / [2.0, 6.8] | VD-M | | | L28 |
| Same at t=4000: 76.1% vs 9.2% | 251 / 391 | none | VD-M | | | L29 |
| GSM t=2000: 16.3% vs 1.0%; t=3000: 32.6% vs 1.9% | 368 / 411; 181 / 266 | [3.7, 30.3] / [0.0, 2.4]; [10.3, 53.1] / [0.3, 3.9] | VD-G | | | L30-31 |
| "No commit at t=2000" catches 95% (MMLU-Pro) and 94% (GSM) of all >8192 runs | | none | VD | | | L33 |
| BL replication: P(reasoning > 8192) 23% vs 0% at t=2000, 44% vs 1.9% at 3000, 63% vs 3.1% at 4000 | 56/49, 27/54, 19/32 | none | BL MMLU-Pro | second dataset | small n | L34-35 |
| Median remaining tokens at t=2000: 3818 with no commit, 1534 with one, 838 with two or more to one candidate | | none | VD-M | | | L36-37 |
| On BL, runs with no commit by 4000 still reach 63% accuracy; 11 of 13 runs longer than 8192 finish by 16384 (54% correct) | 19; 13 | none | BL | | "predicts length, not failure" | L41-42 |
| Value of continuing after two commits to one candidate, MMLU-Pro: t=2000 −0.4 (84.3 vs 84.6; 1289 tokens to come); t=3000 +4.0; t=4000 +5.3 | 267 / 224 / 170 | [−3.6, +2.3]; [+0.9, +7.8]; [+1.4, +10.3] | VD-M | | positives at t≥3000 partly from runs that later exceed 8192 and score 0 (L56) | L49-51 |
| Same, GSM: +0.8; 0.0; +3.4 | 250 / 153 / 87 | [−1.7, +2.9]; [−3.6, +3.1]; [−2.3, +9.0] | VD-G | | same | L52-54 |
| Two-commit rule saves thinking tokens: 15.7% [13.0, 18.3] GSM; 22.3% [19.1, 25.8] MMLU-Pro; 82% / 72% of runs exit early | 3000 / 2400 | as given | VD | BL: 12.5% / 18.8% / 20.6% of thinking | vs think+retry | L61-67 |
| First commit equals the final answer in 97.9% / 89.1% of runs; tail = 31.0% [27.5, 34.3] / 46.1% [42.6, 49.5] of thinking tokens | finished runs | as given | VD | | | L69-70 |
| Another seed's differing answer appears as a commit in this trace: 66.3% (MMLU-Pro, chance about 14%); 38.4% (GSM) | 852 / 198 ordered pairs | [57.1, 73.6]; [23.6, 55.1] | VD | | | L73-75 |
| Pure trace: another seed disagrees 7.5%, accuracy 88.2%; mixed: 45.8%, 55.2% | 1437 / 690 | none | VD-M | | | L76 |
| GSM: pure 2.1% / 95.4%; mixed 39.3% / 61.5% | 2788 / 117 | none | VD-G | | | L77 |
| "This run is wrong" AUC: candidate count 0.715; thinking length 0.551 (MMLU-Pro); GSM length 0.858 vs 0.614 | | [0.648, 0.776]; [0.441, 0.650] | VD | | | L78-79 |
| Held-out combined model: AUC 0.897 GSM (length alone 0.894); 0.785 MMLU-Pro (length alone 0.730) | | none | VD | held-out, split by problem | | L80-82 |
| Seed-pair disagreement, first commit → final: 17.8% → 10.4% (MMLU-Pro); 3.3% → 1.7% (GSM) | 4096 / 5725 pairs | diff 7.4 pt [5.0, 9.7]; 1.5 pt [0.5, 2.7] | VD | | | L85-87 |
| 80% (GSM) / 52% (MMLU-Pro) of >8192 traces contain a commit; gold was committed in 33% on both | 64 / 227 runs | none | VD | | | L90-91 |
| No-commit >8192 runs: no-think gets 16.1% (n=110) / 35.9% (n=13) | | none | VD | | | L93 |
| >8192 runs sit in 11 GSM templates (64 runs) and 24 MMLU-Pro questions (227 runs); combined read-out + no-think 36.0% vs no-think only 26.3% | | [21.0, 52.8] vs [15.2, 40.2] | VD | | wide CIs | L97-98 |
| Two-candidate finished traces: first candidate correct 53.4%, second 28.7%, difference 24.8 pt; returns to first 71.1%; final accuracy 59.7% | 464, 76 problems | [43.8, 63.5]; [20.7, 37.5]; [9.3, 40.1]; [64.7, 77.2] | VD-M | | MMLU-Pro only; GSM 41.2% vs 40.2% (n=97) | L101-107 |
| Switch #1 fixes 28.1%, breaks 45.8% (n=690); #2 47.9 / 26.4 (n=643); #3 27.4 / 41.1; #4 43.4 / 25.8; #5+ 34.7% vs 33.7% over 3250 switches | as given | none | VD-M | | | L104-105 |
| Tokens after the first switch = 12.9% of MMLU-Pro thinking tokens (3.3% GSM) | | none | VD | | | L106 |
| Gold was committed at some point in 39.5% of wrong finished MMLU-Pro runs; GSM 13.8% | 479; 174 | [29.5, 50.9]; [7.7, 26.3] | VD | | | L112-113 |
| State shares, MMLU-Pro: pure 60.2% of runs / 46.2% of tokens; mixed 28.7% / 29.4%; >8192 9.5% / 24.0%; think vs no-think on >8192: 2.2% vs 26.3% (−24.1) | 2400 | [−36.6, −13.2] | VD-M | | | L118-122 |
| GSM: pure +2.8, mixed +1.7 | mixed n=115 | [+1.1, +4.6]; [−8.5, +12.9] | VD-G | | | L124 |
| Q2_K vs Q8_0, MMLU-Pro: tokens before first commit +567, tail +911; switches per trace 8.5 vs 3.5 | 100 | [+185, +995]; [+499, +1406] | `output/quantization` | single, weak | n=100 | L128-130 |
| GSM8K Q2 vs Q8: before −91, tail +184; first-commit accuracy MMLU-Pro 75.3% (Q8) vs 71.7% (Q2), GSM8K 94.9% vs 95.9% | 100 | [−260, +80]; [−15, +361] | quantization | | | L130-131 |
| Tail changes the answer in 0.4% of GSM runs where no-think agrees with the first commit vs 25.3% where it disagrees; MMLU-Pro 5.0% vs 31.2% | | none | VD | | | L146-147 |
| Sibling state persists across phrasings: P(mixed or >8192 \| sibling was) 72.1% vs 17.2% (MMLU-Pro); 37.9% vs 3.9% (GSM) | | none | VD | | | L191-192 |

## C. Strong signals

| signal → target | number | n | used in a tested rule? |
|---|---|---|---|
| Commit count so far → run exceeds 8192 | AUC 0.795 / 0.850 / 0.884 (MMLU-Pro); 0.758 / 0.807 (GSM) | 601-666 etc. | **Used** in "abort when no commit by T": −0.5 / −1.4 pt for 4-9% more saving, killed. **Unused** for scheduling and budgets. Whether the held-out controller uses it is unclear |
| Two commits to one candidate → continuing has no value | −0.4 [−3.6, +2.3] at t=2000 | 267 | **Used** (two-commit rule): 14.2% / 20.4% of tokens at +0.0 / +0.4 pt, simulated |
| Commit state → remaining length | 3818 / 1534 / 838 median tokens | | **Unused** |
| Length + mixed + switches → instability | AUC 0.897 GSM; 0.785 MMLU-Pro (held-out) | | **Used** (trace-certified voting): 72.9 vs 73.0 with 1.76 calls and 67% of tokens |
| Thinking length → wrong (GSM) | AUC 0.858 | | **Used** only as the length-based certificate baseline (needs 86% of tokens on MMLU-Pro) |
| No-think agrees with first commit → tail will not change the answer | 0.4% vs 25.3% (GSM); 5.0% vs 31.2% (MMLU-Pro) | | **Used** (second-opinion gate): saves less than the free rule, killed |
| Sibling state → this request's state | 72.1% vs 17.2% | | **Used** (state memory): −1.3 pt at 43.9% saved; edge over length memory not significant |
| Candidate count → long-wrong run (MMLU-Pro, ≥3000 tokens) | AUC 0.750 | | **Unused** |
| Seed-to-seed stability of tokens before first commit | Spearman 0.74 / 0.73; tail 0.64 / 0.71 | | **Unused** |
| First vs second candidate correct (MMLU-Pro) | 53.4% vs 28.7%, diff 24.8 pt [9.3, 40.1] | 464 | **Used**: "first candidate" rule scores 45.8% vs 55.4% for the model's final choice; fails |
| Tail halves seed disagreement | 7.4 pt [5.0, 9.7] | 4096 pairs | **Unused**; explains why first-commit exit loses |
| Cap read-out vs no retry | +2.7 pt [+1.4, +4.2] | | **Used**: equals think+retry (73.1 vs 72.9) at zero extra tokens |

## D. Prior work named

No titles or arXiv ids. L176-177 names families only: "probing for answer convergence, confidence-based exit at 'wait' tokens, budget forcing". None is marked read, abstract or snippet. For reference, BRIEF.md L27 names Dynasor-CoT, answer convergence and DEER as the known early-exit family.

## E. Self-corrections and caveats

- L13-14: ">8192" in votedata means "longer than 8192 tokens", not a proven loop.
- L41-42: no-commit runs are long, not wrong. On the 16k baseline they reach 63% (n=19) and 11 of 13 runs over 8192 finish by 16384 at 54%. This undercuts any "abort long runs" reading of finding 1 and the 8192-cap conclusions.
- L56: the positive "stop now" differences at t≥3000 partly come from runs that later hit the cap and score 0.
- L65: on the 16k baseline the two-commit rule moves MMLU-Pro 74.5 → 72.5 ("4 questions, inside noise"), against +0.4 on capped votedata.
- L87: the author expected long deliberation to create disagreement; it halves it.
- L125-126, L196-197: finding 8 did not replicate on the 16k baseline, and M3 rests on it.
- L149-150: all of the "soft vote" gain is the read-out of >8192 traces.
- L176-179: the regex is English and tuned on one model; MATH-500 and free-form answers are untested.
- L81-82: the combined model is still below the 0.8 bar on MMLU-Pro.

## F. Data files read

- As named in the report: `output/votedata/{gsmsym,mmlupro}`, `output/baseline/Q8_0`, `output/quantization/*` (L3-4).
- (scripts) `output/votedata/{task}/runs.jsonl`, `variants.jsonl`; `output/baseline/Q8_0/think/{task}.jsonl`, `output/baseline/Q8_0/nothink/{task}.jsonl`; `output/quantization/{q}/think/{task}.jsonl` (including `Q2_K`).
- Derived local files: `cache_*.json`.

---

# 3. cross/findings.md

## A. Ideas / candidates

| # | idea | verdict | cause class | decisive number | where |
|---|---|---|---|---|---|
| X1 | Step cost law: weights once plus every active slot's context | confirmed | confirmed (BRIEF.md L28: "known (roofline)") | 35.8 ms [35.0, 37.3] + 0.87 ms [0.59, 1.06] × active streams + 1.14 ms [1.01, 1.29] per 1000 context tokens; 11 277 requests, 62 runs; simulator reproduces 40 runs with 6.4% mean absolute error | L14-23 |
| X2 | C1: depth-bounded thinking (keep the question plus the last W thinking tokens in KV) | candidate in the report; accuracy unmeasured | published (R-KV, ThinKV named). Later dead in data: BRIEF.md L39 "sliding thought window via context shift (−10 pts on long runs)" | Simulated throughput: W=2048 → 1.42× MATH-500 (113 → 161 tok/s), 1.31× MMLU-Pro, 1.08× GSM8K; W=1024 → 1.63× / 1.49× / 1.17×; W=512 → 1.80× / 1.63× / 1.25× | L136-140 |
| X3 | Evict the trace to its last 150 words before the write-up | weak | inside noise | Total GPU time −4.6-9.1% at −0.5 (GSM8K), −2.1 [−5.2, +0.5] (MATH-500), −1.5 (MMLU-Pro) points | L139 |
| X4 | C2: tail-first control (agreement gate + give-up near 12k + sampled no-think with a loop guard) | weak ("not the contribution") | published (report: "a self-consistency cascade, a known family"; no ids) | Gate alone: 1.4-1.7× less GPU time on MMLU-Pro / MATH-500 at −1.5 to −2.5 points (not separable from zero at n=200); 3.6× on GSM8K | L142-145 |
| X5 | C3: register-forced cut (force a write-up opener after the budget) | candidate, "probably optimistic" | open (close prior art: Qwen's budget mechanism, s1-style budget forcing) | GSM8K b256: 97.5% at 405 tokens and 1.7 GPU-s vs 98.0% at 1718 and 9.7 (−0.5 [−2.0, +1.0]); MATH-500 b256: 81.5-84.5% at 1056 tokens and 5.2 GPU-s vs 84.5% at 4943 and 41.7 (bound −3.0 [−7.5, +1.0]; random half −6.0); MMLU-Pro loses 6.5-9.5 | L147-152 |
| X6 | Stop at N tokens and serve the no-think answer | killed | dead in data | MATH-500: N=12000 +0.5 and 1.11×; N=8192 −3.5 [−7.5, +0.5] and 1.32×; N=4096 −11.0 and 1.94×; MMLU-Pro N=8192 −1.5 and 1.17× | L52, L129 |
| X7 | "No-think Q8 and Q4 agree, else full thinking" | killed | inside noise | MATH-500 83.0% vs 84.5% (−1.5 [−5.0, +2.0]) at 1.6× fewer tokens, 1.7× less GPU time; MMLU-Pro 72.0 vs 74.5 (−2.5 [−6.5, +1.5]) at 1.4×; GSM8K 97.5 vs 98.0 at 3.0× / 3.6× | L125 |
| X8 | "b0 and b128 agree, else full thinking" | killed as a saving | dead in data | MATH-500 87.0% (+2.5 [+0.5, +5.0]) "but no saving" | L125 |
| X9 | Plain vote of three no-think precisions | killed | dead in data | Loses 9 points on MATH-500 and 8.5 on MMLU-Pro | L125 |
| X10 | Search 164-317 policies on half the questions | killed (overfits) | dead in data | The picked policy lost 12 points (MATH-500) and 17 (MMLU-Pro) to full thinking on the held-out half | L126 |
| X11 | Weight-precision diversity as an error signal | killed | dead in data | Unanimity of Q8+Q4+Q3 covers 74% of MATH-500 at 87.2%, where full thinking also scores 87.2%; phi Q8/Q4 0.52-0.80 vs temperature samples 0.51-0.79 | L98-112, L127 |
| X12 | Leak vs restart as a difficulty signal | killed | dead in data | AUC 0.52 (GSM8K), 0.60 (MATH-500), 0.61 (MMLU-Pro) | L128 |
| X13 | More slots for thinking traffic | killed (simulated) | dead in data | MATH-500 full thinking 113 tok/s at 12 → 144 at 32 → 155 at 64 | L29, L130 |
| X14 | More slots for short no-think traffic | proposed, simulated only | open | GSM8K 283 tok/s at 16 slots (recorded 246) → 410 at 32 → 529 at 64 | L29, L156 |
| X15 | Least-attained-service scheduling | weak (simulated) | open | Mean time in system −11% (MATH-500), −18% (MMLU-Pro) at 12 slots; throughput unchanged | L130 |
| X16 | A per-question budget that minimises total tokens | killed | dead in data | Cheapest correct configuration is no-think for 139 of 179 solvable MATH-500 questions and 174 of 199 on GSM8K; the rest scatter | L131 |
| X17 | Budget tuning between 128 and 2048 | killed | inside noise | b128 → b512: 7 fixed, 8 broken; b2048 → full: 5 fixed, 6 broken | L132 |
| X18 | Compressibility guard (zlib) for greedy no-think runaways | confirmed for greedy no-think | not a paper | Catches 14 of 15 truncated runs at median 2450-3730 tokens, 0 false alarms in 385; saves 34-46% of tokens and 58-72% of GPU time of those runs; Q3_K_M 15 of 20, Q2_K 25 of 31 | L94 |
| X19 | The same guard on thinking runaways | killed | dead in data (BRIEF.md L39 lists "loop watchdog (n-gram / gzip)" as dead) | Catches 0 of 11 truncated full-thinking runs and 1 of 18 under budgets | L95 |
| X20 | Sampled instead of greedy no-think | weak (interval touches zero) | not a paper | MMLU-Pro (n=480): truncated 0.5% vs 4.5%, accuracy +2.3 [−0.2, +4.9], tokens −114 [−165, −68]; GSM-Sym (n=600): −0.5 [−1.7, +0.7] | L96 |
| X21 | The model's own budget estimate as a router | killed | dead in data | Estimate 3-5× too low (median real/estimate 2.7 / 5.2 / 3.5); AUC for "thinking helps" 0.69 / 0.73 / 0.57 | L67, L114-115 |
| X22 | KV-cache quantisation to cut the context term | not decidable in the report | open. Later: BRIEF.md L39 "KV quantization for speed (+8%)" dead | 40.1 / 40.1 / 40.3 ms per token on short no-think contexts only | L32, L157 |
| X23 | Several short attempts instead of one long one | killed by inference | dead in data | Thinking length Spearman 0.91-0.95 between two full runs | L53 |
| X24 | Give a no-think writer the first 150 words of a trace | killed | dead in data | MATH-500 77.0% vs 77.5% with no trace; MMLU-Pro 64.1 vs 64.1 | L119 |
| X25 | "Q4_K_M with thinking beats Q8" (summary.txt A2) | killed (correction) | inside noise | Same 100 questions: Q8 80.0%, Q4_K_M 80.0% (0.0 [−3.0, +3.0]) | L89 |
| X26 | "Total tokens roughly constant per question" | killed (holds only in leak mode) | dead in data | ICC 0.36 GSM8K, 0.59 MATH-500, 0.48 MMLU-Pro | L80 |

## B. Measured facts

Defaults: n = 200 questions per task unless stated; brackets are bootstrap 95% CIs of paired per-question differences; "GPU-s" is depth-aware GPU time from the fitted step model in a batch of 12, so it is **SIM**, not measured. Data are single recorded runs per configuration; the report states that rerun noise flips 5-8% of scores (L83) and that only pre-specified rules are reported (L126).

| fact | n | interval | data / mode | replication | basis | caveats | line |
|---|---|---|---|---|---|---|---|
| Rebuilt wall time equals recorded `wall_s` in every run | all runs | none | all | | WALL | | L17 |
| Step law (see X1) | 11 277 requests, 62 Q8_0 runs, 1 / 4 / 8 / 12 / 16 slots | as given | think + no-think | fitted in-sample; validated on 40 runs | WALL fit | per-token timings not recorded; one engine, one machine | L18-20, L32 |
| Context term raises R2 0.06 → 0.74; run fixed effects 1.105 ms per 1000 tokens (within-run R2 0.49); own context alone R2 0.29 | same | none | | | WALL fit | | L21 |
| Context slope by precision: Q6_K 0.77, Q4_K_M 0.99, Q3_K_M 0.78, Q2_K 0.80 ms per 1000 tokens; fixed part 47 → 35 ms | | none | quantization runs | | WALL fit | | L22 |
| Simulator error on 40 runs: 6.4% mean absolute, signed −3.6%; thinking runs within ±8% | 40 runs | as stated | | | SIM vs WALL | 16-slot no-think runs under-predicted by 13-18% | L23 |
| GPU time per token in a batch of 12: 4.0 ms at position 100, 5.0 at 1000, 8.4 at 4000, 13.0 at 8000, 22.1 at 16000 (5.5×) | | none | | | SIM | inferred from the batch | L26 |
| Share of step time spent reading thought traces: MATH-500 full thinking 52%, MMLU-Pro 49%, GSM8K 30%, no-think GSM8K 8% | | none | BL | | SIM | | L27 |
| MATH-500: 9 truncated runs = 14.9% of tokens, 23.5% of GPU time; longest 10% = 28.7% of tokens, 41.6% of GPU time | 200 | none | BL think | | SIM | | L28 |
| No-think MMLU-Pro with a 16k cap (b0): 7 requests = 55.8% of tokens and 78.2% of GPU time | 200 | none | b0 | | SIM | | L28 |
| Q4 vs Q8 median per-stream speed: thinking MMLU-Pro 1.19×, thinking GSM8K 1.47×, no-think 1.31-1.38× | different n | none | | "weak evidence, different n" | WALL | | L30 |
| MATH-500 by full-run length, <4000 tokens: 54.5% of questions, 17.7% of GPU time; full 91.4 / 85.1, no-think 91.4 / 82.4; "0.0 and +2.7 [−4.1, +9.5]" | 200 | as given | BL | single | STAT + SIM | what the two sub-values in this row mean is **unclear** | L41 |
| MATH-500 4000-8192: 30.0% of questions, 29.2% of GPU time; 93.3 vs 70.0, +23.3 | 60 | [+13.3, +35.0] | BL | single | | | L42 |
| MATH-500 8192-16384: 11.0%, 29.5% of GPU time; 81.8 vs 45.5, +36.4 | 22 | [+13.6, +59.1] | BL | single | | | L43 |
| MATH-500 hit 16k cap: 4.5%, 23.5% of GPU time; 0.0 vs 33.3, −33.3 | 9 | none | BL | | | | L44 |
| MMLU-Pro <4000: 69.0% of questions, 25.0% of GPU time; 73-76 vs 68-72, +4.0 to +5.9 | | none | BL | | | | L45 |
| MMLU-Pro 4000-8192: 23.5%, 37.4% of GPU time; 78.7 vs 46.8, +31.9 | 47 | [+14.9, +48.9] | BL | | | | L46 |
| GSM8K <2000: 75.5%, 39.2% of GPU time; 99.3 vs 98.7 | | none | BL | | | | L47 |
| MATH-500: runs of 4000+ tokens win 19 net answers for 6866 GPU-s; shorter runs win 2 for 1482 GPU-s | 200 | none | BL | | SIM | | L49 |
| Past about 12 000 tokens continuing is no better than no-think: 35.7% vs 42.9% | 14 | none | BL MATH-500 | | | small n | L51 |
| Thinking length Spearman: two full-thinking runs 0.91-0.95; across precisions 0.74-0.85; across paraphrases 0.68-0.86 | | none | BL etc. | | STAT | | L53 |
| b0 = b128 agreement, GSM8K: 96.0% of questions; full thinking fixes 1 / breaks 0; +0.5; 90% of thinking tokens there | 200 | [0.0, +1.6] | thinkingbudget | single | STAT | | L62 |
| Same, MATH-500: 77.5%; 1 / 5; −2.6; 59% | 200 | [−5.8, 0.0] | | | | | L63 |
| Same, MMLU-Pro: 72.5%; 8 / 6; +1.4; 60% | 200 | [−3.4, +6.9] | | | | | L64 |
| Where they disagree, full thinking gains +55.6 (MATH-500), +40.0 (MMLU-Pro) | 45; 55 | [+40.0, +71.1]; [+25.5, +54.5] | | | | leaked b128 answers are close to full-thinking answers (L68) | L66 |
| Leak rate among capped requests: MATH-500 42-57% at every budget (942 events), MMLU-Pro 24-28% (829), GSM8K 0-35% (697) | events as given | none | thinkingbudget | | STAT | detector flags 2-6% of clean answers; false positives on GSM8K | L71-73 |
| Leak mode conserves reasoning: median ratio 0.91 on MATH-500 (IQR 0.71-1.11), 0.82 MMLU-Pro, 0.61 GSM8K; total output 0.92 of uncapped in leak mode, 0.33 in restart mode | n=422 (MATH) | IQR | | | | | L74 |
| MATH-500 budget 512 = 55.5% × 5726 + 44.5% × 1038 = 3640 tokens | | none | | | | | L75 |
| Every runaway under a cap is a leak: 33 truncations in 463 leak events, 0 in 479 restart events | 942 | none | MATH-500 | | | | L76 |
| 73% of MATH-500 questions show both modes; a cut inside a formula leaks more (70% vs 41% MATH, 60% vs 21% MMLU-Pro); sentence end 43% vs 50%; a cut after 75% of natural thinking leaks 15% / 4% / 1% | | none | | | | | L77 |
| Restart at the lower budget 83.4% vs leak at the higher 82.9% (+0.5), with 3688 fewer tokens | | [−4.1, +5.3]; [3199, 4244] | MATH-500 | | | | L78 |
| Restart by difficulty: +4.3 where no-think is right; −11.2 where wrong | 109; 35 | [+1.5, +7.7]; [−21.2, −2.4] | MATH-500 | | | | L78 |
| MMLU-Pro restart = bare letter (median 8 answer tokens), −16.3 vs a leak | | [−26.8, −6.0] | | | | | L79 |
| A cap makes the output longer than no cap in 10-25% of MATH-500 questions (2.5-37.5% GSM8K, 7-21% MMLU-Pro) | 200 | none | | | | | L81 |
| Same greedy no-think config in three benchmarks: answers differ on 8.4-11.5% (MATH-500, MMLU-Pro), 1.0-2.0% (GSM8K); scores flip on 10-19 / 10-16 / 2-3 of 200; accuracy moves up to 1.6 points | 200 | none | three benchmarks | **replicated runs** | STAT | | L86 |
| Q8 → Q4_K_M no-think flips 15 (MATH-500), 33 (MMLU-Pro), 7 (GSM8K) | 200 | none | | | | MATH-500 inside the rerun band | L87 |
| Thinking text at budget 128 is an exact prefix of the full run in 68-79% of questions; at 2048 in 17-28% | | none | | | | | L88 |
| Q2_K vs Q8 on the same 100: −10.0 points; +1445 thinking tokens; Q4 thinking tokens −206 | 100 | [−18.0, −2.0]; [+843, +2104]; [−579, +167] | quantization think MMLU-Pro | | | | L89 |
| Error correlation (phi): same config re-run 0.82-0.89 / 0.81-0.87 / 0.83-0.89 (GSM8K / MATH-500 / MMLU-Pro) | 200 | none | | | STAT | | L103 |
| phi: two temperature samples (Q3_K_M) 0.51-0.52 / – / 0.75-0.79; Q8 vs Q4_K_M 0.52 / 0.80 / 0.65; Q8 vs Q3_K_M 0.57 / 0.76 / 0.71 | | none | | | | | L104-106 |
| phi: no-think vs b128 0.53 / 0.61 / 0.61; vs full thinking 0.49 / 0.53 / 0.57; paraphrase 0.38 / – / 0.57; 8B vs 1.7B 0.27 / – / 0.42 | | none | | | | | L107-110 |
| When both are wrong they give the same wrong answer: MATH-500 Q8/Q4 58%, MMLU-Pro 66%; reruns 72-100% | | none | | | | | L112 |
| Budget self-estimate: rank correlation with real thinking tokens 0.44 / 0.62 / 0.25; below real use in 95% / 100% / 89% of questions | 200 | none | `thinkingbudget/estimate` | | | | L115 |
| Anytime curve: a write-up forced after 20-40% of natural thinking gives the full run's answer in 96.8% (no-think 80.6%; after 0-5%: 83.3%); MMLU-Pro 53% → 78% → 94% | restart events | none | MATH-500 | | | restarts are not random | L118 |
| Last 150 words of a trace give 86.4% vs 88.5% for the whole trace (−2.1); MMLU-Pro 73.7 vs 73.7 | 200 | [−5.2, +0.5] | tracecompress | | | | L119 |
| Write-up after full thinking is 9-15% of tokens and 12-18% of GPU time | | none | | | SIM | | L120 |
| Prompt tokens processed at 1400-2900 tok/s vs 10-28 tok/s generated per stream | | none | | | WALL | | L121 |
| Restart over no-think: +6.0 | | [+0.9, +12.1] | MATH-500 | | | confounded with sampling vs greedy | L160 |
| 59% (MATH-500) and 67% (MMLU-Pro) of GPU time sits in runs of 4000-16384 tokens | | none | BL | | SIM | | L145 |

## C. Strong signals

| signal → target | number | n | used in a tested rule? |
|---|---|---|---|
| Total context held by active slots → step time | R2 0.74 | 11 277 requests | **Used**: the simulator (6.4% error) and every GPU-s figure |
| b0 ≠ b128 → "thinking helps" | AUC 0.93 (MATH), 0.91 (GSM8K), 0.78 (MMLU-Pro) | 200 | **Used** ("b0 and b128 agree, else full"): MATH-500 87.0% (+2.5 [+0.5, +5.0]) "but no saving". Results on other tasks not given: unclear |
| Disagreement among six no-think configurations → "thinking helps" | AUC 0.95 / 0.82 / 0.78 | 200 | **Unused** as a six-way rule. The two-way Q8/Q4 version gave −1.5 / −2.5 points at 1.4-1.7×; the three-precision vote lost 8.5-9 points |
| Full-run output length → "thinking helps" | AUC 0.80 / 0.77 / 0.88 (GSM8K: 6 positives) | 200 | **Unused**; known only after the run |
| Thinking length stability across runs | Spearman 0.91-0.95; precisions 0.74-0.85; paraphrases 0.68-0.86 | | **Unused** in a policy |
| zlib ratio < 0.10 → greedy no-think runaway | 14 of 15 caught, 0 false alarms in 385 | | **Partly**: savings computed on the truncated runs only; not run in an end-to-end policy |
| Same-config rerun error correlation | phi 0.81-0.89 | 200 | **Unused**; sets the noise floor |
| Q8 vs Q4_K_M error correlation, MATH-500 | phi 0.80 | 200 | **Used** (Q8/Q4 agreement rule): inside noise |
| Cut position → leak (inside a formula 70% vs 41%; after 75% of thinking 15% / 4% / 1%) | | | **Unused**; the register-forced cut is a counterfactual only |
| Restart vs leak by difficulty | +4.3 [+1.5, +7.7] (n=109) / −11.2 [−21.2, −2.4] (n=35) | | **Unused** |
| Disagreeing questions → thinking gain | +55.6 [+40.0, +71.1] (n=45); +40.0 [+25.5, +54.5] (n=55) | | Same gate as row 2 |
| Long-run bands → thinking gain | +23.3, +36.4, +31.9, all intervals off zero | 60 / 22 / 47 | **Used** negatively: explains why caps fail |

## D. Prior work named

No arXiv ids or titles anywhere, and nothing is marked read, abstract or snippet.
- R-KV, ThinKV (L140): KV-cache compression for reasoning traces exists; this takes away the idea of dropping thought tokens in C1.
- Qwen's own budget mechanism and s1-style budget forcing (L152): close prior art to C3.
- "A self-consistency cascade, a known family" (L145): takes away C2.

## E. Self-corrections and caveats

- L89: correction to summary.txt A2. "Q4_K_M with thinking 80% vs Q8 74.5% on MMLU-Pro" compares 100 questions with 200; on the same 100 both are 80.0%.
- L80: "total tokens roughly constant per question" does not hold in general.
- L126: policy search over 164-317 candidates overfits at n=100 per half; only pre-specified rules are reported.
- L68: the b0 ≠ b128 signal is partly "no-think disagrees with thinking", because leaked b128 answers resemble full-thinking answers.
- L32: the within-request slowdown is inferred, not observed; the KV-quantisation runs cannot confirm or refute a speed effect.
- L23: the simulator under-predicts 16-slot no-think runs by 13-18%, so the 32/64-slot extrapolation (X14) rests on its weakest region.
- L152: the C3 estimate is "probably optimistic"; on the hard quarter of MATH-500 restarts are already 11 points worse than leaks.
- L140: C1's accuracy is unmeasured. BRIEF.md L39 later records it as dead (−10 pts on long runs).
- L30: the Q4 speed evidence is "weak evidence, different n".
- L161: comparisons are single-run; rerun noise is 5-8% of questions.

## F. Data files read

- As named in the report: `output/{baseline,quantization,kvcachequant,thinkingbudget,cascade,tracecompress,cachehint,specdecode}` (L3); "stage-B data" for `s8_temp.py` (L92).
- (scripts, `lib.py`), all under `output/`:
  - `baseline/Q8_0/{think,nothink,think-cap4096}/{task}.jsonl`
  - `quantization/{Q6_K,Q4_K_M,Q3_K_M,Q2_K}/{think,nothink}/{task}.jsonl`
  - `kvcachequant/{f16,q8_0,q4_0}/nothink/{task}.jsonl`
  - `thinkingbudget/budget-{0,128,256,512,1024,2048}/think/{task}.jsonl`, `thinkingbudget/estimate/think/`, `thinkingbudget/route/think/`
  - `tracecompress/{none,full,head-50,head-150,tail-50,tail-150,summary-30,summary-80,cod}/nothink/{task}.jsonl`
  - `cachehint/plain/<hint variant>/{think,nothink}/{task}.jsonl`
  - `cascade/<name>/{gsm8k,mmlu,mmlupro}.jsonl`
- (scripts) `s5a_speed.py` globs every `output/**/*.summary.json` with its `.jsonl`; `s8_temp.py` reads `output/votedata/<task>/runs.jsonl`.
- `specdecode` is named in the scope line but has no entry in the loader table; it would be reached only through the summary glob. Unclear.

---

# 4. cache/findings.md

Written 2026-12-21, before both briefs.

## A. Ideas / candidates

| # | idea | verdict | cause class | decisive number | where |
|---|---|---|---|---|---|
| C1 | Corrected benchmark plus a noise floor for error-bounded caches (merge identical-prompt classes, report exact-match error first) | survives-as-candidate | open (possibly partly published: arXiv 2611.40702, snippet only) | 326 of 3,500 LmArena classes (9.3%) share an identical normalised prompt; static 0.99 error 1.95% (n=1,244) → 0.06%, 97% noise; static 0.95 4.96% → 0.81%; exact-match cache charged 8.9% | L26-54, L194 |
| C2 | Margin (s1 − s2) as the hit rule, no safeguard | killed | dead in data | Margin 0.10: 86.9% hits, 5.96% error (2.42% corrected) vs static 0.90 85.9% / 6.86% / 2.12% | L93-95, L103 |
| C3 | Margin after probation (4 checked requests per entry, then s1 − s2) | weak ("weakest of the three") | open | +16.5 points of hit rate at 0.34-0.37% error, +10.8 at 0.67% vs vCache (LmArena, one vCache seed). No gain on Search (AUC 0.667 vs 0.675); blind to new classes (AUC 0.61 vs 0.991) | L96-108, L196 |
| C4 | Consensus cache: serve the majority of K nearest stored answers | survives-as-candidate | open (report: "nearest-neighbour voting, which is old") | +12.7 points over vCache at 0.8% error, +8.7 at 1.5%, +16.9 at 1.6-1.7%; loses to a static threshold below 0.5%. Served answers agree with 70B +1.1 to +1.4 points more than the 8B model's own; paired +1.77 [+1.40, +2.11], n=9,862 | L110-135, L195 |
| C5 | Label propagation (store served requests with the voted answer) | candidate variant | open | 61.1% hits at 3.00% error vs vCache 41.2% at 2.92% (+19.9 points); whole system agrees with 70B 83.30% vs 81.98% | L122, L133 |
| C6 | Serve the single nearest neighbour at similarity ≥ 0.90 | killed for answer quality | dead in data | Agrees with 70B 90.05% vs 90.87% for the model's own answer (−0.8 points, n=9,845) | L131 |
| C7 | Number regex in front of (or instead of) the LLM gate | confirmed on this data | not a paper ("also cheap and safe") | 0 false accepts of 1,765 near misses (LLM gate lets 11 through); removes 87-94% of gate calls; accuracy 98.00% [97.53, 98.42] vs gate 99.47% [99.22, 99.69] | L150-161, L198 |
| C8 | Pooled similarity threshold for vCache's cold start | killed | dead in data | Never activates on LmArena (49.9% hits with and without); tuned on the first half: +1.1 to +4.8 points with more wrong hits than the budget | L184 |
| C9 | Ignore "not reusable" verdicts at similarity ≥ 0.97 | killed (small ceiling) | dead in data | +0.8 points of hits (50.7%), corrected error 0.22% → 0.28% | L185 |
| C10 | Similarity floor 0.8 on vCache | weak ("small but free") | not a paper | Corrected error 0.22% → 0.12% for 0.7 points of hits | L186 |
| C11 | Cost-aware caching | killed | dead in data | Hit rate equals time saved (static 0.95: 68.0% / 69.8%; vCache 0.05: 49.9% / 50.0%); by cost third 48.3 / 51.2 / 50.2% | L169, L187 |
| C12 | Recency / popularity / admission / eviction policies | killed (cannot be studied) | dead in data | Repeat gaps equal the shuffled stream (LmArena median 2,144 vs 2,144; Search 7,052 vs 7,062); burstiness −0.046 vs −0.048 | L183 |
| C13 | Lexical checks on LmArena (numbers, token overlap) | killed | dead in data | "No gain at any budget" | L87, L188 |
| C14 | "Lost in the middle" | killed | inside noise | F1 by answer position 0.475 / 0.376 / 0.477 (n=71/38/22); Spearman −0.07 [−0.23, +0.11] | L174, L190 |
| C15 | Vote over compressed context variants | killed | inside noise | Three cheap variants (47% of tokens) 0.468 vs 0.431: +0.037 [−0.025, +0.103], n=150 | L178 |
| C16 | "Compression improves the answer" | killed | inside noise | embedding-0.25: +0.033 [−0.023, +0.092] | L178 |
| C17 | Oracle choice over context variants | oracle only | inside noise (BRIEF3 L29: oracle over noisy runs overstates headroom) | 0.725 vs 0.431; some variant fully right for 94 of 150 questions, full prompt for 49 | L176 |
| C18 | vCache cold start as a fixed tax | confirmed | confirmed | 27.2% / 60.8% / 38.0% of the stream must call the model because the nearest entry has fewer than 4 observations | L137-148 |
| C19 | Cost belongs to the question on public data | confirmed | confirmed | Class explains 72% of the variance of log latency; previous-request latency Spearman 0.71 (n=60,296); AUC 0.83 for "costliest 10%" | L163-169 |
| C20 | "vCache dominates static thresholds" (summary.txt A11) | overturned | dead in data | Merged labels: vCache 62.2% at 0.47% vs static 0.97 51.8% at 0.44%. Manual audit: static 0.95 68.0% at about 0.30% vs vCache 0.10 57.2% at about 0.31% | L51-54, L71 |

## B. Measured facts

Defaults: vCache streams LmArena 63,796 / Classification 45,000 / Search 150,000 requests; LongBench n=150, no thinking. Policy numbers are **REPLAY** (exact Go simulators on the recorded stream); canonical-cache numbers are upper bounds. No model was run. Which embedding column was used on the vCache streams is not stated (L203 mentions e5 and text-embedding-3-small as "a second embedding column"): unclear. The "8B" and "70B" models of the Classification stream are not named: unclear.

| fact | n | interval | data | replication | basis | caveats | line |
|---|---|---|---|---|---|---|---|
| 326 of 3,500 classes (9.3%), 5,802 requests (9.1%), share an identical normalised prompt with another class; largest group 28 classes | 63,796 | none | LmArena | whole stream | STAT | lower bound on label noise | L30-31 |
| 9,781 requests (15.3%) repeat an earlier prompt exactly; 872 (8.9%) carry another class than the first occurrence | 63,796 | none | LmArena | | STAT | | L32-35 |
| Static 0.99: hit 26.1%, error 1.95% (n=1,244) → 0.06% after merge; 97% noise | whole stream | none | LmArena | | REPLAY | | L41 |
| Static 0.97: 51.8%, 3.71% → 0.44%, 88% | | none | | | | | L42 |
| Static 0.95: 68.0%, 4.96% (n=3,163) → 0.81%, 84% | | none | | | | | L43 |
| Static 0.90: 85.9%, 6.86% → 2.12%, 69% | | none | | | | | L44 |
| vCache 0.05: 49.9%, 0.47% (n=302) → 0.22%, 53% | | none | | one vCache seed | | | L45 |
| vCache 0.10: 57.2%, 0.82% (n=520) → 0.41%, 49% | | none | | | | | L46 |
| Manual audit, static 0.95: 25 same question, 13 real near misses, 2 unclear; estimated true error 0.30% (0.20-0.43%) vs 4.96% recorded | 40 pairs | range from the 95% interval of 15/40 | LmArena | one reader | manual | "suggestive, not proven" | L48 |
| Manual audit, vCache 0.10: 30 real, 10 noise; estimated true error 0.31%; 50% of corrected wrong hits below similarity 0.80; hits below 0.70 right only 42% | 40 pairs | none | LmArena | one reader | manual | | L49 |
| vCache hit rate 5.7% in twin classes vs 54.3% elsewhere (delta 0.05); 7,142 entries → 4,096 with merged labels; hit rate 49.9% → 54.6% | | none | LmArena | | REPLAY | | L50 |
| At equal error with merged labels: vCache 62.2% at 0.47%, static 0.97 51.8% at 0.44% | | none | | | REPLAY | | L53 |
| Search static 0.99: 10.3% hits, 1.33% (n=1,996); 76.5% of wrong hits share the stemmed bag of words; 0.31% without them; 99.0% inside the same cluster | 150,000 | none | Search | | REPLAY | | L60 |
| Search static 0.97: 26.3%, 4.55%, 44.5%, 2.52%, 94.2%; static 0.95: 36.2%, 7.83%, 26.0%, 5.79%, 86.3%; vCache 0.10: 17.9%, 2.94%, 4.7%, 2.80% | | none | Search | | | | L61-63 |
| About 37 of 45 random wrong hits at 0.95 have the same intent; 6,992 of 54,804 classes (12.8%, 20.3% of requests) share a bag of words with another class | 45 | none | Search | one reader | manual | | L65 |
| Classification label (8B answer) agrees with 70B in 82.0% (amazon 79.0%, commonsense_qa 64.3%, ecommerce 89.4%); 70B rerun agrees with itself 100.0%; exact duplicates get the same 8B answer in 99.9% (5 of 6,326 differ) | 45,000 | none | Classification | | STAT | | L67 |
| AUC for "nearest entry is reusable": similarity 0.291 (0.600 corrected); s1 − s2 0.968 (0.931); s1 − nearest other-class entry 0.971 (0.936); prompt length 0.457 (0.372); token overlap 0.323 (0.614) | 31,898 (second half); reusable in 93.4% | none | LmArena, canonical cache | second half | STAT | upper bound | L75-83 |
| Margin ≥ 0.10 → reusable in 99.8-100% in every similarity bin from 0.70 up (n=553 to 6,698 per bin); margin < 0.02 → 40-61% | | none | LmArena | | | | L86 |
| Margin 0.10 with similarity floor 0.8: 84.5%, 4.99%, 1.76% corrected | whole stream | none | LmArena | | REPLAY | | L94 |
| Margin 0.15 after 4 checked requests: 60.1%, 0.37%, 0.17%; margin 0.10: 64.5%, 0.67%, 0.41%; second-neighbour version 64.3%, 0.67%, 0.41% | | binomial SE of a hit rate 0.2 points | LmArena | one vCache seed | REPLAY | | L96-98, L104 |
| vCache 0.03: 43.6%, 0.34%, 0.14%; vCache 0.07: 53.7%, 0.67%, 0.32% | | | | | | | L99-100 |
| Canonical-cache estimate for the margin: 78.4% hits at 0.40%; second half 81.9% at 0.06% | | none | | | STAT | perfect-knowledge bound | L103 |
| New classes on GSM-Symbolic: margin AUC 0.61 vs 0.991 for similarity; MMLU-Pro both near 1.0 | 3,600 decisions | none | votedata, bge-m3 | | STAT | | L107 |
| Search: at a 1% budget the margin serves 1.8%, similarity 8.6% | | none | Search | | | | L106 |
| Consensus 7 of 7, T=0.70: 34.4% hits, 0.79% error; cache = 70B 96.43% vs model = 70B 95.34% | 45,000 | none | Classification | whole stream, untuned | REPLAY | | L116 |
| 5 of 5: T=0.75 → 28.0%, 0.92%, 95.16 / 93.81; T=0.70 → 41.4%, 1.49%, 94.77 / 93.39; no T → 49.6%, 1.68%, 94.91 / 93.78; T=0.80 → 13.9%, 0.36%, 95.57 / 94.64 | | none | | | | | L117-120 |
| With label propagation: T=0.75 → 37.1%, 1.56%, 95.09 / 93.04; no T → 61.1%, 3.00%, 94.23 / 92.06 | | none | | | | | L121-122 |
| vCache on Classification: 0.015 → 21.7%, 0.76%; 0.03 → 32.7%, 1.59%; 0.05 → 39.6%, 2.51%; 0.07 → 41.2%, 2.92%; static 0.94 → 18.2%, 0.32% | | none | | | REPLAY / recorded | | L123-127 |
| Served-answer advantage vs 70B: +1.1 to +1.4 points (n=12,614 to 22,321 served); paired on canonical cache +1.77 | 9,862 | unpaired half-width 0.4-0.6; [+1.40, +2.11] | | | | | L130 |
| Whole system vs 70B: 82.54% with the cache vs 81.98% without, 49.6% of calls skipped | 45,000 | none | | | | | L130 |
| Nearest neighbour's answer differs from the model's in 4,092 cases (18.2%); 70B sides with the cache 37.7%, with the model 54.3% | 4,092 | none | | | | | L132 |
| With propagation, gap on served requests +2.1 to +2.2 points (n=16,677 and 27,490) | | none | | | | | L133 |
| Storage: 22,679 to 32,386 entries (45,000 with propagation) vs 9,555 for vCache | | none | | | | | L134 |
| Cold start (delta 0.05), LmArena / Search / Classification: nearest entry < 4 observations 27.2% / 60.8% / 38.0%; of the stream where the neighbour was reusable 18.9% / 21.3% / 24.5%; entries never reaching 4 observations 30% / 69% / 56%; entries never receiving a request 27% / 46% / 34% | recorded runs | none | all three | | recorded | | L141-146 |
| Right after the 4th observation an entry serves 91% of its requests (LmArena), later 25-53% | | none | LmArena | | | | L148 |
| Gate table, GSM-Sym (3,600 pairs): LLM gate accepts 99.3% of paraphrases (n=1,200), 0.62% (11) of near misses (n=1,765), accuracy 99.47%; 6.2 s per check under load | 3,600 | [99.22, 99.69] | `gate.jsonl`, Qwen3-8B | | WALL for 6.2 s | | L156 |
| Same set of numbers: 86.7%, 0, 95.56% [94.83, 96.28]; overlap ≥ 0.6 and similarity ≥ 0.85: 94.0%, 0, 98.00% [97.53, 98.42]; similarity ≥ 0.93: 98.2%, 3.85%, 97.50% | 3,600 | as given | | | STAT | | L157-159 |
| MMLU-Pro: same numbers and similarity ≥ 0.80 accepts 87.9% of paraphrases and 0 of 1,440 unrelated pairs (gate 96.9%, 0) | | none | votedata MMLU-Pro | | | no near misses in the data | L161 |
| LmArena latency (gpt-4o-mini): p90/p10 11.4×; costliest 10% hold 37% of time; class explains 72% of log-latency variance (85% of log response length; 5% with shuffled classes) | 63,796 | none | LmArena | | WALL (recorded by the dataset) | | L166-167 |
| Long context: BM25 keeps the answer chunk in 91% / 81% / 64% at ratios 0.5 / 0.25 / 0.1; F1 0.47-0.54 when kept, 0.08-0.14 when lost; plain truncation 72% / 47% / 31% | 131 | none | LongBench, no thinking | | STAT | embedding selector cannot be checked (chunks not saved) | L175 |
| Median 5 different answers per question over 15 recorded variants | 150 | none | | | | | L176 |
| Full and embedding-0.25 agree on 88 questions (F1 0.585), disagree on 62 (0.213); embedding-0.25 and llm-0.03 agree on 58 (0.747) | 150 | none | | | | | L177 |
| Prompt processing = 55% of wall time of the full runs; 0.6 s per 1,000 prompt tokens up to 8k, 0.9-1.0 s above (4 slots); one slot 0.39 s per 1,000 (2,548 tokens/s); four slots give 1.6× aggregate prompt throughput | | none | LongBench runs | | WALL | | L179 |
| A hot set of 1,000 classes gives 30% hits on LmArena, 6.6% on Search; class sizes flat (LmArena median 20, max 24; top-100 classes cover 3.8% of requests) | | none | | | STAT | streams are shuffles | L183 |

## C. Strong signals

| signal → target | number | n | used in a tested rule? |
|---|---|---|---|
| Margin s1 − s2 → nearest entry reusable (warm cache) | AUC 0.968 (0.931 corrected labels) | 31,898 | **Used.** Without a safeguard it is no better than a static threshold (86.9% at 5.96% vs 85.9% at 6.86%). After probation: +16.5 / +10.8 points of hit rate at equal error vs vCache. LmArena only |
| s1 − nearest other-class entry → reusable | AUC 0.971 (0.936) | 31,898 | **Unused** as a policy; the label-free second-neighbour version was tested (64.3% at 0.67%) |
| Similarity → reusable on a warm cache | AUC 0.291 (reversed sign) | 31,898 | This is what static thresholds use; explains their error |
| Similarity → "class is stored at all" (GSM-Sym new classes) | AUC 0.991 vs 0.61 for the margin | 3,600 | **Unused** in combination; the report says the margin "needs a similarity test beside it" |
| Agreement of 5-7 nearest cached answers → safe to serve | error 0.36-1.68% at 13.9-49.6% hits | 45,000 | **Used** (consensus cache): +8.7 to +16.9 points over vCache at equal error above 0.8% |
| Cache vote vs the model's own answer, judged by 70B | +1.77 [+1.40, +2.11] | 9,862 | **Used**: same rule |
| Previous-request latency of the class → this request's cost | Spearman 0.71; AUC 0.83 for the costliest 10% | 60,296 | **Unused**; cost-aware caching found no bias to exploit |
| Class identity → latency | 72% of log-latency variance | 63,796 | **Unused** |
| Same numbers (regex) → same problem | 0 false accepts of 1,765; 98.00% [97.53, 98.42] | 3,600 pairs | **Partly**: scored offline against the gate's pairs; not run inside a cache simulation |
| Answer chunk kept by retrieval → F1 | 0.47-0.54 vs 0.08-0.14 | 131 | **Unused** |
| Agreement between two context variants → F1 | 0.585 vs 0.213 | 88 / 62 | **Used** (vote over variants): +0.037 [−0.025, +0.103], not significant |
| Identical-prompt twin classes → recorded error | 97% / 88% / 84% / 69% of static-threshold errors | | **Used** (re-scoring) |

## D. Prior work named

| paper | arXiv id | what it takes away | read status |
|---|---|---|---|
| "Synchronous Verified Semantic Caching: An Empirical Study" | 2611.40702 | Said to report, from a blinded review of 150 pairs, that LmArena labels are noisy above similarity 0.97. Not found there: the mechanical cause, the effect size on static thresholds, the Search stream, the effect on vCache's entries | **Search snippet only**; "I have not read it and the id should be checked" (L69) |
| vCache (benchmark and policy) | none given | Baseline being re-scored | Not marked |

Krites (LLM-judge cache) is named only in BRIEF.md L31, not in this report.

## E. Self-corrections and caveats

- L71: section A11 of summary.txt ("vCache dominates static thresholds") is true only against the recorded labels.
- L18: canonical-cache analyses are upper bounds. L103 overturns the implication of the AUC 0.97 headline: without a safeguard the margin rule is no better than a static threshold.
- L5 and L161: the regex matches the LLM gate with zero false accepts, so the data "cannot show that an LLM gate is needed". This weakens the BRIEF.md L31 building block (LLM gate: 99.3% paraphrases, 0.6% near misses).
- L54 and L194: the manual audit is one reader with n=40 per policy.
- L104: one vCache seed.
- L19: "corrected labels" are a lower bound on label noise.
- L132: a good part of what vCache counts as cache error is the small model being unstable.
- L16: embeddings (1 GB) were kept outside the repo in that session's scratchpad, so they may no longer exist; L213 says the dumps can be rebuilt.
- L178 and L190: long-context compression "gains" and voting are not significant at n=150, no thinking. BRIEF3 L15 later uses 300 questions with thinking.
- L14 heading: "where I bent a rule" (Go was used for kNN and simulators instead of Python only).

## F. Data files read

- As named in the report: the vCache request streams as parquet files (paths not spelled out); `output/votedata/*/gate.jsonl` (L152); "LongBench runs (n=150)" without a path.
- (scripts) inputs:
  - `datasets/vCache/SemBenchmarkLmArena/train.parquet`, `datasets/vCache/SemBenchmarkClassification/train.parquet`, `datasets/vCache/SemBenchmarkSearchQueries/train.parquet`
  - `output/semanticcache/lmarena/steps_threshold_{thr}.jsonl`, `output/semanticcache/search/steps_threshold_{thr}.jsonl`, `output/semanticcache/classification/summary.json`
  - `output/vcache/lmarena/steps_delta_{d}.jsonl`, `output/vcache/search/steps_delta_{d}.jsonl`, `output/vcache/classification/summary.json`
  - `output/votedata/{gsmsym,mmlupro}/gate.jsonl`, plus `variants.jsonl` and the bge-m3 embeddings from `output/votedata/`
  - `output/promptcompress/`, `output/prefixcache/longbench-{t}.jsonl`, `datasets/zai-org/LongBench/data/{t}.jsonl`
- Local derived files: `<stream>.meta.jsonl`, `*.knn.jsonl`, `lmarena.merged.json`, `search.merged.json`, `margin.results.txt`, `knnvote.results.jsonl`.

---

# 5. mine/findings.md

Dated 2026-12-23.

## A. Ideas / candidates

Gains are F1 points over the convex hull of fixed arms at equal cost, at k = 1 / 4 / 12 busy slots. The interval is the in-sample bootstrap 95%; "held-out" is mean (min, max) over split halves.

| # | idea | verdict | cause class | decisive number | where |
|---|---|---|---|---|---|
| M1 | Agreement cascade, literal (b1000 + b2000, else larger) | dead | dead in data | −1.3 [−4.4, +0.5] at all k; held-out −2.6 (−5.6, +0.2) | L71, L89-98 |
| M2 | Agreement cascade, best of 252 (10% + b3000, else full; 2.2-2.5× cost) | dead | inside noise | +1.4 [−1.1, +2.9]; held-out −1.0 (−3.6, +1.2) | L72 |
| M3 | Thinking answer checked against a no-thinking answer, else larger | dead | dead in data | −0.3 [−4.0, +1.6]; held-out −2.8 (−5.9, −0.5) | L73 |
| M4 | Majority / medoid vote over 2-4 budgets | dead | dead in data | 0.626-0.657 vs 0.659 for the best single arm | L74, L102 |
| M5 | First-finished of 3-4 budgets, server full, every stream at full price (4.0-5.2× cost) | dead as a cost method | dead in data | +4.2 [+1.7, +5.8]; held-out +1.9 (−2.0, +4.9) | L75 |
| M6 | Same with cancellation at the first finish (2.0-2.5× cost) | dead when the server is full | dead in data | +3.4 [+0.7, +5.1]; held-out +0.8 (−1.7, +4.1) | L76 |
| M7 | **Race b3000 + b4500 on idle slots**, serve the first to finish, cancel the other | marginal; "the only one worth a GPU run" | open (novelty not searched, L249-250) | +3.0 [+0.8, +4.9] / +2.5 [+0.5, +4.5] / +2.0 [−0.4, +3.3] at 1 / 2 / 4 concurrent questions; held-out family of 170: +2.3 (−0.6, +4.8) / +1.6 (−1.1, +4.6) / +1.4 (−3.8, +4.2); cost 0.84× [0.78, 0.91] of b3000 at 1 question | L14-20, L77, L115-140 |
| M8 | Same race with the server full | dead as a cost method | dead in data | Costs 1.44× / 1.52× / 1.66× of b3000 at k = 1 / 4 / 12 for +2.1 [−0.0, +4.3] F1 | L117-118 |
| M9 | Hedge: start the second stream only after 300-450 tokens | weak ("a smaller version") | open | 0.89-0.90× / 0.95-0.97× / 1.03-1.10× for +1.1 to +1.8 F1 | L132-133 |
| M10 | Third stream (50%) in the race | variant | open | F1 0.693; cost 0.93× at 1 question, 1.22× at 2 | L131 |
| M11 | Pre-run router (question form, document size, retrieval scores) | dead: "it is the task, not the question" | dead in data | +0.0 [−2.8, +0.2] / artefact / +6.2 [+0.7, +9.0]; held-out −1.4 / −0.8 / +3.9 (−3.1, +12.4); a task-only static rule gets the same +6.2 [+1.2, +9.1] (+1.3 held-out) | L78, L160-166 |
| M12 | Same, strict hull | dead | inside noise | +0.3 / +0.1 / +1.5 [−0.7, +3.8]; held-out −1.4 / −1.4 / +0.2 | L79 |
| M13 | Same, trained on two tasks, applied to the third | dead | dead in data | −3.1 / artefact / +1.4 [−2.8, +4.1]; held-out −3.5 / −3.0 / −0.6; AUC falls to 0.60 | L80, L163 |
| M14 | Post-run cascade on thinking features of the small run (b3000 then full) | dead | inside noise | +1.7 [−0.9, +3.2]; held-out +0.2 / +0.3 / −0.7 | L81, L173-181 |
| M15 | Same with a small first rung (b1000 / 10% / 5% / b2000) | dead | dead in data | +0.1 [−2.9, +1.5]; held-out −1.7 / −2.2 / −3.4; best cascade costs 1.3-1.8× b3000 for F1 0.660 | L82, L180 |
| M16 | "Compression improves the answer" | noise, "except possibly MuSiQue" | inside noise | Questions improved over full are constant across levels (19-24) while only the harmed count grows (18 to 61); MuSiQue b3000 vs full +8.2 [+1.1, +15.8], one cell of twelve | L83, L187-205 |
| M17 | Redo when the final answer abstains (b3000, then 50%; 1.07-1.09× cost) | marginal, "safe add-on" | inside noise | +1.7 [−1.2, +3.0] / [−0.8, +3.0] / [−0.2, +3.1]; held-out +0.3 / +0.7 / −0.2 | L84, L209-214 |
| M18 | No-thinking answer first, think only when its logprob is low (strict hull) | dead | dead in data | −0.4 / −1.6 / −1.8; held-out −3.8 / −4.4 / −4.9 | L85, L215-216 |
| M19 | Thinking deadline, no-thinking fallback on the same context (strict hull, clean simulation) | dead as simulated | inside noise | +2.8 [−1.3, +4.9] / +0.9 / −0.1; held-out +0.6 / −1.0 / −2.3 | L86, L217-218 |
| M20 | Thinking deadline on b3000 / b4500 with fallback from a ratio arm (strict hull, PROXY) | marginal, "needs a measurement" | open (report: "a known family in any case (budget forcing, early exit)") | +5.2 [+1.8, +7.2] / +4.7 [+1.2, +6.7] / +3.8 [+0.7, +6.4]; held-out +3.7 / +3.0 / +2.0; b3000 with L=600: F1 0.633 at 0.59× / 0.66× / 0.75× of b3000's cost | L87, L217-222 |
| M21 | Any router that sends questions to a smaller context | dead (structural) | dead in data | Thinking grows as the context shrinks (709 tokens at b3000, 885 at b1000); b1000 costs 35.9 s vs 30.9 s (k=1), 11.63 vs 11.62 (k=4); cheaper only at k=12 (6.46 vs 7.96, 19%) | L24-27 |
| M22 | Accept b1000 when it finishes within 300 thinking tokens | dead ("looks tempting and is not") | dead in data | 37% of questions, 0.762 vs 0.766; saves less than the b1000 attempt costs on the other 63% | L183-185 |
| M23 | Oracle context router (cheapest of b1000 / b2000 / b3000 no worse than b3000) | ceiling only | inside noise ("flattered by noise") | 0.76× / 0.74× / 0.71× of b3000's cost | L168-171 |
| M24 | Thinking features as a confidence score for the served answer | by-product, untested as a method | open | Out-of-fold AUC 0.81 (b1000), 0.77 (b2000), 0.74 (b3000), 0.81 (full) | L175-181 |
| M25 | Mix of no-thinking 10% and thinking b3000 (strict hull) | observation: thinking on a small context is dominated at k=12 | not a paper | No number given beyond the statement | L59-61 |
| M26 | Abstention repair from a small context (b1000 then b3000) | dead | dead in data | Reaches 0.592 | L213-214 |

## B. Measured facts

Defaults: 300 LongBench questions (100 each HotpotQA, 2WikiMQA, MuSiQue), ten thinking arms and six no-thinking arms in `output/explore/reread/`. The report says "one model" and does not name it; per BRIEF3 it is Qwen3-8B Q8_0. **All cost numbers are SIM** (step law fitted at equal contexts in every slot, 1-12 slots); answers and thinking lengths come from recorded runs at 12 workers (L245-246). Everything was found and scored on the same 300 questions (L19-20); "held-out" means split-half on those 300, not the fresh questions.

| fact | n | interval | mode | replication | basis | caveats | line |
|---|---|---|---|---|---|---|---|
| Fixed arm 5%: F1 0.450, prompt 701, thinking 873, cost 35.0 / 11.00 / 5.80 s (k=1/4/12) | 300 | none | think | single run per arm | SIM cost | | L42 |
| b1000: 0.530, 1158, 885, 35.9 / 11.63 / 6.46 | 300 | | | | | | L43 |
| 10%: 0.552, 1342, 871, 35.6 / 11.65 / 6.60 | | | | | | | L44 |
| b2000: 0.593, 2227, 792, 33.3 / 11.65 / 7.27 | | | | | | | L45 |
| 25%: 0.612, 3238, 744, 32.3 / 12.06 / 8.19 | | | | | | | L46 |
| b3000: 0.659, 3271, 709, 30.9 / 11.62 / 7.96 | | | | | | | L47 |
| b4500: 0.650, 4772, 622, 28.6 / 11.82 / 9.00 | | | | | | | L48 |
| 50%: 0.648, 6352, 663, 31.6 / 13.84 / 11.10 | | | | | | | L49 |
| full: 0.642, 12598, 639, 34.3 / 17.65 / 16.36 | | | | | | | L50 |
| Hull: k=1 b4500, b3000; k=4 5%, b3000; k=12 5%, 10%, b3000 | | | | | SIM | at k=4 the hull climbs 21 F1 points inside 0.6 s, so "+15" gains are artefacts | L52, L57-58 |
| Noise floor: two arms of equal quality flip about 40 questions (13%) by 0.3 F1 or more, half each way (b4500 vs b3000: 21 / 23; full vs 50%: 18 / 19) | 300 | none | think | | STAT | | L52-53 |
| No-thinking arms cost 2-6 s, F1 0.42-0.51 | 300 | none | no-think | | SIM | | L59 |
| Oracle inflation: four equal arms (0.642-0.659) give 0.706 best-of-two, 0.735 best-of-three, 0.753 best-of-four; "smallest context no worse than full" oracle 0.703; "best arm" oracle 0.759; 173 right in all four, 64 wrong in all four, 63 mixed | 300 | none | think | | STAT | | L30-33 |
| On b3000 the 94 questions with thinking over 700 tokens take 67% / 61% / 53% of server time and score 0.43 (b4500 0.44, full 0.48); the other 206 score 0.76 | 94 / 206 | none | think | | SIM for time | | L34-36 |
| b3000 and b4500 agree on 87%: F1 0.700 when they agree, 0.310 when they differ; b1000 and b2000 agree on 75%: 0.650 vs 0.419 | 300 | none | think | | STAT | | L93-94 |
| Best possible selector between b1000 and b2000 scores 0.639; on the 38 questions where b3000 and b4500 differ, full scores 0.393 | 38 | none | | | | | L95-98 |
| First finisher beats second finisher by 1.6 to 5.8 points across ten pairs; eight of ten intervals exclude zero; b3000 + b4500: +5.0 | 300 | [+2.0, +8.0] | think | in-sample | STAT | | L105-106 |
| When two arms differ by ≥ 0.3 F1 and one run is at least twice as long, the shorter is right in 79% (98 of 124, six pairs pooled) | 124 | none | think | | STAT | | L106-108 |
| Not the 4096-token limit: without the 3 capped questions b3000 0.665, b4500 0.655, first to finish 0.684 | 297 | none | | | | | L109-110 |
| Correlation of log thinking length across contexts 0.57-0.72; minimum of two is 25% below their mean (509 output tokens vs 722 and 635) | 300 | none | | | | | L111-113 |
| Race on idle slots: 26.1 / 17.6 / 13.8 server-s per question at 1 / 2 / 4 questions; b3000 alone 30.9 / 17.9 / 11.6; b4500 alone 28.6 / 17.1 / 11.8 | 300 | | think | | **SIM** | step law extrapolated to slots with different contexts | L124-125 |
| Cost ratio to b3000: 0.84 / 0.98 / 1.19 | | [0.78, 0.91] / [0.92, 1.05] / [1.11, 1.25] | | | SIM | | L126 |
| Race F1 0.680 vs 0.659 / 0.650; against b3000 +2.1 / +2.1 / +2.0; against b4500 +3.0 / +3.0 / +2.8 | 300 | [−0.0, +4.3] / [+0.1, +4.3] / [−0.1, +4.0]; [+0.9, +5.3] / [+1.1, +5.2] / [+0.6, +5.1] | | in-sample; pair pre-specified but designed after looking at these questions | STAT | | L16, L127-128 |
| Latency at 1 question: mean 26.1 s (30.9, 28.6), p90 50.3 s (72.5, 64.0), p95 70.9 s (97.3, 78.6) | | none | | | SIM | | L130-131 |
| With the context term doubled: race 29.0 s vs 32.7 and 30.7 at 1 question; 20.4 vs 19.7 and 19.3 at 2 | | none | | | SIM sensitivity | | L133-134 |
| b1000 vs b3000: both right 156, both wrong 80, only b3000 right 53, only b1000 right 11 | 300 | none | | | | | L144 |
| "A or B" questions: 0.851 vs 0.876, −2.5; yes/no: 0.875 vs 0.818, +5.7 | 36; 16 | [−11.1, +6.1]; [−0.5, +12.5] | | | | | L148-149 |
| "When" questions: 0.483 vs 0.768, −28.5; numeric/date gold: 0.395 vs 0.681, −28.6; two relation words: 0.409 vs 0.647, −23.9 | 26; 47; 68 | [−46.8, −10.1]; [−42.7, −15.8]; [−36.0, −12.7] | | | | | L150-152 |
| Thinking at b1000 ≤ 300 tokens: 0.762 vs 0.766 (−0.4); above 1500: 0.210 vs 0.546 (−33.6) | 112; 64 | [−3.8, +3.3]; [−46.7, −20.8] | | | | | L153-154 |
| Loss by document size (under 8k / 8-15k / over 15k): −13.7 / −14.4 / −11.7 | 76 / 79 / 145 | none | | | | | L155 |
| Router out-of-fold AUC for "small arm is good enough": b1000 0.62, 10% 0.76, 5% 0.69; b3000 vs b4500 or full 0.47-0.52 | 300 | none | | out-of-fold | | 22 pre-run features | L160-161 |
| Thinking length alone predicts own answer right: AUC 0.75 / 0.71 / 0.69 / 0.74 (b1000 / b2000 / b3000 / full); combined features add 0.05-0.07 | 300 | none | | out-of-fold | | | L177-179 |
| Full wrong while b3000 and b4500 both right on 11 questions; right while both wrong on 13; the wrong run is the long one (982 vs 570 tokens; 985 vs 696) | 11; 13 | none | | | | | L197-200 |
| "Prefers the smaller context" on disjoint pairs correlates r = −0.06 to +0.22; about 5 questions improve in both pairs where chance predicts 1.5 | | one of six intervals excludes zero | | | | | L194-196 |
| By task, b3000 vs full: MuSiQue +8.2, HotpotQA −0.9, 2WikiMQA −2.1; longest-third documents +2.9; MuSiQue documents 16.4k tokens, full F1 0.503 | 100 per task | [+1.1, +15.8]; [−4.0, +9.8] | | | | per-task cells move 5-8 points on their own (L244) | L201-203 |
| Abstaining answers score 0.00-0.03 in every arm (15 questions at b3000, 35 at b1000, 62 at 5%); redo at b3000 buys +0.5 (b4500) / +1.7 (50%) / +1.0 (full) for 7-17% more server time | as given | none | | | SIM cost | above zero vs b3000 "by construction" | L209-212 |
| No-thinking answer logprob predicts its own correctness AUC 0.68-0.74, but whether thinking would improve it only 0.54-0.64 | | none | `ladder/probe-seen` | | | | L215-216 |

## C. Strong signals

| signal → target | number | n | used in a tested rule? |
|---|---|---|---|
| Finish order of two arms → which answer is better | First minus second +1.6 to +5.8; b3000 + b4500 +5.0 [+2.0, +8.0]; shorter right in 79% (98 of 124) | 300 | **Used** (race): +3.0 [+0.8, +4.9] over the hull at 1 question, marginal; dead when the server is full |
| Two budgets agree → answer right | F1 0.700 vs 0.310 (87% agree) | 300 | **Used** (agreement cascade): dead, −1.3 [−4.4, +0.5]; nothing better to escalate to (full scores 0.393 on the 38) |
| Thinking features of a run → own answer right | AUC 0.81 / 0.77 / 0.74 / 0.81; length alone 0.75 at b1000 | 300 | **Used** (post-run cascade): dead, held-out +0.2 / +0.3 / −0.7. **Unused** as a confidence score |
| Pre-run features → "10% arm is good enough" | AUC 0.76 | 300 | **Used** (router): +6.2 at k=12 in-sample, but it is task identity; cross-task held-out −0.6 |
| Thinking over 700 tokens → low F1 | 0.43 vs 0.76 | 94 / 206 | **Used** (thinking deadline): clean simulation does not beat the strict hull; proxy +5.2 [+1.8, +7.2], unmeasured |
| Thinking at b1000 ≤ 300 tokens → b1000 as good as b3000 | 0.762 vs 0.766; > 1500 tokens: −33.6 [−46.7, −20.8] | 112 / 64 | **Used** (short-thinking rule): not worthwhile |
| Answer abstains → F1 near zero | 0.00-0.03 | 15-62 | **Used** (redo on abstain): +1.7, interval includes zero against the hull |
| Question type → small context fails | −28.5, −28.6, −23.9, all intervals off zero | 26 / 47 / 68 | **Used** inside the router features: dead |
| Thinking-length correlation across contexts | 0.57-0.72 | 300 | **Used**: this is the mechanism behind the race's cost saving |
| MuSiQue: b3000 vs full | +8.2 [+1.1, +15.8] | 100 | **Unused**; one cell of twelve |
| Race cost ratio | 0.84 [0.78, 0.91] | 300 | Simulated only |

## D. Prior work named

None with a title or arXiv id. L249-250: "Novelty was not searched. Hedged requests and answer-consistency cascades are known; racing different context budgets of one question on idle slots was not checked against the literature." L221-222 names "budget forcing, early exit" as a known family for the thinking deadline. L165 mentions "the known 'absolute tokens' rule". Nothing is marked read, abstract or snippet.

## E. Self-corrections and caveats

- L30-33: oracle headroom is mostly the maximum of noisy runs (0.706 / 0.735 / 0.753 for best of 2 / 3 / 4 equal arms). This deflates every oracle in the project, including signals' +10.1 and cache's 0.725 vs 0.431.
- L205: "The honest reading of 'b3000 0.659 vs full 0.642' stays 'no loss', not 'gain'." This bears on BRIEF3 L15 and the "3000-token rule".
- L57-58: gains near 11.1 s at k=4 ("+15") are artefacts of the hull.
- L109-110: the first-finisher effect here is not a cap artefact, unlike the "shortest run wins" effect in the GSM / MMLU data (signals L60-64).
- L138-140: seed racing was judged dead earlier, but in token accounting and on tasks where long runs are productive; the data cannot separate "two different contexts" from "any two runs".
- L19-20, L247-248: everything was found and scored on the same 300 questions; split-half does not guard against families designed after looking at them, and "the race was designed that way".
- L127: the race's F1 gain against b3000 has an interval that touches zero ([−0.0, +4.3]). The headline +3.0 is against the hull, which at 1 question is b4500.
- L133-134: with the context term doubled the race still wins at 1 question but loses at 2.
- L245-246: all costs come from the step law, not from runs at those loads.
- L227-228: at writing, only the full arm existed for the fresh questions, so no true held-out check was done.
- L16-18 vs L127-128: two "+2.0" figures at 4 questions are different quantities: +2.0 [−0.4, +3.3] over the hull, and +2.0 [−0.1, +4.0] against b3000.

## F. Data files read

- As named in the report: `output/explore/reread/` (ten thinking arms, six no-thinking arms) and `output/explore/ladder/probe-seen/` (L3-4); fresh questions through the `held` argument (L227).
- (scripts) `lib.py` imports the loader from `scratch/explore/route/common.py`, which opens `output/explore/<reread|held>/<arm>/<mode>/longbench-*.jsonl` and `output/explore/reread-smoke2.jsonl`; `s6_router.py` and `s8_gate.py` open `output/explore/ladder/probe-seen/*.jsonl`; `lib.py` opens `datasets/zai-org/LongBench/data/{name}.jsonl`.

---

# Points for the project-wide review

- **Prior work is nearly absent in these five reports.** One arXiv id in total (2611.40702, cache report, snippet only, id flagged as unverified). signals, trace, cross and mine name families or nicknames at most.
- **Strong signals no tested policy used:**
  - trace: no-commit state for scheduling and budgets (AUC up to 0.884).
  - signals: one-run logistic confidence (0.79-0.81); template history for thinking correctness (0.83).
  - cross: six-configuration disagreement (0.95 / 0.82 / 0.78) as a full rule.
  - cache: previous-request latency (Spearman 0.71, AUC 0.83); similarity and margin combined.
  - mine: thinking-feature confidence score (0.81).
- **Wall-clock vs model.** No policy gain in any of the five reports is a wall-clock measurement. signals and trace count tokens; cross and mine use the step-law simulator; cache replays recorded streams. The only wall-clock facts are the step-law fit itself, recorded prompt speeds, the gate's 6.2 s, and dataset latencies.
- **Cap-sensitive results.** Every votedata conclusion in signals and trace sits under the 8192 cap. Both reports say so, and both give 16k-baseline numbers that weaken "long = wrong".
- **Replication.** Almost nothing is replicated on a second dataset. Exceptions: the no-commit predictor (votedata and 16k baseline), the thinking-gain-by-length pattern (votedata, baseline, MATH-500), and rerun noise (three benchmarks).
