# r3-idle: spare capacity on bandwidth-bound hardware (2026-12-23)

Scope: is there a new method that spends idle slots on extra work for the same request, with a rule for how much
to spend as a function of busy slots and context length. CPU-only: literature, the llama.cpp b12444 sources and
docs (downloaded from the tagged release, no container started), replays of recorded runs, the step law.

## Bottom line

**No direction has both a free niche and a gain clearly above noise.**

* Every mechanism in scope is published, most of them with a load-adaptive controller already on top.
* The one large effect (speculative decoding, 1.3x to 2.4x) is the most crowded area and cannot be steered per
  request on the stock server.
* The one thing with a small free niche (a race whose width depends on busy slots and context) gains 6-9% of
  server time with one question in service and nothing from four.
* What is left is a measurement that fits the existing "context tax" story: a long prompt cancels the gain of
  draft-model speculation under load, and prompt compression restores it. Predicted from the step law, not measured.

## What llama-server b12444 actually offers (read in the tagged sources)

| fact | where | consequence |
|---|---|---|
| Model-free drafts are built in: `--spec-type ngram-simple, ngram-map-k, ngram-map-k4v, ngram-mod, ngram-cache`; drafts are copied from the slot's own token history (prompt + output) | `docs/speculative.md`, `tools/server/README.md` | Prompt lookup decoding needs no gateway and no engine change, only a flag |
| Per-request speculation fields (`speculative.n_max`, `.type`, `.ngram_size_n` ...) are compiled out (`#if 0`, "we disable speculative parameter adjustments for now") | `tools/server/server-schema.cpp` 199-229 | **A gateway cannot change draft length or type per request.** A load-aware speculation rule is not a gateway method on this build |
| Drafts of all slots are verified in the same step as normal tokens, and drafted in one joint call | `server-context.cpp` 3796-3853, `llama-kv-cache.cpp` 1326 | Speculation works with 12 slots |
| `n_cmpl` (alias `n`): several completions of one prompt; the prompt is processed once on a parent slot, children get it by `seq_cp`, which in a unified KV only tags the cells | `server-context.cpp` 4684-4705, `llama-kv-cache.cpp` 497-538 | A race of seeds reads the prompt once and stores it once |
| In decoding, each sequence is its own slice and reads its own rows, shared cells included | `llama-kv-cache.cpp` 1316-1405 | Children of `n_cmpl` still pay the document in every step: an extra stream costs 0.32 + 0.619 x C ms as the step law says. No Hydragen effect |
| `--cache-idle-slots` (default on): idle slots are saved to the RAM prompt cache and cleared from a unified KV when a new task starts | `server-context.cpp` 1672-1685, 3004-3018 | Stale prompts of idle slots do not tax running streams; nothing to gain there |
| `--spec-synth-len` / `--spec-synth-rates`: synthetic acceptance for benchmarking | `docs/speculative.md` | The cost of a draft token can be measured without a drafter |

One reading of the step law that follows: the context term is one read of each generating sequence's KV per step
(147 KB per token for Qwen3-8B at f16; at the 240 GB/s implied by 8.7 GB in 36 ms that is 0.61 ms per 1000 tokens,
the fitted value is 0.619). Tokens of the same sequence inside one step share that read: recorded prefill runs at
about 0.37 ms per token on 11-14k prompts, where a per-token re-read would cost about 4 ms. So depth (more tokens
of one sequence per step) is cheap; width (another sequence with a long context) is not.

## Ranked candidates

### 1. Speculation under load and context, as a measurement (not a method)

