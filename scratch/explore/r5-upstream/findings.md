# r5-upstream: what the engines gained in the last three months, and what a gateway can do with it

Date 2026-12-25. CPU only. No request was sent to any local server; nothing was run on the GPU.

## Verdict

* **No new method.** In the window 2026-08-15 .. 2026-12-25 llama.cpp, vLLM and SGLang gained no serving primitive that lacks a paper. The engines are implementing the literature (shared prefixes, KV preemption, disk tiers, cache-aware admission), not running ahead of it. Every gateway policy these primitives enable is a published family.
* What is unpublished is narrower: **how this engine's kernels actually read rows that several readers want in the same step.** Three code paths (shared prompt cells, the in-place quantised kernel, a slice over the union of sequences) are the same question, and our own smoke rows already hold a number for it (12 readers of the same rows cost about 3 reads, 4 readers about 1.2).
* Three measurement-grade candidates follow. Honest chance that any of them is accepted as "the novelty" of the paper: about 8-10%. Chance that candidate 1 becomes a defensible section (a corrected model with a measured constant): about 30%.
* **The benchmark does not have to move to a newer build.** Two of three experiments run on b12444. A side image (as was done for `:fork`) is enough for the rest, about 1.7 GPU hours.

## How sources were read

* **llama.cpp source, verified by me:** tag b12444 (`scratch/explore/r4-workloads/results/llama.cpp`, commit 47fe133) and master b13712 (commit 0376b39, 2026-12-25, cloned to `results/llama.cpp-master` with history back to 2026-08-10, 3354 commits). Build numbers below are computed from commit counts (HEAD = b13712) and agree with the release tags b12059, b12889, b12902.
* **Pull requests:** #32358, #33562, #31802, #32520, vLLM #54625, SGLang #35637 were read through a fetch tool that summarises the page ("via fetch tool"); quotes are as returned by it. Other PRs are known by title and state from the GitHub search API ("title only").
* **vLLM and SGLang:** release notes of v0.31.0 .. v0.36.0 and v0.5.22 .. v1.0.1 from the GitHub releases API, filtered by keyword ("release notes"). No source was read.
* **arXiv:** every id cited here was confirmed through the arXiv API (`arxiv_ids.py`). Read level is given per paper; where I rely on an earlier agent's reading I say so.

## 1. Inventory

### llama.cpp, inside the window

