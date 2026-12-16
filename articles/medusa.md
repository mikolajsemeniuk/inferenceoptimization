# Medusa: Simple LLM Inference Acceleration Framework with Multiple Decoding Heads

- **Authors:** Tianle Cai, Yuhong Li, Zhengyang Geng, Hongwu Peng, Jason D. Lee, Deming Chen, Tri Dao
- **Year / venue:** 2024, ICML 2024 (PMLR 235); arXiv v3
- **Link:** https://arxiv.org/abs/2401.10774

## Problem and core idea

Autoregressive decoding is memory-bandwidth-bound: every token needs a full pass of the weights from HBM. Speculative decoding helps but needs a separate draft model, which is costly to train (the paper cites 275 A100 GPU-hours reported by SpecInfer), may be distribution-shifted, and complicates serving. Medusa instead adds K extra heads on the last hidden state of the target model (building on Stern et al., 2018). They predict several future tokens at once; many candidate continuations are verified in one forward pass with a tree attention mask.

## Method

**Heads.** The LM head predicts token t+1, and head k predicts token t+k+1:

`p_t^(k) = softmax(W2^(k) · (SiLU(W1^(k) h_t) + h_t))`

W2 is initialized from the original LM head and W1 to zero. (The equation is partly garbled in text extraction; this is the single-layer residual FFN it describes.) Five heads are trained; 3 or 4 may suffice at inference.

**Tree attention.** The top s_k predictions of head k form the branches at level k. In the simple version the tree is their Cartesian product (e.g. s1=2, s2=3 gives 6 candidates). The mask lets each token attend only to its ancestors, with positional indices adjusted, so the batch size is not expanded. Logits from verification also feed the next step's candidates.

**Optimized sparse tree.** On a calibration set (Alpaca-eval), measure a_k^(i), the accuracy of the i-th top prediction of head k. Assuming independence, a node's probability of being accepted is the product of the a's along its path. Nodes are added greedily by highest value until the node budget is reached, maximizing expected acceptance length. The illustrated tree for Vicuna-7B has 64 nodes and depth 4. The tree is static at run time.

**Training.**
- *Medusa-1* (frozen backbone, lossless): `L = Σ_k −λ_k log p_t^(k)(y_{t+k+1})`, λ_k = 0.8^k. The backbone may be 4-bit quantized. Training heads for Vicuna-7B takes about 5 h on one A100 with 60k ShareGPT samples.
- *Medusa-2* (joint): `L = L_LM + λ0 · L_Medusa-1`, with a 4x larger learning rate for heads, and a warmup (heads first, then backbone, then both; or gradually increasing λ0).
- *Self-distillation* (training data unavailable, or RLHF model): the model generates the dataset from seed prompts; the backbone is trained with `KL(p_original || p^(0))`. With a LoRA adapter, the original model is just the adapter switched off. Training the backbone on hard labels from the generated data degrades quality. For Medusa-1 the authors advise LoRA without quantization here, so the teacher is not the quantized model.

**Typical acceptance** (replaces rejection sampling; does not preserve the original distribution). Accept token x_{n+k} if

`p_orig(x_{n+k} | prefix) > min(ε, δ · exp(−H(p_orig(·|prefix))))`

where H is entropy. The first token is taken greedily and accepted unconditionally; the longest accepted prefix over all candidates wins. The motivation is that rejection sampling gets less efficient as temperature rises.

## Experimental setup

