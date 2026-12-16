# AWQ: Activation-aware Weight Quantization for On-Device LLM Compression and Acceleration

- **Authors:** Ji Lin, Jiaming Tang, Haotian Tang, Shang Yang, Wei-Ming Chen, Wei-Chen Wang, Guangxuan Xiao, Xingyu Dang, Chuang Gan, Song Han
- **Venue / year:** MLSys 2024 (Best Paper Award); arXiv:2306.00978 (version read: v6)
- **Link:** https://arxiv.org/abs/2306.00978 (code: https://github.com/mit-han-lab/llm-awq)

## Problem and core idea

The paper targets on-device LLMs. Low-bit weight-only quantization (e.g. W4A16: 4-bit weights, 16-bit activations) cuts memory, but naive rounding loses accuracy, QAT is too costly, and GPTQ's reconstruction can overfit its calibration set (and needs a reordering trick for some models).

Core observation: about 0.1-1% of weight input channels are much more important than the rest, and they are identified by **activation** magnitude, not weight magnitude. Instead of keeping them in FP16 (hardware-unfriendly mixed precision), AWQ scales these channels up before quantization and scales the activations down, an equivalent transformation that shrinks their relative rounding error.

## Method

Per group: `Q(w) = Δ·Round(w/Δ)`, `Δ = max(|w|)/(2^N − 1)` (formula as printed). Multiplying a salient weight by s > 1 and dividing x by s gives `Q(w·s)·(x/s)`. The expected rounding error (~0.25) is unchanged, and Δ′ ≈ Δ because one element rarely changes the group maximum, so the error ratio is about (Δ′/Δ)·(1/s).

Objective: `s* = argmin_s ||Q(W·diag(s))(diag(s)^-1·X) − W·X||`. It is non-differentiable and approximate gradients converged unstably, so the search space is restricted to `s = s_X^α`, where `s_X` is the per-channel average activation magnitude and α ∈ [0,1] is found by grid search (grid size 20). α = 0 means no scaling. Weight clipping is then applied to minimize quantization MSE. The `s^-1` factor is usually fused into the previous operator. No backpropagation or reconstruction. Calibration uses a small set from the Pile. Default group size is 128.

**TinyChat (inference system).** On-the-fly dequantization fused into matrix-matrix and matrix-vector kernels (no dequantized weights written to DRAM); SIMD-aware packing (ARM NEON: three instructions unpack 32 weights, up to 1.2x speedup; GPU: groups of 8 in order {0,2,4,6,1,3,5,7}); kernel fusion (layernorm, QKV projections, positional embeddings, in-kernel preallocated KV cache updates). PyTorch front end; CUDA/PTX, Neon, AVX back ends.

**Why it speeds up (profiling, LLaMA-7B / Llama-2-7B on RTX 4090).** Processing a 200-token prompt takes 10 ms, generating 20 tokens takes 310 ms. Generation has arithmetic intensity about 1 FLOP/byte in FP16 while the 4090 (165 TFLOPS, 1 TB/s) is memory-bound below 165. Weight traffic dominates activation traffic by orders of magnitude, so 4-bit weights raise the theoretical peak from 1 to 4 TFLOPS.

## Experimental setup

- **Models:** OPT 1.3B-30B; LLaMA 7B-65B; Llama-2 7B-70B; Mistral-7B-Instruct-v0.2; Mixtral-8x7B-Instruct-v0.1; Vicuna 7B/13B; CodeLlama-7b-Instruct-hf; OpenFlamingo-9B; LLaVA-13B; VILA-7B/13B.
- **Tasks/metrics:** WikiText-2 perplexity (PPL, lower is better); GPT-4 judged win/tie/loss against FP16 on 80 Vicuna questions; COCO captioning CIDEr (5k samples); 11 VLM benchmarks; MBPP; GSM8K; tokens/s.
- **Baselines:** round-to-nearest (RTN), GPTQ, GPTQ with reordering (GPTQ-R). ZeroQuant, AdaRound and BRECQ are excluded (backprop-based, reported as not outperforming GPTQ).
- **Hardware:** RTX 4090, RTX 4070 laptop (8 GB), Jetson Orin 64 GB, A100, Raspberry Pi 4B. Speed protocol (from exllama): batch 1, 4-token prompt, 200 generated tokens, median latency.

## Results

**Salient-channel experiment (INT3-g128, PPL).** Columns are the share of channels kept in FP16.

| Model | FP16 | RTN | by activation 0.1% / 1% | by weight norm 1% | random 1% |
|---|---|---|---|---|---|
| OPT-1.3B | 14.62 | 119.00 | 25.03 / 16.91 | 98.55 | 109.38 |
| OPT-6.7B | 10.86 | 23.54 | 11.58 / 11.39 | 22.37 | 24.23 |
| OPT-13B | 10.13 | 46.04 | 10.51 / 10.43 | 48.96 | 42.00 |

