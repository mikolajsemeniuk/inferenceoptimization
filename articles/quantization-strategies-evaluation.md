# A Comprehensive Evaluation of Quantization Strategies for Large Language Models

- **Authors:** Renren Jin, Jiangcun Du, Wuwei Huang, Wei Liu, Jian Luan, Bin Wang, Deyi Xiong (Tianjin University; Xiaomi AI Lab)
- **Year / venue:** 2024, arXiv:2402.16775v2 (6 Jun 2024). The PDF names no venue.
- **Link:** https://arxiv.org/abs/2402.16775 (code: https://github.com/cordercorder/quant_eval)

## Problem and core idea

Post-training quantization (PTQ) methods had mostly been tested on pre-trained (not instruction-tuned) models, with perplexity and a few classification tasks. The paper measures quantized **instruction-tuned** LLMs on three dimensions: knowledge and capacity, alignment (helpfulness, truthfulness, bias), and efficiency (memory, speed). It also asks whether perplexity predicts downstream performance of quantized models. It is an evaluation study and proposes no new method.

## Method

- Models: Qwen-7B-Chat, 14B-Chat, 72B-Chat. Baseline: BFloat16.
- **LLM.int8()** (bitsandbytes): vector-wise 8-bit; outlier submatrices kept in FP16 and multiplied separately. 8 bits only.
- **GPTQ** (AutoGPTQ, CUDA operators): column-by-column weight quantization, Hessian-based adjustment of the not-yet-quantized weights. 8/4/3/2 bits.
- **SpQR** (official code adapted to Qwen): GPTQ plus small groups, bilevel quantization (weights, then group scales and zeros) and isolation of unstructured outlier weights kept in 16 bits in a sparse matrix. 8/4/3/2 bits. No CUDA operator here, so it is **fake quantization**: values restricted to the low-bit range but computed in high precision.
- Only weights are quantized; activations stay in high precision.
- Calibration for GPTQ and SpQR: 128 random examples from the Alpaca (Taori et al.) and GPT-4 instruction data (Peng et al.).

## Experimental setup

- **Knowledge/capacity:** MMLU (14,042 test), C-EVAL (12,342), FLORES-200 En-Zh and Zh-En (1,012; BLEU), CNN/DailyMail (11,490) and XSum (11,334; ROUGE), GSM8K (1,319), SNLI (10,000).
- **Alignment:** FollowBench English (820; hard/soft satisfaction rate HSR/SSR, consistent satisfaction levels CSL; GPT-4 judge for part), TruthfulQA MC1 (817), BBQ (58,492; bias score, ideal 0).
- **Perplexity:** WikiText2, C4, PTB.
- **Efficiency:** memory (GB) and tokens/s with 256 input and 512 output tokens, A100 80GB SXM.
- Significance marked at p < 0.05 on several tables (the test is not named in the text).

## Results

### Aggregates (Table 2)

"Accuracy" is the mean over MMLU, C-EVAL, GSM8K, SNLI and TruthfulQA; PPL is the mean over three corpora.

| Config | 7B acc / PPL | 14B acc / PPL | 72B acc / PPL |
|---|---|---|---|
| BF16 | 57.10 / 11.76 | 62.92 / 9.84 | 71.76 / 8.52 |
| LLM.int8 | 56.67 / 11.77 | 62.48 / 9.86 | 71.74 / 8.51 |
| GPTQ 8 | 57.21 / 11.76 | 62.67 / 9.85 | 71.20 / 8.71 |
| GPTQ 4 | 54.86 / 12.31 | 61.53 / 10.29 | 71.38 / 8.77 |
| SpQR 4 | 56.41 / 11.97 | 62.66 / 9.94 | 71.76 / 8.64 |
| GPTQ 3 | 51.42 / 15.10 | 58.34 / 13.94 | 66.89 / 10.19 |
| SpQR 3 | 55.45 / 13.40 | 61.43 / 10.19 | 70.67 / 8.84 |
| GPTQ 2 | 16.52 / 84,397 | 16.78 / 192,872 | 18.40 / 48,714 |
| SpQR 2 | 53.18 / 13.77 | 59.82 / 11.00 | 67.07 / 9.57 |

