# r4-realitycheck: do adaptive policies beat the fixed frontier, and is the protocol new?

Date: 2026-12-25. CPU only, no requests to the servers. Scripts and raw outputs are in this folder
(`lib.py`, `tb.py`, `cascade.py`, `longctx.py`, `caches.py`, `hint.py`, `noise.py`, `results/*.txt|json`), papers in `papers/`.

## Verdict in five lines

1. **The hypothesis holds for policies that only re-allocate compute, but only against a COMPLETE fixed frontier.** In 8 policy
   families (thinking-budget estimate / route / ladder, two cascades, three long-context policies) no policy has a
   gain whose 95% interval lies above zero once the frontier contains every fixed knob of the server (quantisation, thinking
   budget, context budget). Gains sit between -8 and +3 points.
2. **It does NOT hold against the usual two-endpoint frontier.** The Q3 -> Q8-thinking cascade (escalate unless 3 of 3 samples
   agree) beats the cheap/strong interpolation by +1.5 points [+0.1, +2.9] at 12 slots, pooled over three tasks; the 1.7B
   cascade on GSM8K by +4.5 [+2.3, +7.0]. So what kills the gain is frontier completeness, not the cost definition.
3. **It does NOT hold for caches.** vCache beats the frontier of static thresholds by +3.3 [+2.8, +3.7] (LmArena) and
   +3.0 [+2.6, +3.4] (Classification) error points at equal hit rate, threshold chosen on half the stream. A cached paraphrase
   used as a hint gives +13.6 [+7.1, +20.7] on MMLU-Pro given a hit. These policies bring in information from earlier requests.
4. **The cost definition matters only where configurations differ in the context they carry.** On short prompts the gain of a
   policy moves by at most 0.5 points between generated tokens and server seconds at 12 slots. On long documents the cost order
   of the 10 fixed thinking arms nearly reverses (rank correlation tokens vs 12 slots -0.82; 1 slot vs 12 slots -0.22).
5. **Prior work: three of the four protocol parts are published in 2026.** The closest paper (CRE-Router, 2606.27457) already
   prices routing and cascades in compute time under concurrency, selects on train and tests on held-out, and compares with the
   best equal-cost random split. What is left is narrow: a shared-batch memory-bound box, a load sweep of the frontier, and
   the non-routing families.

## Part A. Method

* **Gain** = policy accuracy minus the accuracy of the fixed frontier at the policy's mean cost, in points. The frontier is the
  non-decreasing upper convex hull of fixed configurations measured on the same questions (a mix of two fixed arms is allowed).
* **Cost definitions.** `tok` generated tokens; `rec` recorded stream seconds in the run (prompt + decode time at the run's own
  concurrency, usually 12-16 workers); `k1 / k4 / k12` modelled server seconds at 1 / 4 / 12 busy slots: cold prefill
  (2700 / 2200 / 1500 tokens per second) plus decode steps from the step law, divided by the number of slots.
* **Intervals.** Policies without a free parameter: bootstrap over questions, frontier rebuilt in every replicate (biased against
  the policy, because the frontier is picked after the fact). Policies with a parameter ("split-half"): frontier vertices and
  the parameter chosen on a random half, both scored on the other half, 400 splits with resampling.
* **Shuffled-signal null** (cascades): the escalation signal is permuted over questions, which keeps the escalation rate.

Limits that apply to every number below:

* Server seconds are **modelled, not measured**. The law is fitted for Q8 (25 points) and Q4 (15 points). For Q6 / Q3 / Q2 and the
  1.7B model it is **extrapolated** (base step linear in file size; context term as Q4, scaled by layers for 1.7B).
* Recorded runs were about 27% slower per step than the law (older server settings), so `rec` and `k12` differ in level.
* "k busy slots" assumes all neighbours look like the request itself. Mixed traffic is not modelled.
* n = 200 per task (300 for LongBench). A single task cannot exclude gains below about 3-5 points; pooled, about 2-3.
* All routers here are training-free (self-estimate, self-consistency, self-verification, answer agreement). There is no trained
  router in the benchmark. This is the main objection a reviewer will raise.

## Part A. The table

Accuracy points over the fixed frontier at equal cost, 95% interval. "Pooled" = mean over the tasks listed.