**Scaling the top 1% channels (OPT-6.7B).** For s = 1, 1.25, 1.5, 2, 4: PPL = 23.54, 12.87, 12.48, **11.92**, 12.36; share of groups with changed Δ = 0%, 2.8%, 4.4%, 8.2%, 21.2%. Too large s hurts non-salient channels.

**AWQ vs 1% FP16 vs plain s=2 (INT3-g128, OPT 1.3B/2.7B/6.7B/13B/30B).** AWQ 16.32/13.58/11.39/10.56/9.77; 1% FP16 16.91/13.69/11.39/10.43/9.85; s=2 18.63/14.94/11.92/10.80/10.32; FP16 14.62/12.47/10.86/10.13/9.56.

**LLaMA family PPL.**

| | L2-7B | L2-13B | L2-70B | L-7B | L-13B | L-30B | L-65B |
|---|---|---|---|---|---|---|---|
| FP16 | 5.47 | 4.88 | 3.32 | 5.68 | 5.09 | 4.10 | 3.53 |
| INT3 RTN | 6.66 | 5.52 | 3.98 | 7.01 | 5.88 | 4.88 | 4.24 |
| INT3 GPTQ | 6.43 | 5.48 | 3.88 | 8.81 | 5.66 | 4.88 | 4.17 |
| INT3 GPTQ-R | 6.42 | 5.41 | 3.86 | 6.53 | 5.64 | 4.74 | 4.21 |
| INT3 AWQ | 6.24 | 5.32 | 3.74 | 6.35 | 5.52 | 4.61 | 3.95 |
| INT4 RTN | 5.73 | 4.98 | 3.46 | 5.96 | 5.25 | 4.23 | 3.67 |
| INT4 GPTQ | 5.69 | 4.98 | 3.42 | 6.22 | 5.23 | 4.24 | 3.66 |
| INT4 GPTQ-R | 5.63 | 4.99 | 3.43 | 5.83 | 5.20 | 4.22 | 3.66 |
| INT4 AWQ | 5.60 | 4.97 | 3.41 | 5.78 | 5.19 | 4.21 | 3.62 |

At INT4, RTN is already close to AWQ (mostly within 0.02-0.18 PPL); the gaps are much larger at INT3.

**Mistral-7B / Mixtral (PPL, AWQ only).** FP16 4.14 / 5.94; INT4 4.30 / 6.05; INT3 4.83 / 6.52.

**Vicuna INT3-g128 vs FP16 (GPT-4 judge, win/tie/loss).** 7B: RTN 6/3/71, GPTQ 4/1/75, AWQ 23/5/52. 13B: RTN 14/9/57, GPTQ 17/6/57, AWQ 22/11/47. So AWQ beats the other quantizers but still loses to FP16 more often than it wins.

**OpenFlamingo-9B, COCO CIDEr at 32-shot (language part only quantized).** FP16 81.70. INT4: RTN 77.13, GPTQ 74.98, AWQ 80.53. INT3: RTN 64.79, GPTQ 64.77, AWQ 74.47. At 0-shot INT3: FP16 63.73, RTN 46.07, GPTQ 29.84, AWQ 56.33.

**VILA INT4 (11 benchmarks).** Near lossless, e.g. 7B VQAv2 80.3 to 80.1, VizWiz 59.6 to 57.8, MM-Vet 35.1 to 35.9; 13B LLaVA-Bench 78.3 to 77.6.

**Code and math (INT4-g128).** MBPP, CodeLlama-7B, pass@1/pass@10: FP16 38.53/49.77, RTN 37.51/48.49, GPTQ 31.97/44.75, AWQ 40.64/49.25. GSM8K, Llama-2 7B/13B/70B: FP16 13.87/26.16/56.41, RTN 11.07/21.23/53.98, GPTQ 12.13/24.26/56.03, AWQ 13.57/25.25/56.40.

**INT2-g64 (OPT 1.3B/2.7B/6.7B/13B/30B PPL).** RTN 10476/193210/7622/17564/8170; GPTQ 46.67/28.15/16.65/16.74/11.75; AWQ+GPTQ 35.71/25.70/15.71/13.25/11.38; FP16 14.62/12.47/10.86/10.13/9.56.

**Calibration (OPT-6.7B, INT3).** AWQ with 16 sequences (2048 tokens each) beats GPTQ with 192. Cross-domain (PubMed vs Enron) calibration costs AWQ +0.50-0.60 PPL and GPTQ +2.33-4.89. Matched PPL: PubMed 32.56 (AWQ) vs 32.48 (GPTQ); Enron 44.57 vs 45.52.

