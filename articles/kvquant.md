# KVQuant: Towards 10 Million Context Length LLM Inference with KV Cache Quantization

- **Authors:** Coleman Hooper, Sehoon Kim, Hiva Mohammadzadeh, Michael W. Mahoney, Yakun Sophia Shao, Kurt Keutzer, Amir Gholami (UC Berkeley, ICSI, LBNL)
- **Venue:** NeurIPS 2024 (arXiv v6, May 2025)
- **Link:** https://arxiv.org/abs/2401.18079 ; code: https://github.com/SqueezeAILab/KVQuant

## Problem and core idea
At long context the KV cache, not the weights, dominates memory. Its size is `2·n·h·d·e·b·l` (layers, heads, head dim, bytes, batch, length). KV loading is always memory-bandwidth bound, so costlier dequantization is acceptable. Earlier methods (per-token uniform or NF4, with fine-grained grouping) degrade badly below 4 bits. KVQuant reaches about 3 bits with roughly 0.1 or less perplexity loss by matching the quantizer to the structure of Keys and Values.

## Method
1. **Per-channel Key, per-token Value quantization.** Keys have persistent large-magnitude outlier channels. Values have outlier channels and tokens, with no fixed pattern.
2. **Pre-RoPE Key quantization.** RoPE rotates channel pairs by position-dependent angles and smears the outlier-channel structure. Keys are cached before RoPE, and a fused kernel applies RoPE after dequantization.
3. **nuqX, a per-layer sensitivity-weighted non-uniform datatype.** Offline k-means on calibration data solves `Q* = argmin_Q Σ F_ii (A_i − Q(A_i))²` (diagonal Fisher). Because vectors are normalized to [−1,1] by scale s_i and zero-point z_i, the clustering is weighted by `F_ii·s_i²`. One shared 2^X-entry lookup table per layer and tensor is rescaled per channel or token.
4. **Per-vector dense-and-sparse.** About 1% of outliers, thresholded per channel (Keys) or per token (Values), go to a sparse matrix in fp16 (CSC for Keys, CSR for Values, so appending is cheap). The rest is quantized densely.
5. **Attention-sink awareness.** The first token stays in fp16 and is excluded from calibration.
6. **Offline vs online.** Key scales, zero-points and thresholds are calibrated offline, since per-channel statistics would change with every token. Value scales and thresholds are computed online per token. The top-k runs on the CPU in parallel (0.026 ms CPU vs 0.088 ms GPU; QKV projection 0.172 ms; fused 0.173 ms).

Prompt processing uses fp16 K/V for the matrix products and compresses afterwards.

## Experimental setup
- **Models:** LLaMA-7/13/30/65B, Llama-2-7/13/70B, Llama-3-8/70B, Mistral-7B; long context: Llama-2-7B-32K (positional interpolation) and Llama-2-70B-32K (LongLoRA).
- **Data:** perplexity (teacher forcing) on Wikitext-2 and C4 at 2K (LLaMA), 4K (Llama-2), 8K (Llama-3, Mistral); passkey (50 samples), LongBench (max input 31500), RULER (32K).
- **Calibration:** 16 samples of 2K from the Wikitext-2 training set, with gradients.
- **Baselines:** intX and NormalFloat (nfX) without grouping; ATOM and FlexGen (uniform, group sizes 128 and 64 per the tables, extended to 3 and 2 bits); KIVI-2 (group 32, 128-token fp16 residual) on the long-context tasks only. Baselines use post-RoPE Keys, which is stronger for per-token quantization.
- **Hardware:** kernels on an A6000 GPU (CPU Xeon Gold 6126), batch size 1; Fisher computation on 8× A100-80GB.

## Results
**Perplexity on Wikitext-2** (lower is better; KVQuant with attention-sink):

