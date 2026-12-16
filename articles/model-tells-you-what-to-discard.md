# Model Tells You What to Discard: Adaptive KV Cache Compression for LLMs (FastGen)

- Authors: Suyu Ge, Yunan Zhang, Liyuan Liu, Minjia Zhang, Jiawei Han, Jianfeng Gao (UIUC, Microsoft)
- Venue: ICLR 2024 (arXiv v4, 29 Oct 2024). Link: https://arxiv.org/abs/2310.01801
- Code: https://github.com/machilusZ/FastGen

## Problem and core idea
The KV cache grows linearly with sequence length and dominates decoding memory. Offloading it is limited by PCIe bandwidth. Attention heads behave very differently (some look only at special tokens, some local context, some punctuation, some frequently attended tokens, some everything), so one eviction rule for all heads is suboptimal. FastGen profiles each head on the encoded prompt and gives each head its own eviction policy. No training or fine-tuning.

## Method
Four base policies plus full cache:
- **Special**: keep only special tokens (`<s>`, `[INST]`, ...; usually fewer than 5 per sentence).
- **Punctuation**: keep punctuation (".", ":", "?").
- **Locality**: keep recent tokens; budget ratio r_l of input length.
- **Frequency (heavy hitter)**: keep tokens with the largest cumulative attention; budget ratio r_f of current length.

Greedy nested set of hybrids (union of kept tokens):
C = {special, special+punct, special+punct+freq, special+punct+freq+local, full}.

Selection per head, after prompt encoding, with A = softmax(Q K^T):

    C* = argmin_{C in set} CacheMemoryCost(C)   s.t.  |A - softmax(Q K_C^T)| <= 1 - T

T is the target recovery ratio (0.91-0.98), the single knob for the memory/quality trade-off; r_l = r_f = 0.3. The norm |.| is not specified. The policy is then fixed for the whole generation; new KV pairs are managed by it (Algorithms 1-2). Core assumption: a head's attention structure is stable during decoding, so one profiling pass suffices.

## Attention analysis (Llama-1 65B, GSM8k samples)
- Profiling at T = 0.95 on layers 1, 10, ..., 80: first and last layers have many heads needing the full cache; in middle layers most heads are covered by special tokens alone (Fig. 3; visually well over half).
- Head patterns over decoding steps 1, 10, 20, 30 are "relatively stable" (Fig. 4). The plots do show drift: in some heads (e.g. L33H3, L23H3) special-token mass falls to about 0.7 by step 30 and "others" rises to about 0.3 (read from figure).

## Experimental setup
- Models: Llama-1 7B/13B/30B/65B, base and self fine-tuned on LIMA + OpenAssistant. Llama-2 excluded because it uses grouped-query attention (GQA).
- Base-model tasks: GSM8k (F1), HumanEval (Pass@1), NQ (F1), TQA (F1; the cited dataset is Kembhavi et al. textbook QA).
- Fine-tuned models: AlpacaEval (805 prompts). GPT-4 compares FastGen output with the same model's full-cache output; a lossless method should score about 50% win rate.
- Baselines: full cache; Local, Frequency, and Frequency+Local applied uniformly to all heads (the last described as identical to H2O and Scissorhands).
- Sampling: nucleus, temperature 0.6, p = 0.9. Hardware: 8x A100 80GB; latency tests on V100.

## Results
### Memory and win rate (Table 1; batch 16, length 512, fp16, fine-tuned models, AlpacaEval)

| Model | Full KV | T | FastGen KV | Pruned | Win rate |
|---|---|---|---|---|---|
| 7B | 4.3 GB | .91 / .95 / .98 | 1.9 / 2.6 / 3.6 | 56.6 / 39.8 / 16.9% | 30.8 / 37.7 / 47.4% |
| 13B | 6.7 GB | .91 / .95 / .98 | 3.1 / 4.1 / 5.5 | 53.4 / 39.0 / 18.3% | 32.0 / 39.9 / 48.7% |
| 30B | 13.1 GB | .93 / .95 / .98 | 5.7 / 6.7 / 9.5 | 56.7 / 48.8 / 27.4% | 37.0 / 42.5 / 47.5% |
| 65B | 21.5 GB | .93 / .95 / .98 | 9.4 / 11.8 / 13.8 | 56.3 / 44.9 / 36.0% | 40.9 / 44.2 / 49.8% |

(The paper prints "Gb".) Larger models compress better at equal quality. The authors, treating win rate > 45% as little-to-no regression, claim about 40% reduction for 65B, 30% for 30B, 20% for 13B and 7B.

- Versus uniform policies (Fig. 2, read from plots): Local-only and Frequency-only stay at roughly 3-15% win rate; Frequency+Local roughly 29-37% even at large budgets; FastGen is mostly above all of them (13B at the smallest budgets is an exception, slightly below Frequency+Local). Text: for 30B, FastGen with 50% pruned beats all uniform methods with 15% pruned.
- Base models (Fig. 5, curves only, no table): FastGen is mostly at or above Frequency+Local; the gap is largest on NQ and TQA for 30B/65B. On GSM8k and HumanEval, especially 7B-30B, quality falls clearly at budgets near 40% (e.g. GSM8k 7B from about 10.7 F1 to about 6), and HumanEval curves are noisy and cross.