Mechanism: turn on built-in speculation (0.6B drafter or n-gram lookup) and measure server throughput at 1-12
busy slots for short, 3000-token and full-document contexts. Prediction to test: a drafter keeps its own KV of the
prompt (115 KB per token, 78% of the target's) and pays it on every draft step, so its gain falls with busy slots
x context; an n-gram draft pays nothing and holds.

New compared with the closest papers: nothing as a method.

| paper | what it does | status |
|---|---|---|
| TurboSpec / SmartSpec, 2024, arXiv 2406.14066 | goodput-optimal draft length per batch, includes prompt lookup; large batches want 1-2 draft tokens | read (parts) |
| Nightjar, 2025, arXiv 2512.22420 | draft length by batch size, switches speculation off under load | read (parts) |
| MagicDec, 2024, arXiv 2408.11049 | long context x large batch makes verification cheap; needs a sparse-KV drafter because a normal drafter's KV grows too | read (parts) |
| Hybrid Spark, 2026, arXiv 2611.05611 | runs a model drafter and an n-gram drafter, gives each request the better chain; names batch size and context length as the workload shape | abstract only |
| STAND, 2025, arXiv 2506.04708 | model-free n-gram drafts for reasoning traces, exploits repetition in thinking | abstract only |
| Session-local drafting, 2026, arXiv 2611.19455 | prompt lookup variants, most recent match wins | abstract only |
| Stacking LLM Inference Optimizations, 2026, arXiv 2612.29477 | 32 combinations incl. prompt lookup at batch 1 and 8; nine verified positions erase other gains under batching | abstract only |
| Faster and Better LLMs via Latency-Aware Test-Time Scaling, 2025, arXiv 2505.19634 | memory-bound hardware: branches and speculation use idle compute; admits it stops holding with many requests | read |
| also | FASER 2604.20503, SpecSched 2612.19820 (edge GPU, idle compute), SPIRe 2504.06419, TriForce 2404.11912, 2610.34440 (step time = bytes / bandwidth, best draft length, llama.cpp) | abstracts |

What is left: the numbers on a unified-memory machine with a thinking model, and the link to prompt compression.

Evidence without a GPU:

* Recorded, one slot (`output/specdecode`): 0.6B drafter, 8 draft tokens: 2.9x without thinking, 2.4x with thinking
  (GSM8K). `ngram-simple` at its defaults (match length 12): 1.01x on thinking, 2.3x on code.
* A cost model fitted to those runs reproduces all eight recorded drafter runs within 9% (`s4_specmodel.py`).
  Extrapolated, not measured, server speedup at 1 / 2 / 4 / 8 / 12 busy slots:

| context | 8 draft tokens | 4 draft tokens | best length per load |
|---|---|---|---|
| 1.0k (short prompt, long thinking) | 2.46 / 2.29 / 2.03 / 1.69 / 1.48 | 2.41 / 2.29 / 2.11 / 1.84 / 1.67 | 2.50 / 2.35 / 2.13 / 1.84 / 1.67 |
| 3.6k (3000-token budget) | 2.22 / 1.94 / 1.60 / 1.28 / 1.12 | 2.25 / 2.04 / 1.77 / 1.48 / 1.33 | 2.29 / 2.06 / 1.77 / 1.50 / 1.37 |
| 12.9k (full document) | 1.73 / 1.40 / 1.12 / 0.93 / 0.86 | 1.88 / 1.60 / 1.34 / 1.14 / 1.07 | 1.88 / 1.60 / 1.37 / 1.22 / 1.15 |

  A rule that picks the length per load adds at most 0.08x over a fixed length of 4. The rule itself is not worth a paper.

* Replay of the 300 recorded LongBench thinking traces against an ideal lookup (`s1_ngram.py`; pieces, not real
  tokens; 0.93 pieces per token): with a 2-piece match and 8 drafted pieces one step yields 1.59 tokens
  [1.54, 1.64]; 37% of the thinking is copied. Thinking over documents does not quote more than thinking on GSM
  and MMLU-Pro (1.50 and 1.63 tokens per step at the same setting). Long thinkers repeat more: 1.78 tokens per step above 700 thinking tokens,
  1.35 below.
* Server speedup of that lookup, setting chosen on one half of the questions and scored on the other, at
  1 / 2 / 4 / 8 / 12 busy slots: full document 1.54 / 1.51 / 1.48 / 1.45 / 1.43; 3000-token budget (upper bound)
  1.55 / 1.50 / 1.45 / 1.39 / 1.36. If a draft token had to re-read its context instead: 1.17 / 1.09 / 1.04 /
  1.02 / 1.00 and 1.34 / 1.24 / 1.15 / 1.07 / 1.05. The prefill speed says it does not.
* Read these as upper bounds. Where a real run exists (GSM8K thinking, match length 12) it gave 1.01x and the
  replay at a comparable setting gives about 1.07x. A short match length is the untested part; the docs advise
  against small values.

Cheapest GPU experiment (about 2 hours in total):

1. 20 minutes: `smoke2.py` layout with `--spec-synth-len 3` and 4 / 8 draft tokens, 1 / 4 / 12 slots, 2% / 25% /
   100% of a 14k prompt. Gives the cost of a draft token as a function of slots and context, which decides between
   the two cost readings above.
2. 100 LongBench questions, thinking, 12 workers, full document and 3000-token budget, three server
   configurations: no speculation, `--spec-type ngram-simple --spec-ngram-simple-size-n 3 --spec-ngram-simple-size-m 8`,
   0.6B drafter with 4 draft tokens. About 15 minutes per run on the budget arm, 30 on the full arm. Repeat the
   budget arm at 1 worker on 30 questions.
3. Kill: n-gram below 1.15x at 12 slots; drafter on the full document at 12 slots above 1.3x (the context tax on
   the drafter would then be wrong).

Probability that it is new as a method and confirmed: 5%. Probability that it gives a clean, confirmed row for
the paper ("a long prompt cancels the gain of draft-model speculation under load; compression restores it"): 55%.

### 2. Race read once: first finisher of n seeds through `n_cmpl`, width from busy slots and context

Mechanism: one request with `n_cmpl` = n starts n thinking streams on idle slots after a single prompt read; the
gateway serves the first stream that finishes and cancels the rest. Width rule from the step law: a race of n
costs less server time than one run while `c x (0.32 + 0.619 x C) < 36.2 x (1 - r) / (n x r - 1)`, with c
questions in service, C context in thousands of tokens and r = steps of the race / steps of one run.

New compared with the closest papers: only the rule with the context term.

| paper | what it does | status |
|---|---|---|
| First Finish Search, 2025, arXiv 2505.18149 | n samples of one prompt in one batch, return the first to finish; cost counted in tokens (n x shortest), no load | read |
| Don't Overthink It (short-m@k), 2025, arXiv 2505.17813 | k parallel chains, stop at the first m, vote; reports up to 33% less wall time | read (parts) |
| Thinking Short and Right (SART), 2025, arXiv 2505.13326 | serving system on continuous batching: sample N, stop at the first M, prune branches; tested at 1 and 4 requests per second, N fixed | read (parts) |
| Latency-Aware Test-Time Scaling, 2025, arXiv 2505.19634 | branches are nearly free on memory-bound hardware; KV treated as a small share, short prompts only | read |
| also | hedged requests (The Tail at Scale, 2013); MARS 2606.12935 and CGES 2511.02603 (early stopping of parallel samples); Hydragen 2402.05099 and Bifurcated Attention 2403.08845 (shared prefix read once, engine level) | abstracts |

Evidence without a GPU (`s2_race.py`):

* Real seeds, short prompt and long thinking, 5 seeds per question, bootstrap over problems:

| | accuracy vs one run | steps | server time at c = 1 / 2 / 4 / 6 |
|---|---|---|---|
| GSM-Symbolic, first of 2 | +0.6 [+0.3, +0.9] | 0.89x | 0.91 / 0.94 / 0.99 / 1.03 |
| GSM-Symbolic, first of 5 | +0.8 [+0.1, +1.6] | 0.78x | 0.87 / 0.95 / over 12 slots |
| MMLU-Pro, first of 2 | +2.3 [+1.2, +3.3] | 0.89x | 0.94 / 0.97 / 1.04 / 1.09 |
| MMLU-Pro, first of 5 | +4.6 [+2.2, +7.4] | 0.79x | 0.94 / 1.07 / over 12 slots |

  The accuracy gain is mostly the avoided 8192 cap: on questions where no seed hit it, first of 2 gives +0.1 and
  +0.6. Thinking lengths of two seeds correlate at 0.88-0.90, so the shorter of two saves only 11% of the steps.
* LongBench has no seeds. Proxy with two arms of equal prompt size and different passages (b3000 + embedding 25%):
  steps 0.74x, F1 +1.8 [-0.2, +3.8] against the mean of the two; server time with one prompt read 0.79 / 0.84 /
  0.91 / 0.96 at c = 1 / 2 / 4 / 6. But one prompt read requires identical prompts, which means seeds. With the
  step saving shrunk to the seed level: 0.92 / 0.97 / 1.04 / 1.09.
* The rule: for two seeds (r = 0.89) the race pays while c is below about 5 on a 1k context, 2 on 3.6k and never
  on the full document. At 8 and 12 questions in service it loses everywhere (1.12-1.21x at c = 12, extrapolated
  beyond 12 slots).
* Voting instead of racing (`s3_merge.py`): majority of 3 seeds +0.5 / +1.0 points for 1.24-1.26x server time at
  c = 1 and 1.42-1.49x at c = 4.

Cheapest GPU experiment (about 1.5 hours): 100 LongBench questions, 3000-token budget, thinking, temperature as in
the grid; arms `n_cmpl` = 1 and 2 with cancellation at the first finish, at 1 and 4 concurrent questions. Kill:
server time above 0.90x at 1 question, or F1 lower. First check, 5 minutes: one request with `n_cmpl` = 1, 2, 4 on
a 3k and a 12k prompt, read the step time; the law predicts +7% and +19% per added stream at one question.

Probability new and confirmed: 7%. The gain is inside the noise for F1 and under 10% for time.

### 3. No third candidate

Nothing else in scope survived its prior-art check.

## Killed

| idea | why |
|---|---|
| n-gram / prompt lookup drafts as a method | Built into the server; STAND, session-local drafting, CopySpec 2502.08923, SuffixDecoding 2411.04975, prompt lookup decoding |
| Speculation length or type as a function of busy slots and context, set by a gateway | TurboSpec, Nightjar, FASER, Hybrid Spark, MagicDec; request fields compiled out in b12444; the best length per load beats a fixed 4 by at most 0.08x |
| Draft produced by the same model on a compressed context, verified on the full one | RAPID 2502.20330, MagicDec, TriForce; the server takes no external draft |
| Racing seeds as a method | First Finish Search, short-m@k, SART; 6-9% of server time at one question, break-even at four |
| Racing two context budgets | Marginal in `mine/findings.md`; each stream needs its own prompt read, 1.13-1.29x at 4-6 questions |
| Race at near-zero cost through shared document cells | Each child of `n_cmpl` reads the shared rows itself; sharing saves prefill and memory only |
| Votes or merged parallel runs | Self-consistency and early stopping (RASC 2408.17017, CGES, MARS, Dynasor 2412.20993); below the best single arm on LongBench, +0.5 / +1.0 points for 1.25x on seeds |
| Map-reduce over chunks on idle slots | METIS 2412.10543 already switches by load; multi-hop questions need the bridge passage |
| Work ahead of time (notes or KV for likely documents) | Sleep-time compute 2504.13171, CacheGen, TurboRAG, RAGCache, CacheClip 2510.10129; the benchmark has one question per document; prefill is 14% of a full-document run at 1 slot and 51% at 12, and slot restore (0.16 s) already removes it |
| Evicting stale prompts of idle slots to stop them taxing every step | The engine does it (`--cache-idle-slots`, default on) |
| Probing or forking a busy slot from an idle one | A new slot must re-read the whole prefix; the probing idea is Dynasor |
| Thinking on a small context, answer on the full one | Draft-then-check family (already Z in the map); and the full document adds no F1 over 3000 tokens |

## Limits

* Semantic Scholar and Google Scholar were not queried; arXiv keyword search is literal. Papers marked
  "abstract only" were not opened.
* Engine behaviour is read from the b12444 sources, not run. In particular "a draft token costs 0.32 ms at any
  context" rests on the code path and on the recorded prefill speed, not on a speculation run with a long prompt.
* The n-gram replay uses word pieces and an ideal lookup; the drafter table is a model fitted on eight single-slot
  runs and extrapolated to 12 slots and to long contexts; acceptance on LongBench thinking is assumed equal to GSM8K.
* Race costs come from the step law; runs at more than 12 generating slots are outside its fitted range.

## Files

| file | content |
|---|---|
| `s1_ngram.py`, `out_s1_ngram.txt` | replay of thinking traces against an n-gram lookup, split-half rule per load |
| `s2_race.py`, `out_s2_race.txt` | first-finisher race on real seeds and on the LongBench proxy, closed-form width rule |
| `s3_merge.py`, `out_s3_merge.txt` | majority vote of 3 seeds in server seconds |
| `s4_specmodel.py`, `out_s4_specmodel.txt` | drafter cost model, check against recorded runs, load x context table |
