# SuffixDecoding: Extreme Speculative Decoding for Emerging AI Applications

- **Authors:** Gabriele Oliaro, Zhihao Jia, Daniel Campos, Aurick Qiao (Snowflake AI Research, CMU)
- **Venue:** NeurIPS 2025 (arXiv v3, 7 Oct 2025)
- **Link:** https://arxiv.org/abs/2411.04975 ; code: https://github.com/snowflakedb/ArcticInference

## Problem and core idea

Agentic workloads (multi-agent pipelines, self-refinement, self-consistency) emit long, repetitive outputs. Draft-model speculative decoding spends GPU time on long drafts; model-free methods such as Prompt Lookup Decoding (PLD) are cheap but speculate a fixed length regardless of confidence. SuffixDecoding is model-free: it keeps CPU-side suffix trees over prompts and past outputs, matches the current suffix, and drafts long when the match is strong and short when it is weak. No GPU is used for drafting.

## Method

**Two trees.** A global tree over previous outputs (built offline in O(n) or updated after each request) and a per-request tree over the current prompt and output (Ukkonen, online). Space is O(n).

**Matching.** For pattern length p, walk the tree from the root along the last p tokens. A failed match means no draft for that p.

**Speculation tree.** From the matched node N_p, with counts from the corpus:
- C(N) = COUNT(N) / sum of COUNT over the children of parent(N)
- D(N) = D(parent(N)) × C(N), with D(N_p) = 1

Leaves are expanded greedily, always adding the child with the highest D, until the tree reaches MAX_SPEC.

**Adaptive length.** MAX_SPEC(p) = α·p, motivated by accepted tokens rising with match length. The authors report α in [1, 4] works well.

**Selection.** Candidate trees are built for both suffix trees and every p = 1..P. The winner maximises SCORE(T) = sum of D(N) over T, read as expected accepted tokens.

**Hybrid.** If SCORE > τ, use the suffix draft; otherwise fall back to EAGLE-3. Guidance: τ near the fallback's mean accepted tokens (MAT) for mixed workloads, τ = 0 for repetitive ones.

"Tree" variants verify a branching tree; "linear" variants verify a single chain.

## Experimental setup

- **Main comparison:** Llama-3.1-8B-Instruct, one H100 80GB, batch size 1, inside a modified Spec-Bench codebase.
- **Baselines:** vanilla, EAGLE, EAGLE-2, EAGLE-3, PLD, Token Recycling.
- **Workloads:** AgenticSQL (proprietary multi-agent text-to-SQL: Classify, Extract, Enrich, SQL1-3, Combine); traces of OpenHands on SWE-Bench; Spec-Bench (13 categories, non-agentic).
- **End-to-end:** vLLM, all-hands/openhands-lm-32b-v0.1-ep3, 4 H100 with tensor parallelism 4, prefix caching on, live OpenHands agent on SWE-Bench Verified, max 100 iterations. Baseline is vLLM's PLD only.
- **Ablations:** simulated greedy verifier on offline traces (draft token compared with the ground-truth response).
- **Metrics:** speedup in time per output token (TPOT) over vanilla, MAT, acceptance rate, speculation time per token.

## Results

### Overall (8B, batch 1)

| Method | AgenticSQL speedup / MAT / TPOT ms | SWE-Bench speedup / MAT / TPOT ms | Spec-Bench speedup / MAT / TPOT ms |
|---|---|---|---|
| Vanilla | 1.0 / 1.0 / 25.92 | 1.0 / 1.0 / 50.07 | 1.0 / 1.0 / 25.08 |
| Suffix linear | 5.35 / 6.35 / 7.31 | 2.45 / 7.82 / 27.44 | 1.66 / 1.77 / 16.94 |
| Suffix tree | 5.18 / 6.24 / 7.59 | 2.43 / 7.55 / 27.71 | 1.66 / 1.75 / 16.88 |
| Hybrid tree | 4.07 / 7.50 / 9.60 | not run | 2.46 / 4.68 / 11.15 |
| Hybrid linear | 3.80 / 7.26 / 10.87 | not run | 2.50 / 4.55 / 10.75 |
| Token Recycling | 2.71 / 3.17 / 9.78 | 1.36 / 3.05 / 43.77 | 2.17 / 2.55 / 11.95 |
| PLD | 2.11 / 2.37 / 15.17 | 1.50 / 3.17 / 37.76 | 1.45 / 1.61 / 19.19 |
| EAGLE-3 | 1.62 / 3.16 / 18.97 | failed | 2.37 / 4.65 / TPOT not in table |
| EAGLE-2 | 1.86 / 3.57 / 14.68 | failed | 1.83 / 3.47 / 14.39 |

EAGLE variants failed on SWE-Bench because contexts exceed 8192 tokens; Token Recycling also failed on some repositories.

### AgenticSQL per task (speedup, suffix linear)

Classify 3.02, Extract 9.85, Enrich 10.41, Combine 4.85, SQL1 3.21, SQL2 2.84, SQL3 3.21. MAT is about 11.8 (Extract) and 12.4 (Enrich) but about 3.0-4.0 on the SQL steps. On SQL2, EAGLE-3 (2.50x) is close to suffix (2.84x).

### Overhead

Speculation time per generated token on AgenticSQL: suffix 0.043 ms, PLD 0.298, Token Recycling 0.592, EAGLE-3 4.85. On SWE-Bench: suffix 0.17 ms, PLD 0.19, Token Recycling 10.6. The paper quotes about 20 µs per draft token.

### Acceptance rate

AgenticSQL: suffix linear 0.415, tree 0.375, PLD 0.173, EAGLE-3 0.036, Token Recycling 0.028. SWE-Bench: suffix linear 0.296, PLD 0.225.

