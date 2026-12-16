# Scissorhands: Exploiting the Persistence of Importance Hypothesis for LLM KV Cache Compression at Test Time

- **Authors:** Zichang Liu, Aditya Desai, Fangshuo Liao, Weitao Wang, Victor Xie, Zhaozhuo Xu, Anastasios Kyrillidis, Anshumali Shrivastava (Rice University)
- **Year / venue:** 2023. The version read is arXiv v2 (28 Aug 2023), marked "Preprint. Under review."
- **Link:** https://arxiv.org/abs/2305.17118

## Problem and core idea

The KV cache limits batch size in LLM inference. At batch 128 and sequence length 2048 (weights GB / KV cache GB): OPT-175B 325 / 1152, LLaMA-65B 130 / 640, BLOOM 352 / 950. (The introduction says about 950 GB for OPT-175B, which conflicts with Table 1.) On 8x A100 80GB, the maximum batch at maximum sequence length is 34 (OPT-175B), 102 (LLaMA-65B) and 36 (BLOOM).

The paper's **Persistence of Importance Hypothesis**: only pivotal tokens, those that had substantial influence at an earlier step, will have significant influence at a later step. If so, the other tokens' keys and values can be evicted at test time, with no finetuning. This shrinks the cache along the sequence-length dimension, which is orthogonal to quantization.

## Evidence for the hypothesis

- A token i is *pivotal* for position t if it receives attention score > α = 1/t (above uniform average).
- S_{a→b} is the union of pivotal sets over positions a..b.
- Persistence ratio = |S_{t+1→l} ∩ S_{0→t}| / |{x ∈ S_{t+1→l} : x ∈ {x_1..x_t}}|, with t = l/2.
- Tested on OPT-6B/13B/30B/66B with datasets "such as" OpenBookQA and WikiText.
- The ratio is over 95% in most layers and drops in late layers. Read off Figure 2a (approximate): about 0.82 in the last layer of OPT-6B and about 0.72 for OPT-66B.
- Figure 2b plots |S_{0→t}|/t. It varies strongly by layer: about 0.05 in some early layers of the large models, and up to about 0.9 in middle layers.
- Attention maps (OPT-6B, a C4 sentence) show the same positions (27, 63, 98, 121, 152, 177) highlighted from positions 178, 228 and 278. Appendix A shows layers 5, 10, 15 and 20.
- A randomly initialized OPT shows no repetitive pattern (Figure 5), so the pattern comes from training and not from the architecture alone.

## Method

**Algorithm 1 (inference with budget B).** Append K/V each step. When the number of cached tokens n exceeds B, run compression so that n ≤ B.

**Algorithm 2 (compression).**
1. Initialize the importance record I = 0.
2. For each step i in the history window [t−w, t], add 1 to the counter of every token with α_i < 1/t. I therefore counts how often a token scored *low*.
3. Protect the most recent r tokens (their importance is not yet known).
4. Sort by I and drop the m tokens with the most low-score hits.

Note: the pseudocode writes `I[:-r] <- 0`, which in Python notation would zero everything *except* the recent tokens. The text makes clear the intent is to protect the recent ones.

**Design choices.**
- r = 10 and w = 400 in all experiments; the authors call both "quite robust" but show no sweep.
- m = 0.5B, so compression is infrequent (half of the budget is evicted at once).
- The extra attention computation at compression time can be avoided by keeping the importance record during generation, at a small memory cost.
- The budget is split evenly across heads within a layer. Across layers it follows Figure 2, giving more to late layers, which have lower persistence. No exact allocation formula is given.
- Inspiration: reservoir sampling and LRU.

Attention on the reduced cache is a softmax renormalized over the n kept keys.

## Theory (single layer, single head toy model)

Model: x_{t+1} = F(a_t), a_t = softmax(1/t · x_t W_Q W_K^T X^T) X W_V W_O, with F(x) = x + W2 relu(W1 x) and ||x_t|| = 1.

- **Theorem 3.1:** if the MLP residual block barely rotates its input, then for tokens with large x_l A x_l^T (A = W_V W_O W_Q W_K^T) the next-step query-key score is proportional to α_{t,l} within ±3ε. High attention now implies high attention next. Appendix Figure 10 supports the assumption: cos(x, F(x)) is high because ||x|| dominates the MLP output.
- **Theorem 4.1:** with attention scores drawn from a power law c(x+b)^−k, dropping the lowest (m = 1), and λ_Vλ_O(1+λ1λ2)(1+λ_Qλ_K) ≤ 1/2 (λ are top singular values), with high probability E||x_t − x̃_t|| ≤ [2.1(1−B/T_max)/(1−ε)^2] · (k − (k−1)((1−ε)/(B/T_max − ε))^{1/(k−1)}). The error is zero when B = T_max.

## Experimental setup

- **Models:** OPT-6B, 13B, 30B, 66B. 66B is the largest that fit on their servers.
- **Tasks:** perplexity on C4; 5-shot HellaSwag, MathQA, PIQA and Winogrande via lm-eval-harness.
- **Hardware:** servers with 4x NVIDIA A100 40GB.
- **Baseline:** only the uncompressed model (1×). Compression goes from 1× to 5×.
- **Metrics:** perplexity and accuracy. No latency, throughput or measured memory.

