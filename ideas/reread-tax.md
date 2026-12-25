# Idea 5: the prompt re-read tax and a context budget that follows the load

Status: **measurement confirmed; the 3000-token rule confirmed on 300 fresh questions (2026-12-24); not a method**. Written 2026-12-23, updated 2026-12-25. Numbers come from this repo (`output/explore/reread-smoke2.jsonl`, `output/explore/reread/`, `scratch/explore/reread/sweet.py`), Qwen3-8B Q8_0 on llama.cpp b12444, 12 slots, `--kv-unified`, LongBench HotpotQA + 2WikiMQA + MuSiQue, 300 questions, thinking on.

## One sentence

Every generated token re-reads the prompt of every busy slot, so a long document slows the whole answer, not only its start, and the slowdown grows with the number of busy slots; for a thinking model the right amount of context is a token budget (about 3000 tokens here) and the gain from cutting to it grows from 1.05x on an idle server to 1.9x on a full one.

## Before

* Prefix caching removes the wait for the first token. It does not touch the cost of the tokens that follow.
* Prompt compression is evaluated by accuracy and by the prompt tokens it saves, at one request at a time. One paper (2604.02985) reports no effect on decoding speed, measured at batch 1.
* Compression is set as a ratio of the document (LLMLingua family: 2x, 4x, 10x).

## What we measured

Step time of the server, fitted on 25 points, mean error 1.1%:

    step = 36.2 ms + 0.32 ms x busy slots + 0.619 ms x busy slots x (context in thousands of tokens)

Tokens/s per request, 14k-token document:

| busy slots | full | 25% of it | gain |
|---|---|---|---|
| 1 | 22.3 | 26.3 | 1.18x |
| 4 | 13.4 | 21.1 | 1.58x |
| 12 | 7.0 | 14.8 | 2.12x |

Accuracy with thinking, same 300 questions (F1, difference to the full document with a 95% interval):

| context | prompt tokens | F1 | difference | thinking tokens | wall time at 12 workers |
|---|---|---|---|---|---|
| full | 12,598 | 0.642 | | 639 | 5556 s |
| ratio 50% | 6352 | 0.648 | +0.6 [-2.6, +3.9] | 663 | 3026 s |
| ratio 25% | 3238 | 0.612 | -3.0 [-6.9, +1.1] | 744 | 2193 s |
| ratio 10% | 1342 | 0.552 | -9.0 [-13.8, -4.3] | 871 | 1737 s |
| budget 4500 tokens | 4772 | 0.650 | +0.9 [-2.3, +4.0] | 622 | 2256 s |
| budget 3000 tokens | 3271 | 0.659 | +1.7 [-1.9, +5.4] | 709 | 2122 s |
| budget 2000 tokens | 2227 | 0.593 | -4.9 [-9.2, -0.7] | 792 | 1890 s |
| budget 1000 tokens | 1158 | 0.530 | -11.2 [-16.0, -6.4] | 885 | 1775 s |

Findings:

1. On these questions the loss followed the absolute number of kept tokens more than the ratio (3000-token budget against the 25% ratio: +4.7 points [+1.1, +8.4]). This did NOT replicate on fresh questions (+0.9), see below; do not claim "budget beats ratio".
2. About 3000 tokens are enough: nothing is lost above it (confirmed on fresh questions). Where the loss starts below it is not settled (2000 tokens: -4.9 here, -1.3 on fresh questions).
3. Less context makes the model think longer (639 -> 885 tokens), which eats part of the speed gain.
4. Reversal: cutting to 10% is slower than the full document with one busy slot (0.88x) and 1.92x faster with twelve.
5. A thinking model is hurt more by compression than the same model without thinking (-9.0 vs -1.8 points at 10%). Seen on these questions at 10% or less only.
6. A long prompt cancels the gain of weight quantization: Q4_K_M over Q8_0 is +9% with the full prompt at 12 slots and +39% with a short one.

## Fresh questions (300 questions never used for tuning, `output/explore/held/`)

| context | prompt tokens | F1 | difference to full | thinking tokens | wall time at 12 workers |
|---|---|---|---|---|---|
| full | 12,252 | 0.596 | | 627 | 5269 s |
| ratio 50% | 6201 | 0.616 | +2.0 [-1.0, +4.9] | 740 | 3189 s |
| ratio 25% | 3170 | 0.587 | -0.9 [-5.0, +3.2] | 907 | 2466 s |
| ratio 10% | 1313 | 0.464 | -13.2 [-18.2, -8.0] | 1007 | 2021 s |
| budget 3000 tokens | 3282 | 0.596 | -0.0 [-3.7, +3.6] | 764 | 2154 s |
| budget 2000 tokens | 2241 | 0.583 | -1.3 [-5.0, +2.2] | 859 | 2037 s |

* Holds: about 3000 tokens keep the F1 of the full document, at 2.45x less wall time with 12 workers. Cutting to about 1300 tokens loses 13 points. Less context means longer thinking.
* Does not hold at the strength of finding 1: budget 3000 against ratio 25% is +0.9 points here (+4.7 on the grid questions), and budget 2000 loses 1.3 points, not 4.9. Do not claim "budget beats ratio"; claim "about 3000 tokens are enough".

## Sweet spot

Recommendation: keep about 3000 tokens of context for a thinking model on long-document questions; with 1-4 busy slots a larger budget (about 4500) costs almost nothing extra, with 8-12 busy slots every extra thousand tokens of context costs about 10% of decoding speed, so stay at 3000. Speed-up over the full document at this budget, decoding only: 1.05x at 1 busy slot, 1.39x at 4, 1.88x at 12; measured wall time with 12 workers and cold documents: 2.5x.


Best F1 per server second, prefix already cached: budget 4500 at 1-4 busy slots, budget 3000 at 8-12. The direction is stable, the exact boundary is not (at 8 slots the two win about half of the bootstrap resamples each).

## What is new, what is not

* Known: long context slows decoding (blogs, survey 2607.02574, FastKV 2502.01068, Kinetics 2506.05333); cutting a document to a fixed number of tokens (top-k retrieval).
* Also known, found on 2026-12-23 (`scratch/explore/lit3/findings.md`): the growth of the effect with batch size and its formula (Aladdin 2405.06856: decode iteration time linear in batch size x average context length; CoMem 2605.30842: flat at batch 1, linear at batch 16-64; Tokenomics roofline; Hydragen / Bifurcated Attention for shared prefixes).
* Still not found: token-level prompt compression evaluated under concurrency (the one systematic latency study, 2604.02985, runs at batch 1), i.e. "slower at 1 busy slot, 2x faster at 12"; the best context budget as a function of busy slots with accuracy on the other axis; a long prompt cancelling the gain of weight quantization as a measured result.
* This is a benchmark result with a rule. It is not a method.

## Tried on top of it and rejected

A gateway that picks the compression per question. An oracle shows large headroom (F1 0.703; 204 of 300 questions need only 5% of the document), but no cheap signal finds those questions: the model's own one-token verdict "are the passages sufficient" has AUC 0.59-0.65, answer confidence 0.55-0.67, retrieval scores 0.41-0.51, phrases in the thinking 0.73. Escalation ladders built on them gain +2 points in sample and -1.3 to -2.5 points on held-out halves.

## Open

* Fresh questions: done, see "Fresh questions" above. Still modelled, not clocked: every server-seconds figure below 12 workers (runs at 1 and 4 workers are queued, `logs/stage4.sh`).
* Cost for fewer than 12 busy slots is modelled from the step law, not measured end to end.
* One model, one machine, one task family.
