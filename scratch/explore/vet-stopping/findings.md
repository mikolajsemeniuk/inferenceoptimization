# Vetting: "when to stop thinking, in GPU-seconds" (2026-12-22)

Folder: `scratch/explore/vet-stopping/`. CPU only, stdlib Python (`python3 -I <script>`), outputs saved next to each script as `*.out`.
All policy numbers are simulations on recorded runs (seed 1 of `output/votedata`, probes replayed on the recorded trace, continuation to 16k from `continue.jsonl`).
GPU-seconds come from the step law (`cross/stepmodel.json`), per request, for k busy slots; k=32 is extrapolation (the law was fitted on 1-16 slots).

## Verdict in one paragraph

The candidate as written does not hold. (i) The cost-derived probe schedule is dead on recorded data and crowded in the literature. (ii) The give-up point exists only past ~10-14k tokens, on 5-14 problems, and is worth at most 1.05-1.11x GPU time; its framing is published. (iii) No pair of methods swaps order robustly between tokens and GPU-seconds; what does change is the size of the saving. (iv) is open only as a configuration study. One thing survives with data behind it: **the saving of a tail-cutting method grows with the number of slots when counted in GPU-seconds (early exit: x1.9-2.1 in tokens, x2.0-2.2 at 1 slot, x2.4-2.7 at 12, x2.8-3.0 at 32), while a method that removes shallow tokens does not grow (no-think gate: x2.6 -> x2.8)**. A second, smaller one: the probe is an intervention, not a measurement (see A3).

## Corrections to the brief

* "Early exit keeps accuracy" holds only against the baseline capped at 8192 (truncated runs scored 0). Against real full thinking to 16k (GSM-Sym 93.0, MMLU-Pro 73.3) the untuned rule is -0.8 [-2.3, +0.3] and -2.5 [-6.7, +1.7] points (`s1_repro.py`). Reproduced exactly: 92.0% / 1124 tokens / 5.3 GPU-s and 70.4% / 1629 / 8.9.
* "A multiple-choice probe costs ~5 tokens" is false for the recorded probes (free answer after `</think>`, limit 1024). MMLU-Pro probe answers: mean 265-492 tokens, median 20 at cut 250 but 415-521 at cuts 2000-4000; 10-15% hit the 1024 limit (thinking leaks into the answer). GSM-Sym: mean 207-437 (`s0_facts.py`).
* Probe tokens are paid at depth, measured: 2.7-2.8 ms per token per 1000 tokens of own depth at 16 busy slots (law: 1.14; confounded by the other slots) (`s0_facts.py`).

## 1. Prior art

Two search agents ran 26 + 31 queries (their search budget ran out; 5 queries refused). They read papers through a summarising fetch tool. I re-opened four abstract pages myself (marked "checked"); the rest is as reported by the agents and not re-checked by me.

