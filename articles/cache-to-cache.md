# Cache-to-Cache: Direct Semantic Communication Between Large Language Models

- Authors: Tianyu Fu, Zihan Min, Hanling Zhang, Jichao Yan, Guohao Dai, Wanli Ouyang, Yu Wang (Tsinghua, Infinigence AI, CUHK, SJTU, SLAI, Shanghai AI Lab)
- Venue: ICLR 2026 (arXiv v2, 2 Mar 2026)
- Link: https://arxiv.org/abs/2510.03215 ; code: https://github.com/thu-nics/C2C

## Problem and core idea

Multi-LLM systems exchange text. The authors argue this compresses rich internal states into strings, is ambiguous, and costs token-by-token decoding. Cache-to-Cache (C2C) instead projects the KV cache of a "Sharer" LLM into the space of a "Receiver" LLM and fuses it there with a small trained network. No intermediate text is generated. Both LLMs stay frozen.

## Motivating oracle experiments

- **Cache enrichment** (MMLU-Redux): prefill exemplars E plus question X, then keep only the question slice, C*(X) = C[|E| : |E|+|X|](E ⊕ X). Accuracy: direct 58.42%, few-shot 63.39%, oracle (question-length cache) 62.34%. So exemplars improve how X is encoded, not only by adding tokens to attend to.
- **Per layer:** enriching a single layer beat the 58.42% baseline only at layer 4 (58.52%) and layer 16 (58.45%); the other 26 of 28 layers were worse (down to 54.24%). Enriching the best layers (e.g. top-5) is slightly better than enriching all; enriching the worst lowers accuracy.
- **Convertibility:** a 3-layer MLP trained with MSE maps Qwen3-4B's last-layer K/V to Qwen3-0.6B's. In t-SNE (300 samples) the mapped cache falls inside the target's space, covering only a subset of it.

## Method

- Fused cache, per layer n: C^F_n = C_n(X) + F_n(C_n(X), C^S_G(n)(X)); G maps receiver layers to sharer layers. Decoding predicts P(y_{i+1} | C^F(X) ⊕ C(Y[0:i])). Only the context (prefill) cache is fused.
- **Fuser:** (1) concatenate both caches, projection layer plus feature-fusion layer; (2) input-aware head modulation that reweights the result; (3) a learnable per-layer gate (Gumbel-sigmoid, temperature annealed 1.0 to 0.001, binary at inference). Residual connection to the Receiver cache.
- **C2C-C (complex variant):** first projects the Sharer cache to the Receiver's dimension with a 3-layer MLP.
- **Layer alignment:** terminal (last with last, going backwards); reported slightly better than depth-normalized alignment.
- **Token alignment:** chat-template sections are aligned by padding. Each receiver message token is decoded to a string and re-encoded with the sharer tokenizer; for one-to-many, take the longest-string token. Longest vs first-token choice gives identical alignments in more than 80% of sequences.
- **Training:** next-token loss on the Receiver's response given the fused cache; only the fuser is trained. LR 1e-4, linear schedule, 10% warmup, weight decay 0.01, grad norm 1, seed 42.

## Experimental setup

- Models: Qwen2.5 (incl. Math, Coder), Qwen3, Llama3.2, Gemma3, 0.6B to 14B, base and instruct. Default Receiver: Qwen3-0.6B.
- Training data: 500k OpenHermes-2.5 samples, 1 epoch, max 2048 tokens, batch 256, 1,929 steps (main results). Scaling/combination studies: MMLU auxiliary train, 15k samples, 116 steps. LongBench: 1,896 samples, 118 steps (3/4 train, 1/4 eval).
- Benchmarks: OpenBookQA, MMLU-Redux, ARC-Challenge, C-Eval (zero-shot, greedy, max 64 new tokens, non-CoT), LongBench.
- Baselines: each model alone; T2T (Sharer writes a "one clear sentence" of background knowledge, told not to answer, max 256 tokens; Receiver then answers); query-level routing (matrix-factorization router, top half of queries by difficulty to the stronger model).
- Hardware and metrics: one NVIDIA A100, batch size 1; accuracy and average inference time.

## Main results

Receiver Qwen3-0.6B; accuracy % (time s).

