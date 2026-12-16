# GPTQ: Accurate Post-Training Quantization for Generative Pre-trained Transformers

**Authors:** Elias Frantar, Saleh Ashkboos, Torsten Hoefler, Dan Alistarh (IST Austria, ETH Zurich, NeuralMagic)
**Venue / year:** ICLR 2023 (arXiv v2, March 2023)
**Link:** https://arxiv.org/abs/2210.17323 . Code: https://github.com/IST-DASLab/gptq

## Problem and core idea

GPT-scale models are expensive to serve: OPT-175B weights take 326 GB in FP16, so inference needs several GPUs. At that scale, the only post-training quantization (PTQ) in use was round-to-nearest (RTN: LLM.int8(), ZeroQuant, nuQmm), which holds accuracy at 8 bits but degrades at higher compression. Accurate second-order or optimization-based PTQ methods existed only for models up to about 100M parameters.

GPTQ is a one-shot, weight-only, second-order quantizer based on Optimal Brain Quantization (OBQ), re-engineered to run on 175B models in about four GPU hours. It reaches 3-4 bits per weight with small perplexity loss, and about 2 bits with fine-grained groups.

## Method

**Layer-wise objective.** For each linear layer with weights W and calibration inputs X, find quantized Wq minimizing ||WX - Wq X||^2. The quantization grid is fixed beforehand; unquantized weights may move freely.

**OBQ background.** The problem splits by rows. The Hessian over the still-unquantized set F is H_F = 2 X_F X_F^T. OBQ greedily picks the weight with the smallest error increase:

- w_q = argmin (quant(w_q) - w_q)^2 / [H_F^-1]_qq
- delta_F = -(w_q - quant(w_q)) / [H_F^-1]_qq * (H_F^-1)_:,q

H^-1 is updated by one Gaussian-elimination step after removing row and column q. Cost is O(d_row * d_col^3).

**Three changes that make it scale.**

1. *Arbitrary order.* Greedy order helps only a little over a fixed order, especially on large layers. So all rows are quantized in the same column order. H_F depends only on X, so it is shared by all rows and updated once per column. Cost drops to O(max{d_row * d_col^2, d_col^3}).
2. *Lazy batched updates.* Columns are processed in blocks of B = 128; updates stay inside the block, then are applied to the remaining weights with a multi-weight (matrix) form. This removes the memory-bandwidth bottleneck (about 10x speedup on very large models).
3. *Cholesky reformulation.* Repeated inverse updates accumulate numerical error and H^-1 can become indefinite, which destroys a layer (almost certain for at least a few layers above a few billion parameters). All needed rows of H^-1 are precomputed with a Cholesky decomposition, plus dampening lambda = 1% of the mean diagonal of H.

**Algorithm 1 (essentials).**

```
H^-1 <- Cholesky((2XX^T + lambda I)^-1)^T
for block i = 0, B, 2B, ...:
  for j in block:
    Q[:,j]   = quant(W[:,j])
    E[:,j-i] = (W[:,j] - Q[:,j]) / H^-1[j,j]
    W[:,j:i+B] -= E[:,j-i] * H^-1[j, j:i+B]
  W[:, i+B:] -= E * H^-1[i:i+B, i+B:]
```

**Sequential calibration.** One Transformer block at a time is loaded on the GPU. The next block's inputs are computed through the already quantized block, which gives "noticeable improvements" (no numbers given).

**Grid.** Uniform per-row asymmetric min-max, optionally with groups of g consecutive weights; group parameters are computed during quantization from the current updated weights.

## Experimental setup

- **Models:** OPT (125M to 175B) and BLOOM (560M to 176B); ResNet18/50, BERT-base and OPT-125M for comparison with slower PTQ methods.
- **Calibration:** 128 random segments of 2048 tokens from C4. No task data.
- **Baselines:** RTN on the same grid (equivalent to LLM.int8() weight quantization); AdaRound, AdaQuant, BRECQ, OBQ on small models.
- **Metrics:** perplexity (WikiText2, PTB, C4; 2048-token non-overlapping segments); accuracy on LAMBADA, PIQA, ARC-easy, ARC-challenge, StoryCloze; quantization runtime; per-token latency.
- **Hardware:** one A100 80 GB for quantization; A100 80 GB and A6000 48 GB for latency. PyTorch plus HuggingFace/accelerate; custom CUDA 3-bit matrix-vector kernel.

## Results

**Against accurate PTQ (small models).**

