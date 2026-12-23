# Vetting: "progressive thinking cache" (answer now, think later)

2026-12-22. CPU only, recorded runs, Python standard library. Folder: `scratch/explore/vet-progressive/`.

## Verdict in five lines

1. **As proposed (no-think answer first, background deepening, priority rule): reject.** On MMLU-Pro it is significantly *less* accurate than cache + early-exit thinking (policy c): -2.4 pts [-4.6, -0.5] at 9 repeats, -3.5 [-6.5, -0.7] at 3 repeats, and its gain over cache + no-think is not significant (+2.8 [-0.3, +6.1], +3.8 [-0.3, +8.1]). On GSM-Sym thinking itself is worth only +1.8 pts [-0.2, +4.0], so nothing can be shown there. The only edge over (c) is time to first answer (0.38-0.41x mean).
2. **The one original element, the priority rule for idle compute, has no measurable effect.** 11 rules x 10 settings, paired bootstrap: no practical rule beats first-in-first-out with a CI that excludes 0. An oracle that knows which entries thinking will fix gains +3 to +6 pts under overload, so headroom exists, but popularity, cheap-answer disagreement, answer length, depth and recency do not capture it.
3. **A trivial baseline beats the literal candidate on MMLU-Pro:** cache + "think 500 tokens, then forced answer", no background work at all: 69.3% at 6.5 s vs candidate 68.5% at 8.8 s (9 repeats, full load), with 1/3 of the tokens.
4. **The only form that works** is the "(or after a very short thought)" variant: the first answer is a forced answer after 500 thinking tokens and the *same* thinking stream continues in the background until two probes agree. On MMLU-Pro it matches early-exit accuracy (71.5 vs 71.0, difference +0.6 [-1.9, +3.1]) at 0.38x the mean time to answer. But its gain over the trivial baseline of point 3 is +1.7 to +2.4 pts with CIs that include 0, and on GSM-Sym it is worse than no-think-first. It is "early exit with a foreground deadline plus stale-while-revalidate".
5. **Prior art: partly taken, every component has an owner** (sleep-time compute, Krites, Cambazoglu WWW 2010, ConServe, Stint, Dynasor, ThinkJev, CLEAR). The composition is unpublished, but what is left is a measurement, and the measurement shows plateaus, not a sharp knee. Not a standalone paper.

## 1. Prior art (full tables in `priorart.md`; 41 searches, 22 abstracts read, 1 paper text)

Decision: **partly taken.** I spot-checked the abstract pages of Krites (2602.13165), ThinkJev (2610.37732) and ConServe (2410.01228) myself; the rest is from the search pass and marked there as abstract / snippet. ConServe's venue is not on its arXiv page.

