# H2O: Heavy-Hitter Oracle for Efficient Generative Inference of Large Language Models

- **Authors:** Zhenyu Zhang, Ying Sheng, Tianyi Zhou, Tianlong Chen, Lianmin Zheng, Ruisi Cai, Zhao Song, Yuandong Tian, Christopher Ré, Clark Barrett, Zhangyang Wang, Beidi Chen
- **Year / venue:** 2023, NeurIPS 2023 (arXiv v3, Dec 2023)
- **Link:** https://arxiv.org/abs/2306.14048 ; code: https://github.com/FMInference/H2O

## Problem and core idea

The KV cache grows linearly with sequence length and batch size. The paper's example: a 30B model at batch 128 and length 1024 needs 180 GB of KV cache. The goal is a fixed-size cache with a cheap eviction policy and no retraining.

Observations:
1. **Sparsity.** Attention matrices are over 95% sparse in almost all layers (OPT, Wikitext-103 validation; threshold = 1% of each row's maximum).
2. **Heavy hitters (H2).** Accumulated attention per token follows a power law. In the paper's figure it correlates with word co-occurrence counts in the data. Removing H2 tokens sharply degrades accuracy.
3. **Local statistics suffice.** Scores accumulated only over past decoding steps work about as well as "global" scores that include future tokens (which are infeasible in deployment).

## Method

The budget is k cache entries. At step i:
- if i <= k, keep everything;
- otherwise compute attention o_i over the retained keys only (renormalized, evicted entries contribute zero), accumulate a score per token, and evict the one token from S_{i-1} ∪ {i} whose removal leaves the largest summed score.

Practical design:
- The budget is split **half heavy hitters, half most recent tokens**.
- Eviction is decided **independently per layer and per attention head**.
- Memory is preallocated and evicted slots are overwritten in place. The recent half is a circular queue.
- Each decoding step, the oldest recent entry leaves the recent window and one heavy hitter is evicted per head.
- After prefill, K heavy hitters and K recent tokens are selected from the prompt. Nothing is evicted while the cache holds fewer than 2K entries.
- Built on FlexGen (OPT only for the system experiments).

**Theory.** Eviction is framed as "dynamic submodular" maximization. Assuming the attention score function is submodular and monotone and changes slowly between steps, greedy selection satisfies f(S) >= (1 − α)(1 − 1/e)·max_{|S|=k} f(S) − β.

## Experimental setup

- **Models:** OPT (6.7B to 175B claimed), LLaMA-7B/13B/30B, GPT-NeoX-20B.
- **Tasks:** COPA, MathQA, OpenBookQA, PiQA, RTE, Winogrande (lm-eval-harness, 5-shot by default); XSUM, CNN/DailyMail (HELM, zero-shot, 1000 test samples). AlpacaEval and MT-bench are announced for the appendix, but I found no such results in it.
- **Budgets:** 4% to 100%; the appendix lists 4/10/20/60% of prompt length.
- **Baselines (accuracy):** full cache; "Local" (recent tokens only); Sparse Transformer strided and fixed; full cache with 0/1-shot prompts.
- **Baselines (speed):** Hugging Face Accelerate, DeepSpeed ZeRO-Inference, FlexGen.
- **Hardware:** NVIDIA T4 16 GB (with CPU offload where needed), A100 80 GB.
- **Metrics:** task accuracy or summarization score; throughput = generated tokens / (prefill + decode time); latency.

## Results

### Accuracy
The headline claim is 5–10× KV memory reduction with comparable accuracy on a **majority** of tasks (20% budget = 5×). Most per-budget curves are figures only.

Table 1 (the model is not named in the text I extracted):

| Method | PiQA | COPA | OpenBookQA | Winogrande |
|---|---|---|---|---|
| Full, 5-shot | 80.09 | 81.00 | 44.80 | 71.51 |
| Full, 0-shot | 78.89 | 76.00 | 41.40 | 70.00 |
| Full, 1-shot | 79.11 | 76.00 | 43.60 | 70.24 |
| Local | 57.94 | 56.00 | 28.40 | 51.30 |
| H2O (20%, about 1.2 shots' worth of tokens) | 79.22 | 85.00 | 43.80 | 71.67 |

Table 2, OPT-30B, 20% budget, with and without keeping H2:

| Policy | COPA | OpenBookQA | PiQA | Winogrande |
|---|---|---|---|---|
| Full | 85.00 | 43.20 | 78.51 | 70.24 |
| Local / +H2 | 48.00 / 84.00 | 25.20 / 43.00 | 55.82 / 78.45 | 49.17 / 69.06 |
| Sparse strided / +H2 | 50.00 / 83.00 | 24.60 / 42.60 | 56.20 / 78.24 | 47.59 / 69.61 |
| Sparse fixed / +H2 | 61.00 / 76.00 | 23.80 / 41.40 | 58.60 / 77.80 | 49.88 / 64.96 |

On some tasks H2O slightly beats the full cache (+0.73% on OPT-66B RTE, +0.64% on OPT-30B MathQA, +0.18 on GPT-NeoX XSUM), which the authors read as a regularization effect. "Local" can collapse even at a 60% budget (e.g. LLaMA-13B XSUM, LLaMA-7B CNN/DM).

### Throughput, T4, tokens/s (prompt+generation; effective batch in brackets)

| System | 6.7B 512+32 | 30B 512+32 | 6.7B 512+512 | 30B 512+512 | 6.7B 512+1024 | 30B 512+1024 |
|---|---|---|---|---|---|---|
| Accelerate | 20.4 (2) | 0.6 (8) | 15.5 (1) | 0.6 (8) | 5.6 (16) | 0.6 (8) |
| DeepSpeed | 10.2 (16) | 0.6 (4) | 9.6 (16) | 0.6 (4) | 10.1 (16) | 0.6 (4) |
| FlexGen | 20.2 (2) | 8.1 (144) | 16.8 (1) | 8.5 (80) | 16.9 (1) | 7.1 (48) |
| H2O 20% | 35.1 (4) | 12.7 (728) | 51.7 (4) | 18.83 (416) | 52.1 (4) | 13.82 (264) |

Real data (XSUM), 6.7B / 30B: Accelerate 11.98 / 0.23, DeepSpeed 3.52 / 0.31, FlexGen 10.80 / 3.29, H2O 30.40 / 6.70. The headline "up to 29×" is against Accelerate and DeepSpeed and "up to 3×" against FlexGen. The gains come from larger batches and from avoiding CPU offload.

### A100 (FlexGen vs H2O 20%)

| Setting | FlexGen | H2O |
|---|---|---|
| 30B, 7000+1024, batch 1, latency | 57.0 s | 50.4 s |
| 13B, 5000+5000, batch 4, latency | 214.2 s | 155.4 s |
| 6.7B, 2048+2048, batch 24, latency | 99.5 s | 53.5 s |
| same, throughput | 494.1 tok/s | 918.9 tok/s |
| 6.7B, batch 64, throughput | OOM | 1161.0 tok/s |

OPT was trained only to 2K positions, so the longer lengths measure speed only, not quality.

## Ablations, extensions, negative results

- **Both halves are needed** (Full / Local only / H2 only / H2O): OPT-30B PiQA 78.51/55.82/67.25/78.45; OpenBookQA 43.20/25.20/26.60/43.00; Winogrande 70.24/49.17/47.36/69.06 (here H2-only is *worse* than Local, despite the text saying H2-only is consistently better). OPT-13B PiQA 77.37/54.62/76.12/77.26.
- **Averaged instead of summed scores degraded performance.** It was tried to remove the bias of sums toward old tokens. Many H2 tokens sit at sentence beginnings.
- **Fewer shots:** with 0/1-shot prompts (length 100–300), some tasks need a 30–40% budget, not 20%.
- **10-shot, OPT-30B/66B, 20%:** H2O stays close to full (COPA 85/86 vs 86/85); Local gives 60/76.
- **4-bit quantization (OPT-30B):** COPA full 85, H2O 84, quant 84, both 84; PiQA 78.51/78.45/78.67/78.80. With FlexGen compression on OPT-6.7B (T4), throughput goes 35.1→50.5, 51.7→72.5, 52.1→62.3 tok/s, with batch 70/52/44 instead of 4. A 20× larger batch gives under 2× speed because FlexGen's quantization has high overhead.
- **Top-K baseline + H2:** +up to 2 points (COPA 80→82, PiQA 76.96→77.96).
- **SpAtten** (scores pooled across heads and layers), OPT-30B COPA/OBQA/PiQA: 82/41.9/77.06 vs H2O 84/43/78.45.
- **Streaming:** up to 4M tokens with attention sinks and position rolling; lower perplexity than StreamingLLM, especially argued for tasks with key information mid-context (figures only, no numbers in text).
- **Diversity:** Self-BLEU on 100 XSUM prompts (LLaMA-7B): full 0.0057, H2O 0.0051, Local 0.0436 (lower = more diverse).
- **MLP side study:** neuron activation frequency also follows a power law. Pruning neurons with >20% activation in GPT-2 raises perplexity 19.32→31.78; 500 fine-tuning iterations on 1% of data restore it to 19.86.

## Limitations

**Stated by the authors:** model parameters, mostly in MLP blocks, still dominate deployment cost; H2O addresses only the KV cache. Low-shot prompts may need larger budgets.

**My observations (not from the paper):**
- H2O needs explicit attention weights and per-head kept indices. This conflicts with fused kernels such as FlashAttention, and the paper does not report the isolated cost of scoring and eviction, or index memory.
- Speed comparisons change batch size and offload level together with the policy. At batch 1, long context, the latency gain is only about 1.13×. No comparison with paged-KV servers (e.g. vLLM) or with multi-query/grouped-query attention.
- Throughput tables show speed at a 20% budget without quality measured at those lengths.
- The accuracy tasks are mostly short multiple-choice scoring, where the generated part is tiny, so long-generation drift is barely tested. No exact-recall (needle), code or multi-turn chat tests.
- A token that is irrelevant now but needed later is lost for good. Sums favour old tokens (the authors note this), with no decay.
- Submodularity of attention scores is assumed, not verified, and the constants α and β are uninformative. Appendix D.17–D.22 analyses a regularized softmax loss that the method does not use.
- No variance or significance reporting; "+0.2 to +0.7" gains over full cache look like noise.

## Open questions and hooks (my suggestions)

- **Prefix caching / paged KV:** per-head eviction breaks block sharing between requests. Can eviction be made block-level or prefix-stable, so that a shared cached prefix stays reusable?
- **Semantic caching:** accumulated attention scores mark which prompt tokens mattered. They could weight a cache key or decide whether two prompts differ only in unimportant tokens.
- **Speculative decoding:** verifying several tokens at once changes the score updates and needs rollback of evictions. An evicted-cache draft with a full-cache verifier is another option.
- **KV quantization:** instead of dropping non-H2 entries, store them at 2–4 bits (tiered precision).
- **Reasoning budgets:** in long chain-of-thought, does heavy-hitter status predict which steps the answer depends on? H2O was not tested there; early constraints may be attended rarely and be lost.
- **Cascades/routing:** the attention mass concentration (how skewed the scores are) could signal per request how small a budget is safe.
- **Adaptive budgets:** allocate k per layer/head according to measured sparsity instead of a uniform 20% and a fixed 50/50 split.
