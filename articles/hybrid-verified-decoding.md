# Hybrid Verified Decoding: Learning to Allocate Verification in Speculative Decoding

- Authors: Xin Su, Dawid Majchrowski, Fangyuan Yu, Vanshil Atul Shah, Sebastian Rogawski, Pawel Morkisz, Anahita Bhiwandiwalla, Phillip Howard (Thoughtworks, Nvidia)
- Year / venue: 2026, arXiv preprint 2606.01019v1 (cs.CL, 31 May 2026); no venue stated
- Link: https://arxiv.org/abs/2606.01019

## Problem and core idea
Parameter-free draft sources (suffix or prompt lookup) propose long continuations almost for free, common in agentic and structured work. But a suffix match may be accepted for only a few tokens, wasting a verification step. The paper predicts, before verification, how many tokens of the cache draft the target will accept, and uses that to choose between the cache draft and a model-based drafter (EAGLE3) at every step. Target model and verification rule are unchanged.

## Method
- Cache draft: d_c = D_C(x_1:t; C), a suffix cache as in SuffixDecoding, over prompt plus committed tokens, initialised from warmup traces.
- Features phi_t: cache match (suffix score, matched length, draft length); decode state (prompt length, generated length, relative position); recent history (cache selection rate, accepted lengths); draft structure (whitespace, punctuation, line breaks, brackets, delimiters).
- Predictor: MLP, 2 hidden layers of 256, ReLU; lr 0.001, batch 65536, 20 epochs, seed 42. Squared-error regression on accepted length.
- Labels from trace replay, with no extra target inference: y_t = max l in {0..|d_c|} such that d_c[1:l] = x_{t+1:t+l} in a recorded greedy target trace. Every token position is a training state.
- Rule: if y_hat >= tau verify d_c, else verify D_m(x) (EAGLE3). tau = 6.
- Loop: build cache draft, score, pick, verify, append committed block, update cache and history.
- EAGLE3: 32 draft tokens, depth 8, top-k 4. Suffix cache: depth 64, max draft 64, speculative factor 1.0, offset 0.0, min token probability 0.1.

## Experimental setup
- Targets: Qwen3-8B, Qwen3-4B, Llama-3.1-8B-Instruct, each with a public EAGLE3 checkpoint.
- 16 datasets in 6 families: agentic editing (Delegate-52, InstructEdit/FineEdit); code (RepoBench, SWE-bench OpenHands, Magicoder, MBPP); structured (BFCL, Spider); multi-hop QA (HotpotQA, MuSiQue, 2WikiMultiHopQA); long context (InfiniteBench, CNN/DailyMail, GovReport); open-ended (Alpaca, MT-Bench).
- 20 test prompts per dataset (320 per model); separate warmup/training prompts from the same dataset.
- Batch 1, temperature 0, float16, max 8192 new tokens, max length 16384, H100, official EAGLE repository generation loop. About 50 GPU-hours in total.
- Baselines: greedy (G), EAGLE3 (E3), SuffixDecoding (SD), frequency-based hybrid (FH: same cache-first/EAGLE3 fallback, decided by the SuffixDecoding frequency score).
- Metrics: tokens/s, speedup (throughput ratio), cycles per 1K tokens, time per cycle, accepted length, draft-source share.

## Results
Unweighted mean of per-dataset speedups of the method over each baseline:

| Model | vs G | vs E3 | vs SD | vs FH |
|---|---|---|---|---|
| Qwen3-8B | 3.16 | 1.15 | 3.32 | 1.30 |
| Qwen3-4B | 2.53 | 1.29 | 1.95 | 0.99 |
| Llama3.1-8B | 3.20 | 2.04 | 2.66 | 1.29 |

- Faster than greedy in 47/48 model-dataset pairs and than SD in 46/48; the text quotes averages of 2.97x and 2.64x.
- Agentic datasets: beats E3 in every setting, 2.73x average (1.44 to 5.49), and beats FH there too.

Aggregates (tokens/s; cycles/1K; mean accepted; cache share %):

| Method | Qwen3-8B | Qwen3-4B | Llama3.1-8B |
|---|---|---|---|
| Greedy | 39.9; 998.7 | 38.3; 1000 | 40.7; 1000 |
| EAGLE3 | 109.5; 240.2; 3.16; 0 | 76.7; 309.7; 2.23; 0 | 47.7; 571.0; 0.75; 0 |
| Suffix | 42.1; 397.8; 1.51; 97.6 | 54.6; 346.1; 1.89; 97.6 | 78.2; 264.0; 2.79; 93.9 |
| Freq hybrid | 105.0; 188.4; 4.31; 8.0 | 104.5; 223.9; 3.47; 8.2 | 98.3; 234.9; 3.26; 9.4 |
| Hybrid Verified | 133.0; 189.7; 4.27; 9.7 | 101.1; 228.6; 3.37; 8.8 | 126.2; 200.1; 4.00; 18.6 |

