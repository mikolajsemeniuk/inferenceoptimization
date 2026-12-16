# LayerSkip: Enabling Early Exit Inference and Self-Speculative Decoding

- **Authors:** Mostafa Elhoushi, Akshat Shrivastava, Diana Liskovich, Basil Hosmer, Bram Wasti, Liangzhen Lai, Anas Mahmoud, Bilge Acun, Saurabh Agrawal, Ahmed Roman, Ahmed A Aly, Beidi Chen, Carole-Jean Wu (FAIR/GenAI/Reality Labs at Meta, and universities)
- **Year / venue:** 2024, arXiv:2404.16710 (v4, 18 Oct 2024). The PDF names no peer-reviewed venue.
- **Links:** https://arxiv.org/abs/2404.16710, code https://github.com/facebookresearch/LayerSkip

## Problem and core idea

Early exit (decode from an intermediate layer) saves compute, but standard LLMs predict badly from early layers. Speculative decoding is lossless but needs a second model, with extra memory and a second KV cache. LayerSkip (1) trains with layer dropout plus an early-exit loss through **one shared LM head** (no added modules), (2) infers with the first E layers, and (3) does **self-speculative decoding**: draft with layers 1..E, verify with the remaining layers, reusing the draft's activations and KV cache.

**Motivation:** on one HumanEval prompt with Llama1 7B, a token needed on average 23.45 of 32 layers, so even a perfect zero-cost exit predictor would save only about 26%. Intermediate layers sometimes "change their minds" before settling.

## Method

**Layer dropout:** `x_{l+1} = x_l + M(p_{l,t}) f_l(x_l)`, where M(p) is 0 with probability p, applied per sample. `p_{l,t} = S(t) D(l) p_max`.
- Depth scaling: `D(l) = exp(l ln2/(L-1)) - 1`, rising from 0 at the first layer to 1 at the last.
- Time scaling: S(t)=1 for finetuning or continual pretraining; `S(t)=exp(t ln2/(T-1)) - 1` from scratch.
- All GPUs share the RNG seed, so each layer drops the same number of samples.

**Early-exit loss:** `J = sum_l ẽ(t,l) CE(g(x_{l+1}), Y)`, with `ẽ(t,l) = C(t,l)e(l) / sum_i C(t,i)e(i)`.
- `e(l) = e_scale * sum_{i<=l} i` for l < L-1; the last layer gets `L-1 + e_scale * sum_{i<=L-2} i`.
- C(t,l) is a binary curriculum, because enabling all exits every step slowed training and hurt last-layer accuracy. Either *rotational* (every R-th layer, rotating each iteration) or *gradual* (enable from layer L-1 down to 0, one every T/2L iterations).

**Self-speculation:** draft d tokens greedily with E layers; verify all in one parallel pass; accept up to the first disagreement plus the verifier's next token. Draft and verify share one KV cache for the first E layers. An "exit query cache" stores the layer E-1 query vector, so verification resumes at layer E and runs only L-E layers (together: "KVQ cache"). E and d are fixed per experiment.

## Experimental setup

| Regime | Models | Data | p_max / e_scale / curriculum |
|---|---|---|---|
| Continual pretraining | Llama2 7B; 13B | 52B tokens (text+code) | 0.1/0.2/rot R=8; 0.1/0.1/rot R=39 |
| Continual pretraining | Llama3 8B; Llama3.2 1B | 419B; 839B tokens | 0.1/0.1/rot R=8 |
| From scratch | custom Llama 1.5B (24 layers); Llama2 7B | 26B tokens | 0.1/0.2/R=23; 0.2/0.2/R=31 |
| Code finetune | Llama1 7B | 5.2B tokens (CodeLlama mix) | 0.1/1.0/R=16 |
| Task finetune | Llama 1.5B | TOPv2 semantic parsing | 0.2/1.0/gradual |

Training used A100s (8 to 64 GPUs). From scratch, dropout runs used higher learning rates (8e-4 vs 4e-4 for 1.5B; 8e-4 vs 3e-4 for 7B).