| # | method (policy) | workload | frontier | tok | rec | k1 | k4 | k12 | token-cost verdict changes under load? |
|---|---|---|---|---|---|---|---|---|---|
| 1 | thinking budget: self-estimate (as run) | GSM8K + MATH-500 + MMLU-Pro, pooled, n=3x200 | all fixed | -0.1 [-2.2, +1.3] | +0.0 [-2.3, +1.3] | -0.1 [-2.3, +1.2] | -0.1 [-2.3, +1.2] | -0.2 [-2.3, +1.2] | no |
| 2 | same | same | budgets only | +0.2 [-2.0, +2.3] | +1.5 [-2.1, +3.7] | +0.2 [-2.0, +2.5] | +0.5 [-2.1, +3.1] | +1.6 [-2.2, +3.1] | no (grows, never significant) |
| 3 | thinking on/off router at 150 (as run) | same | all fixed | -0.7 [-2.8, +0.4] | -0.7 [-2.9, +0.4] | -0.7 [-2.8, +0.4] | -0.8 [-2.9, +0.4] | -0.8 [-3.0, +0.4] | no |
| 4 | on/off router, threshold tuned (split-half) | same | all fixed | +1.2 [-1.9, +5.7] | +1.2 [-1.9, +5.3] | +1.3 [-1.8, +5.5] | +1.3 [-1.8, +5.5] | +1.3 [-1.8, +5.3] | no |
| 5 | budget ladder from the estimate, tuned (split-half) | same | all fixed | +0.3 [-2.7, +4.0] | +0.4 [-2.9, +3.8] | +0.3 [-2.7, +4.0] | +0.3 [-2.8, +3.9] | +0.3 [-3.0, +4.0] | no |
| 6 | cascade Q3 no-think -> Q8 think, 3-of-3 agreement | GSM8K + MMLU + MMLU-Pro, pooled | two endpoints | +0.7 [-0.6, +2.0] | +2.2 [+0.7, +3.7] | +1.6 [+0.2, +2.9] | +1.5 [+0.1, +2.9] | **+1.5 [+0.1, +2.9]** | **yes: appears** (not under tokens, yes under seconds) |
| 7 | same | same | all fixed | -1.1 [-3.1, -0.4] | -0.4 [-2.7, +0.4] | -0.6 [-2.8, +0.1] | -0.6 [-2.8, +0.1] | -0.7 [-2.9, +0.0] | no |
| 8 | cascade Q3, best of 3 rules (split-half) | same | two endpoints | +0.7 [-2.0, +3.6] | +1.4 [-1.2, +4.4] | +1.0 [-1.7, +4.0] | +0.9 [-1.7, +4.0] | +0.9 [-1.8, +3.9] | no |
| 9 | same | same | all fixed | +0.5 [-3.0, +4.4] | +1.1 [-2.3, +4.9] | +0.9 [-2.6, +4.6] | +0.8 [-2.8, +4.4] | +0.7 [-3.3, +4.4] | no |
| 10 | cascade 1.7B no-think -> Q8 think, 3-of-3 | same | two endpoints | -2.2 [-4.5, -0.1] | +2.5 [+0.5, +4.6] | +1.3 [-0.7, +3.3] | +1.1 [-1.0, +3.1] | +0.6 [-1.6, +2.8] | **yes: sign flips** (negative under tokens, zero to positive under seconds, shrinking with load) |
| 11 | same | same | all fixed | -8.1 [-11.5, -5.9] | -7.4 [-11.1, -5.3] | -7.5 [-11.1, -5.4] | -7.6 [-11.2, -5.4] | -7.7 [-11.3, -5.5] | no |
| 12 | cascade 1.7B, 3-of-3 | GSM8K only | two endpoints | +1.6 [-0.3, +3.5] | +6.2 [+3.5, +9.0] | +5.0 [+2.6, +7.4] | +4.8 [+2.5, +7.3] | **+4.5 [+2.3, +7.0]** | yes: appears |
| 13 | same | GSM8K only | all fixed | -2.5 [-5.0, -0.8] | -2.0 [-4.5, -0.4] | -2.1 [-4.6, -0.5] | -2.1 [-4.7, -0.5] | -2.2 [-4.9, -0.6] | no |
| 14 | no-think probes (10% and 25% context agree -> serve, else think on 3000 tokens) | LongBench 300 | all 16 fixed | +1.4 [-2.9, +3.9] | -2.0 [-5.6, +1.1] | +1.5 [-2.5, +3.8] | +0.3 [-3.3, +2.5] | **-4.4 [-8.1, -1.0]** | **yes: disappears.** Swing tok - k12 = +5.8 [+2.0, +8.5] |
| 15 | same, nested prompts with prefix reuse (assumed, generous) | same | same | +1.4 [-2.9, +3.9] | n/a | +2.0 [-1.9, +4.4] | +2.4 [-1.1, +4.4] | +0.8 [-2.2, +3.5] | no: the swing of row 14 is the cost of re-reading |
| 16 | no-think probe family, tuned (split-half) | same | same | +2.5 [-3.2, +9.0] | -1.4 [-7.3, +5.1] | +2.5 [-3.5, +9.0] | +1.0 [-4.6, +6.3] | -4.0 [-10.1, +2.5] | direction as row 14, not significant |
| 17 | answer-agreement cascade between context budgets, tuned (split-half) | same | same | +0.3 [-5.6, +5.6] | +0.1 [-5.8, +5.3] | +0.1 [-5.8, +5.2] | +0.1 [-5.8, +5.2] | +0.1 [-5.8, +5.2] | no |
| 18 | thinking-length ladder (more context if thinking ran long), tuned (split-half) | same | same | -1.1 [-6.8, +4.2] | -1.3 [-7.3, +3.6] | -1.3 [-7.3, +3.6] | -1.3 [-7.0, +3.7] | -1.3 [-7.3, +3.3] | no |
| 19 | vCache, delta tuned (split-half) | LmArena stream, 63 796 requests | static thresholds | **+3.3 [+2.8, +3.7]** in model calls | | | | | cost definition not testable (see below) |
| 20 | same | Classification, 45 000 | same | **+3.0 [+2.6, +3.4]** | | | | | same |
| 21 | same | Search queries, 150 000 | same | +0.1 [+0.0, +0.2] | | | | | same |
| 22 | vCache on a thinking model (in-house stream, split-half) | GSM-Symbolic / MMLU-Pro, 3 repeats | static + retry | +0.4 [-2.2, +4.7] / -0.3 [-6.2, +6.0] | +0.4 / -0.3 | +0.4 / -0.3 | | +0.4 / -0.4 | no |
| 23 | vote cache, all variants (split-half) | same | same | +2.3 [-2.4, +7.8] / +3.6 [-3.2, +11.8] | +2.3 / +3.6 | +2.2 / +3.6 | | +2.0 [-1.9, +7.9] / +3.7 [-3.2, +11.9] | no |
| 24 | LLM gate only (split-half) | same | same | +1.9 [-2.4, +9.2] / +2.4 [-3.3, +9.7] | +1.3 / +2.4 | +1.7 / +2.4 | | +1.2 [-2.7, +6.4] / +2.5 [-3.8, +10.4] | no |
| 25 | cache hint, given a correct hit | GSM8K / MMLU-Pro (paraphrased prompts) | no-hint arms of the same run | +3.5 [+0.0, +7.0] / **+13.6 [+7.1, +20.7]** | same | same | same | same | no |