| Method | LLaMA-7B | LLaMA-65B | Llama-2-7B | Llama-3-8B | Mistral-7B | bits |
|---|---|---|---|---|---|---|
| fp16 | 5.68 | 3.53 | 5.12 | 5.54 | 4.76 | 16 |
| int4 | 5.98 | 3.73 | 5.66 | 7.89 | 4.97 | ~4 |
| KVQuant-4 | 5.72 | 3.55 | 5.16 | 5.60 | 4.80 | ~4 |
| KVQuant-4-1% | 5.69 | 3.54 | 5.13 | 5.56 | 4.78 | ~4.33 |
| int3 | 10.87 | 6.37 | 22.71 | 125 | 7.64 | ~3 |
| FlexGen-3 | 5.93 | 3.66 | 5.64 | 6.38 | 5.00 | 3.30 |
| KVQuant-3 | 5.87 | 3.63 | 5.34 | 5.84 | 4.98 | ~3 |
| KVQuant-3-1% | 5.75 | 3.57 | 5.17 | 5.64 | 4.82 | ~3.33 |
| FlexGen-2 | 11.09 | 5.54 | 25.69 | 57.82 | 12.47 | 2.28 |
| KVQuant-2 | 7.23 | 4.03 | 7.03 | 7.04 | 6.84 | ~2 |
| KVQuant-2-1% | 6.01 | 3.70 | 5.41 | 6.04 | 5.14 | ~2.33 |

On C4, 3-bit-1% gives 7.13 vs 7.08 (LLaMA-7B) and 7.19 vs 7.10 (Llama-3-8B); 2-bit-1% gives 7.33 and 7.60. Memory savings versus fp16 are about 3.7× (4-bit-1%), 4.8× (3-bit-1%) and 6.9× (2-bit-1%). For LLaMA-7B at 128K: fp16 64 GB, nuq3-1% 13.3 GB, nuq2-1% 9.3 GB.

