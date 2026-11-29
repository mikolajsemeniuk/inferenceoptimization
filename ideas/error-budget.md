# Idea 2: error budget as a common currency

Status: candidate, not validated. Written 2026-11-29. Numbers below come from this repo (`output/`), Qwen3-8B on llama.cpp, n=200 per task.

## One sentence

The operator sets one number, delta = the maximum share of answers allowed to differ from the reference configuration (Q8, full thinking); for every request the system picks the cheapest action whose estimated risk still fits that budget - across cache, thinking and quantization at once.

## Before

* Only the cache has an error guarantee (vCache, Surplus).
* Quantization level, thinking budget and cascade thresholds are tuned separately, offline, per benchmark, with no guarantee.
* Nobody knows how their errors add up when they are switched on together.
* Every request pays the same configuration, although most requests do not need it.

## After

* One knob: delta.
* Every optimization is an *action* with a cost and a per-request risk of disagreeing with the reference.
* Per request: estimate the risk of each action from cheap signals, pick the cheapest action that fits the remaining budget.
* A small random share of requests is audited with the reference configuration; the audit keeps the served error under delta and supplies labels for the risk estimators.

## Evidence: the headroom

For each of the same 200 questions, pick the cheapest of 8 configurations that answers correctly (Q8 / Q4 / Q3 without thinking, thinking budgets 128 / 512 / 2048, self-estimated budget, full thinking):

| task | full thinking | ideal choice | requests where thinking is needed |
|---|---|---|---|
| GSM8K | 98.0% / 1718 tokens | 99.5% / 206 | 2.5% |
| MATH-500 | 84.5% / 4943 | 90.0% / 1096 | 12% |
| MMLU-Pro | 74.5% / 3359 | 82.5% / 468 | 15.5% |

Thinking changes the outcome for 3-19% of requests and is paid for on all of them: 4-8x fewer tokens are available at equal or better accuracy. The accuracy of the ideal choice is inflated (8 tries per question; on multiple choice some of it is luck), the cost part of the conclusion holds.

No method in the benchmark gets close:
* cascade with a 3-vote consistency check: MMLU-Pro 69.0% at 28% escalation (`output/cascade`)
* router that asks a model "is this hard?": same reply for every question (`output/thinkingbudget/route`)
* self-estimated budget: matches full thinking on GSM8K / MATH-500 with 3-6x fewer thinking tokens, loses 4.5 points on MMLU-Pro (`output/thinkingbudget/estimate`)

## Actions (all already benchmarked separately)

| action | cost | source of numbers |
|---|---|---|
| return the cached answer | ~0 | `output/semanticcache`, `output/vcache` |
| agree-or-think (see `agree-or-think.md`) | one no-thinking pass | `output/cachehint` |
| quantized model, thinking off | lowest generation cost | `output/quantization` |
| reference model, thinking off | low | `output/baseline` |
| capped thinking (128 / 512 / 2048) | medium | `output/thinkingbudget` |
| full thinking (reference) | full | `output/baseline` |

Lossless accelerations (speculative decoding, prefix cache) are orthogonal: they lower the cost of every action without spending budget.

## Risk signals (cheap, available before or during the cheap action)

* similarity to the nearest cached request
* agreement of the no-thinking answer with the cached answer
* agreement between repeated cheap answers (consistency vote)
* the model's own budget estimate
* probability of the answer tokens (logprobs - not recorded yet)

## Closest prior work and the difference

| work | what it does | what it lacks |
|---|---|---|
| vCache (2502.03771), Surplus (2611.02498) | error budget for the cache hit decision; Surplus spends the unused part and keeps an error ledger | the budget covers the cache only |
| model cascades and routers with guarantees | choose between models under a risk or cost constraint | no cache, no thinking budget, no quantization in the same budget (not read yet - must be checked) |
| "When to Reason" (2510.08731), TALE | thinking on / off or budget per request | trained router or self-estimate, no guarantee |
| Budget-Aware Compression Pipeline (2608.30076) | quantization + pruning + KV compression under a memory / latency budget | resource budget, not an error budget; static, not per request |
| Reasoning Language Model Inference Serving Unveiled (2510.18672) | measurements of reasoning-model serving | no control policy |

Not found so far: one error budget allocated per request across cache reuse, thinking and quantization. This rests on a handful of searches, not a full review.

Checked and dropped as stand-alone novelty: "quantization makes models think longer" (NeurIPS 2026 oral, 2606.25519), reuse of reasoning for same-structure problems (Retrieval-of-Thought, CPU-ARC 2611.09891, Method-Based Reasoning 2508.04289), "do optimizations compose" as a pure measurement study (partly covered).

## Risks

* **Signals may not predict need.** Everything depends on whether cheap signals can tell which requests need thinking. If they cannot, we have a gap and no way to close it. Data set 1 below answers this before anything is built.
* **Cascade literature.** Risk-controlled cascades exist; the difference (cache + thinking + quantization in one budget, reference-relative error) must survive a careful read.
* **Guarantee under drift.** The audit gives a statistical bound only if audited requests are representative; workload drift needs the same care as in Surplus.
* **Scope.** A framework paper is judged on how close it gets to the ideal choice; a small gain over the best single method would not be enough.

## Data to generate before committing

1. **Action matrix, larger sample.** Same questions x all actions, about 1000 per task instead of 200 (at 200 the error is about +-3 points, too coarse to calibrate risk), with answer-token logprobs. Lets us simulate any policy offline without rerunning the model.
2. **Repetitive stream where thinking matters.** vCache sets need no reasoning; our reasoning sets have no repetition. Mix of paraphrases (true hits), same problems with changed numbers (dangerous near-misses, GSM-Symbolic / GSM-Plus) and unrelated questions. Doubles as the kill test of `agree-or-think.md`.
3. **Small composition grid.** Quantization x thinking budget x hint (e.g. 3 x 3 x 2): do errors add or amplify?
4. **Second model family**, last, for generality.

Estimated cost of 1 and 2: 2-3 days of GPU.

## Decision rule

Simulate policies on the action matrix:
* a policy built on the cheap signals recovers a large part of the headroom at a held delta -> build the gateway around this idea
* it does not -> fall back to `agree-or-think.md` alone, or use the matrix to look for another direction

## If it passes

* `pkg/risk/`: per-action risk estimators + budget ledger with audit
* `pkg/gateway/` + `cmd/gateway/`: OpenAI-compatible proxy that executes the chosen action
* baselines on the same streams: every single method from this benchmark, vCache, Surplus-style cache, best cascade
* report: served error vs delta, cost per request, distance to the ideal choice, ablation with each action removed