- **Models:** Vicuna-7B and 13B (v1.5, Llama-2 based, public ShareGPT data, 2 epochs, sequence length 4096); Vicuna-33B (private training data) and Zephyr-7B (SFT + alignment), both via self-distillation on about 100k samples from ShareGPT and UltraChat (33B data generated at temperature 0.3; sequence length 2048, batch 128).
- **Training:** Axolotl, cosine schedule, 8-bit AdamW, LoRA/QLoRA rank 32, α=16, dropout 0.05. For 7B/13B: batch 64, learning rate 5e-4 backbone and 2e-3 heads, 4-bit backbone, λ0=0.2, two-stage. For 33B/Zephyr: backbone rate 1e-4, λ0=0.01, scheduled upward.
- **Data for evaluation:** MT-Bench with GPT-4 as judge (0–10); AlpacaEval for extra speed results.
- **Baselines:** default Hugging Face generation; speculative decoding (open-source implementation) with drafts Llama-68M, Llama-160M, TinyLlama-1B and Tiny-Vicuna-1B, using torch.compile for drafts.
- **Metrics:** acceleration rate (tokens per decoding step); overhead (per-step latency relative to vanilla); speedup = acceleration rate / overhead (wall time).
- **Scope:** batch size 1.

## Results

**Vicuna speedup on MT-Bench:**

| Model | Medusa-1 | Medusa-2 |
|---|---|---|
| Vicuna-7B | 2.18x | 2.83x |
| Vicuna-13B | 2.33x | 2.83x |

**Medusa-2, all models (Table 1):**

| | Vicuna-7B | Zephyr-7B | Vicuna-13B | Vicuna-33B |
|---|---|---|---|---|
| Acceleration rate | 3.47 | 3.14 | 3.51 | 3.01 |
| Overhead | 1.22 | 1.18 | 1.23 | 1.27 |
| Quality (delta vs original) | 6.18 (+0.01) | 7.25 (−0.07) | 6.43 (−0.14) | 7.18 (+0.05) |
| Speculative decoding speedup | 1.47 | not run | 1.56 | 1.60 |
| Medusa speedup | 2.83 | 2.66 | 2.83 | 2.35 |

**Per MT-Bench category (Vicuna-7B, Medusa-2):** from about 2.58x up to 3.62x (Extraction, highest); Coding 3.29x. Other bar labels are 2.58, 2.7, 2.72, 2.77 and 3.01x; the text extraction does not reliably map these to categories.

**AlpacaEval (Table 4):**

| Model | Base tok/s | Medusa tok/s | Acc. rate | Speedup |
|---|---|---|---|---|
| Vicuna-7B | 37.07 | 106.76 | 3.23 | 2.88 |
| Vicuna-13B | 29.01 | 91.54 | 3.28 | 3.16 |
| Vicuna-33B | 17.87 | 40.43 | 2.85 | 2.26 |
| Zephyr-7B | 34.21 | 99.50 | 3.08 | 2.91 |

**Speculative decoding best settings:** Llama-68M with γ=4 for 7B and γ=3 for 13B; Tiny-Vicuna with γ=3 for 33B.

## Ablations and negative results

- **Contribution of components (Table 3, approximate):** heads without tree ~1.5x; plus tree ~1.9x; optimized tree ~2.2x; Medusa-2 training ~2.8x.
- **Quality (Vicuna-7B, Table 2):** original 6.17; direct fine-tuning with heads 5.925 (degraded); Medusa-1 6.23; Medusa-2 6.18.
- **Tree size (writing and roleplay only):** acceleration grows roughly logarithmically with node count; speed in tokens/s drops as dense trees grow. A 64-node sparse tree has a better acceleration rate than dense trees with 256 nodes.
- **Typical acceptance (Vicuna-7B Medusa-2, writing/roleplay, temperature 0.7, ε from 0.01 to 0.25):** higher ε gives better quality and lower acceleration. Random sampling beats greedy on these creative tasks, and typical sampling approaches random sampling as ε grows. Results are shown only as a plot (the text also gives a relation between the two thresholds that reads as δ, or "α", = √ε).
- Vicuna-33B has the lowest speedup; the authors hypothesize a mismatch between its hidden training data and the self-distillation data.
- Hard-label training on self-generated data lowers quality.

## Hardware analysis (Appendix G)