Predictor quality (positive: true accepted length >= 6):

| Model | P(y>=6) % | P(y_hat>=6) % | Precision | Recall |
|---|---|---|---|---|
| Qwen3-8B | 4.8 | 3.8 | 78.2 | 61.4 |
| Qwen3-4B | 6.6 | 5.4 | 82.9 | 67.8 |
| Llama3.1-8B | 8.9 | 8.1 | 87.6 | 79.8 |

- Selected cache drafts by family (count, mean accepted tokens): agentic 14,783, 18.0; code 13,455, 16.6; structured 1,063, 7.1; multi-hop 2,596, 8.9; long context 4,711, 22.6; open-ended 436, 9.7.
- Llama time per cycle: HVD 39.6 ms, SD 48.4, FH 43.3, E3 36.7.
- Cross-GPU (Qwen3-8B, InfiniteBench, only 4 prompts), vs E3: RTX 5090 1.59x (cycles/1K 260.0 to 152.9); H100 1.73x (257.1 to 135.2); B200 only 1.06x (256.8 to 230.3).
- vLLM prototype (Qwen3-8B, H100, batch 1): vs E3 2.31x (MT-Bench), 3.56x (CNN/DailyMail); vs SD 1.21x and 1.16x.

## Ablations and negative results
- Prompt-template diagnostic (Llama, MT-Bench; accepted tokens, cycles/1K, tokens/s): E3 without chat template 1.20, 455, 55.6; E3 with official template 4.21, 192, 134.4; HVD without template 7.32, 120, 194.2. The learned drafter is very sensitive to prompt construction.
- Qwen3-4B: FH is as good or better on average (0.99; 104.5 vs 101.1 tokens/s).
- Cache-only SD is often barely faster than greedy (Qwen3-8B: 42.1 vs 39.9 tokens/s).
- B200 gain nearly vanishes.
- No ablation of features, threshold, predictor architecture or regression vs classification.

## Limitations
### Stated by the authors
Only the Qwen and Llama families; only one pair of draft sources (suffix cache and EAGLE3); other sources such as multi-head drafters are not evaluated.

### Noticed by the summarizer (mine, not the authors')
- The method loses to plain EAGLE3 in 20 of 48 cells of Table 1 (my count), mostly open-ended, multi-hop QA and structured tasks. No per-step fallback guarantee exists.
- tau = 6 is fixed and unswept. It ignores drafting and verification costs, draft length, and what EAGLE3 would achieve in the same state. The right quantity is the comparative gain per unit time, y_cache versus y_eagle, not an absolute y_cache.
- MSE regression is used for what is effectively a rare-event threshold decision; no classification, quantile or calibrated alternative is compared. FH's threshold is not described as tuned.
- Predictor inference overhead, training-set size and cross-model or cross-dataset generalisation are not reported. Training prompts come from the same dataset as the test prompts.
- Labels use a greedy trace; sampling (temperature > 0) is untested.
- 20 prompts per dataset, no variance or confidence intervals.
- Qwen3-8B: cycles/1K match FH (189.7 vs 188.4), yet throughput is 133.0 vs 105.0. The gain must come from per-cycle time, which is not analysed for Qwen.
- Llama EAGLE3 accepts only 0.75 tokens on aggregate and is barely above greedy, although it reaches 4.21 on MT-Bench with the official template. This suggests a weak or misconfigured baseline on some datasets, inflating the 2.04x.
- vLLM reports 2.31x and 3.56x over E3 on MT-Bench and CNN/DailyMail, while the offline Table 1 gives 0.98 and 0.94 for Qwen3-8B. This is not explained.
- No batching above 1, so no evidence about server throughput or latency under load.

## Open questions and hooks (summarizer's ideas)
- Predict both drafters' payoff and cost, then choose by expected tokens per millisecond; or a contextual bandit learned online, without offline traces.
- Choose draft length or truncate the cache draft by per-token acceptance confidence, or merge cache and EAGLE3 candidates into one tree instead of either/or.
- Add "no speculation" as an arm; make tau depend on hardware (B200 result) and batch load.
- Semantic caching: the same accepted-length predictor could gate drafts retrieved from a cross-request semantic cache; target verification keeps it lossless.
- KV cache: account for rollback and memory cost of long rejected drafts; use KV reuse across agent turns as a predictor feature.
- Quantization: how do payoff distribution and threshold change with a quantized target or drafter, where verification cost shrinks (Qwen3-4B suggests simple heuristics then suffice)?
- Cascades/routing: this is per-step routing; target hidden states or EAGLE3 confidence could be router features.
- Reasoning budgets: reasoning traces repeat heavily; test whether payoff differs between thinking and answer phases.