### End-to-end latency, Llama-1 7B, V100 (Table 2, seconds)

| batch, [prompt, gen] | HF Accelerate | DeepSpeed | FastGen |
|---|---|---|---|
| 1, [32,512] | 13.35 | 11.58 | 11.21 |
| 1, [32,2048] | 57.37 | 47.12 | 44.6 |
| 1, [32,8192] | 299 | 201.23 | 179.43 |
| 1, [32,16384] | 799.14 | 435.74 | 359.83 |
| 2, [512,32] | 1.12 | 0.79 | 0.73 |
| 2, [512,512] | 19.16 | 10.45 | 9.71 |
| 2, [4096,4096] | 167.64 | 91.04 | 76.93 |
| 8, [512,512] | 23.44 | 12.93 | 10.57 |
| 8, [4096,4096] | OOM | 127.94 | 82.16 |
| 16, [512,512] | OOM | OOM | OOM |

Speed-up is 16-55% over HF but only 3.2-18.25% over DeepSpeed (35.78% at batch 8, 4096), and grows with length and batch. FastGen is a custom DeepSpeed kernel with KV pruning.

### Overhead (Table 3, 65B)
Profiling takes 0.11 s: 0.35% of total generation time at 128 tokens, 0.07% at 1024. The cumulative-attention counters for the Frequency policy cost 1/128 = 0.78% of the KV cache by the authors' estimate.

## Ablations (65B, AlpacaEval, T = 0.98)
Full policy set: 36.04% pruned, 49.75% win rate.

| Removed policy | Pruned | Win rate |
|---|---|---|
| Special | 31.16% | 47.64% |
| Punctuation | 34.23% | 49.56% |
| Local | 30.18% | 49.06% |
| Frequency | 21.26% | 46.08% |

Frequency and special matter most; punctuation adds little. Order: special, punct, freq, local gives 36.04% / 49.75%; special, freq, local, punct gives 36.40% / 47.64%. Sensitivity (Fig. 6): r_l, r_f in 0.1-0.4 keep win rate above 45%, but pruned ratio moves by several points (roughly 28-36%), peaking near 0.3.

## Limitations stated by the authors
Very few. GQA integration is left to future work; so is combination with quantization and distillation. The sparsity kernel is unpolished. The method assumes per-head stability within a sequence.

## Limitations I noticed (mine, not the authors')
- Stability is shown for only 30 decoding steps, a few heads, one model and GSM8k-style input, while speed tests run to 16k tokens with no quality measurement at that length. Quality experiments are short; memory is reported at length 512.
- No re-profiling, fallback or drift detection. Evicted tokens cannot return, so long context, needle retrieval, multi-turn or topic shifts are risky and untested.
- Profiling compares attention maps, not output logits; low attention error does not guarantee the same output (V norms are ignored).
- Latency table does not say which T or compression ratio was used, and reports no quality for that configuration. It is 7B only, where near-lossless pruning was just 16.9%.
- Table 3 looks internally inconsistent: 0.10 s/token cannot give 30.98 s for 128 tokens or 157.43 s for 1024.
- Text says 45% win rate gives 44.9% pruning on 65B, but Table 1 shows 44.2% win rate there. The text on order ablation claims the chosen order has the highest pruned ratio, but Table 5 shows the alternative slightly higher (36.40 vs 36.04).
- Win rate comes from a single GPT-4 judge against stochastic samples (T = 0.6); no confidence intervals, seeds, tie handling or answer-order control reported. Full-vs-full is not measured as a noise floor.
- Baselines use one global budget for all heads; no per-head adaptive H2O-style budget, so the gain from "adaptivity" and from "including special tokens" is not separated (uniform baselines apparently lack the special-token guarantee).
- Overhead omits storage and gather cost of per-head token index sets (ragged KV across heads and batch).
- Only Llama-1 with multi-head attention; no GQA/MQA, where heads share KV and per-head policies no longer map directly. Full-cache F1 values are low (e.g. GSM8k 7B about 11), so the absolute regime is weak.

## Open questions and hooks
- **GQA/MQA**: choose one policy per KV group (union or worst head); how much of the gain survives?
- **Quantization**: per-head bits instead of or in addition to eviction: tokens kept by "special" at high precision, the rest at 2-4 bits. The same profiling could assign bits.
- **Online re-profiling**: cheap drift signal (rising mass on the kept-set boundary, entropy) to re-profile or restore evicted tokens from CPU.
- **Offline/cross-request profiles**: is the per-head policy mostly a property of the head, not the prompt? The paper does not measure agreement across prompts. If high, a static table removes profiling and enables pre-allocated, batched kernels.
- **Prefix/semantic caching**: shared prefixes are profiled for one query, but a later query may need evicted tokens; study eviction that is safe for reuse.
- **Speculative decoding**: run the draft with an aggressively pruned cache and verify with the full or less pruned one; lossless with exact verification.
- **Reasoning budgets**: long chain-of-thought is exactly where one-shot profiling on the prompt may fail; measure recovery against generated length.
- **Cascades/routing**: T is a per-request cost knob; pick it by predicted difficulty (GSM8k/code degrade sooner than QA).
- **Metric**: replace attention-map recovery with output-KL or a value-norm-weighted criterion, with a budgeted global allocation across heads instead of one threshold T.