Roofline benchmarks of operators for Llama-7B/13B/33B on A100-80GB-PCIe (1,935 GB/s, 312 TFLOP/s), A40 (696 GB/s, 149.7 TFLOP/s) and A6000 (768 GB/s, 181 TFLOP/s); batch 1–64, length 128–8192.
- In ordinary decoding, attention and linear layers are both memory-bound.
- Llama-33B on A100, batch 16, length 1024: attention goes from 1.24 TFLOP/s (intensity 0.99) with 1 token to 54.8 TFLOP/s (40.96) with 64 candidates, about 44x and 41x.
- Linear layers shift to compute-bound, plateauing near 225–247 TFLOP/s at large batch × candidates.
- Simulation (one Llama-7B block, fitted `acc_rate = 0.477·log(num_candidates)`, verification cost ignored): speedup declines beyond about 64 candidates; above batch size 32 it drops and may fall below 1; longer sequences lower it because of attention cost, while the optimal candidate count stays about the same.

## Limitations

**Stated by the authors:** experiments focus on batch size 1; Medusa-1 does not use the backbone's full potential; Medusa-2 needs a special recipe to keep quality; typical acceptance does not match the original distribution; larger trees cost compute and can cause slowdown; self-distilled models show weaker speedup (quality/speed trade-off); broader concerns (bias, interpretability, misuse).

**My observations (not stated by the authors):**
- The sections reporting headline speedups do not clearly say which acceptance rule, temperature or ε was used, nor which GPU produced the wall-time numbers.
- "Without compromising quality" rests on single MT-Bench averages judged by GPT-4, with no variance or significance tests. Vicuna-13B drops 0.14. There is no task-accuracy, code-execution or math evaluation.
- The baseline is default Hugging Face generation, not an optimized engine (static cache, compiled kernels, FlashAttention, vLLM). Overhead and speedup could differ considerably there.
- The speculative decoding baseline uses small off-the-shelf drafts not trained against the targets, unlike Medusa-2, which also modifies the target model. The comparison is not like-for-like.
- The tree is chosen from average accuracies with an independence assumption; it does not adapt per token to confidence.
- Acceptance thresholds are studied only on writing and roleplay, where factual or logical errors matter least.
- The "lossless" claim applies to Medusa-1 with exact sampling or greedy verification, not to typical acceptance or Medusa-2.
- No memory footprint of heads and tree KV entries, no energy, TTFT or throughput measurements under load (the environmental benefit is asserted, not measured).
- Minor inconsistencies: the abstract says Medusa-1 achieves over 2.2x while the results give 2.18x for 7B; Appendix B's self-distillation setup says no two-stage training is used.

## Open questions and hooks (my suggestions)

- **Adaptive trees:** choose node count and depth per step from head entropy or confidence, batch size and sequence length. The roofline analysis suggests a controller that balances expected acceptance against hardware cost, including under continuous batching.
- **Reasoning budgets:** how does acceptance differ between chain-of-thought and final-answer phases? Head agreement or acceptance length might serve as a cheap difficulty or early-exit signal (untested here).
- **Cascades/routing:** the gap between head predictions and the LM head, or per-prompt acceptance rate, could be a free routing feature.
- **Semantic caching:** tokens or continuations from a cached similar answer could be added as extra tree branches and verified exactly, turning risky cache hits into safe speculation.
- **Quantization:** Medusa-1 already trains heads on a 4-bit backbone. Open: how quantization of the served model affects acceptance, and whether a cheaper quantized drafting pass with higher-precision verification pays off.
- **KV cache:** tree verification creates many short-lived KV entries; interaction with multi-query/grouped-query attention, paging or eviction is not measured.
- **Quality-aware acceptance:** vary ε and δ by task or token type, with error budgets or statistical guarantees on reasoning and code benchmarks.
- **Speculative decoding:** combine heads with drafts or n-gram lookup, and compare fairly on an optimized engine.