## Results

The headline claim is up to 5× KV cache reduction with no quality loss. The values below are **read off Figure 3 by eye (approximate)**; the paper gives no table for them.

C4 perplexity (lower is better):

| Model | 1× | 5× |
|---|---|---|
| OPT-13B | ~8.82 | ~9.10 |
| OPT-30B | ~8.37 | ~8.56 |
| OPT-66B | ~8.05 | ~8.12 |

- The text says perplexity is maintained down to 50% of the cache (2×) for one smaller model (the sentence garbles "OPT-6B" and "OPT-13B") and down to "75% of the original KV cache" for OPT-66B. This does not match the 5× headline.
- 5-shot, OPT-6B/13B/30B: PIQA, Winogrande and MathQA are nearly flat to 5× (slight drops, e.g. Winogrande on 13B ~0.61 to ~0.59).
- **HellaSwag is the sensitive task.** 6B falls from ~0.70 to ~0.65, and its curve stops near 3.5×. The 13B curve also stops near 3.4×. 30B falls from ~0.75 to ~0.70 at 5×.
- The text summarizes that accuracy is generally maintained with 15%–30% of the original cache.
- The text claims Winogrande and MathQA hold at 5× on OPT-66B, but Figure 3 has no few-shot panel for 66B.
- Larger models show flatter degradation curves.

**Quantization (Table 3, HellaSwag, 2× compression, 4-bit following FlexGen):**

| Model | Original | Scissorhands | + 4-bit |
|---|---|---|---|
| OPT-6B | 0.702 | 0.706 | 0.704 |
| OPT-13B | 0.720 | 0.720 | 0.720 |

No compounded error at 2×.

## Ablations and negative results

- **Attention change ratio** (α_s − α_o)/α_o, OPT-13B at 3× on C4 (Figure 4): a tall spike at 0 and a small spike at −1. The authors read −1 as a small share of important tokens being dropped.
- The random-initialization control shows no persistence.
- Negative: persistence falls in late layers, and HellaSwag degrades at high compression.
- There is **no ablation** of w, r, m, α or the per-layer budget allocation.

## Limitations

**Stated by the authors:** the largest model is OPT-66B because of hardware; they have no access to the training process and cannot explain why training produces the behaviour. The link to degenerate repetition is left open.

**My observations (not from the authors):**
- **No eviction baselines** (random, recency/sliding window, LRU, attention sinks, first+last tokens). We cannot tell how much the importance score contributes over trivial policies.
- **The persistence evidence lacks a chance baseline.** Where |S_{0→t}|/t is about 0.9, a high overlap is nearly automatic. The text says S_{0→t} is "considerably smaller than half of the sentence length", but it covers up to about 90% of the first half.
- The ratio is measured between two halves, not per step, and at unstated sequence lengths.
- With w = 400, short few-shot inputs may trigger little or no compression. Prompt lengths, B and the number of compressions are not reported, and 5-shot multiple-choice scoring barely tests long generation.
- No long-context retrieval test (needle-in-a-haystack), where a token unimportant so far becomes crucial later. This is the obvious failure case, e.g. a question asked after a long document.
- No speed or throughput numbers, despite the batch-size motivation. Per-head eviction gives a different kept set in each head, with indexing and fragmentation costs that are not discussed.
- Only OPT. LLaMA and BLOOM appear in the memory table but are never evaluated.
- The theory uses a toy one-layer model with a strong spectral-norm condition and m = 1, while experiments use m = 0.5B.
- Eviction is irreversible; nothing is offloaded or recomputable.

## Open questions and possible hooks

- **Semantic / prefix caching:** which tokens of a shared system prompt survive? Eviction depends on the queries seen so far, so a compressed prefix cache built under one request may fail on another. One could study query-agnostic versus query-conditioned eviction for reusable prefix caches, or the hit-quality cost of storing compressed prefixes.
- **Speculative decoding:** run the drafter (or draft-time verification) on an evicted cache and verify on the full or larger cache. Verifier attention on accepted drafts could supply importance signals. Does eviction change acceptance rates?
- **Quantization:** replace the binary keep/drop with tiered precision by importance count (fp16, 4-bit, dropped or offloaded). Table 3 tests only uniform 4-bit at 2×.
- **Cascades / routing:** the importance mass lost at eviction (the −1 spike) could serve as a confidence or escalation signal, routing to the full-cache path when too much mass is discarded.
- **Reasoning budgets:** does persistence hold across thousands of chain-of-thought tokens, or does importance shift between reasoning phases? Evict or summarize thought tokens by importance, and measure accuracy against reasoning length.
- **Adaptive budgets:** set B per layer, head or request from observed persistence instead of a fixed rule.
- **Evaluation gap:** a controlled benchmark of eviction policies under delayed-relevance workloads, including chance-corrected persistence metrics.
- **Repetition:** the authors ask whether repetitive attention patterns cause repetitive generation; eviction policy could be tested as an intervention.
