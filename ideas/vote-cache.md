# Idea 3: vote cache - a semantic cache for a model that changes its mind

Status: candidate, prior art checked, not validated. Written 2026-11-29. Numbers come from this repo (`output/`), Qwen3-8B Q8_0 on llama.cpp, unless marked *probe*. Probes are ad hoc runs made while researching the idea; they are not in `output/` and must be reproduced by the Go harness (step 1 below).

## One sentence

A reasoning model gives a different answer to the same question in about a quarter of repeated runs, so a cache entry should hold a tally of answers plus the cost of producing them, and serve the majority - not replay whichever sample happened to come first.

## Before

Every error-bounded semantic cache (vCache, Surplus, MVR-cache) treats one model output as the truth:
* the first answer is stored and replayed to every later paraphrase, right or wrong
* a control call that disagrees with the stored answer is read as "these are different questions": the hit is refused and a duplicate entry is added
* nothing is remembered about what the answer cost

Every 2026 cache paper that uses a thinking-capable model switches thinking off.

## After

A cache entry is a small record, not one answer:

| question | votes | thinking cost | ran away? |
|---|---|---|---|
| "How many ..." | B x3, D x1 | ~900 tokens | no |
| "Probability that the chords ..." | none | 16 000 (cap) | yes |

0. **Gate a candidate hit with the serving model, thinking off.** "Same problem, only reworded? yes / no", under a second per check. Needed because similarity ranks a changed number above a paraphrase (see evidence). The question has to be a yes / no about one candidate; letting the model pick from a list fails on changed numbers. A known technique (LLM judges, Krites): required, not claimed as ours.
1. **Serve the majority.** B is returned even if the first sample was D.
2. **Votes are calls the cache makes anyway.** Control calls of an error-bounded cache are counted instead of discarded. An entry becomes trusted after k agreeing votes; voting stops early when the first two agree. Extra votes can be collected on idle slots.
3. **Disagreement is not non-equivalence.** With B x3, D x1 in the entry, a fresh D means "the model hesitates here", not "different question". The hit decision separates the two causes.
4. **Remember the cost.** The entry stores thinking tokens and whether the run hit the cap. A question known to run away goes straight to a fallback (short budget or no thinking) instead of burning the cap again.

## Evidence we already have

| observation | numbers | where |
|---|---|---|
| the model disagrees with itself | two independent seeds give a different answer in 27.0% of pairs; all 5 runs agree on 15 of 30 questions (MMLU-Pro, thinking on) | *probe*, 30 questions x 5 runs |
| same without thinking | 18.5% of sampled pairs differ (Q3_K_M, temperature 0.7, MMLU-Pro) | `output/cascade` |
| vCache breaks under it | at 20% self-disagreement and delta 0.03: hit rate 25.2% -> 12.1%, cache entries 5 061 -> 9 331 | *probe*, simulation on the first 30 000 LmArena requests |
| voting helps, thinking on | one run 67.5% correct, majority of three other runs 77.5% | *probe*, 30 questions - wide confidence interval |
| voting helps, thinking off | majority of 3: GSM8K 95.5 -> 97.0%, MMLU 75.0 -> 76.0%, MMLU-Pro 59.5 -> 62.0% | `output/cascade/Qwen3-8B-Q3_K_M` |
| cost belongs to the question | the question explains 90% of the variance of thinking cost; two seeds differ by 1.19x (median), 1.69x (p90), 3.46x (max) | *probe* |
| cost survives paraphrasing | rank correlation of thinking tokens, original vs paraphrase: 0.71 (GSM8K), 0.87 (MMLU-Pro) | `output/baseline` vs `output/cachehint/plain/nohint-think` |
| history predicts a runaway | recorded cost of an earlier run -> the new run is very long or truncated: AUC 0.87 (GSM8K), 0.96 (MMLU-Pro), 0.94 (new seed) | same, plus *probe* |
| the trace itself does not | doubt words in the first 500-2000 thinking tokens: AUC 0.43-0.69 | `output/baseline/Q8_0/think` |
| runaways are where the tokens go | truncated requests: 3-9% of requests, 13-56% of generated tokens, ~0% accuracy | `output/baseline`, `output/thinkingbudget/budget-0`, `output/quantization/Q2_K` |
| a fallback beats the cap | 9 truncated MATH-500 thinking runs: 0% correct; the same questions without thinking: 33% | `output/baseline` |
| idle slots are nearly free | per-stream speed 30.2 -> 25.9 tokens/s from 1 to 12 parallel streams (aggregate 24 -> 297) | *probe* on the running server |
| similarity cannot see a changed number | bge-m3 similarity to the cached original: paraphrase 0.962, same problem with one number changed 0.984; AUC 0.19 for telling them apart (below 0.5 = the dangerous case ranks higher) | *probe*, 36 GSM8K problems, variants made by changing one number |
| the serving model can, a small one cannot | Qwen3-8B, thinking off: accepts 34/36 paraphrases, 0/36 changed numbers, 0.76 s per check. Qwen3-1.7B: accepts 33/36 changed numbers | same *probe* |
| the gate must verify one candidate, not choose from a list | same model shown the 10 nearest cached problems and asked "which one is the same, or none": 40/40 paraphrases, 0/40 unseen questions served, but 33/36 changed numbers served wrongly (1.43 s) | *probe*, 40 cached GSM8K problems |