**Evaluation:** perplexity (Wikipedia, Books, The Stack), BoolQ, PIQA, SIQA, HellaSwag, WinoGrande, ARC, OBQA, COPA, RACE, MMLU, NQ, TriviaQA, GSM8K, MATH, HumanEval, MBPP. Speculation: CNN/DM (1-shot), XSUM (0-shot), HumanEval, TOPv2; greedy, up to 512 tokens, HuggingFace implementation, H100 (A100 for code finetune; CPU for some tests). Metrics: exact match (EM), ROUGE-2, acceptance rate, tokens/s, speedup in per-token time. Baselines: autoregressive decoding of the model trained *without* LayerSkip; Draft & Verify (Zhang et al. 2023), numbers only on 13B summarization.

## Results

### Early exit at the middle layer (baseline → LayerSkip)

| | Llama2 7B (L16) | Llama2 13B (L20) | Llama3 8B (L16) |
|---|---|---|---|
| Wikipedia perplexity | 1900 → 8.12 | 507 → 10.5 | 1.1e5 → 12.2 |
| BoolQ | 62.2 → 75.7 | 62.2 → 69.7 | 62.3 → 79.5 |
| HellaSwag | 31.5 → 43.8 | 35.6 → 46.8 | 28.0 → 44.8 |
| MMLU | 38.9 → 40.2 | 49.2 → 52.9 | 27.6 → 38.1 |
| NQ | 0.055 → 4.07 | 0.61 → 4.43 | 0 → 4.63 |
| GSM8K | 0 → 2.05 | 0.08 → 1.74 | 0 → 2.27 |
| HumanEval | 0 → 4.88 | 0 → 3.05 | 0 → 7.32 |

Early exit on generation tasks therefore remains far below full depth. Classification tasks degrade much less at mid-depth, even in the baseline (13B MMLU 55.2 → 49.2). The authors suggest these need one token from 2 to 4 options, while generation compounds errors over many tokens from a huge vocabulary.

### Cost at the last layer (baseline → LayerSkip)

- **Llama2:** mostly small. 7B: MMLU 46.0 → 43.1, GSM8K 14.3 → 12.2, HumanEval 13.4 → 15.9. 13B: GSM8K 29.3 → 27.4.
- **Llama3 8B:** large. MMLU 66.5 → 60.5, GSM8K 54.2 → 45.0, MATH 17.3 → 12.3, HumanEval 37.8 → 28.7, MBPP 49.0 → 40.0.
- **Llama3.2 1B:** MMLU 31.2 → 24.8, HumanEval 17.7 → 9.15, MBPP 25.8 → 13.2, Books perplexity 1.23 → 2.39.

The authors suggest the cause is that Llama3 early-layer perplexity is 2 to 3 orders of magnitude worse than Llama2's (8T vs 2T pretraining tokens), so repairing it is harder.

### Self-speculative decoding

| Model / task | E, d | Acceptance | Speedup | ROUGE-2 (baseline → spec) |
|---|---|---|---|---|
| L2-7B CNN/DM | 8, 12 | 68.9% | 1.86× | 0.079 → 0.078 |
| L2-13B CNN/DM | 15, 12 | 74.5% | 1.81× (D&V 1.56×) | 0.098 → 0.098 |
| L2-7B XSUM | 8, 12 | 54.6% | 1.54× | 0.073 → 0.073 |
| L2-13B XSUM | 15, 4 | 67.7% | 1.34× (D&V 1.48×) | 0.124 → 0.124 |
| L2-7B HumanEval | 8, 6 | 67.1% | 1.83× | 0.041 → 0.042 |
| L2-13B HumanEval | 7, 4 | 57.0% | 1.66× | 0.055 → 0.055 |
| Scratch 1.5B CNN/DM | 8, n/r | 77.4% | 1.76× | 0.063 → 0.063 |
| Scratch 7B CNN/DM | 8, n/r | 77.8% | 2.16× | 0.060 → 0.067 |
| Code-finetuned L1-7B HumanEval | 6, 12 | 45% | 1.82× | 0.0513 → 0.0513 |

(n/r = not reported.) Early exit alone on these tasks is near useless (ROUGE-2 0.0005 to 0.016).