### End-to-end (32B, vLLM)

Decoding dominates task time over prefill and code execution. SuffixDecoding beats PLD by 1.3-3x, with 1.8-4.5x speculative speedup over vanilla, varying by repository. Task score equals the model's 37.2% on SWE-Bench Verified (the method preserves the output distribution).

### Headline claims

Up to 5.3x; 2.8x over EAGLE-2/3 and 1.9x over Token Recycling (AgenticSQL averages).

## Ablations and negative results

- **Alone it loses on open-ended work:** 1.66x on Spec-Bench, below EAGLE-3 (2.37x) and Token Recycling (2.17x).
- **Tree speculation did not help:** linear equals or beats tree on the overall speedup on AgenticSQL and SWE-Bench, and ties on Spec-Bench. The paper does not discuss this as a negative result.
- **Hybrid hurts on agentic work:** 4.07x vs 5.35x, despite higher MAT (7.5 vs 6.35), because fallback drafting is expensive (1.30 ms vs 0.047 ms per token for the tree variants).
- **Threshold sweep, Spec-Bench:** overall speedup τ=0: 1.66, 1: 1.80, 2: 2.03, 3: 2.13, 4: 2.25, 5: 2.37, 6: 2.31, 7: 2.50.
- **Threshold sweep, AgenticSQL:** τ=0: 5.35, 1: 3.95, 2: 3.80, 3: 3.22, 7: 3.66.
- **Global vs per-request tree (AgenticSQL):** using both is best except on Enrich and Extract, where the scorer sometimes picks the worse per-request draft. Global beats per-request everywhere except Combine, which copies from its context.
- **Tree size (WildChat, Magicoder, 256 to 10,000 outputs, α=1):** speedup keeps rising with size (plot range about 1.0-1.7x), acceptance rate stays roughly flat because shorter matches yield shorter drafts.
- **Distribution shift:** a tree built on 4,000 WildChat outputs gives 1.5x and 8% acceptance on SpiderSQL, against 2.6x and 20% with 500 SpiderSQL examples. With online insertion it nearly closes the gap after 500 requests.
- **Predicting usefulness:** average next-token entropy of a tree built from about 100 outputs tracks performance. Extract 0.086, Enrich 0.17, Classify 0.74, SQL and Combine about 1.5, Spider 2.50, Magicoder 2.95, WildChat 3.43.
- **Memory and latency:** 1K / 5K / 10K / 20K entries (27M / 143M / 285M / 572M tokens) use 1.67 / 2.98 / 4.07 / 6.15 GB. Update about 4 µs per token, lookup about 11-12 µs per speculated token. Extrapolated: 144 GB of RAM holds about 31 days of one A100's output at 5,000 tok/s. LRU eviction is suggested, not evaluated.

## Limitations stated by the authors

- Weaker than draft models on open-ended, non-repetitive tasks.
- The scoring function can choose the wrong tree (Enrich, Extract).
- The global tree grows with history and eventually needs eviction.
- Batch-level control of how much to speculate is left to future work (TurboSpec, AdaServe could be combined with the per-request scores).

## Limitations noticed by the summariser (not stated in the paper)

- **Overall speedup appears to be a mean of ratios.** The AgenticSQL 5.35x equals the unweighted average of the seven per-task speedups. The ratio of overall TPOTs in the paper's own table is 25.92/7.31 = 3.5x, and against Token Recycling 9.78/7.31 = 1.34x, not 1.9x or 2x. SWE-Bench: 50.07/27.44 = 1.8x, not 2.45x.
- Main comparisons run at batch size 1 in a research codebase, not a production engine. vLLM results compare only with PLD; no batch-size or throughput study is reported.
- AgenticSQL is proprietary and cannot be reproduced.
- EAGLE heads were unusable on long contexts, so SWE-Bench has no model-based comparison.
- P, α and τ used in the main experiments are not clearly stated; no numeric α sweep is given (only Fig. 2b).
- The D values come from raw counts with no smoothing; a path seen once gets probability 1. SCORE's calibration as expected accepted tokens is never measured.
- Verification cost is not part of the selection rule. SCORE only grows with more nodes; length is limited by the αp heuristic alone.
- Ablations use a simulated greedy verifier; sampling with temperature is not studied.
- A shared global tree across users raises privacy and timing side-channel questions that are not discussed.
- The memory figures imply roughly 8-11 bytes per token, very low for a suffix tree; the implementation detail that permits this is not explained.
- The threshold sweeps are non-monotonic, and the best Spec-Bench τ is at the edge of the tested range.
- End-to-end concurrency is given as 8 in the figure caption and as at most 16 workers in the appendix.

## Open questions and hooks

- **Cost-aware draft length:** choose the number of nodes by maximising expected accepted tokens per unit of verification latency (depending on batch size and hardware), with calibrated or learned acceptance probabilities instead of MAX_SPEC = αp.
- **Cascade of drafters:** replace the fixed threshold τ with a per-step router (suffix, draft head, none) based on score, entropy and measured costs.
- **Semantic caching:** retrieve similar past requests and build a small per-request tree from their answers, instead of one global tree; this could also isolate tenants.
- **KV cache:** long accepted chains often copy the context; study joint eviction of tree entries and prefix-cache blocks.
- **Reasoning budgets:** repetition within long chain-of-thought or agent loops could be measured with the trees, both to speed up decoding and to detect unproductive loops for early stopping.
- **Quantization:** not addressed; a quantized target changes verification cost and therefore the best draft length.
- **Entropy as a deployment predictor:** the correlation is shown only as a table; a quantitative model predicting speedup from entropy, verification cost and output length is open.