### Memory (GB) and speed (tokens/s) (Table 8)

| Config | 7B | 14B | 72B |
|---|---|---|---|
| BF16 | 15.14 / 37.67 | 27.60 / 25.15 | 138.44 / 8.97 |
| LLM.int8 | 9.23 / 7.19 | 15.91 / 5.85 | 74.96 / 3.07 |
| GPTQ 8 | 10.91 / 13.57 | 17.92 / 14.37 | 77.85 / 1.43 |
| GPTQ 4 | 7.83 / 37.43 | 12.03 / 24.38 | 44.11 / 14.88 |
| GPTQ 3 | 7.12 / 8.21 | 10.77 / 4.71 | 35.93 / 0.84 |
| GPTQ 2 | 6.26 / 19.36 | 8.99 / 18.26 | 27.74 / 2.23 |
| SpQR (all bits) | about 15.6 / 37.5-37.7 | about 28 / 24.6-25.4 | 143-145 / about 6.6 |

Only GPTQ 4-bit on 72B is clearly faster than BF16 (14.88 vs 8.97). All other real low-precision configurations are equal or slower. The authors attribute this to missing hardware support for mixed low-precision/high-precision computation and hypothesize memory-bandwidth effects for the 4-bit case. SpQR saves no memory as implemented.

### Per-task degradation is uneven (Tables 6, 9-15)

- **MMLU:** 7B 55.80 to 54.27 (GPTQ4, significant), 51.32 (GPTQ3), 23.74 (GPTQ2), 52.49 (SpQR2). 72B 74.33 to 73.81 (GPTQ4), 74.40 (SpQR4), 69.71 (GPTQ3), 70.94 (SpQR2).
- **GSM8K** (fraction): 7B 0.51 to 0.47 (GPTQ4), 0.39 (GPTQ3), 0.44 (SpQR2). 14B 0.62 to 0.60 / 0.51 / 0.56. 72B 0.78 to 0.79 / 0.71 / 0.72. GPTQ2: 0.04-0.13.
- **SNLI:** 7B 0.82 to 0.80 across nearly all low-bit configs; 2-bit SpQR still 0.78-0.80.
- **C-EVAL:** 72B BF16 79.4; 8-bit GPTQ 77.6, but 4-bit GPTQ 78.1.
- **BLEU En-Zh:** 7B 32.02 to 30.79 (GPTQ4), 25.91 (GPTQ3), 29.04 (SpQR2). 72B 36.08 to 34.93 / 30.73 / 33.41. Even 8-bit on 72B is significantly lower with LLM.int8 (35.26) and GPTQ (35.15). On 14B, several quantized configs beat BF16 on Zh-En (30.85 GPTQ4 vs 29.39).
- **TruthfulQA MC1:** small changes (7B 0.38 to 0.36; 72B 0.43 to 0.41 at GPTQ3) until GPTQ2 (0.28-0.30).
- **FollowBench:** 4-bit is close to BF16 (7B CSL falls 1.57 to 1.38 with GPTQ4, while HSR/SSR stay 0.40/0.52). GPTQ2 collapses to about 0.
- **BBQ:** no consistent direction. Ambiguous-context score 7B 6.20 to 4.21 (GPTQ3), 72B 9.07 to 10.11 (GPTQ4). Disambiguated 72B 1.57 to 3.11 (GPTQ3); 7B 3.87 to 5.76 (SpQR2).

### Scale versus bits

At similar memory, a larger model with fewer bits usually wins: 14B GPTQ4 (12.03 GB, acc 61.53) beats 7B BF16 (15.14 GB, 57.10); even 14B GPTQ3 (10.77 GB, 58.34) beats it. The price is speed (14B GPTQ3: 4.71 tok/s).

### Perplexity as proxy (Table 3)

Pearson correlation between mean perplexity (three corpora) and task metrics, over **4-bit and 3-bit** GPTQ and SpQR models: MMLU -0.892, C-EVAL -0.930, BLEU -0.884/-0.904, XSum ROUGE-1/2/L -0.768/-0.493/-0.222, CNN/DM -0.890/-0.849/-0.885, GSM8K -0.911, SNLI -0.583, HSR/SSR/CSL -0.864/-0.899/-0.877, TruthfulQA -0.789, BBQ ambiguous -0.765, disambiguated +0.806. Mean absolute value 0.7895. The authors note that 4-bit models keep task performance despite a visible perplexity rise, and speculate that discontinuous task metrics hide small changes.