**TOPv2, Llama 1.5B (d=8, 80 tokens, H100).** Baseline: EM 85.9%, 36 ms/token.

| E | Early-exit EM, ms | Spec acceptance, ms, speedup (EM 82.9%) |
|---|---|---|
| 18 | 83.3%, 28 | 98.9%, 29, 1.24× |
| 12 | 79.4%, 19 | 97.6%, 22, 1.64× |
| 6 | 62.9%, 10 | 76.0%, 18, 2.0× |

CPU (d=7, 50 tokens, 100 samples): autoregressive 165 ms; speculation at E=18/12/6 gives 134/104/87 ms with 99/97/76% acceptance. Early exit at E=6 has EM 29.8 here.

## Ablations and negative results

- **KVQ reuse (CPU, ms/token, with → without):** TOPv2 E=18 134 → 143, E=12 104 → 110; CNN/DM E=18 166 → 182, E=12 165 → 185. The text says it saves 9-20 ms, but the table's TOPv2 E=12 saving is 6 ms.
- **Training length (1.5B from scratch, 50k steps, 32/64/128 GPUs):** last-layer perplexity falls with more tokens, but *middle-layer perplexity rises drastically* by default. Early-exit loss prevents this; dropout only reduces it.
- **Dropout profile:** exponential 0 → 0.2 gives lower training loss than a constant 0.0889 of equal average (shown to 2500 steps).
- Rotational/gradual curricula were motivated by all-exits-every-step hurting speed and accuracy (no numbers given).

## Limitations

**Stated by the authors:** needs retraining or finetuning (Draft & Verify does not); p_max, e_scale and R need tuning to avoid last-layer accuracy loss; from-scratch training needs higher, hard-to-tune learning rates. Future work: better early layers and per-token dynamic exit layers.

**My observations (not from the authors):**
- "No accuracy drop" is relative to the retrained model's own full depth. Versus the original baseline there can be a loss (TOPv2 85.9 → 82.9), and speedup mixes two different sets of weights.
- No speculation results for Llama3 8B / 3.2 1B, where the last-layer damage is largest.
- E and d differ per model and task; the selection procedure is not reported, and no E×d sweep is shown.
- No draft-model speculative decoding, n-gram/prompt-lookup or confidence-based exit baseline is measured, although the text claims to exceed traditional speculative decoding.
- ROUGE-2 on HumanEval does not measure code correctness.
- Memory savings and KV-cache footprint are claimed but not measured. Batch size for latency is not stated; no batched serving, sampling or optimized engine (vLLM etc.).
- No ablation of speculation speedup by LD vs EE vs LD+EE. Higher learning rates confound the from-scratch dropout comparison.
- The "23.45 layers" motivation rests on a single prompt.
- The conclusion says "up to 1.86×" while abstract and Table 4 say 2.16× (from a model trained on only 26B tokens).

## Open questions and hooks (my suggestions)

- **Adaptive exit and draft length:** choose E and d per token from confidence or layer-to-layer agreement; stop drafting early when uncertain. Acceptance vs cost (TOPv2) shows a clear trade-off.
- **Draft/verify disagreement as a free difficulty signal:** use acceptance rate for cascade routing, hallucination detection, or deciding how much reasoning budget a query needs.
- **Semantic caching:** on a near-hit, use the cached answer as the draft and verify it with the model, or verify it with only E layers as a cheap acceptance check. Early-layer hidden states might also serve as cache keys. None of this is tested in the paper.
- **Retraining-free variants:** tuned-lens-style adapters or LoRA on early exits (the authors mention LoRA), to avoid damaging Llama3-class last layers.
- **Why does mid-layer perplexity grow with training tokens?** A recipe preserving exitability without last-layer loss is open.
- **Quantization:** quantize the draft layers only (would need care, since they share the KV cache with verification) or quantize everything and measure how acceptance changes.
- **Speculative engines:** combine with tree drafting, prompt-lookup drafts, or prefix caching of KVQ states.
- **Reasoning models:** does early-exit acceptance differ between chain-of-thought tokens and final-answer tokens?