Notes on rows:

* Rows 19-21: the files hold only hit / correct per request, no tokens or latency (the benchmark's responses are precomputed,
  and the parquet files cannot be read here without pyarrow). Cost is "share of requests sent to the model". If every miss costs
  the same, the gain is identical under every cost definition; whether hits fall on short or long answers is not testable.
  Blocks of the stream (300) are the bootstrap unit.
* Rows 22-24: only total tokens per request are stored, so k1 and k12 are approximate (tokens split evenly over the calls).
* Row 25 is cheaper than the cheapest fixed arm, so it is compared with that arm. The earlier thinking run that filled the
  cache is not charged. With a hint from a different question the gain is zero (-1.0 [-7.1, +4.5] on MMLU-Pro).
* Not adaptive, so not in the table: trace compression, prompt compression, quantisation, KV quantisation, prefix cache,
  speculative decoding (fixed configurations; several of them are arms of the frontier above).
* Not on the same questions, not forced: thinking runs of quantised models (n=100) and KV quantisation (n=100) were left out
  of the frontier; MMLU has no thinking-budget arms; MATH-500 has no cascade.

## What contradicts the hypothesis (report first)

1. **Caches beat the fixed frontier** (rows 19, 20, 25). The claim must be restricted to policies that choose among
   configurations for one request with no memory of other requests.
