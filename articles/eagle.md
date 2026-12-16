# EAGLE: Speculative Sampling Requires Rethinking Feature Uncertainty

- **Authors:** Yuhui Li, Fangyun Wei, Chao Zhang, Hongyang Zhang (Peking University, Microsoft Research, University of Waterloo, Vector Institute)
- **Year / venue:** arXiv 2401.15077, 2024 (summary based on v3, 4 March 2025). The PDF read does not name a venue.
- **Link:** https://arxiv.org/abs/2401.15077 ; code: https://github.com/SafeAILab/EAGLE

## Problem and core idea
Speculative sampling needs a cheap, accurate draft model. A smaller model of the same family is often unavailable (e.g. for LLaMA2-Chat 7B) or too slow (7B drafting for 13B). Head-based methods (Medusa, Lookahead) are cheap but inaccurate: the paper quotes about 0.6 draft accuracy for Medusa, lower for Lookahead, and about 0.8 for EAGLE.

EAGLE rests on two observations:
1. Autoregression on **features** (the second-to-top-layer hidden states before the LM head) is easier than on tokens.
2. The next feature is ambiguous, because it depends on which token gets sampled. The fix is to give the drafter the token sequence **shifted one step ahead** of the features, so it sees the sampling outcome.

## Method
**Draft model:** target embedding layer (frozen) + trainable autoregression head (one FC layer reducing 2×hidden to hidden, then one transformer decoder layer) + target LM head (frozen).

Inputs are features F_{1:i} and tokens T_{2:i+1}; the output is f̂_{i+1}. A token is sampled from LM_head(f̂_{i+1}), and feature and token are appended for the next step. So approximate features are fed back in.

**Loss:**
- L_reg = SmoothL1(f_{i+1}, DraftModel(T_{2:i+1}, F_{1:i}))
- L_cls = CrossEntropy(softmax(LM_head(f_{i+1})), softmax(LM_head(f̂_{i+1})))
- L = L_reg + w_cls·L_cls, with w_cls = 0.1 (L_cls is about an order of magnitude larger numerically).

Uniform noise U(-0.1, 0.1) is added to target features during training to limit error accumulation.

**Tree draft and tree attention:** one static tree for all models, temperatures and batch sizes (k = 4 children at the root, deeper and wider on high-probability branches). The draft model makes 5 forward passes with tree or chain drafts. Greedy uses top-k children; sampling draws k tokens. The authors say the tree was chosen by intuition and not optimized.

**Verification:** one target forward pass over the tree, then multi-round speculative sampling at each node. For candidates t_i ~ p̂_i, i = 1..k: accept t_i with probability p(t_i)/p̂_i(t_i); on rejection set p ← norm(max(0, p − p̂_i)) and try the next. If all are rejected, sample from the residual p. The output distribution equals the target's.

**Training:** ShareGPT, 68,000 dialogue iterations, AdamW, lr 3e-5, betas (0.9, 0.95), gradient clipping 0.5. Trainable parameters: 0.24B (7B), 0.37B (13B), 0.56B (33B), 0.99B (70B), 0.28B (Mixtral). Takes 1-2 days: 7B-33B on an RTX 3090 node, 70B on 4x A100 40G. The introduction cites 2-4B training tokens, against 3,000B for TinyLlama.

## Experimental setup
- **Models:** Vicuna 7B/13B/33B, LLaMA2-Chat 7B/13B/70B, Mixtral 8x7B Instruct v0.1.
- **Data:** MT-bench (dialogue), HumanEval (code), GSM8K (math), Alpaca (instructions); temperature 0 and 1.
- **Baselines:** vanilla decoding; speculative sampling with a 7B drafter (best draft length from 2 to 10); DistillSpec (forward KL, same training data); Medusa and Lookahead (numbers **copied from their reports**, greedy only).
- **Hardware:** RTX 3090 (24 GB), A100 40G (4 for 70B); FP16.
- **Metrics:** wall-clock speedup; τ (tokens accepted per target forward pass); n-α (chain-draft acceptance rate with n predicted, possibly inexact, features in the input). Batch size 1 unless stated.

