# TokenSkip: Controllable Chain-of-Thought Compression in LLMs

- **Authors:** Heming Xia, Chak Tou Leong, Wenjie Wang, Yongqi Li, Wenjie Li (Hong Kong PolyU; USTC)
- **Year / venue:** arXiv 2502.12067 (v3, 16 Sep 2025). The PDF does not name a venue; its ethics statement refers to ACL ethics.
- **Link:** https://arxiv.org/pdf/2502.12067 (code: https://github.com/hemingkx/TokenSkip)

## Problem and core idea
Long chain-of-thought (CoT) raises latency and KV-cache memory. The authors argue that CoT tokens differ in importance (equations and numbers matter more than connectors such as "so" or "since"). So the target LLM is fine-tuned to write CoT with the unimportant tokens already left out, at a user-chosen ratio. The reasoning steps stay; the words inside them are removed.

## Method
**Token importance.** LLMLingua-2: a small bidirectional BERT-like classifier, trained on GPT-4 keep/drop labels, I(x_i) = P(x_i important | whole text). The alternative, Selective Context, uses I(x_i) = -log P(x_i | x_<i) from a causal LM. It is position-biased (sentence-final tokens look unimportant).

**Pruning.** For a CoT c = {c_i} and ratio γ (fraction kept), the threshold I_γ is a quantile of the scores, and the compressed CoT is {c_i | I(c_i) >= I_γ}, in original order. (The text calls it the "γ-th percentile" while ranking in descending order; the intent is to keep about a γ fraction.)

**Training.**
1. Generate CoTs with the target model itself and discard those with wrong answers.
2. Prune each with γ drawn from {0.5, 0.6, 0.7, 0.8, 0.9, 1.0}; γ = 1.0 keeps some original CoTs.
3. Train on `Q [EOS] γ [EOS] compressed CoT, answer`; the answer is never compressed.

LoRA rank 8, α = 16, 3 epochs, peak LR 5e-5 (cosine, warmup 0.1), AdamW, LLaMA-Factory. About 0.2% of parameters are trained for Qwen2.5-14B. Training data: at most the original set size (7,473 GSM8K, 7,500 MATH). Time: about 2 h (7B) and 2.5 h (14B) on two RTX 3090.

**Inference.** Ordinary greedy autoregressive decoding with `Q [EOS] γ [EOS]`. No runtime overhead from a compressor.

## Experimental setup
- **Models:** LLaMA-3.1-8B-Instruct; Qwen2.5-Instruct 3B, 7B, 14B.
- **Data:** GSM8K, MATH-500; out of domain GSM8K and MMLU-STEM; CommonsenseQA.
- **Baselines:** prompts ("Be concise.", "Only use numbers or equations.", "Abbreviate words as much as possible."); length-control prompt ("Please reduce X% of the words..."); hard truncation.
- **Metrics:** accuracy, mean CoT tokens, latency per sample, actual compression ratio.
- **Hardware:** RTX 3090 24 GB; latency on a single GPU, batch size 1, HF transformers; PyTorch 2.1.0, CUDA 12.1.
- **max_len:** 512 (GSM8K), 1024 (MATH). For TokenSkip on MATH-500 the budget is max_len x γ, because many samples hit the limit.

## Results
### LLaMA-3.1-8B (accuracy % / CoT tokens / latency s / actual ratio)
| Setting | GSM8K | MATH-500 |
|---|---|---|
| Original | 86.2 / 213.17 / 5.96 / - | 48.6 / 502.60 / 16.37 / - |
| γ=1.0 | 86.7 / 213.60 / 5.98 / 1.00 | 48.2 / 504.79 / 16.43 / 1.00 |
| γ=0.9 | 86.1 / 198.01 / 5.65 / 0.93 | 47.8 / 448.31 / 15.26 / 0.89 |
| γ=0.8 | 84.3 / 169.89 / 5.13 / 0.80 | 47.3 / 398.94 / 13.39 / 0.79 |
| γ=0.7 | 82.5 / 150.12 / 4.36 / 0.70 | 46.7 / 349.13 / 11.55 / 0.69 |
| γ=0.6 | 81.1 / 129.38 / 3.81 / 0.61 | 42.0 / 318.36 / 10.58 / 0.63 |
| γ=0.5 | 78.2 / 113.05 / 3.40 / 0.53 | 40.2 / 292.17 / 9.67 / 0.58 |

- GSM8K at γ=0.5: -8.0 points, 1.8x speedup. MATH-500 at γ=0.7: -1.9 points, 30% fewer tokens, 1.4x speedup. Accuracy falls sharply on MATH below 0.7.
- **Prompt baselines** barely compress on MATH-500 (ratios 0.94-0.97) and reach only 0.76-0.80 on GSM8K, losing 2.5-3.3 points (GSM8K) and 1.0-2.2 (MATH).
- **LC-Prompt** ignores the target: asked for 0.5 it gives 0.89 (GSM8K, 83.7%) and 0.94 (MATH, 47.8%). Asked for 0.9 on GSM8K it gets longer (1.06).
- **Truncation:** GSM8K 70.2 / 25.9 / 7.0% at 0.9 / 0.7 / 0.5; MATH-500 47.8 / 45.0 / 27.4%.