| Method | RN18 4bit / 3bit (FP 69.76) | RN50 4bit / 3bit (FP 76.13) |
|---|---|---|
| AdaRound | 69.34 / 68.37 | 75.84 / 75.14 |
| AdaQuant | 68.12 / 59.21 | 74.68 / 64.98 |
| BRECQ | 69.37 / 68.47 | 75.88 / 75.32 |
| OBQ | 69.56 / 68.69 | 75.72 / 75.24 |
| GPTQ | 69.37 / 67.88 | 75.71 / 74.87 |

BERT-base SQuAD F1 (FP 88.53): OBQ 88.23 / 85.29, GPTQ 88.18 / 86.02. OPT-125M perplexity (FP 27.66): OBQ 32.52 / 69.32, GPTQ 31.12 / 53.85 (4 / 3 bit). GPTQ takes under 1 minute versus about 1 hour.

**Quantization runtime (one A100).** OPT 13B 20.9 min, 30B 44.9 min, 66B 1.6 h, 175B 4.2 h. BLOOM 1.7B 2.9 min, 3B 5.2 min, 7.1B 10.0 min, 176B 3.8 h. ZeroQuant-LKD reports 3 h for 1.3B.

**WikiText2 perplexity, OPT (lower is better).**

| bits / method | 125M | 350M | 1.3B | 2.7B | 6.7B | 13B | 30B | 66B | 175B |
|---|---|---|---|---|---|---|---|---|---|
| 16 full | 27.65 | 22.00 | 14.63 | 12.47 | 10.86 | 10.13 | 9.56 | 9.34 | 8.34 |
| 4 RTN | 37.28 | 25.94 | 48.17 | 16.92 | 12.10 | 11.32 | 10.98 | 110 | 10.54 |
| 4 GPTQ | 31.12 | 24.24 | 15.47 | 12.87 | 11.39 | 10.31 | 9.63 | 9.55 | 8.37 |
| 3 RTN | 1.3e3 | 64.57 | 1.3e4 | 1.6e4 | 5.8e3 | 3.4e3 | 1.6e3 | 6.1e3 | 7.3e3 |
| 3 GPTQ | 53.85 | 33.79 | 20.97 | 16.88 | 14.86 | 11.61 | 10.27 | 14.16 | 8.68 |

**BLOOM WikiText2** (560M, 1.1B, 1.7B, 3B, 7.1B, 176B): full 22.42, 17.69, 15.39, 13.48, 11.37, 8.11; 4-bit RTN 25.90, 22.00, 16.97, 14.76, 12.10, 8.37; 4-bit GPTQ 24.03, 19.05, 16.48, 14.20, 11.73, 8.21; 3-bit RTN 57.08, 50.19, 63.59, 39.36, 17.38, 571; 3-bit GPTQ 32.31, 25.08, 21.11, 17.40, 13.47, 8.64.

**175B-class models** (Wiki2 / PTB / C4 perplexity; LAMBADA accuracy).

| Method | OPT-175B | BLOOM-176B |
|---|---|---|
| FP16 | 8.34 / 12.01 / 10.13; 75.59 | 8.11 / 14.59 / 11.71; 67.40 |
| 4 RTN | 10.54 / 14.22 / 11.61; 71.34 | 8.37 / 15.00 / 12.04; 66.70 |
| 4 GPTQ | 8.37 / 12.26 / 10.28; 76.80 | 8.21 / 14.75 / 11.81; 67.71 |
| 3 RTN | 7.3e3 / 8.0e3 / 4.6e3; 0 | 571 / 107 / 598; 0.17 |
| 3 GPTQ | 8.68 / 12.68 / 10.67; 76.19 | 8.64 / 15.57 / 12.27; 65.10 |
| 3 GPTQ g1024 (about +0.02 bit) | 8.45 / 12.48 / 10.47; 77.39 | 8.35 / 15.01 / 11.98; 67.47 |
| 3 GPTQ g128 (about +0.15 bit) | 8.45 / 12.37 / 10.36; 76.42 | 8.26 / 14.89 / 11.85; 67.86 |

**Extreme quantization** (WikiText2; FP16 / 2-bit g128 / g64 / g32 / vanilla 3-bit): OPT-175B 8.34 / 9.58 / 9.18 / 8.94 / 8.68; BLOOM 8.11 / 9.55 / 9.17 / 8.83 / 8.64. g128 is about 2.2 effective bits, g32 about 2.6. Ternary with g8 gives 9.20 on OPT-175B.