| primitive | since | what it does | state it exposes or lets a client change | verified |
|---|---|---|---|---|
| `kv_rows` (PR #29510) | b12059, 2026-11-03 | In a unified cache each sequence attends over its own list of cells instead of a mask over the whole pool. Env `LLAMA_KV_ROWS_DISABLE` returns to the dense mask | none directly; it decides what a decode step reads | source, both builds |
| Shared-prefix prompt across slots (PR #32358) | b13445, merged 2026-12-17 | A new request waits for a **busy** slot that has, or will have, the start of its prompt, then takes those cells by `seq_cp` (no copy). On by default with `--kv-unified`; log line "prompt sharing between slots is enabled" | implicit: any two requests with `cache_prompt` and a common prefix; needs a gain of 256 tokens, an active donor task, `kv_rows`; off with `--context-shift`, `--cache-reuse`, sliding window | source (master) + PR via fetch tool |
| same, live donor | b13445 | The donor's prefix is matched against its live token list, which includes what it has generated so far (`select_donor`, `n_done`) | a request whose prompt continues a running generation gets the running stream's cells | source, **not run** |
| KV preemption (PR #33562), `--kv-unified-preempt` | b13482, 2026-12-18, default on | When the unified pool is full, the newest request that holds cells is paused, its cells freed, its tokens recomputed later; no token lost | metrics `kv_preemptions_total`, `kv_preempted_tokens_total`; victim rule is fixed (newest); groups from `n_cmpl` and media requests are not paused | source + PR via fetch tool |
| Disk prompt cache (PR #32303), `--cache-disk` | b13372, 2026-12-16 | Prompts dropped from the RAM cache go to files and survive a restart; loaded when the match is at least `--cache-disk-min-tokens` (1024) better | `--cache-disk-max-size`, `--cache-disk-min-tokens`, `prompt_cache_disk_*` metrics. "While a large state is written or read, the other requests wait" | README of master |
| Quantised K/V read in place through `kv_rows` (PR #32520), row-limited conversion (PR #33427) | b12889 / b12902, 2026-12-01 | With `--kv-unified` and q8_0 / q4_0 / bf16 K/V and one token per sequence, the vector kernel reads the listed rows without converting the pool to f16 | `-ctk/-ctv` become usable with `--kv-unified` | dispatcher read in master (`fattn.cu` 1070-1087) + PR via fetch tool |
| Tile kernel for q4_0 / q8_0 K/V (PR #31234) | b13267, 2026-12-14 | Dequantises K/V blocks inside the kernel; selected on AMD RDNA3/4 only | nothing on this machine | source (dispatcher) |
| Fused dequantisation in the tensor-core kernel (PR #31802) | **open draft** | Would read quantised K/V once per KV head; reports +5..+60% decode at depth against master. Maintainer: "adds a lot of complexity ... that I don't want to maintain" | not available | PR via fetch tool |
| `--slot-attach` (PR #30970) | **open** since 2026-10-22 | Prefix cells shared with idle donors too | not available | title + r4-forkprior |
| Context checkpoints: reference-counted (#30137), kept across slot save/restore (#26004), thinned (#34101), no re-verify at temp 0 (#33373) | 2026-10-08 .. 2026-12-08 | Only for hybrid / sliding-window models | not relevant to Qwen3 | commit log |
| `/v1/systemone` and decision models (PR #29818); children with their own prompt and a shared prefix (`n_tokens_shared`) | 2026-10-02, in b12444 | Typed questions (choice, score, yes/no) about a state, answered by a dedicated decision model in one pass | a new kind of cheap judge; needs a decision model, none on disk | README + pickaxe; **not run, models not checked** |
| `/metrics` and `/slots` readable during a decode (PR #27041) | 2026-08-14, in b12444 | Live slot state while the server is busy | k and context per slot for a gateway | commit log |
| Embedding span pooling `pool_groups` (PR #34451) | b13699, 2026-12-24 | One pass over a text, one pooled vector per span (late chunking) | cheaper passage embeddings for retrieval | README of master |
| Speculation: `--spec-type` list (draft-simple, eagle3, dflash, dflash2, dspark, lilicorr, mtp, ngram-cache, ngram-simple, ngram-map-k, ngram-map-k4v, ngram-mod), `--spec-synth-len/-rates`, logprobs with speculation, saved n-gram cache | mostly before b12444; lilicorr 2026-10-15, DFlash2 2026-08-27 | Drafts of all slots are verified in the same step as normal tokens | server flags only. **Per-request `speculative.*` fields are still compiled out** in master (`server-schema.cpp` 200-229) | source, both builds |
| `--kv-offload-dir` (PR #34174) | 2026-12-21 | K/V of sparse-attention layers in a mapped file | not for Qwen3 | commit log |
| Open, title only: #34359 timings split into reasoning and answer; #33177 disable `--cache-idle-slots` by default with unified KV; #34323 evict ranked sessions when the pool is full; #29738 session-keyed slot save/restore; #35570 cache and slot fields in `/props`. Closed unmerged: #32219 request `priority` | - | - | - | title only |

### llama.cpp, older but asked about

| primitive | since | note | verified |
|---|---|---|---|
| `reasoning_control: true` + `POST /v1/chat/completions/control` (`reasoning_end`) | PR #23971, 2026-06-02 | ends the reasoning block of a running request | README + source, both builds |
| Reasoning budget sampler: `--reasoning-budget N`, per request `reasoning_budget_tokens` / `thinking_budget_tokens`, `reasoning_budget_message`; `reasoning_effort` levels (2026-10-27) | PR #20297, 2026-03-11 | token budget enforced in the sampler | source (master) |
| `n_cmpl` | PR #17775, 2025-12-06 | children take the parent's prompt by `seq_cp`; the server clears child prompts at release (still in master) | source + r4 |
| Host prompt cache `--cache-ram`, `--cache-idle-slots` | #20993 / #21741, 2026-04 | idle slots saved and cleared at every launch | r4-workloads, source |
| Context shift, `n_cache_reuse`, slot save/restore, `logit_bias`, `t_max_predict_ms`, `n_indent`, `backend_sampling` | old | all per request except context shift; sharing (#32358) switches itself off with context shift or cache reuse | source (schema field list) |

### vLLM and SGLang (release notes only), counterpart or contrast

| engine, release | primitive | counterpart in llama.cpp |
|---|---|---|
| vLLM v0.32.0 (2026-10-18) | cascade attention **removed**; `/v1/systemone` added | by r4-forkprior's source check neither vLLM nor SGLang now reads a shared prefix once; llama.cpp master should reach the 66 ms level without a patch (expected, not yet measured on master) |
| vLLM v0.31.0 (2026-10-05) | `--max-num-active-seqs`, adaptive `--long-prefill-token-threshold`, atomic admission of `n > 1` | slots; `-b` is the only prefill chunk control |
| vLLM v0.34.0 (2026-11-16) | `--cache-aware-admission-window` (#54625, via fetch tool: +2..5% p90, prefill side only); `thinking_token_budget` on `/v1/responses`; aborts handled while waiting for output | none (FIFO plus slot similarity); `reasoning_budget_tokens` |
| vLLM v0.35.0 / v0.36.0 (2026-12) | `/v1/decisions`, `/inference/v1/abort_requests`; KV offload on preemption ("opt-in preemption store trigger"), GDS file tier; native FP8-KV attention | `/v1/systemone`; preemption by recompute only (#33562); `--cache-disk`; in-place q8_0 / q4_0 in the vector kernel |
| SGLang v0.5.23 (2026-11-02) | `--prefill-decode-interval` gated on running batch size; goodput in `bench_serving` | none |
| SGLang v1.0.0 (2026-12-04) | sessions with branching ("append with the turn's `rid` to branch"), `/pause_generation`, checkpoints "only at fork points" | live-donor sharing (#32358) is the nearest; no pause endpoint |
| SGLang v1.0.1 (2026-12-22) | UniBoost schedule policy (#35637, via fetch tool: prefill-side, no thinking), `lpm` with priority | none; a gateway is the only place for ordering on llama.cpp |

## 2. Three code facts that the candidates rest on

All read in the source of both builds unless marked; none was run by me.

1. **A decode step with unequal token counts per slot is one slice over the union of cells.** `llama_kv_cache::get_n_kv_slices` gives one slice per sequence only if every sequence brings the same number of tokens; otherwise "a single slice over the cells of all the sequences of the ubatch". For a union slice `get_seq_cells` ORs the sequences' bit sets, so **a cell shared by several sequences is listed once**. With a unified cache the batch is split by `split_simple`, so nothing re-equalises the runs. Unequal runs arise when slots carry drafts of different length (`handle_last_sampled_token` adds the sampled token plus that slot's draft) and when one slot is still reading its prompt.
2. **Measured in round 4, one run per cell** (`output/explore/fork-smoke.jsonl`, `fork-patched.jsonl`; recomputed in `gains.py`): with one slice per sequence, k sequences that list the same 11.5k cells do not pay k reads. Effective reads of the shared part: 1.0 at k = 1, 1.15-1.26 at k = 4, 2.7-3.1 at k = 12. Under the dense mask: 0.8-0.9 at 4 and 0.7-1.0 at 12 (values below 1 show the error of the residual method, about +-0.2). Shape between 4 and 12 is unknown: three points.
3. **The in-place quantised kernel is the same situation with 4 readers.** The vector kernel runs one block per query head; Qwen3-8B has 4 query heads per KV head, so 4 blocks read the same rows in the same step (r4-mechanism, `fattn-vec.cuh`). On master this kernel is taken for q8_0 / q4_0 with `--kv-unified` when each slice has one token (`Q->ne[1] == 1`); with drafts the step falls back to the tensor-core kernel with a row-limited conversion.

## 3. What each primitive lets a gateway do, with numbers from the law

Law: `step_ms = 36.1 + 0.37 k + 0.611 x (thousands of cells read)`; prefill 2700 / 2200 / 1500 tokens/s at 1 / 4 / 12 busy slots. All numbers from `gains.py` (`out_gains.txt`); they are model numbers unless marked measured.

| primitive | policy or rule it enables | expected gain at 1 / 4 / 12 busy slots | status |
|---|---|---|---|
| Prompt sharing (#32358), stock | many askers of one 11.5k document read it once and share cells | step 1.00x / 1.41x / 1.97x against own copies (measured 1.00 / 1.41 / 1.90 on the patched b12444); burst wall time with 700 generated tokens 0.99x / 1.79x / 3.63x | method taken (Hydragen, PAT, Read Once Answer Many); measurement open |
| same, against private 3.2k retrieval | share the document or retrieve per question | step: 43.8 / 47.4 / 65.1 ms shared against 38.7 / 46.4 / 66.9 ms retrieved: **a tie from 4 askers up on the stock path**; the gain is in reading (4.5 s against 5.8 / 25.6 s), so wall time 0.81x / 1.02x / 1.45x. With read-once (dense or union) the step also wins at 12: 51.4 ms | crossover unclaimed (r4-forkprior); stage 1 is measuring it |
| same, live donor | fork a forced-answer probe or a branch from a running thought without reading | probe cost 1.8 / 2.2 / 3.1 s -> about 0.03 s | early exit is Dynasor 2412.20993, 2606.30852, RAPS; dead in our data for accuracy, not for cost |
| same, racing seeds | race of 2 on shared cells | server time 0.91x / 0.95x / needs 24 slots (3.6k context) | First Finish Search 2505.18149, SART 2505.13326; under 10% |
| same, admission order | admit the queued request whose document is already in service | bounded by the first row times the overlap of askers | DLPM 2501.14312, SGLang `lpm`, vLLM #54625, Preble 2407.00023 |
| KV preemption (#33562) | size the pool for the mean thinking length, not the worst case | 0 at 1 / 4 / 12: the pool (240k cells, 35 GB) is not binding for an 8B model here | 2607.16892, Stint 2611.20106, RampMeter 2612.38927, vLLM since 2023 |
| Disk cache (#32303) | load a document's state or read it again, by load | saves 4.3 / 5.2 / 7.7 s of reading per reused document; the load blocks all k streams | Cake 2410.03065; the main workload has one question per document |
| Quantised K/V in place (#32520) | KV precision as a lever for independent requests | context coefficient 0.611 x bytes ratio x effective reads of 4 head blocks. q4_0 at 12.6k: 1.13 / 1.41 / 1.81x if 1.26 reads; 1.10 / 1.32 / 1.59x if 1.65; 0.98 / 0.95 / 0.92x if 4. q8_0: 1.06 / 1.18 / 1.30x; 1.02 / 1.06 / 1.09x; 0.84 / 0.66 / 0.56x | lever published as such (GAAC 2610.38210 on this machine class, 2611.30027); the number for this kernel is open |
| Unequal runs -> union slice (drafts) | switch speculation on for sharers to get the read-once level | per step, before any accepted token: 1.00x / 1.04x / 1.29x with free drafts, 0.90x / 0.93x / 1.17x with 12 draft tokens in the step. Strangers pay +10% (66.9 -> 73.8 ms at 12 x 3.6k) | not found anywhere; engine-specific |
| Speculation in general | drafts are cheap on a bandwidth-bound machine | break-even acceptance per draft token 1.0% / 3.2% / 6.6% at 3.6k context | TurboSpec 2406.14066, Nightjar 2512.22420, MagicDec 2408.11049, 2610.34440; a gateway cannot set draft length per request |
| `reasoning_end`, reasoning budgets | cut thinking of running requests by load | none over the best fixed budget (r3-deadline) | LASER 2606.31580, Weir 2612.28028 |
| `/v1/systemone` decision models | a one-pass judge as router or stop signal | not computed: no model on disk | at least 12 arXiv papers on "System 1 decision models" since 2026-10 (2610.33775, 2611.00505, 2611.16961, abstracts only); routers do not beat the fixed frontier in our data |
| `pool_groups` | late-chunked passage embeddings for the 3000-token rule | within the 3-point noise | Late Chunking 2409.04701 |
| `/slots` during decode | exact k and context for admission by predicted step time | none by itself | SLO admission is a crowded area; configurator vetted earlier |

## 4. Candidates

Ranked by "new AND confirmable on this machine".

### 1. A step law with a reader factor (corrected model, measurement)

**Mechanism.** The context term is not "cells x sequences" and not "unique cells": rows wanted by n readers in the same step cost rho(n) reads, with rho between 1 and n, set by the kernel path. One measured curve rho(n) then predicts three things that today look unrelated: the decode gain of upstream prompt sharing, the speed of the in-place quantised kernel (4 head blocks), and the gap between the default and the read-once path.

**Primitives.** PR #32358 (b13445) for the stock sharing level; `n_cmpl` on b12444 for the curve itself; PR #32520 (b12889) for the quantised path.

**Expected.** Table above: stock sharing 1.41x / 1.97x per step at 4 / 12 askers; share-or-retrieve is a tie in the step from 4 askers up and is decided by reading (wall 1.02x at 4, 1.45x at 12). The arithmetic rule `k* = C_doc / C_sel = 4` that a reviewer would write gives the right number for the wrong reason on the stock path.

**Closest prior work and what is left.**

| paper | read level | what it has | what is left |
|---|---|---|---|
| PAT 2511.22333 | read by r4-forkprior | the two levels on an A100: shared physical blocks already cut latency by 67% through cache reuse, read-once packing is 1.7x better | no law, no slot engine, no unified memory |
| RelayAttention 2402.14808 | read by r4-forkprior | counts `b(s+c)d` against `sd + bcd` | only the two extremes |
| Read Once, Answer Many 2611.15130 | read by r4-forkprior | same workload, kernel mask, offline | no partial level, no retrieval comparison |
| 2610.34440 (MoE speculation) | abstract only | the same form for expert weights: bytes each kernel requests over its effective bandwidth, share of bytes against ratio of bandwidth, fitted on llama.cpp | not K/V, not sequences sharing cells |
| llama.cpp PR #32358 | via fetch tool | wall time -16..-39%; reviewer: "Decode speed with 60k tokens in context is unchanged" | no decode gain claimed or measured |

So the form is published twice (RelayAttention for the extremes, 2610.34440 for weights); a fitted rho(n) for K/V on a slot engine and its two consequences are not. This is the leftover that r4-forkprior named, made sharper: one curve, three predictions, two of them written here before any measurement.

**Experiment.**

* E-B, **b12444, stock image**, about 20 min. Server `--kv-unified --cache-ram 0`, then the same with `compose.dense.yaml`:
  `python3 -I scratch/explore/r5-upstream/upstream_smoke.py http://localhost:8101 rows ncmpl 1,2,3,4,6,8,10,12 1.0,0.5`
  Gives rho(k) at two document lengths on both paths. Kill the "one curve" claim if rho at k = 4 and 12 differs by more than 0.4 between the two lengths.
* E-D, **side image b13712** (`docker build --build-arg LLAMA_CPP_VERSION=b13712 -t inferenceoptimizationbench-llama:b13712 .`, `compose.master.yaml`), about 20 min build + 45 min. (a) refit the law: `scratch/explore/reread/smoke2.py <url> master-f16 12,4,1`; (b) stock sharing with no patch and no primer: `upstream_smoke.py <url> master burst,separate 12,4 1.0`; check `prompt_n` (one slot about 11.5k, the rest under 100) and the log line "prompt sharing between slots is enabled". Kill if `tok_ms` of `burst` at 12 is above 0.67 x `separate` (expected 0.52).
* Accuracy and wall time: stage 1 already running (`separate`, `fork-rows`, `fork-dense`, `select-b3000`, `union-b3000`). Nothing to add.

**Probability.** rho(n) measurable and stable: 75%. Accepted as a new section-level result: 40%. Both: **about 30%**. As the headline novelty of the paper: about 8%.

### 2. Drafts as the stock switch to the read-once level (decision rule, engine-specific)

**Mechanism.** When slots carry drafts of different lengths, the step becomes one slice over the union of cells and shared cells are read once, which is the level that today needs the debug variable `LLAMA_KV_ROWS_DISABLE` (and that upstream sharing excludes, because it requires `kv_rows`). So for askers of one document, n-gram speculation should pay twice (accepted tokens and cheaper steps), while for strangers it only adds the draft rows.

**Primitives.** `--spec-type ngram-*` (in b12444) + shared cells (`n_cmpl` on b12444, #32358 on master).

**Expected.** At 12 sharers of 11.5k: 65 ms -> 50-56 ms per step (1.17-1.29x) before counting accepted tokens; nothing at 1-4 sharers; strangers +10% per step with 12 draft tokens. Break-even acceptance per draft token at 12 slots: 3-7%.

**Closest prior work.** TurboSpec 2406.14066 and Nightjar 2512.22420 (draft length by load, read in parts by r3-idle), MagicDec 2408.11049 (long context x batch), 2612.29477 (abstract: verified positions erase other gains under batching), 2610.34440 (abstract: best draft length from bytes and bandwidth, llama.cpp). None has shared cells. arXiv searches for speculation with a shared prefix returned DeFT 2404.00242 (tree attention) and DraftBridge 2612.23924 (retrieval drafts), neither about this. **Left:** the interaction itself. It is narrow and tied to one engine's slicing rule.

**Experiment.** E-C, **b12444, stock image**, about 30 min. Servers: `--kv-unified --cache-ram 0` and the same plus `--spec-type ngram-simple --spec-ngram-simple-size-n 3 --spec-ngram-simple-size-m 8` (and once with `--spec-default`).
`python3 -I scratch/explore/r5-upstream/upstream_smoke.py http://localhost:8101 spec ncmpl,burst 12,4 1.0 700`
Read `req_step_ms` (time per step, drafts excluded) and `draft_n`. Kill if at 12 sharers `req_step_ms` with drafts is above 55 ms (0.87 x the 63 ms without), or if fewer than 30% of steps carry a draft, or if tokens per second do not rise by 1.15x.

**Probability.** Prediction holds: 50% (n-gram drafts on thinking were rare at default settings: 1.01x in `output/specdecode`). Counts as a novelty: 20%. Both: **about 10%**. If it holds, the durable product is an upstream issue ("use a union slice for sequences that share cells"), not a paper claim.

### 3. In-place quantised K/V as the lever for independent requests (measurement, threshold in k x C)

**Mechanism.** On b12889 and later, q8_0 / q4_0 K/V are read without conversion, but by 4 head blocks per KV head. With the reader factor of candidate 1 the context coefficient is predicted before measuring: 0.611 x 0.53 x rho(4) for q8_0 and 0.611 x 0.28 x rho(4) for q4_0. If rho(4) is near the 1.26 seen for shared cells, q4_0 is the first lever for the main workload (one question, one document, own context).

**Primitive.** PR #32520 (b12889); the same kernel is reachable on b12444 without `--kv-unified`.

**Expected.** q4_0 at 12 slots: 1.27-1.34x at 3.6k context and 1.59-1.81x at 12.6k if rho(4) is 1.26-1.65; nothing at 1 slot (1.03-1.04x). The one old point (q8_0 +8% at 12 x 8.3k, without `--kv-unified`, mixed with prefill) implies rho(4) near 1.65 or worse, so q8_0 is probably not worth it. Accuracy of the thinking model with q4_0 K/V is not measured.

**Closest prior work.** GAAC 2610.38210 (read by r4-mechanism: DGX Spark, 1.4x fewer KV bytes -> 1.19-1.27x with a fused kernel), 2611.30027 (4-bit KV on Hopper), vLLM FP8 blog, llama.cpp PR #32520 (via fetch tool: q8_0 3.02 ms against f16 2.83 ms at shallow depth, no deep multi-slot number), PR #31802 (open). **Left:** only the multi-slot number on this machine and the parameter-free prediction. The claim "fewer KV bytes buy speed when read in place" is published.

**Experiment.** E-A = r4-mechanism's E1, **b12444, stock image**, 35 min: no `--kv-unified`, `-ctk/-ctv` f16, q8_0, q4_0, `scratch/explore/reread/smoke2.py <url> kvn-<type> 12,4,1`. Kill if the q4_0 context coefficient is above 0.8 x the f16 one. If it survives: the same three types with `--kv-unified` on the side image (45 min, part of E-D), and F1 of `embedding-b3000` thinking with q4_0 K/V on the 300 held-out questions (about 20 min).

**Probability.** q4_0 cuts the context term by 20% or more: 35%. Accepted as new: 15%. Both: **about 5%**. Worth running anyway: a benchmark of inference optimisations that reports KV quantisation only for a fixed regression window (b12059-b12888) is easy to attack.

## 5. Killed

| idea | primitive | why |
|---|---|---|
| Forced-answer probes or branches forked from a live thought | #32358 live donor | Cost falls from about 2 s to 0.03 s per probe, but early exit died on accuracy and probe length, not on cost (vet-stopping); Dynasor 2412.20993, 2606.30852, 2609.09989; SGLang has had `fork` since 2312.07104 |
| Race or vote of seeds on shared cells | #32358, `n_cmpl` | r3-idle's reason ("children re-read the shared rows") is refuted by the 63 ms row, but seeds' thinking lengths correlate at 0.88-0.90, so the race still saves 5-9%; First Finish Search 2505.18149, SART 2505.13326 |
| Document-affinity admission (serve next the request whose document is in service) | #32358 | Same policy as DLPM 2501.14312, SGLang `lpm`, vLLM `--cache-aware-admission-window`; only the place of the gain differs |
| Gateway primer or keep-alive donor so the prefix survives a released donor | #32358 | PR #30970 (open) does it in the engine; the host cache restores a released prefix; cache warm-up is not a method |
| Overcommit the KV pool and rely on preemption; pick the victim by thinking length | #33562 | Pool not binding here; 2607.16892, Stint 2611.20106, RampMeter 2612.38927; victim choice from a gateway is the deadline policy again (LASER 2606.31580) |
| Time-slicing long-context requests by pause and recompute | #33562 | The law is additive in slots, so more concurrency is always cheaper per token (vet-configurator); no client control of pausing |
| Load or recompute a document's state, by load | `--cache-disk` | Cake 2410.03065; one question per document in the main workload |
| Load-aware draft length or speculation on/off per request | `--spec-type` | Per-request fields compiled out in master too; TurboSpec, Nightjar, 2610.34440 |
| Decision model as thinking router or stop judge | `/v1/systemone` | Routers do not beat the fixed frontier (r4-realitycheck); literature already dense (2610.33775, 2611.00505, 2611.16961); no model on disk |
| Cut reasoning of the slot with the largest context to shorten everyone's step | `reasoning_end` + `/slots` | A deadline policy by another trigger; r3-deadline found no gain over the best fixed budget |
| Late-chunked embeddings to shrink the 3000-token budget | `pool_groups` | Late Chunking 2409.04701; expected change inside the 3-point noise; bge-m3 window is 8192 tokens |
| Smaller prefill chunk so running streams do not stall behind a long prompt | `-b`, union slice | Sarathi-Serve 2403.02310; server-wide flag |
| Cross-engine table "which stock engine gains decode speed from a shared prefix" | vLLM v0.32 removal, #32358 | A benchmark row, not a candidate; needs vLLM and SGLang on this machine (4-6 hours) |

## 6. Cost in GPU time and builds

| experiment | build | hours | serves |
|---|---|---|---|
| E-A quantised in place, no unified cache | b12444 stock | 0.6 | candidate 3, and the KV row of the benchmark |
| E-B rho sweep with `n_cmpl` | b12444 stock | 0.35 | candidate 1 |
| E-C n-gram drafts on shared cells | b12444 stock | 0.5 | candidate 2 |
| E-D law refit, stock sharing, unified quantised | side image b13712 | 0.35 build + 1.3 | candidates 1 and 3; answers "outdated build" |

Total about 1.5 hours on the current image and 1.7 hours on a side image. No candidate needs the benchmark itself moved off b12444.

## 7. Limits and things not verified

* Nothing here was run. `upstream_smoke.py` compiles and was never executed; the field names `draft_n`, `draft_n_accepted`, `predicted_ms` in `timings` are from memory of the server output and must be checked on the first run.
* The union-slice claim is from the source of both builds. I did not trace which CUDA kernel variant a union slice with more than 16 tokens takes, so the cost of 2-4 "tiles" is an estimate (rho 1.09-1.26 borrowed from the shared-cell rows).
* "A live donor shares what it has generated" is from `select_donor` and `handle_last_sampled_token` in master; not run.
* rho values come from one run per cell and a residual against the fitted law; the dense values below 1 show the error (+-0.2).
* GitHub pages came through a summarising fetch tool. Open PRs other than #31802 are title only.
* vLLM and SGLang: release notes only, keyword-filtered; a primitive without one of my keywords would be missed.
* The decision-model family (`/v1/systemone`) is newer than anything I know; I read the README section and 12 arXiv titles, no model card.
* arXiv keyword search is literal; searches run are in `results/api/search1.txt` and `search2.txt`.

## Files

* `findings.md` (this file); `gains.py` + `out_gains.txt` (law numbers, rho from the recorded rows); `upstream_smoke.py` (unrun), `compose.master.yaml` (side image override); `arxiv_ids.py`, `arxiv_search.py`; `results/llama.cpp-master` (b13712 with history since 2026-08-10), `results/api/` (API answers).