What the data did *not* confirm:
* spending the error budget on expensive requests first: no gain in simulation, because paraphrases and unrelated questions separate cleanly by similarity in our data (no grey zone). Needs the near-miss benchmark before it is claimed.
* neighbours that are *different* questions do not predict whether thinking is needed (AUC ~0.5). Cost memory works for repeats and paraphrases only.

## Closest prior work and the difference

| work | what it does | what it lacks |
|---|---|---|
| vCache (2502.03771), Surplus (2611.02498), MVR-cache (2605.24914) | error-bounded hit decision | one answer per entry, taken as truth; greedy or thinking off; a mismatch starts a new entry |
| Many Steps into One (2610.17544) | says vCache "bounds disagreement with the LLM, not error against gold"; measures 91.9% seed agreement with thinking off | calls the variance negligible; its noise-aware certificate (symmetric verifier flips) is a negative result, left to future work |
| 2607.06893 | theory: cached vs fresh oracle calls, majority amplification | no system, no semantic matching, no experiments |
| Cache Saver (EMNLP Findings 2025), Mnimi (2511.22118) | keep several samples per key | exact match only, never aggregate |
| When Reuse Repeats Mistakes (MAKE 8(11):346) | measures wrong answers replayed per cache key; refresh policy | negative result for refresh; no voting (abstract only, not fully read) |
| SpeedupLLM (2505.20643) | taxonomy identical / reworded / same structure other numbers, sampled reasoning model | 10 questions, memory benchmark, not a cache |
| 2611.04098 | 31 of 45 000 responses hit the cap and dominate cost | no per-question breakdown, early detection not evaluated |
| Multi-Turn SC (2611.01077) | weighs saved generation cost against reuse risk | regret bound, no error budget, no thinking tokens |
| DART (2606.23181) | two no-thinking drafts agree -> answer | no memory across requests; this is why idea 1 (`agree-or-think.md`) is no longer new |