| Sharer | Task | Receiver | Sharer | Routing | T2T | C2C |
|---|---|---|---|---|---|---|
| Qwen2.5-0.5B | MMLU-R | 35.53 | 38.42 | 35.58 | 41.03 (1.52) | 42.92 (0.40) |
| | OpenBook | 39.20 | 45.60 | 40.80 | 44.00 (0.81) | 52.60 (0.30) |
| | ARC-C | 41.04 | 42.09 | 40.70 | 49.48 (1.00) | 54.52 (0.36) |
| | C-Eval | 32.04 | 40.21 | 34.61 | 35.88 (1.51) | 41.77 (0.34) |
| Llama3.2-1B | MMLU-R | 35.53 | 32.30 | 33.38 | 43.32 (0.75) | 44.42 (0.50) |
| | OpenBook | 39.20 | 32.60 | 36.40 | 41.20 (0.70) | 47.80 (0.43) |
| | ARC-C | 41.04 | 33.57 | 37.22 | 50.00 (0.70) | 53.39 (0.47) |
| | C-Eval | 32.04 | 31.31 | 31.92 | 35.27 (0.71) | 40.77 (0.49) |
| Qwen3-4B-Base | MMLU-R | 35.53 | 1.03 | 16.39 | 43.87 (7.54) | 43.95 (0.45) |
| | OpenBook | 39.20 | 2.20 | 22.20 | 46.40 (5.08) | 53.20 (0.34) |
| | ARC-C | 41.04 | 1.48 | 19.65 | 53.91 (6.56) | 55.39 (0.40) |
| | C-Eval | 32.04 | 5.65 | 15.10 | 38.92 (3.59) | 42.79 (0.39) |

- Average gain over Receiver: +11.00, +9.64, +11.88 points (by Sharer). Over T2T: +5.36, +4.15, +3.06. Speedup over T2T: 3.46×, 1.51×, 14.41× (abstract says "average 2.5×").
- Receiver-only takes 0.25-0.29 s, so C2C is slower than the single model.
- Time breakdown (MMLU-R, Qwen2.5-0.5B sharer): C2C 445 ms (sharer prefill 20 ms + fusion 90 ms; receiver prefill 27, decode 308 for 12 tokens). T2T 1596 ms (sharer decodes 80 tokens in 1312 ms). Receiver alone 308 ms.

**Other pairs (MMLU-R, Receiver / Sharer / T2T / C2C):**

| Receiver + Sharer | R | S | T2T | C2C |
|---|---|---|---|---|
| Qwen3-0.6B + Gemma3-1B | 35.53 | 31.75 | 41.35 | 45.90 |
| Qwen3-0.6B + Qwen2.5-Math-1.5B | 35.53 | 39.86 | 43.71 | 46.13 |
| Qwen3-0.6B + Qwen2.5-Coder-0.5B | 35.53 | 25.09 | 39.74 | 46.89 |
| Qwen2.5-0.5B + Qwen3-0.6B (swap) | 38.42 | 35.53 | 32.12 | 43.47 |
| Qwen3-0.6B + Qwen2.5-0.5B | 35.53 | 38.42 | 41.03 | 46.50 |

**Long context, LongBench (Receiver / Sharer / T2T / C2C):**

| Sharer | 0-4k | 4-8k | 8k+ |
|---|---|---|---|
| Qwen2.5-0.5B | 30.52/24.94/33.46/37.31 | 26.03/23.18/29.70/34.01 | 25.99/16.44/25.64/30.72 |
| Qwen3-4B | 30.52/50.48/38.52/41.46 | 26.03/48.28/35.79/37.57 | 25.99/44.36/33.79/34.23 |

With the 4B Sharer, C2C averages 37.97 vs 47.90 for the Sharer alone (51.01% of the performance gap recovered).

**C2C-C (Qwen3-4B sharer, response capped at 8 tokens)**, C-Eval / ARC-C / MMLU-R / OpenBook: 4B alone 68.09/87.48/71.38/79.40; T2T 36.96/52.00/42.95/46.40; C2C 44.40/60.17/45.92/55.20; C2C-C 60.63/80.96/62.78/70.40. C2C-C recovers 76-86% of the gap vs 29-41% for C2C, with times of 0.15-0.26 s.

Model-size scaling (figure only): C2C gains generally grow faster with Sharer size than T2T gains; gains are smaller for larger Receivers.

## Ablations, analyses, negative results

