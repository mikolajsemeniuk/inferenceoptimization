# Break the Sequential Dependency of LLM Inference Using Lookahead Decoding

- **Authors:** Yichao Fu, Peter Bailis, Ion Stoica, Hao Zhang (UCSD, Google, UC Berkeley)
- **Year / venue:** 2024, arXiv preprint 2402.02057v1 (the PDF read here names no venue)
- **Link:** https://arxiv.org/abs/2402.02057 (code: https://github.com/hao-ai-lab/LookaheadDecoding)

## Problem and core idea

Autoregressive decoding emits one token per forward pass and is memory-bandwidth bound, so GPU FLOPs sit idle. Speculative decoding needs a draft model that is hard to train, does not generalize across base models and datasets, and can slow inference when acceptance is low.

Lookahead decoding is exact and needs no draft model or external datastore. It views greedy decoding as a nonlinear system y_i = argmax P(y_i | y_{1:i-1}, x0), solvable by Jacobi (fixed-point) iteration: update all future positions in parallel; at least one more token becomes correct per iteration. Plain Jacobi decoding hardly reduces steps, because tokens land at wrong positions and correct ones get overwritten. However, adjacent tokens along the iteration trajectory form meaningful n-grams. These are cached and later verified by the model. The method trades per-step FLOPs for fewer steps.

## Method

Each step is one forward pass with a custom attention mask and two mutually invisible branches.

1. **Lookahead branch:** a fixed 2D window of W future positions by N-1 past Jacobi steps. It generates one new token at each of the W positions, conditioned on that trajectory. New n-grams go into an n-gram pool; the oldest time step and position are dropped. Window initialization is random.
2. **Verification branch:** take up to G pooled n-grams whose first token exactly equals the last accepted token, and verify them in parallel as in speculative decoding. At least one token is always produced per step; up to N if a whole n-gram plus the bonus token is accepted. In practice G = W.