Not found after two search rounds (queries in the session log): a cache entry holding votes, a bound against the mode, a cache tested with thinking on, a negative cache for runaway requests (only a GitHub issue, suman2280/llm-cache #65).

Corrections to the older idea files: 2606.25519 is "Quantization Inflates Reasoning" (EMNLP 2026), not a NeurIPS oral; LaCache (2608.01718) is a defence against cache poisoning that compares the first generated tokens with the cached prefix.

## Risks

* **Where do the votes come from.** A good cache drives control calls to zero, so most entries would hold one or two votes. The claim must be made at an equal number of model calls, against vCache plus self-consistency on every miss. If that baseline is as good, the contribution shrinks to handling self-disagreement.
* **A bound against the mode is not a bound against the truth.** The mode can be confidently wrong. The benchmark must have gold answers so both errors are reported.
* **Small samples.** 27% disagreement and +10 points from voting rest on 30 questions of one task.
* **Cost stability is contested.** 2603.23971 reports up to 9.7x variation of thinking tokens between repeated runs; we see 3.46x at most. Different models and sampling; must be reconciled.
* **Repeat rate.** The cache only pays for questions that come back. Real traffic may repeat less than a benchmark stream.

## Plan (cheapest evidence first)

1. **Gate, ~1 GPU day.** Reproduce the probes in Go: 200 questions x 5 seeds x 3 tasks (GSM8K, MATH-500, MMLU-Pro), thinking on. Go on only if self-disagreement stays above ~10% and voting gains more than ~3 points on at least one task.
2. **Stream, 2-3 days.** Paraphrases (generator already in `pkg/cachehint`), same problem with changed numbers (GSM-Symbolic, which ships gold answers), unrelated questions; every request answered with several independent seeds.
3. **The real test.** `pkg/votecache` as a new policy on `semanticcache.Simulate`, against static threshold, vCache and vCache with voting on every miss, at an equal number of model calls. Report hit rate, error against the mode, error against gold, tokens, cache size.
4. **Second model family**, then write.

Left out on purpose: cost-weighted error budget (no evidence), free-form answers (need an answer-equivalence judge; future work).

## Checked and rejected: memory as a model (MeMo)

MeMo (2605.15156) fine-tunes a small "Memory" model on a corpus and lets a frozen large model query it instead of doing RAG. The variant for us would be to train the small model on the cache content ("cache as a model"). Rejected:
* it is neural caching (Cache & Distil, 2310.13561; OCaTS, 2310.13395; Online Cascade Learning, 2402.04513); the two-tier variant (explicit cache + consolidated weights) is UniMem (2607.26017), CLAM (2611.20759), PEAM (2605.27762)
* a trained cache is a worse cache: a hit costs a small-model generation instead of a lookup, there is no miss signal, entries cannot be updated or deleted one by one
* SpeedupLLM (2505.20643): fine-tuning as memory saved less compute than in-context memory (10.8% vs 27.4%)
* our probe: a small model cannot tell a changed number from a paraphrase even with the entry in front of it (33/36 wrongly accepted)
* MeMo is not an inference optimization: no cost numbers in the arXiv version; its ICLR 2027 submission reportedly shows about 10-13x the large-model tokens of RAG (second-hand, not verified); training takes hundreds of GPU hours per corpus
* it needs training, which this repo excludes. (llama.cpp at our version does ship `llama-finetune`, so it could stay Python-free if the rule were relaxed.)

Still open there, not pursued: majority-vote filtering as the admission rule for cache-to-weights consolidation; a memorisation signal as the hit detector of a trained cache.

## Decision rule

* at equal model calls: clearly more hits than vCache at the same error, and accuracy against gold at least that of a single call -> build the gateway around this idea
* voting on every miss does as well -> keep only the self-disagreement handling and the cost memory, as a smaller paper
* step 1 fails -> drop

## If it passes

* `pkg/votecache/` + `cmd/bench/votecache/`
* a public benchmark for semantic caches on reasoning workloads (none exists)
* working title: "Caching a model that changes its mind"

## Relation to ideas 1 and 2

Both are superseded. `agree-or-think.md` is close to DART, ThinkJev (2610.37732) and JointThinking (2508.03363). `error-budget.md` sits among CERTA (2610.26937), CompCRC (2611.11114), the PAC Reasoning family (2510.09133) and 2606.30852.