**Speed.**
- RTX 4090: 2.7-3.9x over Hugging Face FP16. Llama-2-7B 52 (HF) to 62 (TinyChat FP16) to 194 tok/s (AWQ); Llama-2-13B 110; MPT-7B 59/63/158; MPT-30B 49 (FP16 OOM); Falcon-7B 33/53/124.
- Jetson Orin: Llama-2-7B 11/12/39; 13B 21 (FP16 OOM); MPT-7B 11/12/38.
- RTX 4070 laptop 8 GB: Llama-2-7B 61, 13B 33, MPT-7B 60, Falcon-7B 52 tok/s; FP16 OOM for all.
- VILA-7B (A100/4090/Orin): 81.6/58.5/11.5 to 155.3/168.1/35.6 tok/s; VILA-13B 48.5/OOM/6.1 to 102.1/99.0/17.5.
- Versus other systems on Orin (Llama-2-7B, AutoGPTQ/llama.cpp/exllama/TinyChat): 13.4/22.5/15.9/39.1; 13B 8.0/13.3/9.1/21.2; 70B 1.3/3.0/1.4/3.5. Raspberry Pi 4B: 0.7 tok/s for Llama-2-7B (same as llama.cpp), 3.0 for OPT-1.3B.

## Ablations and negative results

- Selecting protected channels by weight norm is about as useless as random selection.
- Mixed precision (1% FP16) works but is rejected for implementation complexity.
- Very large scaling (s = 4) is worse than s = 2.
- Gradient-based optimization of s converged unstably.
- GPTQ is sometimes worse than RTN (LLaMA-7B, both INT3 and INT4; MBPP; COCO INT3 0-shot).
- At INT2, RTN fails completely and AWQ is reported only in combination with GPTQ.

## Limitations

**Stated by the authors:** the FP16-salient-channel approach is impractical to implement (which motivates scaling); W4A16 needs dequantization inside the compute loop, which makes kernels hard to write; dequantization remains expensive. The paper has no dedicated limitations section for AWQ itself.

**Noticed by me (not stated in the paper):**
- The activation-saliency explanation is a hypothesis; which channels are salient, and whether they depend on domain, language or prompt, is not analysed.
- Scales are static, fixed offline; no per-input or per-task adaptation is tested.
- The claim Δ′ ≈ Δ is checked only for scaling 1% of channels, while AWQ's `s_X^α` scales all channels.
- Accuracy rests heavily on WikiText PPL. MBPP and GSM8K sample counts, variance and seeds are not reported; AWQ exceeding FP16 on MBPP pass@1 suggests noise. The GSM8K FP16 scores are low, so the protocol may compress differences.
- The Vicuna evaluation uses 80 questions; the text mentions both orders and 160 trials, but the figure's bars sum to 80.
- The speed baseline is Hugging Face FP16. No W8A8 speed or accuracy comparison; prompt-processing (prefill), batch > 1, energy and peak memory are not measured. The 4-token prompt and batch 1 make this a pure decode benchmark.
- Accuracy of the other systems' quantizers is not reported next to their speeds.
- Effects on calibration/confidence, output agreement with FP16, or long-context behaviour are not measured.
- No ablation separates the gain from weight clipping from the gain from scaling.

## Open questions and hooks to other techniques

- **Cascades/routing:** quantized model as the cheap tier with FP16 (or a bigger model) as fallback. The Vicuna result shows a per-query split (some wins, many losses), so predicting when the INT3/INT4 answer diverges is an open problem. Per-channel activation statistics of a query versus calibration statistics could be a routing signal (untested).
- **Speculative decoding:** an AWQ INT3/INT2 model as drafter for an INT4/FP16 verifier; shared tokenizer and architecture. The paper shows decode is memory-bound, which is exactly where verifying several tokens at once helps. Acceptance rates versus bit width and scaling are unknown.
- **KV cache:** the activation-aware idea (scale salient channels before rounding) could apply to KV quantization or eviction; the paper quantizes weights only and keeps activations FP16.
- **Quantization:** adaptive or mixture-of-scales α per domain/adapter; selective high precision chosen at runtime; interaction with MoE experts (only Mixtral PPL reported).
- **Semantic caching:** does a cache filled by an FP16 model remain valid when served/verified by a quantized one, and do quantized models change embedding or answer-equivalence judgments? Not addressed.
- **Reasoning budgets:** whether INT3/INT4 models need more reasoning tokens to reach the same accuracy (cost per correct answer, not per token) is not measured; only short GSM8K accuracy is given.