| element | verdict | closest papers | what is left |
|---|---|---|---|
| (i) probe schedule from cost | partly taken, heavily | **2606.30852** "When Does Learning to Stop Help?" (checked: Qwen3-8B on vLLM, picks the cheapest certified early-exit policy at the serving price; agent: 14 near-geometric checkpoints, compares 14/7/4/2-point schedules, probe cost with a price for the re-read prefix, probes capped at 48 tokens). **2612.12491** RAPS (checked: per-question probe interval from a risk estimator, stop when two probes agree, probe outputs counted, Dec 2026). 2609.09989 ("probe tax", fixed intervals 64-512). 2610.25212 (probe overhead 0.43-0.83 of trace cost). Dynasor 2412.20993 (interval swept 32-320, default 64, probe max 20 tokens, not derived). DEER 2504.15895 (probes at transition words). | a closed-form rule "probe when expected saving > probe cost"; long worked probe answers (~200 tokens; every paper caps at 10-96); depth-priced decode |
| (ii) give-up / three-way decision | partly taken | **"Stop or Restart?" FPI**, NeurIPS 2026 poster 149605 (checked: stop / continue / "diversified restart" from marginal gain vs cost; restart type and cost unit not stated on the page; no arXiv id found). Re-FORC 2511.02130 (Pandora's box, continue / terminate / switch). "Knowing When to Quit" 2604.18419 (mid-reasoning abstention to a fallback). "When More Thinking Hurts" 2604.10739 (marginal utility negative beyond 12K tokens, R1-32B). 2609.03436 (continue beats empty-prefix restart with thinking). 2504.09858 (no-think beats budget forcing under ~3k). | the third action "drop the trace and answer without thinking", compared per depth with continue and force; a measured give-up depth for Qwen3-8B; depth-priced cost |
| (iii) GPU-seconds instead of tokens, ranking changes | partly taken as an idea | **Kinetics 2506.05333** (checked: scaling law with memory-access cost; agent: KV term quadratic in length). 2505.19634 (token budget does not capture latency; sequential vs parallel reversal). 2604.06787 and 2605.17672 (DEER / Dynasor slower than full CoT in wall-clock: reversal caused by probing overhead). 2511.01866 EdgeReasoning (per-token time = m x context + n on Jetson; finds m small). **Counter-evidence: 2606.30852** (checked: "mean response time fell in proportion to generated tokens", Qwen3-8B, vLLM; agent: H100, concurrency 16). | re-costing single-trace methods under a cost that is depth-weighted and shared across a batch; scoped to bandwidth-bound hardware |
| (iv) joint sweet spot schedule x cap x slots | open in the narrow form | LASER 2606.31580 (exit threshold as a function of load; simulation, single-server FIFO). 2601.10274 (optimal thinking budget under M/G/1, Qwen3-8B). 2510.18672 (budget and batch studied separately). Dynasor scheduling. | the three-way grid measured on a real engine with a recommended point; reads as a configuration study |

## 2. Kill-tests

### a. Schedule (`s2_schedule.py`, `s2b_probelen.py`): KILLED

405 policies = 31 subsets of {250,500,1000,2000,4000} x {first, agree2, agree3, logprob >= .9/.99/.999, agree2 & logprob} x zero checkpoint. n = 600 runs / 100 problems (GSM-Sym), 480 / 120 (MMLU-Pro).

* The densest recorded schedule is the cheapest at equal accuracy for every probe length billed from 5 to 400 tokens, on both tasks, in tokens and in GPU-seconds at 1 and 12 slots. The best schedule does not move with answer length. (At 800 tokens it starts to move on GSM-Sym.) The optimum sits on the edge of the grid, so denser probing is untested.
* Why the cost argument fails: a probe and the thinking it saves are priced at the same depth, so the depth factor cancels; and the stopping probe replaces the final answer, so only non-stopping probes are waste. What a schedule really trades is accuracy (false stops), not probe cost: first probe at 250 / 500 / 1000 gives MMLU-Pro -2.5 / -0.6 / 0.0 points at x2.08 / x1.67 / x1.27 fewer tokens (`s5_sweet.py` B).
* Held-out (pick on half of the problems, 300 splits, test on the other half), floor "accuracy >= untuned on the training half":
  GSM-Sym: x1.36 fewer tokens [1.07, 1.55] and x1.40 GPU-s at 12 slots than untuned, accuracy -0.2 [-3.3, +0.7]; the pick is the untuned schedule plus the no-think answer as probe zero (144-148 of 300). Nothing from the schedule.
  MMLU-Pro: x1.32 [0.82, 2.40] at -1.9 points [-5.4, +0.4]; picks unstable (top pick 94-110 of 300 is the untuned rule itself). A move along the frontier, not past it.
* Logprob margin: useless on GSM-Sym (98% of probes have p >= .99); logprob stop at .99 loses -4.5 [-7.2, -2.0] (GSM-Sym), -4.8 [-8.8, -0.8] (MMLU-Pro).
* agree3 instead of agree2: accuracy -0.7 / 0.0, but only x1.13 fewer tokens.

### b. Give-up (`s3_giveup.py`): weak, small

Runs still thinking at depth d (seed 1), accuracy of force-now / continue to 16k / no-think restart:

| d | GSM-Sym n | force | continue | restart | MMLU-Pro n | force | continue | restart |
|---|---|---|---|---|---|---|---|---|
| 1000 | 392 | 85.5 | 89.8 | 86.0 | 380 | 65.5 | 71.3 | 60.8 |
| 2000 | 156 | 69.9 | 76.9 | 68.6 | 259 | 63.7 | 67.6 | 56.4 |
| 4000 | 55 | 54.5 | 63.6 | 52.7 | 126 | 51.6 | 56.3 | 43.7 |
| 8192 | 10 | 20.0 | 60.0 | 30.0 | 41 | 17.1 | 31.7 | 17.1 |

* Continue wins at every depth up to 8192. Points gained per GPU-second of continuing do not fall with depth (GSM-Sym at 12 slots: 0.23 at 250 -> 0.32 at 1000 -> 0.37 at 2000 -> 0.33 at 4000; same on the 16k baselines: MATH-500 0.25 -> 0.43 at 4000 -> 0.36 at 8192). There is no give-up depth below 8192.
* Past 8192 (all seeds of `continue.jsonl`; MMLU-Pro still growing, 159 rows): continue minus restart = GSM-Sym +9.4 [-8.3, +37.5] at 8192 (n=64, 11 problems), +2.1 at 9000, -2.6 at 10000, 0.0 at 12000 (n=20, 5 problems); MMLU-Pro +19.5 [+2.4, +37.5] at 8192 (n=159, 22 problems), +16.8 at 10000, +4.0 [-9.1, +21.3] at 12000 (n=75, 12 problems), -6.1 [-21.8, +7.3] at 14000. MATH-500 baseline: 0.0 at 12000 (n=14). The crossing is at 10-14k in every data set, never significant.
* Worth of the rule: cap 12000 + no-think fallback = MATH-500 85.0 vs 84.5 at x1.11 less GPU time (12 slots), MMLU-Pro 74.5 vs 74.5 at x1.05 (`s4b_ranking.py`).
* Slots: the accuracy crossing does not depend on slots. Only the price does: at 8192, continuing earns 2.0-2.2x the points per GPU-second of fresh thinking at 1 slot, 0.9-1.0x at 12, 0.8x at 32 (law-based; the numerator is the noisy +9.4 / +19.5).
* Side fact with support: a forced answer at the 8192 cap is no better than a no-think restart (20.0 vs 30.0, 17.1 vs 17.1). Raising the cap from 8192 to 16384 gives +0.7 [0.0, +1.5] and +1.2 [0.0, +2.9] points.

### c. Ranking change (`s4b_ranking.py`, `s4a_measured.py`, `s4c_lawcheck.py`): NOT SUPPORTED

* 17 simulated policies per task (136 pairs) and 12 recorded configurations on gsm8k / math500 / mmlupro (66 pairs). Pairs out of order between tokens and GPU-seconds, per data set: 0-2 at 1 slot, 0-9 at 12, 1-13 at 32. **Robust swaps (>= 95% of bootstrap resamples over problems): 0.**
* Best case: "two no-think answers agree, else full thinking" has 10.3% fewer tokens but 13% (12 slots) / 29% (32 slots) more GPU-seconds than early exit with probe zero, same accuracy 92.2 (GSM-Sym), in 62-75% of resamples. MATH-500: budget-256 has 10% fewer tokens but 28-46% more GPU-seconds than cap 4096 + no-think (93-95% of resamples), but accuracy 83.5 vs 73.5, so not a fair pair.
* Swaps are driven by a handful of runaway requests; GPU-seconds amplify the tail and are noisier than tokens.
* Measured wall time of the recorded budget runs (single runs, 12 workers): 5, 5 and 11 of 36 pairs swap, but the law predicts the opposite sign for several, and the forward simulation misses single runs by -17% to +8%. That error is as large as the differences that make the swaps.
* What is systematic: the saving factor. Early exit agree2: x1.91 tokens, x1.97 / x2.14 / x2.43 / x2.77 GPU-s at 1 / 4 / 12 / 32 slots (GSM-Sym); x2.08, x2.18 / x2.41 / x2.72 / x2.99 (MMLU-Pro). Cap 4000: x1.33 -> x1.39 / x1.71 / x1.87. No-think gate + full: x2.62 -> x2.64 / x2.76 / x2.83 (flat).

## 3. Sweet spots (`s5_sweet.py`)

| parameter | curve from recorded data | optimum? | runs that would complete it |
|---|---|---|---|
| first probe depth | 250 / 500 / 1000 / 2000: GSM-Sym -0.8 / -0.8 / -0.7 / -0.3 pt at x1.91 / x1.42 / x1.13 / x1.01; MMLU-Pro -2.5 / -0.6 / 0.0 / -1.2 at x2.08 / x1.67 / x1.27 / x1.04 | edge of the grid; MMLU-Pro hints at 500 (x1.67 at -0.6 [-4.0, +2.3]) | probes every 125 tokens up to 2000, 200 runs per task |
| probe answer cap (A3) | MMLU-Pro: cap 8-512 -> accuracy = full (+0.4 [-2.7, +3.8]) at x1.2; cap 1024 -> -2.5 at x2.08. GSM-Sym: cap <= 64 -> no saving, 256 -> x1.17, 512 -> x1.71 at -0.7, 1024 -> x1.91 at -0.8 | a real knob with a knee per task (512 on GSM-Sym) | same probes with caps 16 / 64 / 256 / 512 and with a forced "Answer:" prefix |
| thinking cap | marginal points per GPU-s positive up to 16k; cap 8192 + forced answer loses 0.7-1.2 pt; crossing vs no-think at 10-14k | "do not cap below 12k" is the only recommendation; n too small | continue the runs alive at 12k to 32k (about 90 runs) |
| agreement count | 2: x1.9-2.1 at -0.8 / -2.5; 3: x1.13 at -0.7 / 0.0 | frontier, no optimum | finer cuts make agree3 cheaper; same probe run |
| slots | steady state, law: slots needed for 90% of the throughput limit: full thinking 63-104, early exit 99-180, no-think 145-244 (mean token depth 3731 / 2076 / 1181 on MMLU-Pro) | early exit moves the useful slot count up ~1.6x; unvalidated beyond 16 slots | slot sweep 8 / 16 / 32 / 48 with `--kv-unified`, full vs early exit |

A3 in words: most of the saving and all of the accuracy loss of early exit on MMLU-Pro come from probes whose answer is 512-1024 tokens long, i.e. the model keeps reasoning inside the answer. A free probe is a shorter second attempt, not a read-out.

## 4. What survives, odds, risks, runs

| rank | claim | survives prior art? | odds a live run confirms | main risk |
|---|---|---|---|---|
| 1 | Slot-dependent "depth premium": GPU-second saving of tail-cutting methods grows with slots (x1.9-2.1 tokens -> x2.4-2.7 at 12 slots), shallow-token methods do not; token counts under-rate early exit and caps on bandwidth-bound servers | partly (Kinetics has the cost idea; nobody measured it for early exit; 2606.30852 saw no effect on H100) | 70% for the magnitude at 12 slots within +-15%; 15% for a robust rank swap | it is the known cost law applied; a reviewer may call it a corollary. Live probes may cost more than modelled (slot pinning, prompt re-evaluation) |
| 2 | Probe as intervention: probe answer cap / free vs forced-prefix probe decides both saving and loss | not searched specifically; papers cap probes at 10-96 tokens and name long answers a limitation | 50% | forced-prefix probes may simply be worse on Qwen3; closeness to "rebound" work (Thinking Inertia, ThinkDial) |
| 3 | Terminal rule: never force an answer at the cap; continue to ~12k, then answer without thinking | third action "no-think restart" not found; framing taken (FPI, Knowing When to Quit, 2604.10739) | 35% that the 10-14k crossing is significant with 32k runs | few problems reach 12k (5-14 here); effect <= 1.1x GPU time |
| 4 | Cost-derived probe schedule | no (2606.30852, RAPS) | 10% | killed on recorded data |

GPU runs, in order (rough cost on this box):

1. Smoke, 30 min: live early exit (in-place probes with `cache_prompt`, pinned slot) vs full thinking, 40 MMLU-Pro questions, 12 slots. Go if measured wall-time saving >= 1.2x the token saving (law predicts x2.7 vs x2.1).
2. Dense probes, 3-4 h: cuts every 125 tokens to 2000 then 3000 / 4000 / 6000, 200 runs per task, free probe and forced-prefix probe with caps 16 / 64 / 256 / 512.
3. Live cost validation, about 14 h per repeat (two repeats needed for the noise floor): {full, early exit agree2, agree3, cap 4000, no-think gate} x {1, 12, 32 slots}, MMLU-Pro 120 + GSM-Sym 200 questions (60 at 1 slot), `--kv-unified`.
4. Long tail, 7-14 h: continue 48-90 runs alive at 12k up to 32k (2-3 tokens/s per stream at that depth).

## Script index

| script | what it does |
|---|---|
| `lib.py`, `core.py` | loader (probes, continuation, no-think), policy simulator, cost in tokens and GPU-s |
| `s0_facts.py` | probe answer length, bare vs worked probes, logprob signal, measured ms per probe token by depth |
| `s1_repro.py` | reproduces the changelog table; effect of the terminal rule |
| `s2_schedule.py [terminal]` | 405 policies, in-sample frontier, 300 half-splits by problem |
| `s2b_probelen.py` | best schedule vs billed probe length 5-800 |
| `s3_giveup.py` | cap curve; force / continue / restart by depth; beyond 8192; 16k baselines |
| `s4a_measured.py`, `s4c_lawcheck.py` | tokens vs measured wall time of recorded runs; law error per run |
| `s4b_ranking.py` | pairs that swap order between tokens and GPU-s, with bootstrap |
| `s5_sweet.py` | probe cap, first probe depth, agreement count, slots |