- **Source of gain** (OpenBook/ARC-C/MMLU/C-Eval): fine-tuning the Receiver alone (596M trainable) 45.80/47.65/36.81/35.81; C2C with an identical Sharer (529M) 50.60/52.52/42.17/40.34; C2C with Qwen2.5-0.5B (478M) 52.60/54.52/42.92/41.77. Most of the gain over the baseline appears even with a self-copy; heterogeneity adds about 0.75-2 points.
- **Fuser components** (average): projection only, replacing the Receiver cache, 20.70; plus residual fusion 44.88; plus gate 47.95. On MMLU the gate hurts (43.36 to 42.92).
- **Gates:** with general training, more than 98.21% of gates stay open (some layers have mean key weights below 0.1). With MMLU training only 52.67% open, with weights mostly above 0.4.
- **Partial fusion:** replacing a growing share of the context cache first lowers accuracy and only above 50% raises it steadily (attributed to training only on fully fused caches). Later tokens matter more than earlier ones.
- **Effective rank:** K 388 to 395, V 532 to 560 (Sharer 539/689).
- **Overlap:** among questions the Sharer gets right, C2C-C gets 72.11% (4B sharer) and 50.97% (Math-1.5B sharer). Some questions the Receiver got right become wrong after C2C.
- **Training cost:** about 5.6-6.8 h wall-clock, 45-54 GPU-hours. At 300 steps (under 9 GPU-hours) MMLU-R is 44.30/44.37/44.11, equal to or above the final 42.92/44.42/43.95. At 50 steps the Llama pair drops to 28.66, below baseline.
- **Multi-sharer** (MMLU): Receiver 35.53; from 4B-Base 60.71; from Math-1.5B 46.13; both, with separately trained fusers and no extra training, 64.60.
- **Shared latent space** (O(N) instead of O(N²) fusers), Receivers Qwen3-0.6B / Qwen2.5-0.5B: none 34.78/38.44; Coder-0.5B 46.07/42.44; 4B-Base 51.23/59.17; both 51.08/59.81.
- **Agentic case (GSM8K):** single 41.17; T2T two-agent 61.18; C2C 62.55; T-C2C (interpreter writes text, then C2C over question plus text) 78.01.

## Limitations

**Stated by the authors:** a much weaker Sharer can inject noise into a stronger Receiver (shared with T2T); scaling to many models with O(N) training cost is open.

**Noticed by me (not stated as limitations in the paper):**
- Receivers are tiny (0.5-0.6B), and tasks are mostly multiple choice. No open generation at scale, no large Receiver.
- The fuser is very large (478M parameters), comparable to the Receiver itself. A fair comparison would be a single model, or LoRA/distillation, with the same total budget. Training data for "Single" fine-tuning versus capacity is only partly controlled.
- The T2T baseline is weak: one background sentence, explicitly forbidden to answer. No "Sharer solves, Receiver verifies" or debate variant. Latency is not matched to accuracy (e.g. just running the 4B model costs 0.24 s in the C2C-C table and scores far higher).
- Memory for loading both models plus fuser, and throughput under batching, are not reported.
- Only the prefill cache is fused; the Sharer never sees the generated tokens. Multi-turn and incremental fusion cost are untested.
- Several numbers do not line up: the text says +8.59 average over T2T on five pairs, but the table rows give about +6.2; 4B-Base to 0.6B is 60.71 MMLU in the multi-sharer table versus 43.95 in the main table; the abstract's 2.5× speedup does not follow obviously from the three per-Sharer factors.
- No variance over seeds or significance tests; LongBench fusers are trained on LongBench itself.
- The privacy claim (no explicit text) is not evaluated.

## Open questions and hooks

- **Routing / cascades:** fuse a large model's cache only for hard queries; learn a per-query gate with a cost term (current gates are per layer). Escalation could reuse the small model's work instead of restarting.
- **Speculative decoding and token-level routing:** the authors propose this as future work. C2C could raise draft acceptance by giving the drafter the target's context understanding.
- **Semantic caching:** store a strong model's KV for frequent prompts or documents offline and fuse it online into a small model, removing the Sharer's runtime cost. Untested here.
- **KV compression / quantization:** how much of the Sharer cache is needed (subset of layers or tokens, low precision) given that about half the gates can close and later tokens matter more?
- **Reasoning budgets:** can a cache produced by a long reasoning run transfer the benefit without the Receiver generating the reasoning tokens?
- **Self-C2C:** an identical Sharer already gives large gains; this links to latent or looped computation as an alternative to chain-of-thought.
- **Selective enrichment:** only 2 of 28 layers helped individually in the oracle, yet C2C trained on general data opens nearly all gates. Better layer and token selection is open.
- **Hallucinated transfer:** detect when the Sharer's cache would mislead (e.g. confidence or divergence between fused and unfused logits) and fall back.