2. **Cascades beat the two-endpoint frontier under server-second cost** (rows 6, 12). The self-consistency signal is real:
   shuffled-signal null p = 0.000 (1.7B, GSM8K) and p = 0.010 (Q3, MMLU). The gain vanishes only because a fixed thinking
   budget of 512 tokens or a Q4 model without thinking sits above the cascade (rows 7, 11, 13).
3. **Token cost is not always the flattering one.** For multi-sample cascades unweighted tokens punish the policy (three cheap
   samples count like strong-model tokens); server seconds are kinder (rows 6, 10, 12). The paper cannot say "gains reported in
   tokens disappear in seconds" as a general rule. It happened in one family (row 14) and went the other way in two.
4. **The one significant "disappears under load" case depends on re-reading.** Row 14 loses 5.8 points between token cost and
   12 slots because three prompts are read separately. With nested prompts and prefix reuse (row 15, assumed, not measured)
   the policy is at +0.8 to +2.4, not significant either way.
5. **On short prompts the cost definition changes nothing** (rows 1-5). Same as the earlier in-house check ("0 stable rank
   swaps between tokens and GPU seconds", `vet-stopping`) and as two published checks (CRE-Router appendix J: median ratio 1.01;
   2606.30852: time proportional to tokens).

## What supports it

* **The frontier moves with load on long documents.** Among the 10 fixed thinking arms on LongBench the cheapest arm within
  2 F1 points of the best is the 4500-token budget at 1 slot (68% of bootstrap samples) and the 3000-token budget at 12 slots
  (91%). At 1 slot a 1000-token budget costs more than a 4500-token one (34.3 s against 27.1 s, it thinks longer); at 12 slots
  it costs less (4.9 s against 7.4 s).
* **On short prompts the frontier does not move.** MMLU-Pro has the same vertices under all five cost definitions
  (Q3 no-think -> Q4 no-think -> budget 512 -> full thinking).
* **Noise floor on these tasks.** Three runs of the same greedy no-thinking configuration (same prompts, different days and
  concurrency) flip 1.0-1.5% of answers on GSM8K, 5.2-9.9% on MATH-500, 4.5-8.1% on MMLU-Pro; only 47-67% of answers are
  byte-identical. Best of two such runs gains +0.5 to +0.7 / +2.6 to +5.0 / +2.3 to +4.0 points.
* **Oracle headroom is mostly noise.** An oracle over 7 thinking budgets gives 0.895 (MATH-500) and 0.820 (MMLU-Pro) against
  the best single budget 0.850 and 0.745. If the 7 arms were exchangeable reruns, the oracle would already give 0.890 and 0.804.
  The headroom not explained by noise is about +0.5 and +1.6 points, not +4.5 and +7.5.
* **Choosing in-sample did not flatter the policies here.** In rows 4-5 and 8-9 the split-half value is above the in-sample
  one (in-sample best: -0.1 for the tuned thinking routers, -0.9 to +0.2 for the Q3 cascade against all fixed arms), because
  the frontier is also chosen on the half and loses more than the policy. All these intervals contain zero.

## Earlier in-house policies that fit the same table (numbers from `changelog.md`, not recomputed)

