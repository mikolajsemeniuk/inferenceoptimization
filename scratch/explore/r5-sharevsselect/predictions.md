# Pre-registered predictions for the running "share or select" test

Written 2026-12-25 before any file under `output/explore/fork/` (and before `logs/fork-stage1.log`, `logs/fork-stage2.log`) was opened.
Inputs used: `output/explore/fork-smoke.jsonl`, `fork-patched.jsonl`, `reread-smoke2.jsonl`, thinking lengths from
`output/explore/{reread,held}/full/think/longbench-{hotpotqa,2wikimqa}.jsonl`, the dataset files, `cmd/research/fork/main.go`,
`logs/fork-stage1.sh`, `logs/fork-stage2.sh`. Model: `model.py`; per-document numbers: `predict.py` -> `predictions.json`, `out_predict.txt`.

## What the model assumes (each can fail on its own)

1. Step law `36.1 + 0.37 k + 0.611 x (cells read, thousands)`; shared cells counted `r(k)` times per step:
   default (rows) path `r(k) = 1 + 0.018 (k-1)^2` (1.16 at 4 sharers, 3.18 at 12), dense path `r = 1` plus 0.8 ms,
   and the dense path also reads the tails of slots that already finished.
2. Prefill: one stream 0.381 ms per token; k streams at once `0.289 + 0.0073 k + 0.00182 k P` ms per token.
3. Tokens: NarrativeQA 3.9 characters per token, QMSum 3.5 (guesses from the text format; the tool assumes 4.4, HotpotQA measured 4.15).
   So "3000 tokens" of retrieval are about 3.3k (NarrativeQA) and 3.8k (QMSum) real tokens.
4. Generated tokens per question (thinking + answer): the recorded HotpotQA / 2WikiMQA distribution (mean 522, median 291, p90 1277)
   scaled by 0.85 for NarrativeQA (mean about 445) and 1.20 for QMSum (mean about 625); select thinks 10% longer.
5. The tool embeds all chunks of the document once per question (m parallel calls): I charge `0.6 x m x 1.56 s`. A gateway would embed once (1.56 s).
6. Stock server (arms `separate`, `select`) copies idle slots to the host cache at a launch: 0.05 s per 1000 idle tokens.
7. Union size from a BM25 proxy (the arm uses bge-m3).

## P1. Wall time, totals and per question

| task | arm | total wall, s | per question, s | mean latency per question, s |
|---|---|---|---|---|
| NarrativeQA (9 documents, 85 questions) | separate | 1569 | 18.5 | 129 |
| | fork-rows | 669 | 7.9 | 29 |
| | fork-dense | 674 | 7.9 | 27 |
| | select-b3000 (as run) | 841 | 9.9 | 51 |
| | select-b3000, document embedded once | 776 | 9.1 | |
| | union-b3000 | 702 | 8.3 | 36 |
| QMSum (32 documents, 182 questions) | separate | 4419 | 24.3 | 104 |
| | fork-rows | 2518 | 13.8 | 37 |
| | fork-dense | 2564 | 14.1 | 36 |
| | select-b3000 (as run) | 2799 | 15.4 | 49 |
| | select-b3000, document embedded once | 2679 | 14.7 | |
| | union-b3000 | 2466 | 13.5 | 39 |

Ratios I commit to (point, and the range outside which I count the prediction as wrong):

| ratio of total wall time | NarrativeQA | QMSum | wrong if outside |
|---|---|---|---|
| fork-rows / separate | 0.43 | 0.57 | 0.33-0.67 |
| fork-dense / fork-rows | 1.01 | 1.02 | 0.92-1.08 |
| fork-rows / select (as run) | 0.80 | 0.90 | 0.70-1.00 |
| fork-rows / select (document embedded once) | 0.86 | 0.94 | 0.78-1.05 |
| union / fork-rows | 1.05 | 0.98 | 0.90-1.10 |

