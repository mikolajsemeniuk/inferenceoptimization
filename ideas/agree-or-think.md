# Idea 1: agree-or-think

Status: candidate, not validated. Written 2026-11-29. Numbers below come from this repo (`output/`), Qwen3-8B Q8_0 on llama.cpp, n=200 per task unless stated.

## One sentence

For a reasoning model the cache should replace the *thinking*, not the model: answer with thinking off and the cached neighbour in the prompt; if the answer agrees with the cached one, serve it, otherwise think.

## Before

A semantic cache makes one binary decision per request:
* confident hit -> return the cached answer (cost ~0)
* anything else -> full model, full thinking

vCache and Surplus make that decision safe (error below a user-set delta), but a refused hit still costs a full inference. On hard workloads most requests are refused: vCache on SearchQueries serves 2-18% of requests (`output/vcache/search`).

## After

1. Confident hit (vCache estimate) -> return the cached answer.
2. Uncertain neighbour -> same model, thinking off, neighbour's question + answer in the prompt.
   * answer agrees with the cached answer -> serve it (about 1/15 of the full cost)
   * answer disagrees -> detected miss -> full thinking; the pair (similarity, disagreed) is a free training label for the hit estimator
3. No neighbour -> full thinking.

One knob: delta, the maximum error rate, calibrated on the pair (similarity, agreement) instead of similarity alone.

The verifier is not a judge that returns yes/no. Its output is already the answer, so a successful check costs nothing extra and a failed one produced a label.

## Evidence we already have

| observation | numbers | where |
|---|---|---|
| thinking is the cost | MMLU-Pro 278 s with thinking, 3359 tokens vs 600 without | `output/baseline` |
| hint from the same question (paraphrase), thinking off | MMLU-Pro 74.7% (cache itself: 74.5%), 18 s | `output/cachehint/plain/hint-qa-nothink` |
| hint from a different question, thinking off | MMLU-Pro 60.1% vs 61.1% without any hint: harmless, useless | `output/cachehint/plain/wrong-qa-nothink` |
| agreement separates hits from misses | GSM8K, n=40: correct neighbour -> agrees 39/40, wrong neighbour -> agrees 0/40 | computed from `lookup-gsm8k.jsonl` + rows |
| a wrong hint plus a little thinking is worse than no thinking | GSM8K 92.5% (hint + 256 thinking tokens) vs 97.0% full thinking | `wrong-qa-think256` |

What the data did *not* confirm: the earlier claim in `goal.md` that near-miss neighbours shorten thinking at equal accuracy. A hint from a different question does not help.

## Closest prior work and the difference

| work | what it does | what it lacks |
|---|---|---|
| vCache (2502.03771), Surplus (2611.02498) | error-bounded hit / miss decision | a miss always costs a full inference |
| TweakLLM (2507.23674) | small model rewrites the cached answer on high similarity | no error bound, no miss detection, no escalation |
| Krites (2602.13165) | LLM judge for the grey zone, asynchronous | judge output is not the answer, does not help the current request |
| LaCache (2608.01718) | regenerates the first tokens and compares with the cache | no hint, aimed at robustness against poisoning |
| Retrieval-of-Thought (2509.21743), TRS (2604.21764) | retrieved reasoning steps shorten thinking | no cache serving, no error bound |

Not found so far: same model with thinking off as a verifier whose output is the answer + escalation to thinking on disagreement + bounded error. This rests on a handful of searches; Surplus and LaCache were read only as abstracts.

## Risks

* **Hint copying.** The "wrong hint" test used clearly different questions (similarity 0.5-0.66). Untested: a near-identical question with a different correct answer (same problem, changed numbers). If the model copies the cached answer there, the idea fails.
* **Small sample.** 39/40 and 0/40 is n=40 on one task. On MMLU-Pro the agreement signal is noisier (letters agree by chance, answer extraction is imperfect).
* **Error is relative to the model, not to the truth.** A wrong cached answer gets confirmed, same as in vCache.
* **Incremental.** Known building blocks plus one new observation.

## Kill test (run first)

Data: GSM-Symbolic / GSM-Plus style variants (same problem, changed numbers) for GSM8K and MATH-500, plus paraphrases and unrelated questions.

Measure, thinking off, neighbour in the prompt:
* copy rate: how often the answer equals the cached answer although the correct answer differs
* agreement rate on true paraphrases
* accuracy and tokens vs full thinking

Go: copy rate of a few percent. No-go: frequent copying -> try a short thinking budget as the verifier, or drop the idea.

## If it passes

* `pkg/gateway/` + `cmd/gateway/`: OpenAI-compatible proxy with the three steps above
* baselines on the same request stream: static threshold, vCache, TweakLLM-style rewrite, cascade (consistency vote), full thinking
* report: error rate vs delta, share of requests per step, tokens and latency per request
* expected win: reasoning-heavy workloads with many paraphrases; expected tie or loss: low-redundancy workloads (every request pays one extra no-thinking pass before thinking)

## Relation to idea 2

Agree-or-think is one action inside `error-budget.md`. It can ship alone as a smaller paper, or as a component of the larger one.