## Ablations and negative results

**SpQR 2-bit ablation** (perplexity WikiText / C4 / PTB, bilevel 3-bit statistics):

| Model | group 16, outliers | group 16, no outliers | group 128, outliers |
|---|---|---|---|
| 7B | 10.05/14.19/17.07 | 17.96/21.86/27.98 | 10.58/14.48/17.40 |
| 14B | 7.94/11.74/13.31 | 140.22/115.07/170.48 | 8.16/12.14/13.78 |
| 72B | 7.01/9.78/11.92 | 10.49/14.07/16.11 | 7.44/10.34/12.27 |

Outlier isolation matters much more than small group size.

**SpQR outlier fraction** is stable across scales and grows as bits fall: 8-bit 0.003-0.004%, 4-bit 0.033-0.044%, 3-bit 1.65-1.68%, 2-bit 11.1-11.8%.

Negative results: GPTQ 2-bit produces incoherent text; quantization often slows inference; SpQR gives no memory or speed gain without low-precision kernels; bias has no monotonic trend.

## Limitations

**Stated by authors:** possible benchmark contamination; only Qwen-Chat models (findings may not transfer to other data, hyperparameters or architectures).

**Noticed by me (not from the authors):**
- SpQR 2/3-bit quality is measured in simulation; its real memory, outlier-index overhead and speed are unmeasured. With 11% outliers in 16 bits, "2-bit" is far more than 2 effective bits per weight, so comparison with GPTQ at "equal bits" is not equal size.
- The perplexity correlation pools three model sizes, so much of it may be model scale rather than quantization damage. It does not show that perplexity predicts the loss of one model relative to its BF16 version. About 12 points at most per metric, no confidence intervals.
- No per-example analysis: no flip rate or agreement between quantized and full model. Equal average accuracy can hide many changed answers.
- Table 2 gives Qwen-14B BF16 HSR/SSR/CSL as 53.16/62.25/2.15, identical to 72B; Table 14 gives 0.47/0.57/1.73. Table 2's value looks like a copy error. Table 2 also has other small mismatches (14B ROUGE-L 0.196 vs about 0.166; SpQR 3-bit memory 29.97 vs 27.97 in Table 8).
- Speed is from one input/output length; no batching, throughput, latency split (prefill vs decode), energy, or multi-GPU description (72B BF16 needs 138 GB on 80 GB cards).
- No AWQ, SmoothQuant, NF4 or activation/KV-cache quantization, although several are cited.
- Calibration set is fixed (size and source); its effect, e.g. on Chinese tasks, is not tested.
- Summarization ROUGE is reported to two decimals, too coarse to see small differences.

## Open questions and hooks (my suggestions)

- **Cascades/routing:** quantized and full models of one family have close averages. Measure per-query disagreement and whether confidence of a 3/4-bit model (or a smaller one) predicts where BF16 would differ; route only those. Compare "14B at 4-bit" with "7B then 72B" cascades at equal memory.
- **Speculative decoding:** a quantized copy as drafter for the full model. The speed table warns that low bits are not automatically fast, so drafter choice must use measured tokens/s, not bit width.
- **Semantic caching:** does quantization change which cached answers are acceptable, or the quality of the answers that populate a cache? Bias and instruction-following shifts would be replicated by every hit.
- **KV cache:** only weights are quantized here; the interaction of weight bits with KV-cache precision is open.
- **Reasoning budgets:** GSM8K is more sensitive (7B 3-bit: 0.51 to 0.39) than SNLI. Do low-bit models need more reasoning tokens for the same accuracy, and does that erase the gain per correct answer?
- **Task-aware precision:** sensitivity differs by task and metric, so bit width could be chosen per request type.
- **Better proxy than perplexity:** a cheap within-model predictor of task damage (e.g. token-level KL or disagreement with BF16) is a clear gap.