**Memory and speed (OPT-175B, 3-bit).** About 63 GB including FP16 embeddings and output layer; the KV cache for 2048 tokens adds about 9 GB, so it fits on one 80 GB A100 (4-bit would not fully fit). FP16 needs 5x80 GB; LLM.int8() needs 3. Latency at batch size 1, 128 tokens:

| GPU | FP16 | 3-bit | Speedup | GPUs |
|---|---|---|---|---|
| A6000 48 GB | 589 ms | 130 ms | 4.53x | 8 to 2 |
| A100 80 GB | 230 ms | 71 ms | 3.24x | 5 to 1 |

Communication is under 5% of runtime even with 8 GPUs; the gain comes from less memory traffic. For large batches, full-layer decompression takes under 1.5 ms (A100) and under 3 ms (A6000), against 76 / 365 ms for the OPT-175B FC2 computation at batch 16x1024 tokens.

**Zero-shot accuracy (appendix, examples).** OPT-175B full / 4 GPTQ / 3 GPTQ / 3 RTN: PIQA 81.07 / 81.00 / 80.03 / 51.25; ARC-easy 71.04 / 68.69 / 65.36 / 26.77; ARC-challenge 43.94 / 42.75 / 41.04 / 23.81; StoryCloze 79.82 / 80.08 / 78.04 / 46.47.

## Ablations and negative results

- At 3 bits GPTQ is slightly worse than the best PTQ methods on ResNets.
- Greedy versus arbitrary order: claimed generally small difference; no dedicated table.
- Small models lose much at 3-4 bits: OPT-125M 27.65 to 31.12 (4-bit) and 53.85 (3-bit).
- OPT-66B is an outlier (3-bit WikiText2 14.16 vs 9.34; PTB 28.12 vs 13.36; LAMBADA 57.02 vs 74.93). The authors link this to many dead units in early layers.
- RTN is erratic at 4-bit (OPT-1.3B 48.17, OPT-66B 110) and collapses at 3-bit.
- Without the Cholesky reformulation, large models fail numerically.

## Limitations

**Stated by the authors:** speedup comes only from reduced memory movement, not less computation (no mainstream FP16 x INT4 multiply); no activation quantization; focus on generative tasks; kernels target low batch size; effects on bias and other secondary measures were not studied.

**My observations (not from the paper):**

- Latency is measured only at batch size 1 with 3-bit, against a HuggingFace/accelerate FP16 baseline spread over 5-8 GPUs. No optimized serving stack, continuous batching or throughput/energy figures. The GPU count differs between the two arms.
- No 4-bit latency table; no LLM.int8() latency measured in this table.
- Quality is measured by perplexity and multiple-choice or completion tasks. No long free-form generation, instruction following, math, code, or reasoning; no per-example disagreement with the FP16 model; no calibration or confidence measurements.
- Averages can hide changes: some quantized scores exceed FP16 (LAMBADA 76.80 vs 75.59; OPT-1.3B ARC-easy 59.97 vs 50.93; BLOOM-560M ARC-easy 3-bit RTN 45.44 vs 41.71), with no error bars or seeds.
- The calibration set (128 x 2048, C4) is not varied: no sensitivity to size, domain or language (BLOOM is multilingual). C4 perplexity shares the calibration source (acknowledged in the table captions).
- The g1024/g128 bit overheads and 2-bit grouped variants have no matching fast kernel or latency numbers.
- RTN is the only large-scale baseline.
- Outlier handling and dead units (OPT-66B) are not analysed in depth.

## Open questions and hooks (my suggestions)

- **Cascades / routing:** how often does a 3-bit model give a different answer than FP16, and can its confidence predict this? A quantized-first, full-precision-fallback cascade needs per-query data that this paper does not report.
- **Speculative decoding:** use a 3-bit GPTQ copy as drafter for the FP16 target, or GPTQ-compress the drafter. Measure acceptance rate versus bits and group size.
- **KV cache:** after weight compression the cache (9 GB of about 72 GB at batch 1) is the next cost and would dominate at large batch. How do weight and KV quantization errors combine?
- **Workload-aware calibration:** calibrate on the served traffic (cached or frequent queries) instead of C4, possibly with per-domain variants. Same method, different Hessian.
- **Semantic caching:** do quantized models produce answers or embeddings that shift cache hit/correctness rates, and should cache thresholds depend on precision?
- **Reasoning budgets:** does a low-bit model need more reasoning tokens to reach the same accuracy? If so, the 3-4x per-token speedup may not carry over to per-answer latency or cost.
- **Mixed precision by layer:** allocate bits or group size using quantization error per layer, motivated by the OPT-66B outlier.