### Qwen2.5 on GSM8K (accuracy / tokens / actual ratio)
| γ | 3B | 7B | 14B |
|---|---|---|---|
| Original | 83.7 / 314.87 | 91.4 / 297.83 | 93.1 / 313.11 |
| 1.0 | 83.4 / 318.79 | 91.7 / 295.78 | 93.0 / 314.55 |
| 0.9 | 83.2 / 262.99 / 0.83 | 91.1 / 254.77 / 0.86 | 93.3 / 269.22 / 0.86 |
| 0.8 | 81.6 / 250.71 / 0.79 | 90.1 / 237.27 / 0.80 | 93.2 / 247.24 / 0.79 |
| 0.7 | 80.1 / 233.03 / 0.73 | 89.9 / 216.73 / 0.73 | 93.4 / 218.62 / 0.70 |
| 0.6 | 77.3 / 199.55 / 0.63 | 87.9 / 178.07 / 0.60 | 92.7 / 180.68 / 0.57 |
| 0.5 | 74.4 / 170.55 / 0.54 | 86.0 / 151.44 / 0.51 | 91.4 / 156.85 / 0.50 |

Larger models tolerate compression better. The headline "40% fewer tokens (313 to 181), < 0.4% drop" is 14B at γ=0.6. No Qwen latency is reported.

### Generalization
- LLaMA trained on MATH, out of domain: GSM8K 86.2 original, 82.6 at 0.7, 76.6 at 0.5 (122.55 tokens). MMLU-STEM 58.5 original (356.31 tokens); 59.4 / 59.3 / 58.9 / 59.2 / 58.1 at 0.9-0.5 (188.87 tokens at 0.5), i.e. essentially flat.
- CommonsenseQA (trained on 9,700 of its own training samples, evaluated on validation): 7B 80.3 to 80.6 at 0.5 (272.13 to 128.43 tokens); 14B 82.1 to 82.1 (247.81 to 121.03).

## Ablations, analyses, negative results
- **Lower ratios fail:** an extra model trained with 0.3 and 0.4 ("More Ratio") adheres poorly to low ratios and also adheres worse overall. The authors attribute this to over-pruned training data losing critical information (hypothesis, not tested).
- **Importance metric** (LLaMA, GSM8K, figure only): GPT-4o pruning (upper bound, too costly) is better than LLMLingua-2, which beats Selective Context. The authors conclude better scorers would help.
- **Same length budget** (MATH-500, max_len 1024 for both): TokenSkip at γ=0.7, 0.8, 0.9 beats the original 48.6 by 1.3 to 2.6 points (figure labels 49.9, 51.2, 50.4).
- **Skipped vs retained tokens** (14B, GSM8K, γ=1.0 vs 0.7): skipped tokens have lower importance scores.
- **CoT recovery:** LLaMA-3.1-8B and GPT-4o can expand a compressed CoT back into readable steps (shown on one example; no quantitative faithfulness measure).

## Limitations
### Stated by the authors
- No Qwen2.5-32B/72B and no long-CoT models such as QwQ-32B-Preview (compute).
- LLMLingua-2 was not trained on math, so it may handle numbers and expressions badly.

### Noticed by me (not from the authors)
- Only short CoT (about 150-500 tokens), although the motivation is CoT over 10,000 tokens.
- The prompt baselines are weak; there is no fine-tuned baseline (e.g. shorter CoTs written by a strong model, as in C3oT, or LoRA with only correct, short CoTs). So the gain from importance-based pruning over "any length-conditioned fine-tune" is not isolated.
- Random or heuristic pruning (e.g. drop stopwords, keep numbers) is not tested as an importance metric.
- The max_len x γ budget on MATH-500 mixes compression with truncation. Figure 9 shows the effect is large, and the latency of the same-budget runs is not reported.
- Latency speedup is measured at batch size 1 on LLaMA only; no throughput, KV memory or energy numbers.
- No seeds, confidence intervals or paired tests. MATH-500 differences of 1-3 points are only 5-15 questions.
- "Performance drop" mixes absolute points and loose wording (e.g. "10% drop" for 86.2 to 78.2).
- No per-problem analysis of which questions break under compression, and no adaptive choice of γ: it is a global user knob.
- The telegraphic output is less readable, and recovering it costs extra generation that is not counted.

## Open questions and hooks (my suggestions)
- **Adaptive γ / routing:** predict per query (difficulty, confidence) which γ is safe; cascade from γ=0.5 and escalate to 1.0 when self-consistency or logprobs are low. The γ token is a ready-made cheap/expensive control within one model and one KV prefix.
- **Speculative decoding:** skipped tokens are mostly predictable connectors, which drafts also get nearly free. Does compression lower acceptance rate and cancel the speedup? Combined speedup is likely sub-multiplicative and unmeasured. A compressed-CoT model could also serve as drafter, with the full CoT verified or expanded.
- **Quantization:** compressed CoT removes redundancy that might protect against errors. Measure accuracy under γ x quantization level jointly (energy and accuracy per correct answer).
- **Semantic caching / KV cache:** shorter CoTs are cheaper to store and reuse as cached reasoning. Can a compressed CoT from a similar cached question steer a new one? KV savings in multi-turn or agent settings are unmeasured.
- **Reasoning budgets:** compare token skipping (fewer words) with step reduction or early exit (fewer steps) at equal token budgets, especially on RL-trained long reasoning models, where wrong-path exploration rather than connectors may dominate.
- **Importance scorer:** a math-aware or causally grounded scorer (effect of removing a token on the answer probability) versus LLMLingua-2.
- **Self-check:** majority voting over several compressed samples versus one full CoT at equal cost.
