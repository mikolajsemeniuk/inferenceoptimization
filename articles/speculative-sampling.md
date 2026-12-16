# Accelerating Large Language Model Decoding with Speculative Sampling

- **Authors:** Charlie Chen, Sebastian Borgeaud, Geoffrey Irving, Jean-Baptiste Lespiau, Laurent Sifre, John Jumper (DeepMind)
- **Year / venue:** 2023, arXiv preprint 2302.01318v1 (2 Feb 2023); no venue stated in the PDF
- **Link:** https://arxiv.org/abs/2302.01318

## Problem and core idea

Auto-regressive sampling (ArS) from large transformers is memory-bandwidth bound: every parameter passes through an accelerator for each token, so model size divided by total memory bandwidth is a hard ceiling on tokens per second. Model parallelism adds communication overhead. The observation behind speculative sampling (SpS) is that scoring a short continuation of K tokens in parallel with the large **target** model costs about the same latency as sampling one token. So a small, fast **draft** model proposes K tokens, the target scores them in one call, and a modified rejection sampling rule accepts a prefix while preserving the target's output distribution exactly (up to hardware numerics). The authors note it is concurrent and independent work with Leviathan et al. (speculative decoding, 2022), with the same core idea and more focus on distributed serving.

## Method

**Why scoring K tokens is nearly free** (Megatron-style sharded models, small batch, small K):
1. Linear layers stay memory bound with few embeddings, so time barely changes.
2. Attention is dominated by reading the KV cache, whose size does not depend on K.
3. All-reduces carry few activations, so they are latency bound, not throughput bound.

Implementation details (positional encoding, the sort needed for nucleus sampling, hardware limits) can add some delta between scoring and sampling.

**Loop** (target q, draft p, context x_1..x_n):
1. Sample draft tokens x̃_1..x̃_K auto-regressively from p (K calls).
2. In one parallel target pass, compute K+1 logit sets q(·|x_1..x_n, x̃_1..x̃_t), t = 0..K.
3. For t = 1..K, draw r ~ U[0,1]. Accept x̃_t if r < min(1, q(x̃_t|ctx) / p(x̃_t|ctx)).
4. On the first rejection, sample a replacement from the normalised positive residual (q(·|ctx) − p(·|ctx))+ and stop.
5. If all K are accepted, sample one extra token from the (K+1)-th target distribution.

Each loop therefore yields between 1 and K+1 tokens.

**Correctness (Theorem 1, supplement):** P(X=x) = min(p(x), q(x)) from draft-and-accept, plus P(reject) · (q−p)+(x). P(reject) = 1 − Σ min(p,q) = Σ max(0, q−p), which cancels the normaliser, giving min(p,q) + max(0, q−p) = q(x).

**Sampling parameters:** temperature, top-k and nucleus are applied to the probabilities before rejection sampling. The authors state the acceptance rate is robust to the exact parameters (no data shown).

**Choice of draft.** Options discussed and not taken: extra heads trained into the target (Stern et al. 2018); sequence-level distillation into a parallel predictor (Ge et al. 2022); feeding some target activations into the draft. These need much target-generated data or changes to the target. They instead use a small model of the same family.

**Hardware-aware draft design.** The smallest model is not automatically the best draft. Chinchilla 70B is served on 16 TPU v4 (14.1 ms/token). A Chinchilla-optimal 7B is fastest on 4 TPU v4 (5 ms/token) and gets slower on 16 because of communication. So they train a wide, shallow 4B model that runs well on the same 16 chips: **1.8 ms/token**.

| Model | d_model | Heads | Layers | Params |
|---|---|---|---|---|
| Target (Chinchilla) | 8192 | 64 | 80 | 70B |
| Draft | 6144 | 48 | 8 | 4B |

The draft uses the same tokeniser and dataset as Chinchilla.

## Experimental setup

- **Hardware:** 16 TPU v4, distributed serving, batch size 1.
- **Tasks:** XSum summarisation, 1-shot, 11,305 sequences, max length 128, metric ROUGE-2. HumanEval code generation, 100-shot, 16,400 samples, max length 512, metric reported as a percentage (the pass-rate definition is not spelled out).
- **Decoding:** XSum with nucleus p=0.8 and greedy; HumanEval with nucleus p=0.95, temperature 0.8.
- **Baseline:** plain ArS with the target on the same 16 chips. No other acceleration method is compared.
- **Speed measurement:** per-loop time is read from TPU profiles (low variance); the number of tokens produced per loop is logged, and speedup is derived from these.

## Results (K = 4, batch size 1)