## Results
**MT-bench speedup (bs = 1)**

| Target | EAGLE T=0 | EAGLE T=1 | Medusa / Lookahead T=0 | SpS / DistillSpec T=0 | SpS / DistillSpec T=1 |
|---|---|---|---|---|---|
| Vicuna 7B | 2.90x | 2.13x | 1.97x (M) | N/A | N/A |
| Vicuna 13B | 3.07x | 2.32x | 1.92x (M) | N/A | N/A |
| Vicuna 33B | 2.95x | 2.40x | 1.94x (M) | 1.12x / 1.27x | 1.09x / 1.22x |
| LC 7B | 2.78x | 2.22x | 1.64x (L) | N/A | N/A |
| LC 13B | 3.03x | 2.68x | 1.51x (L) | N/A | N/A |
| LC 70B | 3.01x | 2.67x | 1.45x (L) | 1.88x / 2.13x | 1.84x / 2.06x |

(Baseline values are read from Figures 1 and 2.) Claimed gains are 1.47x-1.60x over Medusa and 1.70x-2.08x over Lookahead.

**Other datasets (speedup / τ)**

| Model | HumanEval T=0 | GSM8K T=0 | Alpaca T=0 | HumanEval T=1 | GSM8K T=1 | Alpaca T=1 |
|---|---|---|---|---|---|---|
| V7B | 3.33/4.29 | 3.01/4.00 | 2.79/3.86 | 2.39/3.43 | 2.34/3.29 | 2.21/3.30 |
| V13B | 3.58/4.39 | 3.08/3.97 | 3.03/3.95 | 2.65/3.63 | 2.57/3.60 | 2.45/3.57 |
| V33B | 3.67/4.28 | 3.25/3.94 | 2.97/3.61 | 2.76/3.62 | 2.77/3.60 | 2.52/3.32 |
| LC7B | 3.17/4.24 | 2.91/3.82 | 2.78/3.71 | 2.61/3.79 | 2.40/3.52 | 2.29/3.33 |
| LC13B | 3.76/4.52 | 3.20/4.03 | 3.01/3.83 | 2.89/3.78 | 2.82/3.67 | 2.66/3.55 |
| LC70B | 3.52/4.42 | 3.03/3.93 | 2.97/3.77 | 2.92/3.76 | 2.74/3.58 | 2.65/3.47 |

Code is easiest (templated text); temperature 1 is consistently slower than 0.

**Acceptance on MT-bench:** T=0: τ 3.62-3.98, 0-α 0.74-0.79, 1-α 0.69-0.74, 4-α 0.64-0.71. T=1: τ 3.17-3.46, 0-α 0.71-0.73, 4-α 0.64-0.69. The largest drop is from the first inexact feature; after that α is fairly flat.

**Mixtral 8x7B (MT-bench, T=0):** only 1.50x, τ = 3.25, α from 0-α to 4-α: 0.67, 0.62, 0.61, 0.64, 0.63. Explanation given: shorter acceptance, and verifying several tokens may touch more than the usual 2 experts, raising memory reads.

**With gpt-fast (LC 7B, RTX 3090, MT-bench, T=0), tokens/s**

| Setup | FP16 | int4 |
|---|---|---|
| Hugging Face vanilla | 24.5 | N/A |
| gpt-fast | 55.1 | 106.9 |
| EAGLE + gpt-fast | 100.2 | 160.4 |

**Batch size (MT-bench, T=0), speedup at bs = 1/2/3/4**
- Vicuna 7B: 2.90 / 2.87 / 2.65 / 2.76x (bs 4 beats 3 because of target multi-token pass timing).
- LC 70B: 3.01 / 2.81 / 2.50 / 2.40x.
- Maximum-throughput gain: 1.97x (V7B) and 1.99x (70B), each method at its own maximum batch: 8 vanilla vs 7 EAGLE (RTX 3090), 5 vs 4 (4x A100). At bs = 7, dropping tree attention was better.