**Sampling.** Lookahead tokens are always generated greedily, so each draft distribution is one-hot and the pool only needs to store token ids (no vocabulary-sized probability vectors). Verification (Algorithm 4, following SpecInfer's idea but over disjoint n-grams rather than trees): at position i take candidates in turn; accept s_j if r ~ U(0,1) <= P(s_j); else set P(s_j)=0, renormalize, try the next; if all fail, sample from the residual. Candidates whose prefix differs from the accepted token are pruned. Appendix B proves by induction that the output distribution equals the base model's.

**Kernel.** The attention pattern (parametrized by W, N, G) is hard-coded into FlashAttention; this gives about 20% end-to-end speedup over native PyTorch.

**Lookahead Parallelism (LP).** Every GPU holds a full model copy (more memory). The disjoint lookahead branches and verification candidates are split across GPUs, with some prefix tokens computed redundantly. Only generated tokens are synchronized after each forward pass (near-zero communication).

**Scaling model.** With per-token acceptance alpha and draft length gamma, one-sequence speculation accepts E = (1 - alpha^(gamma+1)) / (1 - alpha) tokens. With b independent candidates, E = (gamma+1) - sum_{i=1..gamma} (1 - alpha^i)^b. With b = G = W and gamma = N-1, assume one "good" step in every f and plain one-token steps otherwise: step compression ratio S = (f - 1 + E)/f, where S = generated tokens / lookahead steps. Claimed law: steps fall linearly in log(per-step FLOPs), given large enough N. Per-step FLOPs are roughly proportional to (W+G)(N-1). Fig. 4 plots the model with alpha = 0.425, f = 3.106 against measurements (LLaMA-2-7B-Chat, MT-Bench), which agree "to some extent".

## Experimental setup

- **Models:** LLaMA-2-Chat 7B/13B/70B; CodeLlama and CodeLlama-Instruct 7B/13B/34B; CodeLlama-Python 7B/13B (ClassEval). FP16, batch size 1.
- **Data:** MT-Bench, GSM8K (first 1k), HumanEval (completion and infilling, max length 512), MBPP, ClassEval (max 2,048); CNN/DailyMail and XSum for sampling quality.
- **Hardware:** S1: A100 80GB (70B uses 2 GPUs with pipeline parallelism). S2: DGX with 8x A100 40GB, NVLink. Also RTX 3090 in one ablation.
- **Baselines:** HuggingFace greedy search, with and without FlashAttention; DeepSpeed tensor parallelism (TP); Accelerate pipeline parallelism (PP); transformers v4.37 prompt lookup (ablation only).
- **Metrics:** tokens/s, speedup, S, ROUGE-1/2/L.

## Results

**Single GPU, no FlashAttention (Fig. 5), speedup over HF greedy:**

| Task | 7B | 13B | 34B / 70B |
|---|---|---|---|
| MT-Bench | 1.64x | 1.51x | 1.45x (70B) |
| GSM8K | 1.89x | 1.72x | 1.7x (34B) |
| MBPP | 1.87x | 1.75x | 1.76x (34B) |
| HumanEval completion | 2.25x | 2.26x | 1.72x (34B) |
| HumanEval infill | 1.55x | 1.4x | not shown |

The text summarizes this as 1.5x-2.3x. Code does better because tokens repeat; larger models gain less because they hit the GPU FLOPs cap sooner.

**LP + FlashAttention (Figs. 6, 7).** All values are relative to 1 GPU *without* FlashAttention (FlashAttention autoregressive alone is 1.05-1.1x). Entries are LP without / with FlashAttention.

| Model, task | 1 GPU | 4 GPUs | 8 GPUs |
|---|---|---|---|
| 7B ClassEval | 2.34 / 2.76 | 3.18 / 3.88 | 3.27 / 3.99 |
| 7B HumanEval | 2.42 / 2.65 | 3.16 / 3.71 | 3.32 / 3.87 |
| 7B MT-Bench | 1.73 / 1.9 | 1.8 / 2.05 | 1.85 / 2.18 |
| 13B ClassEval | 2.16 / 2.46 | 2.83 / 3.52 | 3.15 / 3.79 |
| 13B HumanEval | 2.25 / 2.44 | 2.88 / 3.26 | 2.99 / 3.42 |
| 13B MT-Bench | 1.53 / 1.67 | 1.72 / 1.91 | 1.79 / 1.97 |

TP and PP *slow down* single-batch decoding (about 0.71x-0.82x) on 4 and 8 GPUs. The headline 1.8x on 7B MT-Bench is 1.9x vs 1.07x.

**Sampling (Table 2, LLaMA-2-7B-Chat),** autoregressive vs lookahead:

| Data, temp | ROUGE-1 / 2 / L (AR) | ROUGE-1 / 2 / L (LA) | Speedup | S |
|---|---|---|---|---|
| CNN, 1.0 | 36.55 / 13.20 / 22.68 | 36.53 / 13.27 / 22.71 | 1.46x | 1.64 |
| CNN, 0.0 | 37.79 / 14.59 / 23.96 | identical | 1.57x | 1.72 |
| XSum, 1.0 | 19.15 / 4.53 / 12.84 | 19.20 / 4.53 / 12.87 | 1.50x | 1.67 |
| XSum, 0.0 | 19.38 / 4.78 / 13.05 | 19.39 / 4.79 / 13.06 | 1.60x | 1.77 |

**Greedy exactness (Appendix E).** In FP32, outputs match HF greedy on all 160 MT-Bench turns (1, 4, 8 GPUs). In FP16, HF greedy itself differs from the FP32 reference on 35/160 (42 with FlashAttention) answers; lookahead variants differ on 35-44. FlashAttention changes average S from 3.259 to 3.267 (<0.3%); LP from 2.558 to 2.557.

## Ablations and negative results

**Table 3** (7B-Chat, MT-Bench, A100, FlashAttention; setting is (N,W,G); "PR" = prompt also seeds the pool):

| Setting | PR | Speedup | S |
|---|---|---|---|
| Autoregressive | no | 1.00x | 1.00 |
| HF prompt lookup (10 tokens) | yes | 1.44x | 1.55 |
| (10,1,3) | yes | 1.36x | 1.45 |
| (5,1,10) | yes | 1.36x | 1.51 |
| (5,1,30) | no | 1.04x | 1.12 |
| (5,1,30) | yes | 1.46x | 1.59 |
| (5,30,1) | no | 1.61x | 1.79 |
| (5,15,15) | no | 1.78x | 1.96 |
| (5,15,15) | yes | 1.88x | 2.05 |

- Both branches matter; balanced is best. With a minimal lookahead (W=1) and no prompt, the gain nearly vanishes (1.04x).
- Plain prompt lookup (1.44x) beats the lookahead codebase's minimal prompt-as-reference variants (1.36x), because HF matches several starting tokens and lookahead matches only one.
- **Fig. 8** (N=5, W=G in {2,5,10,15,30}): S rises to a little above 2 at 30 and is device-independent. A100 speedup saturates near 1.8x at 15-30. RTX 3090 peaks at under 1.5x around 15 and falls to about 1.0x at 30 (read from the plot). The authors cite about 30% on 3090 and >50% on A100 as easily achievable.
- **Good A100 configs (Table 4, G=W, N=5):** W=15 (7B), 10 (13B), 7 (34B), i.e. about 120x, 80x and 56x per-step FLOPs.

## Limitations

**Stated by the authors:** needs large surplus FLOPs; compute-bound settings such as large batches may slow down; weaker GPUs gain less; exponential FLOPs are needed for linear step reduction (diminishing returns); sampling gives smaller speedups than greedy; FP16 outputs are not bit-identical to HF.

**Noticed by me (not claimed by the paper):**
- No batch-size > 1 or serving experiment, so the cost under load is asserted, not measured. No throughput per GPU, energy or cost numbers: 8 GPUs give about 4x at best, and going from 4 to 8 adds little.
- No head-to-head with draft-model or retrieval speculation (standard speculative decoding, Medusa, EAGLE, REST); the only competitor is prompt lookup, in one ablation on one dataset.
- Multi-GPU speedups use the no-FlashAttention baseline, which inflates them slightly against the stronger baseline.
- No latency split between time per step and S, no memory footprint of the pool or LP, and no time-to-first-token.
- The pool's policy is unstudied: no hit rate, size cap, eviction, ranking among candidates (which G are picked when more match) or per-n-gram provenance.
- W, N, G are static per model; no adaptation to prompt, task or acceptance.
- The scaling model assumes independent, equal-acceptance candidates and uses two parameters (alpha, f) in one setting; the fit is only visual. Pool candidates are likely correlated.
- ROUGE on summaries is a coarse test of distribution preservation; the proof carries that claim. The proof and Algorithm 3/4 pseudocode are terse.
- Long-context behaviour (growing attention cost) is explicitly ignored in the FLOPs estimate. Quantized models are not tested.

## Open questions and hooks

- **Adaptive budget:** choose W/G (and whether to speculate at all) per step from observed acceptance, batch load or GPU headroom; a scheduler that spends only idle FLOPs under batched serving.
- **Smarter pool:** multi-token matching keys (the paper's own explanation for losing to prompt lookup), scoring by past acceptance or confidence, eviction.
- **Semantic / cross-request caching:** persist the n-gram pool across requests or users, or seed it from cached answers to similar queries. Table 3 shows that prompt seeding helps (1.78x to 1.88x; 1.04x to 1.46x with W=1). Verification keeps outputs exact even if the cache is wrong.
- **Speculative decoding hybrids:** mix lookahead n-grams with a draft model or retrieval drafts in one verification branch, allocating slots by expected yield.
- **KV cache:** branch masks create short-lived entries; study KV memory and bandwidth cost, paged or shared prefixes.
- **Quantization / cascades:** run the lookahead branch at lower precision or on a smaller model while verification stays full precision; exactness is kept since draft origin does not matter.
- **Reasoning budgets:** long chain-of-thought and self-repetition (revisiting earlier text) may give high pool hit rates; not tested here.
- **Hardware dependence:** S is device-independent but speedup is not, so a predictive per-step cost model could pick configs automatically.