| policy | source | gain over fixed hull, in-sample | chosen on half, scored on half | cost used |
|---|---|---|---|---|
| verdict ladder (model says "passages suffice") | "Wersja mocniejsza" | +1.7 to +2.7, interval contains 0 | -1.3 to -2.5 | modelled server seconds |
| ladder on an in-thinking signal (start at 10%) | same | +2.0 [-0.3, +5.0] | not given | same |
| answer-agreement cascade (1000 + 2000 tokens) | `mine` | -1.3 | -2.6 | same |
| vote over 2-4 context budgets | `mine` | 0.626-0.657 against best single 0.659 | - | - |
| router before the answer (question form, length, retrieval) | `mine` | +6.2 at k=12 (task identity) | -1.4 to +3.9; leave-one-task-out -3.5 to -0.6 | same, k=12 |
| cascade on thinking features | `mine` | +1.7 | +0.2 to -0.7 | same |
| race of two budgets on free slots | `mine` | +3.0 / +2.5 / +2.0 at 1 / 2 / 4 questions | +2.3 / +1.6 / +1.4 | cost 0.84x at 1 question, 1.44-1.66x on a full server: **gain exists at low load only** |
| load-dependent thinking deadline | `r3-deadline` | latency ratio 0.99-1.22 against best fixed (Poisson) | chosen on half the problems | simulated latency; bursts: p95 -13% to -24% |
| shortest-context-first queue | `sched` | 0% at load <= 0.5, -7 to -10% at 0.9 | - | simulated latency |
| batch-noise pair as a gate | `vet-flips` | -3.4 [-6.5, -0.4] against a sampled pair | - | equal calls |
| early exit "two probes agree" | `vet-stopping` | -0.8 [-2.3, +0.3] / -2.5 [-6.7, +1.7] against full thinking | - | tokens and GPU seconds, no rank swap |
| adjudication among cheap candidates | changelog 12-22 | 61.0 against 59.8 at more tokens | - | tokens |
| oracle over context budgets | `mine` | 0.703, but best of 2 / 3 / 4 equal arms gives 0.706 / 0.735 / 0.753 | - | - |

Rows that cannot be put in the table without new work: tail handoff, template cache, pin-and-focus, loop guard, context window
during thinking (reported as accuracy drops, not as gain at equal cost).

## Part B. Prior work

All ids checked in the arXiv API (title and date match). "read" = relevant sections read by the literature sub-agent, key
sentences re-checked by me in the text; "skim" = abstract plus located passages; "abs" = abstract only.

| paper | id | status | what it already does | what it leaves |
|---|---|---|---|---|
| Cluster, Route, Escalate (CRE-Router), 2026-06, v3 2026-12 | 2606.27457 | read | Cost = "compute time ... on that hardware under concurrent requests, rather than a price per token" (vLLM, A100, up to 32 concurrent). Baselines: best single model and best random split of two models at equal cost, chosen on train, scored on test, 5 runs, bootstrap over questions x runs. Re-pricing every request at full load: median ratio 1.01. One vs two GPUs pick different routings at 11 of 15 budgets. | One server per model, no shared batch; one load level; routing and cascades only. **Opposite sign: routing beats the random split significantly at 4 of 8 budgets.** |
| Most of the LLM Routing Gap Is Task Type, 2026-08 | 2608.23023 | read | Whole matrix run twice at temperature 0: 221 of 4116 cells flip (5.37%); "both-run rule"; small wins read against that floor. | API cost, no hold-out, no load |
| The Capability Frontier, 2026-06 | 2606.26836 | read | Oracle over noisy estimates is "positively biased"; inflation up to 8.7% accuracy; debiasing | no serving |
| What Does a Routing Oracle Measure Under Stochastic Decoding?, 2026-07 | 2607.03436 | skim | Splits the oracle gap into a one-model ceiling and credit from several attempts | sampling noise, not batching |
| Opportunity Is Not Realizability, 2026-08 | 2608.08265 | skim | Best fixed model picked on the test examples invalidates paired inference; selection-valid intervals; best of 11 policies has lower limit zero | no serving cost |
| Dynamic LLM Routers are Often Misguided, 2026-10 | 2610.02762 | skim | Six commercial routers: none beats a random choice between two well-chosen models at matched cost | API cost; says it is not a latency study |
| RouterBench, 2024-03 | 2403.12031 | read | Zero router = non-decreasing convex hull of fixed models; 70/30 split | dollars; no noise; latency left as future work |
| LLMRouterBench, 2026-01 | 2601.07206 | skim | Several routers fail to beat the best single model reliably; 5 seeds | no noise floor, no load |
| When Does Learning to Stop Help?, 2026-06 | 2606.30852 | read | Certified static thinking budget against learned early exit, chosen on calibration data, 50 splits: neither better throughout; vLLM at concurrency 16 | one load level; time proportional to tokens there |
| LASER, 2026-06 | 2606.31580 | read | Load-aware exit threshold and budget in a queue simulation | no best-fixed-budget baseline, no real concurrency, no split |
| Synchronous Verified Semantic Caching, 2026-11 | 2611.40702 | skim | Compares with the linear interpolation of the static-threshold frontier, honest calibration, bootstrap; 11 of 30 points worse than static | no load |
| CascadeServe, 2024-06 | 2406.14424 | skim | A different Pareto-optimal cascade per load range ("gear plan") | not LLM-specific, no noise |
| METIS, 2024-12 | 2412.10543 | abs | Per-query RAG configuration under GPU load, reports gains over fixed configurations | **counter-evidence, not read** |
| Noise papers: 2411.00640 (error bars), 2406.10229 (variance), 2506.09501 (numerical non-determinism across batch size; the "FP32" title could not be matched to an id), 2612.01085 and 2611.29663 (greedy rerun flips on Qwen3 / vLLM) | | abs | Rerun noise, its sources, error bars | none of them links it to policy evaluation under load |