**Passkey** (success rate at 2K/4K/8K/16K/32K):
- 7B-32K: fp16 and nuq4-1% are 1.0 throughout. nuq3-1% is 0.98 at 2K, else 1. nuq2-1% is 0.98 at 8K, else 1. KIVI (3.05 bits) is 0.76/0.72/0.72/0.68/0.70.
- 70B-32K: nuq3-1% is 1.0 throughout. nuq2-1% is 0.98/0.98/0.96/1/**0.74**.

**LongBench** (7B-32K, average): fp16 31.96, KVQuant-3-1% 31.21 (3.33 bits), KIVI 30.04 (3.17 bits). Per task it is mixed: KIVI wins NarrativeQA (19.25 vs 18.87), HotpotQA (12.48 vs 12.07) and MuSiQue (6.38 vs 6.25). PassageRetrieval: fp16 23, KVQuant 19.5, KIVI 13.58.

**RULER** (7B-32K, average accuracy): fp16 56.40, KVQuant-3-1% 53.65, KIVI 39.78, KVQuant-2-1% **36.54**. 3-bit per task vs fp16: MKey2 61.6 vs 68.2, MKey3 6.4 vs 11, MValue 47.5 vs 55.95, MQuery 54.45 vs 64.5. 2-bit collapses on multi-needle and tracing: Needle3 49.8 vs 98.6, MKey2 23.4, MValue 16.65, MQuery 22.95, VT 22.52 vs 37.88. Single-needle stays at 95.4 vs 100.

**With weight quantization** (SqueezeLLM; LLaMA-7B/13B): 4-bit weights give 5.77/5.17, adding nuq4-1% KV gives 5.79/5.18. 3-bit weights give 6.13/5.45, adding nuq3-1% gives 6.23/5.52.

**Speed** (µs, 7B-32K, l = 2K/4K/16K): Key fp16 33.3/59.1/219.4 vs nuq4-1% 25.6/39.9/126.3. Value fp16 26.0/50.2/203.7 vs 22.1/37.9/124.5. At 16K the Value total is packing 4.1 + dense 62.0 + sparse 58.2, so 1% outliers cost about as much as the dense part.

**Cost of calibration** (65B): Fisher 2.8 min; per layer 4.5, 2.7 and 1.9 min for 4, 3 and 2 bits; at most 6 h sequentially at 4-bit.

## Ablations and negative results (LLaMA-7B, 3-bit unless noted)
- int3 per-token K and V: 10.87. Per-channel K with per-token V: 7.05. **Per-channel on both: 223.** Hypothesis: per-channel Value error concentrates in particular output dimensions and hits important tokens.
- Pre-RoPE with per-channel K: 7.05 → 6.23. **But with per-token K, pre-RoPE is worse** (int3 14.68 vs 10.87 post-RoPE).
- Datatype (LLaMA-7B): int3 6.23, nf3 6.05, unweighted k-means **6.84** (worse than uniform), Fisher-weighted 6.01, plus scale-aware 5.94. On Llama-2-7B unweighted gives 8.52 vs 5.39.
- Outliers: none 5.94; 0.1% per-matrix 5.89 vs per-vector 5.82; 1% per-matrix 5.85 vs per-vector 5.75.
- Attention sink matters mostly at 2-bit without outliers: Llama-3-8B 16.63 → 7.04, Llama-2-13B 23.34 → 9.59. With 1% outliers: 6.29 → 6.04.
- Offline Key calibration: nuq3 5.94 vs 5.91 online; with 1% outliers both 5.75.
- Cross-domain calibration (Wikitext-2 vs C4) changes perplexity by at most 0.02 (LLaMA-7B table).

## Limitations
**Stated by authors:** training long-context models beyond 100K is out of scope; latency is measured only for bandwidth-bound generation, not prompt processing with multi-token compression; the end-to-end pipeline copies previous sparse data on every append (blocked allocation is future work).

**My observations (not claimed by the authors):**
- The "1M on one A100 / 10M on 8 GPUs" figures are memory estimates, not runs. They use nuq2 *without* outliers (64.1 GB and 611.5 GB), where LLaMA-7B perplexity is 7.23 vs 5.68. With 1% outliers the estimates are 74.4 and 709.2 GB; the latter exceeds 8×80 GB. No accuracy is measured beyond 32K.
- Speedups are per matrix-vector kernel at batch 1 for 4-bit only. No end-to-end tokens/s, TTFT, batched serving, or comparison with FlashAttention-style fused attention. Sub-4-bit kernels are not benchmarked.
- The text quotes 1.2-1.6× for Keys and 1.3-1.7× for Values; Table 6 ratios are about 1.3-1.7× for Keys and 1.2-1.6× for Values (apparently swapped).
- "2-bit matches KIVI at 1.5× smaller bit-width": the RULER table shows 2.33 vs 3.05 bits (about 1.3×), and 36.54 vs 39.78.
- Perplexity hides task-level loss: 2-bit-1% looks acceptable in perplexity yet loses about 20 RULER points.
- Prefill still materializes fp16 K/V, so peak memory and prompt cost for huge contexts are not addressed.
- Needs per-model calibration with gradients. No chat or reasoning-generation tasks, no long free-running generation where Value and Key errors could compound.
- KIVI comparison is limited to one 7B model, and average bit widths differ and depend on the assumed length.

## Open questions and hooks
- **Adaptive precision:** choose bits or outlier ratio per layer, head, token age or predicted importance. The paper uses one setting everywhere. Combine with eviction (H2O, SnapKV), which the authors call orthogonal.
- **Prefix and semantic caching:** quantized KV takes about 1/5 of the space, so more prefixes fit in GPU or CPU memory and transfer faster between nodes. Hit rate versus quality, and reuse of quantized KV across requests, are untested. Offline Key scales make cached Keys context-independent, which helps sharing.
- **Speculative decoding:** draft with a 2-bit view and verify with 3/4-bit or fp16. Acceptance rate under KV quantization and rollback cost for the sparse CSC/CSR structures are unmeasured.
- **Reasoning budgets:** long chains of thought are KV-bound decode. Does quantization change answer length, loop rate or accuracy? Precision could be traded against thinking tokens under a fixed memory budget.
- **Cascades and routing:** KV precision as a cheap tier, with escalation to higher precision when confidence drops. Task type (single-needle tolerates 2 bits, multi-key and tracing do not) could drive the router.
- **Error budget:** joint allocation across weight bits, KV bits and outlier ratio; the joint results cover only two models and perplexity.