| component of the candidate | status | closest work |
|---|---|---|
| serve a cheap answer first, upgrade the cache entry off-path, later requests benefit | pattern taken, exact instance not found | Cambazoglu et al., WWW 2010 (https://dl.acm.org/doi/10.1145/1772690.1772710): result cache serves stale entries, refresh uses idle back-end cycles, rate follows load, priority hot x old. Krites (https://arxiv.org/abs/2602.13165): off-path LLM judge promotes better answers, never regenerates. |
| answer first, think after, inside one request | taken, also training-free | Asynchronous Reasoning (https://arxiv.org/abs/2512.10931); ThinkJev (https://arxiv.org/abs/2610.37732): no-think answer, then thinking on the same cached prompt, answer readable at every budget, confidence stop. |
| resume (not restart) stored thinking | taken as a mechanism | ConServe (https://arxiv.org/abs/2410.01228), Stint (https://arxiv.org/abs/2611.20106): preempt and resume from KV. |
| stop deepening at answer convergence | taken | Dynasor (https://arxiv.org/abs/2412.20993), Answer Convergence (2506.02536). |
| idle work must not slow foreground | taken | ConServe, HyGen (2501.14808), Valve (2604.07874). |
| priority rule over entries | mostly taken | CLEAR (https://arxiv.org/abs/2606.03092): marginal-utility allocation across queries; Re-FORC (2511.02130); DART (2606.23181) for the disagreement term; Whittle-index cache refresh. |
| precompute in idle time | taken for contexts | Sleep-time Compute (https://arxiv.org/abs/2504.13171) and follow-ups. |

Not found: a reasoning-model answer cache whose entries are deepened after serving; popularity-weighted test-time compute; a published continue-vs-restart number. Expected review line: "sleep-time compute applied to a semantic cache with Dynasor early exit, scheduled like ConServe; the refresh policy is Cambazoglu 2010".

## 2. Simulation

### Setup and assumptions (`sim.py`, `lib.py`)

* Server: 12 slots. One decoding step gives one token to every active slot and takes 35.8 ms + 0.87 ms per active stream + 1.14 ms per 1000 context tokens held by active slots. **The law is hard-coded in `stepmodel.json` in this folder**; nothing is imported from `scratch/explore/cross/`. The shared file was overwritten around 16:03 UTC; I pinned the law at 16:04:29 and regenerated every result file after that (16:04-16:20). The first bootstrap, started before the overwrite, and its rerun are identical. 12 slots is inside the fitted range (1-16).
* Assumes `--kv-unified` (no scattered-slot penalty), prompt processing ignored, a paused slot costs nothing, resuming a paused background stream costs 0.5 ms per context token. Probes are charged as extra tokens on the same stream (forced answers are long: 207-490 tokens on average).
* Cache lookup = recorded gate verdicts (`gate.jsonl`); oracle gate changes accuracy by at most 0.2 pts (`res_gate.jsonl`). Lookup time 2.0 s for every request and policy. A request for a question whose first run is in flight waits for it (all policies).
* Entry accuracy at depth d = recorded forced-answer probe of thinking seed 1 at d; a run cut at 8192 gets the recorded forced answer.
* Streams: (a) stationary: new questions are a Poisson process, the other k-1 requests come after exponential delays, mean 600 s unless stated; questions x3 copies (MMLU-Pro 360 question instances, GSM-Sym 600). (b) shuffled: the recorded-study stream, k requests per question in random order; this is a cold-start burst (about 65% of the misses fall in the first 11% of the time at k=9).
* Load rho = arrival rate of new questions / capacity of the always-think policy (0.0412 questions/s MMLU-Pro, 0.0750 GSM-Sym). rho > 1 means always-think cannot keep up.
* 20 seeds per cell; headline differences by paired bootstrap over problems (400 replicates, n = 120 problems MMLU-Pro, 100 GSM-Sym, new arrival seed per replicate).
* Metrics: accuracy over the stream; mean and p95 time to answer; generated tokens per request; GPU busy seconds per request; stale = served from an entry whose deepening is not finished.

Policies: `think` (a), `nothink` (b), `early` (c: probes at 250/500/1000/2000/4000, stop when two consecutive agree), `adapt` (load shedding: early-exit thinking if a slot is free and nobody waits, else no-think; no background work), `prog0` / `prog1` (the candidate: no-think first, background deepening with / without the no-think answer as probe zero), `short` (think 500 tokens, forced answer, nothing else), `progshort` (`short` + the same stream continues in the background), `hybrid` (`adapt` + background deepening of shed entries), `+votes` (idle time spent on more thinking seeds).

### Static numbers (`static.py`, no queue)

| | GSM-Sym (600 variants, 100 problems) | MMLU-Pro (480 variants, 120 problems) |
|---|---|---|
| no-think | 90.5 / 264 tokens | 64.4 / 649 |
| think, 8192 + forced answer | 92.3 / 2106 | 72.1 / 3255 |
| early exit (c) | 92.2 / 1124 | 70.6 / 1612 |
| think - no-think | +1.8 [-0.2, +4.0] | +7.7 [+2.3, +13.5] |
| forced answer after 250 thinking tokens | 87.7 / 469 | 62.3 / 515 |
| forced answer after 500 | 88.5 / 702 | 69.0 / 766 |
| deepened entry, probe zero (prog0) | 92.2 / 652 extra | 69.0 / 1144 extra |
| deepened entry, no probe zero (prog1) | 92.2 / 1124 extra | 70.6 / 1612 extra |
| vote of 5 thinking seeds - one seed | +1.2 [+0.3, +2.0] | +2.7 [+0.2, +5.2] |

A forced answer after 250 thinking tokens is worse than the no-think answer on both tasks (-2.8, -2.1).

### Headline table: MMLU-Pro, stationary stream, full load (rho = 1.0), `boot.out`, `boot3.out`

Accuracy % [95% CI] / mean time to answer s / p95 s / tokens per request.

| policy | 3 repeats per question | 9 repeats per question |
|---|---|---|
| (a) think | 72.4 [66.4, 78.8] / 323 / 934 / 1153 | 72.5 [65.5, 78.9] / 298 / 926 / 393 |
| (c) early | 70.9 [63.5, 77.9] / 40.1 / 181 / 564 | 71.0 [63.7, 77.7] / 23.8 / 125 / 192 |
| adapt | 70.8 / 39.7 / 180 / 562 | 70.9 / 23.5 / 123 / 191 |
| (b) nothink | 64.6 [56.6, 71.9] / 12.2 / 46 / 226 | 64.7 [56.5, 71.6] / 6.5 / 26 / 76 |
| (d) prog0 | 66.7 / 15.0 / 60 / 626 | 67.3 / 8.0 / 33 / 212 |
| (d) prog1 | 67.4 [60.5, 74.2] / 16.3 / 67 / 790 | 68.5 [60.6, 75.0] / 8.8 / 37 / 268 |
| short (500 tokens, no background) | 69.3 [62.1, 76.4] / 13.3 / 54 / 270 | 69.3 [61.5, 76.3] / 6.5 / 33 / 92 |
| progshort | 70.9 [64.2, 76.9] / 17.8 / 71 / 712 | 71.5 [63.9, 77.6] / 8.6 / 47 / 242 |

Paired differences in accuracy [95% CI], and ratio of mean time to answer:

| difference | 3 repeats | 9 repeats |
|---|---|---|
| prog1 - nothink | +2.8 [-0.3, +6.1], 1.33x | +3.8 [-0.3, +8.1], 1.34x |
| prog1 - early | **-3.5 [-6.5, -0.7]**, 0.41x | **-2.4 [-4.6, -0.5]**, 0.38x |
| prog1 - think | -5.0 [-9.6, -0.5], 0.07x | -4.0 [-8.1, +0.3], 0.05x |
| short - nothink | +4.7 [-0.8, +10.7], 1.10x | +4.6 [-1.5, +10.5], 1.00x |
| short - prog1 | +1.9 [-1.9, +5.4], 0.83x | +0.8 [-2.1, +3.8], 0.76x |
| progshort - short | +1.7 [-0.8, +4.4], 1.34x | +2.2 [-1.3, +5.2], 1.33x |
| progshort - nothink | **+6.3 [+1.0, +11.7]**, 1.47x | **+6.9 [+1.9, +12.6]**, 1.33x |
| progshort - early | +0.1 [-2.1, +2.3], 0.45x | +0.6 [-1.9, +3.1], 0.38x |
| progshort - think | -1.5 [-5.8, +2.2], 0.07x | -1.0 [-4.6, +2.3], 0.05x |

GPU busy seconds per request (3 repeats, rho 1.0, `res_main.jsonl`): think 8.89, early 8.00, nothink 5.40, prog0 8.12, prog1 8.38. At a fixed arrival rate the server is busy most of the time under every policy, so tokens per request is the cleaner cost: the candidate uses 2.8-3.5x the tokens of no-think and 1.1-1.4x those of early exit.

GSM-Sym, same setting: think 92.2, early 91.8-91.9, nothink 90.2-90.3, prog1 90.9-91.2 (prog1 - nothink +0.7 [-0.7, +2.2] / +0.9 [-0.8, +2.8]; prog1 - early -0.9 [-2.1, 0.0] / -0.7 [-1.3, -0.1]). `short` is worse than no-think there (88.3; short - prog1 -2.6 [-4.7, -0.6]) and `progshort` loses to early exit (-1.8 [-2.9, -0.8]).

### Overload and bursts (MMLU-Pro; accuracy / mean time to answer; `boot.out`, `boot3.out`, `res_extra.jsonl`)

| setting | early | adapt | nothink | prog1 | short | progshort |
|---|---|---|---|---|---|---|
| stationary, 9 repeats, rho 2.5 | 71.0 / 164 s | 69.1 / 26.7 s | 64.7 / 7.2 s | 66.0 / 11.3 s | 69.3 / 7.0 s | 70.1 / 10.9 s |
| shuffled (cold-start burst), 12 repeats, rho 1.0 | 70.9 / 65.5 s | 66.8 / 12.1 s | 64.5 / 6.0 s | 68.5 / 6.9 s | 69.2 / 7.6 s | 71.5 / 8.4 s |

* On a stationary stream plain load shedding (`adapt`) is more accurate than the candidate at every load (prog1 - adapt: -3.4 [-6.3, -0.5] at 3 repeats and rho 1.0, -2.4 [-4.5, -0.5] at 9 repeats and rho 1.0, -3.1 [-6.8, +0.3] at 9 repeats and rho 2.5); the candidate is 2.3-2.6x faster.
* On the burst stream the candidate is ahead of `adapt` in both (+1.7 [-2.9, +6.2], 0.59x time), not significant.
* `hybrid` vs `adapt` at the same admission threshold: +0.5 to +3.8 pts, every CI includes 0 (`boot.out`).

### Null results

* **Priority rules** (`boot2.out`; paired, vs first-in-first-out; MMLU-Pro and GSM-Sym, rho 1.5-4.0, stationary and burst): last-in-first-out, popularity, shortest / longest no-think answer, cheap-answer disagreement (charged and free), least-deepened-first, disagreeing-probe-first, screen-then-deepen, popularity x disagreement. Largest practical effect: free disagreement signal +1.0 [-0.2, +2.5] (MMLU-Pro, rho 2.5); when the second cheap run is paid for: +0.2 [-1.4, +1.6]. Least-deepened-first hurts on GSM-Sym at rho 4 (-2.0 [-4.2, 0.0]). Oracle: +6.1 [+3.4, +9.0] (MMLU-Pro, 9 repeats, rho 2.5), +5.7 [+2.7, +8.8] (rho 4.0). At rho <= 1 the free rules are within 0.1 pts of first-in-first-out because the backlog is empty, and paying for the second cheap run costs 0.6-0.8 pts. Zipf popularity stream: popularity rule +0.1 to +0.4 (`res_prio.jsonl`).
  The disagreement signal itself is real: entries whose two cheap answers differ gain +21.4 pts from deepening (n=70) vs +3.7 (n=410) on MMLU-Pro; but they need 3119 vs 1355 background tokens and the second cheap run costs 649 tokens per entry.
* **Allowance per repeat** ("compute proportional to popularity", `res_budget.jsonl`): never better than unlimited deepening; deepening only after the second request saves the wasted work on singletons (648 vs 1795-2260 tokens per request at 1 repeat) and costs 1.0-1.5 pts at 3 repeats.
* **Idle-time votes** (more thinking seeds for an entry, breadth first; `res_lowload.jsonl`, `boot3.out`): -1.4 to +0.9 pts across loads from a 95% idle server to full load, no CI above 0, at 4-7x the tokens. Dead.
* **Continue to 16384 in the background**: +0.0 to +0.2 pts (`res_budget.jsonl`).

## 3. Sweet spots (MMLU-Pro unless stated; curves given as tables, from `res_*.jsonl`)

**First-answer depth** (9 repeats, rho 1.0; accuracy / mean time to answer s; `res_variants.jsonl`):

| thinking tokens before the first answer | no background | + background continuation | GSM-Sym: no background / + background |
|---|---|---|---|
| 0 (no-think) | 64.6 / 6.6 | 68.3 / 8.7 | 90.3 / 3.3, 91.5 / 3.7 |
| 250 | 62.0 / 4.8 | 68.5 / 5.7 | 87.9 / 4.3, 91.0 / 4.8 |
| 500 | 69.1 / 6.5 | 71.6 / 8.5 | 88.4 / 5.8, 91.0 / 6.9 |
| 1000 | 69.1 / 10.2 | 71.5 / 16.5 | 90.1 / 9.6, 91.3 / 12.8 |
| 2000 | 71.4 / 19.2 | 71.5 / 35.9 | 91.2 / 16.5, 91.6 / 23.4 |

Knee at 500 on MMLU-Pro; 0 is best on GSM-Sym; 250 is a trap on both. The best value depends on the task, and the gaps are inside the CIs.

**Idle budget per entry** (thinking tokens; 9 repeats, rho 0.5; `res_budget.jsonl`):

| budget | 250 | 500 | 1000 | 2000 | 4000 | 8192 | 16384 |
|---|---|---|---|---|---|---|---|
| prog0 accuracy | 62.1 | 67.5 | 66.6 | 67.3 | 67.3 | 67.4 | 67.4 |
| prog1 accuracy | 62.1 | 67.5 | 67.6 | 68.4 | 68.5 | 68.6 | 68.6 |
| prog1 tokens per request | 137 | 199 | 228 | 246 | 260 | 267 | 274 |

A plateau from 500 (prog0) or 2000 (prog1); a cliff below 500. No knee beyond "do not stop at 250".

**Slots open to background work** (prog1, 9 repeats; accuracy / stale %; `res_budget.jsonl`):

| slots | 1 | 2 | 3 | 4 | 6 | 8 | 12 |
|---|---|---|---|---|---|---|---|
| rho 0.5 | 64.8 / 77 | 67.9 / 20 | 68.5 / 11 | 68.6 / 9 | 68.6 / 9 | 68.6 / 9 | 68.6 / 9 |
| rho 1.5 | 64.6 / 81 | 64.8 / 77 | 65.1 / 71 | 65.5 / 62 | 67.0 / 36 | 67.6 / 23 | 67.9 / 19 |
| rho 4.0 | 64.6 / 81 | 64.7 / 79 | 64.7 / 77 | 64.8 / 76 | 64.9 / 73 | 65.0 / 72 | 65.0 / 72 |

The knee moves with load (3 slots at rho 0.5, 8 at rho 1.5, none at rho 4): no single recommendation.

**"Idle slots" are not idle compute on this box** (`res_extra.jsonl`, 3 repeats): background streams lengthen the foreground no-think run from 25.2 / 26.0 / 26.9 s to 29.0 / 35.0 / 42.5 s at rho 0.5 / 1.0 / 1.5 (+15%, +35%, +58%). Running background work only on an empty server removes the slowdown but leaves 14% / 51% / 58% of answers stale and the accuracy gain falls to +3.0 / +0.4 / +0.1 pts.

**Load** (9 repeats; prog1 - nothink in pts, stale %; `res_main.jsonl`): rho 0.25: +4.1, 8% | 0.5: +4.0, 9% | 0.75: +3.9, 9% | 1.0: +3.7, 10% | 1.5: +3.3, 19% | 2.5: +1.1, 59% | 4.0: +0.4, 72%. Knee between 1.5 and 2.5, where background demand exceeds the capacity left over.

**Repetition** (rho 1.0; prog1 - nothink): 1 repeat: 0.0 (and 3.5x the tokens) | 2: +2.4 | 3: +3.3 | 5: +3.4 | 9: +3.7 | 12: +3.8. Saturates at about 3; never closes the gap to early exit (-4.1 at 2 repeats, -2.3 at 12).

**Gap between repeats** (9 repeats, rho 0.5; prog1 - nothink; `res_tau.jsonl`): mean gap 10 s: -0.2 | 30 s: 0.0 | 120 s: +1.3 | 600 s: +4.0 | 3600 s: +5.2. The repeat has to come later than about 2-3 thinking times.

Sensitivity: with the wrong cost-law fit that was briefly in the shared file (a = 45.4 ms, b = 0; kept only as `stepmodel_alt.json`), accuracies move by at most 0.2 pts and times by 5-18%; no ordering changes (`res_main_alt.jsonl`).

## 4. Verdict

* **Is there a real, new, defensible contribution?** No, not as a standalone topic. The literal candidate reduces to "serve the no-think answer, then recompute with early exit"; against policy (c) it has no edge in accuracy (it is significantly worse on MMLU-Pro) or in tokens, only in time to first answer, and a fixed 500-token budget gives the same latency with higher accuracy and no background machinery.
* **What is original after the prior-art search:** (1) the priority rule: measured null; (2) "foreground deadline, the same stream continues in the background and upgrades the entry": unpublished as an instance, but it is ThinkJev + stale-while-revalidate + ConServe-style resume, and its increment over a fixed budget is +1.7 to +2.4 pts, not significant at n = 120; (3) measurements with no published twin: the 250-token trap, the task-dependent first-answer depth, the foreground tax of background streams (+15% to +58%). These are supporting observations for another paper.
* **Probability that a live run confirms the simulated numbers:**
  * time-to-answer ratios between policies within 25%: about 65% (the law is validated at full load only; preemption, restore, probes as separate requests and `--kv-unified` at partial load are not);
  * MMLU-Pro ordering nothink < short < progshort ~ early in direction: about 70%; progshort significantly above nothink: about 65%; progshort significantly above short: about 15% at 120 problems, about 50% at 480;
  * literal candidate reaching early-exit accuracy: under 5%; significantly above no-think at 120 problems: about 35%;
  * any practical priority rule with a significant gain: under 10%;
  * anything on GSM-Sym: under 10% (no headroom).
* **GPU runs that would settle it** (Qwen3-8B Q8_0, 12 slots, `--kv-unified`):
  1. Smoke, 2-3 GPU-hours: gateway prototype on 30 MMLU-Pro questions x 4 phrasings at rho 1.0: 500-token thought + forced answer in the foreground, continuation of the same slot in the background (slot kept or slot save / restore), probes as a second request. Check: continuation reproduces the recorded answers, foreground slowdown matches the law (+35% at rho 1.0), time to answer within 25% of the simulation.
  2. Minimum confirmation, 8-10 GPU-hours: nothink, short, early, progshort, prog1 at rho 1.0 and 2.5, 9 repeats, 120 questions (about 1.6 hours per policy).
  3. Full matrix, about 50 GPU-hours: the same five policies x rho 0.25 / 1.0 / 2.5 x 3 and 9 repeats.
  4. Statistical power, about 20 GPU-hours: record no-think, thinking seed 1 and probes for 360 more MMLU-Pro questions x 4 phrasings (about 7.8 M tokens); then the accuracy claims can be settled offline.
  My recommendation: do not spend more than run 1 on this candidate.

## Risks and limits of this vetting

* 120 MMLU-Pro and 100 GSM-Sym problems: every accuracy difference under about 4 pts is inside the noise.
* One model, two tasks, one thinking seed with probes; the entry is always deepened along the first requester's phrasing.
* The stationary stream uses each question 3 times as separate instances; this steadies the queue, not the accuracy estimate (the bootstrap resamples the 120 problems).
* Gate latency (2.0 s) and probe cost model are assumptions; they are the same for all policies.
* Search results were read at abstract level except Cambazoglu 2010.

## Files

| file | content |
|---|---|
| `priorart.md` | prior-art tables |
| `prep.py`, `data_*.json` | compact per-variant tables built from `output/votedata` and `output/explore/trajectory` |
| `lib.py` | entry timelines from recorded probes (deepening, short first answer, votes) |
| `sim.py`, `stepmodel.json` | queue simulator, pinned cost law |
| `static.py`, `static.out` | static accuracy / tokens by budget and rule |
| `run.py`, `res_*.jsonl`, `report*.py` | sweeps: `main`, `shuf`, `prio`, `budget`, `tau`, `extra`, `variants`, `lowload`, `gate`; `res_*_alt.jsonl` = sensitivity |
| `boot.py`, `boot2.py`, `boot3.py`, `boot*.out` | paired bootstrap over problems: headline, priority rules, short-thought variants |