| Method | Benchmark | Quality | Mean token time | Speedup |
|---|---|---|---|---|
| ArS nucleus | XSum ROUGE-2 | 0.112 | 14.1 ms | 1× |
| SpS nucleus | XSum ROUGE-2 | 0.114 | 7.52 ms | 1.92× |
| ArS greedy | XSum ROUGE-2 | 0.157 | 14.1 ms | 1× |
| SpS greedy | XSum ROUGE-2 | 0.156 | 7.00 ms | 2.01× |
| ArS nucleus | HumanEval | 45.1% | 14.1 ms | 1× |
| SpS nucleus | HumanEval | 47.0% | 5.73 ms | 2.46× |

- Quality is at parity, consistent with the lossless proof. Outputs are not identical to ArS because of different seed processing and computation graphs.
- On HumanEval and greedy XSum, SpS beats the theoretical memory-bandwidth ceiling for ArS on this hardware.
- **Domain dependence.** HumanEval gains most. The authors hypothesise: code has many predictable sub-sequences, splits into a smaller set of shorter tokens, and temperature sharpens both draft and target logits. These factors are not isolated experimentally.

## Effect of lookahead K (Figure 1; approximate values read from the plot)

K from 0 to 7:
- **Time per 128 tokens:** about 1800 ms at K=0. XSum reaches its minimum of about 930 ms at **K=3**, then regresses to about 1000 ms at K=7. HumanEval keeps falling, about 775 ms (K=3), 735 ms (K=4), 670 ms (K=7), with strongly diminishing returns.
- **Acceptance rate** (accepted tokens / (K+1)): HumanEval about 0.95 (K=1), 0.80 (K=4), 0.68 (K=7); XSum about 0.88, 0.62, 0.45.
- **Loop time:** roughly linear, about 14 ms (K=0) to 28.5 ms (K=7). The slope is slightly above the draft's 1.8 ms/token because of nucleus decoding overhead.
- **Variance** of generation time grows steadily with K. The authors warn that large K may hurt P90/P99 latency even when the mean improves slightly.

## Ablations and negative results

- The only ablation is the sweep over K.
- Negative findings: larger K can make XSum slower; a naively chosen small draft (7B on its optimal 4 chips) would give only modest speedup and under-use hardware; a 7B spread over 16 chips is slower than on 4.
- Techniques such as multi-query attention (related work) mainly help throughput at large batch, not latency of large models.

## Limitations

**Stated by the authors:** the benefit relies on linear layers, attention and all-reduces dominating (small K, small batch); other overheads may break the parity between scoring and sampling; acceptance depends on domain and decoding method; variance rises with K; the claimed complementarity is for the small-batch latency setting.

**My observations (not from the authors):**
- One target, one draft, one hardware topology. No study of draft size, depth/width, or draft training, although the draft is the key design variable.
- Batch size 1 only. No throughput, cost, energy or memory measurements; the extra memory and KV cache of the draft are not discussed. Behaviour under batching, where sequences accept different numbers of tokens, is not addressed.
- K is fixed for a whole run. No adaptive or early-stopping draft.
- No comparison with quantised or distilled targets, or with the draft alone for quality. It is unknown how much of the task quality needs the 70B model.
- No P90/P99 numbers despite the warning about tails.
- Table 1 internal inconsistency: 14.1 / 7.52 is about 1.88×, not the listed 1.92× (the other two rows match). Figure 1 at K=4 suggests about 7.35 ms, so the token time may be a typo.
- "Robust to sampling parameters" is asserted without data.
- "Lossless" is checked only through aggregate task metrics, not a distributional test.

## Open questions and hooks (my suggestions)

- **Adaptive K / draft stopping:** the K sweep and growing variance suggest choosing K per step from draft entropy or recent acceptance, optimising mean or tail latency. The loop-time and acceptance curves give a simple cost model: speedup = accepted tokens per loop / loop time.
- **Reasoning budgets:** long reasoning traces probably mix predictable and hard spans; acceptance could be a cheap signal for where to think longer or route to the large model.
- **Cascades / routing:** per-token q/p agreement is already computed and could serve as a confidence signal to answer with the draft alone, trading exactness for cost.
- **Semantic caching:** cached answers or retrieved similar completions could act as a zero-cost draft; the accept rule needs the proposal distribution, so a deterministic cached draft requires treating p as a point mass.
- **KV cache:** rejected positions need the cache rolled back for both models; the cost and interaction with prefix caching are not measured here.
- **Quantisation:** the authors say SpS composes with it. Numerical mismatch between the scoring and sampling graphs, and a quantised draft or target, are worth measuring.
- **Batched serving:** when does scoring K+1 positions stop being free as batch size and hardware change (GPU rather than TPU)? A break-even model across batch size, K and draft/target cost ratio is not given.
