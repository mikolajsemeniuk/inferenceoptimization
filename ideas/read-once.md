# Idea 6: read once, think on notes

Status: **core idea taken** by "Closed-Book Thinking: Cutting the Decoding Cost of Long-Context Reasoning with Notes" (arXiv 2612.28085, 2026-12-17), found on 2026-12-23 (`scratch/explore/lit3/findings.md`, existence checked on arXiv). What is left for us is listed in "After the prior-art check". Written 2026-12-23. Motivated by `ideas/reread-tax.md`.

## One sentence

Let the model read the whole document once, write a few lines of notes for this question, then release the document and do the thinking on the notes alone, so the thousands of thinking tokens no longer re-read the document.

## Before

Two ways to serve a question about a long document, both with a flaw:

* Full document + prefix cache. No wait at the start when the document repeats, but every thinking token re-reads it: at 12 busy slots a 14k-token document halves the decoding speed.
* Compress for the question first (retrieval, LLMLingua). Decoding is fast, but the compressed prompt is different for every question, so the prefix cache never hits, and retrieval misses evidence that is only reachable through another passage (second hop).

## After

1. Phase "read": full document (prefix-cached when it repeats) + question + an instruction to copy the facts needed, at most N tokens, no thinking. The document is re-read only for these N tokens.
2. Phase "think": a new request with the notes and the question only, thinking on. Context is a few hundred tokens.
3. Load rule: with few busy slots the tax is small, so skip phase 1 and think on the document directly; the switch point and N come from the step law.

Expected cost at 12 busy slots, document already cached (step law, 650 thinking tokens, 150 note tokens):

| method | server seconds per question |
|---|---|
| full document | 7.9 |
| budget 3000 (never cached, 2.2 s to read it) | 6.4 |
| read once, think on notes | about 4.5 |

Cold documents: reading 12.6k tokens costs 8.4 s at 12 busy slots whatever happens after, so the method cannot beat a 3000-token budget on cost there; it would have to win on accuracy.

## What must be true

1. Notes written by the model from the full document keep the F1 of the full document (0.642 on the 300 grid questions), in particular on 2WikiMQA where retrieval at small budgets fails.
2. Thinking on notes is not longer than thinking on the document.
3. The measured cost matches the estimate at 1, 4 and 12 busy slots.

## Risks

* Summarise-then-answer exists (Chain-of-Note, RECOMP, CompAct). The contribution here would be the serving argument (decoding cost under batching, compatibility with the prefix cache) and the load rule. To be checked.
* Without thinking the model reads worse (no-thinking F1 on the full document is 0.502), so notes written without thinking may miss the second hop. Variant: a short thinking allowance in phase 1.

## After the prior-art check

* Closed-Book Thinking: a tool call records notes, the engine then hides the document and skips its KV blocks, thinking runs on notes. Same starting observation as ours, thinking models, prefix cache unchanged. Reported 0.19x modelled decode time zero-shot. It admits: cost is modelled, "not measured in wall-clock time"; needs a vLLM plugin; best accuracy needs fine-tuning (83.5% zero-shot vs 87.3% vanilla, 87.7% trained).
* CoMem (2605.30842): a separate model summarises agent history; speed-up grows with concurrency (1.02x at 16, 1.70x at 64).
* METIS (2412.10543): chooses per query between all chunks in one prompt and summarise-then-answer, by free GPU memory.
* Chain-of-Note, RECOMP, CompAct, Refiner: notes or summary, then answer; motivated by quality or token count.
* Left unclaimed: a wall-clock measurement on a live batched server; a version with two plain requests on a stock server (no plugin, no training); an online rule keyed on busy slots. This is a follow-up to Closed-Book Thinking, not a new method.

## Test

Same 300 questions, 12 workers: notes of 100 / 200 / 400 tokens, with and without a short thinking allowance in phase 1; then thinking on the notes. Compare F1 and measured wall time with `full` and `embedding-b3000`. Then repeat the winner on the fresh 300 questions and at 1 and 4 workers.

## Measured (2026-12-24 and 2026-12-25)

Same 300 questions, 12 workers, thinking on. Full document 0.642; text budget of 3000 tokens 0.659.

* Notes on a stock server, two plain requests (`self-w150`): F1 0.634 (-0.8, CI [-4.1, +2.6]); notes 142 tokens, thinking 320 tokens instead of 639. Modelled server seconds per question with the document cached, at 1 / 4 / 12 busy slots: 18.6 / 5.8 / 3.0 against 29.6 / 11.9 / 7.9 for the full document. Cold, at 12 workers, the 3000-token budget is faster (2122 s against 3203 s of wall time).
* Notes written with thinking (`selft-w150`): F1 0.659, but costlier than the full document.
* KV subset ("warm budget": read once, keep the KV cells of the chosen passages with `n_cache_reuse`): 0.618 / 0.576 / 0.523 at 3000 / 2000 / 1000 tokens against 0.659 / 0.593 / 0.530 for the same passages sent as text. No accuracy gain from cells computed with the whole document in view; thinking is about 100 tokens longer. It saves about 1.2 s of reading per question and costs 2.4 s to save and 0.9 s to restore the slot.

Verdict: notes work zero-shot on a stock server and match the budget rule in accuracy, which is a measurement that extends Closed-Book Thinking. The KV subset is rejected as a method.