Per element of the protocol:

* **Cost in server seconds under concurrency: largely taken** (CRE-Router). Left: one box where all policies share one batch,
  with cost split by a fitted occupancy x context law. The context term is the only place where our data show the definition
  changing a verdict, and no paper found applies it to policy evaluation.
* **Select on one half, score on the other: taken** (RouterBench, LLMRouterBench, CRE-Router, 2608.08265, 2611.40702).
* **Rerun noise floor and oracle inflation: taken** (2608.23023, 2606.26836, 2607.03436; sources of flips in 2612.01085,
  2611.29663). Left: a replication on a slot engine.
* **Frontier moves with load: partly taken** (CascadeServe, CRE-Router with 1 vs 2 GPUs). Left: a measured frontier of fixed
  LLM configurations (thinking budget x context budget x precision) swept over busy slots.
* **Scope beyond model routing: open as one study.** Each family has its own paper (thinking budgets 2606.30852, caches
  2611.40702, retrieval 2501.12835), none under load, none together.

Search limits: arXiv full-text search is weak; a paper from November-December 2026 can be missing. METIS was not read.

## Probability

* A paper **section** "fixed frontier under load + noise-aware protocol", written as a replication and extension that cites
  CRE-Router, 2608.23023 and 2606.26836 as the protocol and claims only (a) the shared-batch memory-bound box, (b) the frontier
  swept over busy slots, (c) thinking-budget, context-budget and cache families, (d) "complete frontier" as the reason cascades
  stop winning: **about 40%** new and defensible. With the runs below done and confirming: about 50%.
* The same section claiming the protocol itself (cost under load, split-half, noise floor) as new: about 15%.
* A standalone paper on it: about 10-15%. The data weaken it too: the general sentence "adaptive policies do not beat the
  fixed frontier" is false for caches and for cascades against two endpoints, and the routers tested are all training-free.

## Minimum GPU runs to make it solid

| # | run | arms and questions | time | why |
|---|---|---|---|---|
| G1 | step law of the cheap models | Q3_K_M and 1.7B Q8, thinking off, the smoke script that produced `reread-smoke2.jsonl`, at 1 / 4 / 12 busy slots, short prompt and one 3000-token prompt | about 20 min | rows 6-13 rest on an extrapolated law |
| G2 | held-out no-thinking probes | `embedding-0.10` and `embedding-0.25`, thinking off, the 300 held questions (`-part held`), 12 workers | about 10 min | lets rows 14-16 be re-scored on fresh questions with the rule fixed now: probes agree exactly -> serve, else think on 3000 tokens |
| G3 | probe router run for real, with prefix reuse | one slot per question, prompts ordered so that 10% is a prefix of 25% and of the 3000-token budget; the policy of row 14; the fixed arms `b3000/think` and `b4500/think`; 300 grid questions at 12 workers, the first 100 at 4 workers and at 1 worker; cost = wall time of the run / questions | 12 workers about 1.5 h, 4 workers about 1.5 h, 1 worker about 2.5 h | decides between row 14 and row 15, and replaces the modelled cost by a clock in the only case where load changes a verdict |
| G4 | rerun floor on LongBench | `b3000/think` twice more, 300 grid questions, 12 workers | about 1.2 h | flip rate and best-of-k on the workload of G3 (skip if two reruns already exist) |
| G5 | embeddings for a trained router | bge-m3 embeddings of the 200 questions of GSM8K, MATH-500, MMLU, MMLU-Pro and the 600 LongBench questions | about 2 min | a kNN router can then be scored offline with the same code; answers "your routers are weak" |

Order by value: G2, G1, G5 (half an hour together), then G3, then G4. Without G3 the load claim rests on a model.