## Ablations and negative results
- **Tree vs chain (T=0):** τ rises by 0.62-0.75 (Vicuna 7B 3.20 → 3.94; LC 70B 3.12 → 3.81). Speedup goes from 2.39/2.56/2.42 to 2.90/3.07/2.95x (Vicuna 7/13/33B) and from 2.27/2.64/2.66 to 2.78/3.03/3.01x (LC 7/13/70B). Speedup gains less than τ because each pass processes more tokens.
- **Drafter inputs (Vicuna 7B, Figure 8, final epoch, approximate readings at T=0):** token only ≈1.5x, feature only ≈1.9x, feature + unshifted token ≈2.1x, feature + shifted token ≈2.75x. The same ordering holds at T=1 (≈1.1 / 1.35 / 1.5 / 2.0x). Token-only 0-α is only ≈0.3 at T=0. The curves are still rising at the last epoch.
- **Training data (LC 7B, T=0):** fixed ShareGPT answers give 2.78x, τ 3.62; answers generated by the target give 2.88x, τ 3.75. The difference is small.
- **DistillSpec:** helps only a little, because the drafter's cost, not its acceptance, is the bottleneck.
- **Plain speculative sampling:** no speedup for 13B with a 7B drafter.

## Limitations
**Stated or acknowledged by the authors**
- The tree structure is not optimized and the best one is likely context-dependent (e.g. smaller at large batch).
- Gains shrink as batch size grows; EAGLE uses slightly more GPU memory.
- Modest gain on the MoE model.
- Latency is the main target.
- A drafter must be trained per target model.

**Noticed by me (not from the authors)**
- Medusa and Lookahead numbers are copied from their own reports, not rerun under the same hardware, software stack or tree.
- No variance, repeated runs or confidence intervals. Number of prompts, generation length limits and the software for the main experiments are not fully specified.
- No time breakdown (draft pass, verification pass, tree bookkeeping), and no measured latency or memory per tree size.
- Throughput is only an offline fixed-batch test up to bs 7: no continuous batching, request arrival, TTFT, tail latency or energy. Speedups may not carry over to a loaded server.
- Speedup over an optimized runtime is much smaller: from Table 4, 100.2/55.1 ≈ 1.82x (FP16) and 160.4/106.9 ≈ 1.50x (int4), against 2.78x for the same model in Figure 1 (my ratios). This suggests headline speedups depend strongly on baseline overhead.
- Losslessness is argued theoretically and not measured; numerical effects (quantization, tree attention) are not checked.
- Feature noise augmentation, w_cls, head depth and tree depth have no ablation.
- Training and test data are all English chat, code and math; no long context, RAG, other languages or domain shift. Data sensitivity was tested on one model and dataset only.
- Old target models; no long chain-of-thought or reasoning workloads.

## Open questions and hooks (my suggestions)
- **Adaptive drafting:** choose tree shape and depth online from drafter confidence, batch size, free GPU compute or temperature; this includes switching speculation off under load. The paper shows both the static tree and the bs = 7 reversal.
- **Quantization:** quantizing target and drafter changes the draft/verify cost ratio (1.82x → 1.50x in Table 4). A cost model for when speculation stops paying, or a drafter trained on quantized-target features, is open.
- **KV cache:** tree attention, KV rollback and memory per request (max bs drops by 1). KV compression or eviction could change feature quality and acceptance.
- **MoE:** expert-aware tree pruning to reduce the number of distinct experts loaded per verification pass.
- **Semantic caching:** cached answers to similar queries could seed draft-tree branches (retrieval drafting, as in REST) alongside EAGLE's learned branches.
- **Cascades / routing:** drafter features, or per-request acceptance rate and entropy, might serve as a free difficulty signal for routing or early escalation. Not studied in the paper.
- **Reasoning budgets:** acceptance varies by task (code > math > instructions for τ). Acceptance over a long reasoning trace could help predict cost or decide when to stop thinking; untested.
- **Training on the fly:** target features are available during serving, so the single-layer head could be updated online for the live traffic distribution.