Statement behind the second row: in a lone burst the dense path does NOT beat the default path in wall time, although its step at 12
sharers is 23% shorter, because the wall time of a burst is set by the few longest thinkers, and with few active sharers both paths read
the document about once. The dense path should win only in mean latency per question, by under 10%.

## P2. Wall time per document by number of questions m

Predicted mean wall seconds per document (full table per document: `out_predict.txt`):

| task | m | documents | mean length, k tokens | separate | fork-rows | fork-dense | select (as run) | union | fork-rows / select |
|---|---|---|---|---|---|---|---|---|---|
| NarrativeQA | 5 | 1 | 19.5 | 120 | 61 | 61 | 61 | 56 | 1.00 |
| | 7-8 | 2 | 10.9 | 115 | 62 | 63 | 78 | 66 | 0.79 |
| | 9-12 | 6 | 13.9 | 203 | 81 | 81 | 104 | 86 | 0.78 |
| QMSum | 1-3 | 2 | 9.8 | 58 | 42 | 43 | 44 | 39 | 0.97 |
| | 4 | 7 | 16.1 | 109 | 70 | 72 | 72 | 65 | 0.98 |
| | 5-6 | 15 | 13.3 | 128 | 78 | 79 | 88 | 77 | 0.89 |
| | 7-8 | 6 | 12.9 | 164 | 91 | 93 | 107 | 93 | 0.85 |
| | 9-12 | 2 | 20.1 | 315 | 114 | 114 | 128 | 115 | 0.90 |

As a function (burst on an idle server, document 11.5k tokens, budget 3k, the recorded thinking-length spread, retrieval 1.56 s once):
wall per document separate / select / share-rows / share-dense = 28 / 23 / 28 / 28 s at m = 1; 75 / 51 / 54 / 55 at m = 4;
105 / 65 / 66 / 67 at m = 6; 135 / 77 / 75 / 77 at m = 8; 203 / 101 / 94 / 95 at m = 12.

## P3. The m at which share beats select

* Wall time per document, as run (retrieval once per question): share is level with select at m = 4-5 and ahead from m = 5-6;
  the lead stays small: 10-22% at m = 7-12. For m <= 3 select is ahead or level.
* With retrieval charged once per document: level at m = 6-8, lead under 10% at m = 12.
* For documents above about 17k real tokens with m <= 6: select level or ahead (ratio 0.98-1.15).
* Mean latency per question (not wall): share ahead from m = 4, by 25-35% at m >= 8, because select reads m x 3.3-3.8k tokens at once
  and share reads the document once.
* The arithmetic crossover `m* = D / B` (3.8 for 11.5k against 3k) is the per-step value on the dense path with all sharers active.
  In a lone burst I predict it does not show in wall time: there it is roughly `(D/B) x E[max thinking]/E[mean thinking]`, about 2-3 times later.

## P4. Accuracy

| comparison | prediction |
|---|---|
| fork-rows, fork-dense against separate (same prompts) | no difference: absolute difference of mean F1 at most 2 points on each task, interval over documents includes 0 |
| select against full document, QMSum | parity: absolute difference at most 1.5 points (word-overlap F1 against 70-word summaries is insensitive); level of F1 0.18-0.28 |
| select against full document, NarrativeQA | select lower by about 3 points (anything from -8 to +2); with 9 documents the interval will include 0; full-document F1 0.22-0.35 |
| union against full document | within 2 points on both tasks |

## P5. Smaller numbers

* Mean generated tokens: NarrativeQA about 445 (wrong if outside 300-650), QMSum about 625 (wrong if outside 450-900).
* `primer_s` about 0.38 ms per real token: means about 5.3 s (NarrativeQA) and 5.4 s (QMSum); wrong if the mean is outside 4-7 s.
* `evaluated_tokens` in the fork arms: 30-70 per question; in `separate` the whole prompt; in `select` 3.2-4.0k.
* Real document tokens: NarrativeQA mean about 13.9k, QMSum mean about 14.0k (tool's assumption: 12.3k and 11.2k).
