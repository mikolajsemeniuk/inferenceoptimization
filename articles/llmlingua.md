# LLMLingua: Compressing Prompts for Accelerated Inference of Large Language Models

- **Authors:** Huiqiang Jiang, Qianhui Wu, Chin-Yew Lin, Yuqing Yang, Lili Qiu (Microsoft)
- **Year / venue:** 2023. The arXiv v2 (6 Dec 2023) that was read states no venue; it is generally cited as EMNLP 2023 (not from the PDF).
- **Link:** https://arxiv.org/abs/2310.05736 (code: https://aka.ms/LLMLingua)

## Problem and core idea

Long prompts (CoT, in-context demonstrations, documents, dialog) cost money and latency. Model-side acceleration is impossible when the LLM is only reachable by API. LLMLingua shortens the prompt using a **small local LM**, with no gradients or internals from the target LLM. Low-perplexity tokens add little information and can be dropped. It improves on Selective-Context (Li, 2023), which ignores dependencies between the kept and removed tokens and the mismatch between the small and target models.

The goal is formalized as min over (x̃, τ) of KL(P(x̃_G | x̃), P(x_G | x)), where x = (instruction, demonstrations, question), τ = L̃/L is the compression rate and 1/τ the compression ratio. The method is a heuristic; this KL is never measured.

## Method

**1. Budget controller (coarse).** Instructions and questions are compressed lightly (τ_ins = 0.85, τ_que = 0.9) and demonstrations absorb the rest:

τ_dems = (τL − (τ_ins·L_ins + τ_que·L_que)) / L_dems

The small LM computes the perplexity of each demonstration. Demonstrations are taken in **descending** perplexity order until the next one would exceed k·τ_dems·L_dems tokens (granularity k = 2). Unused budget goes back to instruction and question: Δτ = (k·τ_dems·L_dems − L̃_D) / (L_ins + L_que).

**2. Iterative token-level compression (fine).** The remaining prompt is split into segments of 100 tokens. Each segment's token probabilities are computed **conditioned on the already compressed preceding segments** (with KV cache). A per-segment threshold γ_j is derived from the segment's perplexity distribution and its target rate (τ_ins+Δτ, τ_dems or τ_que+Δτ). Tokens with perplexity above γ_j are kept.

**3. Distribution alignment.** The small LM is instruction-tuned on (instruction, LLM output) pairs (Alpaca data) so that its perplexities better match the target LLM.

## Experimental setup

- **Target LLMs:** GPT-3.5-Turbo-0301 and Claude-v1.3, greedy, temperature 0.
- **Small LMs:** Alpaca-7B (main) and GPT2-small fine-tuned on Alpaca (8 epochs, lr 1e-4, about 150 min).
- **Datasets:** GSM8K (1,300 test problems; original prompt is a complex multi-step CoT prompt), BBH (23 subsets, 6,500 problems, 3-shot CoT), ShareGPT (575 dialogs; all but the last turn is the prompt), Arxiv-March23 (500 papers; first five sections, each truncated to 10,000 characters).
- **Baselines:** GPT-4 asked to compress (best of 10 instructions), random selection, sentence selection, Selective-Context (same Alpaca-7B).
- **Metrics:** Exact Match (EM) for GSM8K/BBH. For ShareGPT/Arxiv, BLEU, ROUGE and BERTScore F1 **against GPT-3.5 outputs on the uncompressed prompt**.
- **Hardware:** Tesla V100 32GB.

## Results

### Reasoning (GPT-3.5-Turbo). Each cell is EM / tokens / ratio

| Method | GSM8K | BBH |
|---|---|---|
| Full-shot (original) | 78.85 / 2366 | 70.07 / 774 |
| 1-shot | 77.10 / 422 / 6x | 69.60 / 284 / 3x |
| **Ours, 1-shot budget** | 79.08 / 446 / 5x | 70.11 / 288 / 3x |
| Selective-Context, 1-shot budget | 53.98 / 452 / 5x | 54.27 / 276 / 3x |
| GPT-4 generation, 1-shot budget | 71.87 / 496 / 5x | 27.13 / 260 / 3x |
| **Ours, half-shot** | 77.41 / 171 / 14x | 61.60 / 171 / 5x |
| Sentence selection, half-shot | 72.33 / 230 / 10x | 39.56 / 175 / 4x |
| Selective-Context, half-shot | 52.99 / 218 / 11x | 54.02 / 155 / 5x |
| **Ours, quarter-shot** | 77.33 / 117 / 20x | 56.85 / 110 / 7x |
| Sentence selection, quarter-shot | 66.67 / 195 / 12x | 46.00 / 109 / 7x |
| Selective-Context, quarter-shot | 44.20 / 157 / 15x | 47.37 / 108 / 7x |
| Zero-shot (incl. instruction for this comparison) | 48.75 / 11 / 215x | 32.32 / 16 / 48x |
| Simple prompt (8-shot, 3-step CoT) | 74.9 / 691 / 3x | not reported |

- The headline "20x with little loss" is **GSM8K only**: −1.52 EM. At 14x the loss is −1.44.
- BBH degrades much more: −8.47 at 5x and −13.2 at 7x, attributed mainly to hard tasks such as tracking_shuffled_objects_seven_objects.
- At 25x-30x on GSM8K all methods, including this one, drop substantially (Figure 3, no table).

### Conversation and summarization. Format: BLEU / ROUGE-L / BERTScore F1 / tokens

| Setting | Sentence selection | Selective-Context | Ours |
|---|---|---|---|
| ShareGPT, 2x | 28.59 / 37.94 / 88.64 / 388 (1.5x) | 25.42 / 36.99 / 88.92 / 307 (1.9x) | 27.36 / 38.55 / 89.52 / 304 (1.9x) |
| ShareGPT, 3x | 18.94 / 26.75 / 85.63 / 255 (2.3x) | 15.79 / 28.89 / 87.12 / 180 (3.3x) | 19.55 / 30.98 / 87.70 / 177 (3.3x) |
| Arxiv, 350 tok | 22.77 / 33.63 / 88.21 / 379 (4x) | 21.41 / 36.73 / 89.60 / 356 (4x) | 23.15 / 42.74 / 90.33 / 345 (4x) |
| Arxiv, 175 tok | 12.41 / 26.72 / 87.09 / 229 (7x) | 12.23 / 29.47 / 88.16 / 185 (8x) | 13.45 / 34.94 / 89.03 / 176 (9x) |

### Other target and small models (GSM8K)

- **Claude-v1.3:** 83.51 EM at 439 tokens (5x), 82.61 at 171 tokens (14x), simple prompt 81.8 at 691 tokens. The text swaps the two gains; per the table they are +1.7 at 5x and +0.8 at 14x.
- **GPT2-Alpaca as compressor:** 77.02 (5x), 76.42 (14x), 76.27 (128 tokens, 18x). That is 2.06, 0.99 and 1.06 points below Alpaca-7B.

### Cost and latency

- Compute model: c = (L + kL/τ + L/τ)·c_small + (L/τ)·c_LLM, where "τ" here is evidently used as the compression ratio (notation clashes with the definition above). Assuming c_small ≈ c_LLM/25 (7B vs 175B), ratio 5 gives c ≈ 0.264·L·c_LLM, nearly 4x savings.
- GSM8K latency in seconds (Table 6):

| Ratio | 1x | 2x | 5x | 10x |
|---|---|---|---|---|
| End-to-end | 8.6 (no LLMLingua) | 4.9 (1.7x) | 2.3 (3.3x) | 1.3 (5.7x) |
| LLMLingua overhead | – | 0.8 | 0.3 | 0.2 |

- GPT-3.5 API cost in dollars, original to compressed: GSM8K 5.2 to 0.5, BBH 12.8 to 4.8, ShareGPT 0.7 to 0.3, Arxiv 1.3 to 0.2.
- Generated output length tends to shrink as the compression ratio grows (Figure 2), by varying amounts across datasets.

## Ablations and negative results

GSM8K, 1-shot budget (Table 3):

| Variant | EM | Tokens |
|---|---|---|
| Full method | 79.08 | 439 |
| Without iterative compression | 72.93 | 453 |
| Without budget controller | 73.62 | 486 |
| Without dynamic compression ratio | 77.26 | 457 |
| Random selection in budget controller | 72.78 | 477 |
| Without distribution alignment (raw LLaMA-7B) | 78.62 | 452 |
| Stop-word removal instead | 76.27 | 1882 (1.3x) |

- Alignment contributes very little (0.46 by the table; the text says 0.56).
- GPT-4 is a poor compressor, especially on BBH (about 27 EM at every budget, below zero-shot 32.32). The authors cite uncontrollable length and content, and cost.
- **Recoverability:** GPT-4 can reconstruct the compressed, human-unreadable prompts; GPT-3.5 struggles to. With Alpaca-7B at 17x the full 9-step CoT is recovered; with GPT2-Alpaca at 19x only 7 steps, with errors. In the BBH counting example (7x) the recovered text **hallucinates a different question** with the same answer format.
- **Qualitative failure:** in the ShareGPT spectrum-table example (2x), the output from the compressed prompt has badly corrupted and missing numeric values.

## Limitations

**Stated by the authors**
- Notable degradation at very high ratios (25x-30x on GSM8K). The achievable ratio depends on prompt length, task type and number of sentences.
- Tokenizer differences between small and target LLM may cause prompt token length to be underestimated.

**Noticed by the summarizer (not claimed by the paper)**
- ShareGPT/Arxiv measure similarity to the full-prompt output, not correctness. Absolute BLEU is low (13-27), so "little loss" is not established there. Sentence selection also has higher BLEU at ShareGPT 2x.
- No significance tests, variance or repeated runs. Gains over full-shot (+0.23 GSM8K, +0.04 BBH) look like noise.
- No Claude full-prompt baseline and no Claude results beyond GSM8K. The models are old (2023).
- Table 6 is internally inconsistent: 3.3x and 5.7x match 8.6/(end-to-end + overhead), while 1.7x matches 8.6/4.9. It is unclear which model served the V100 latency test. The 1/25 cost ratio ignores batching, serving efficiency and input/output price differences.
- Input compression is evaluated without provider prefix caching. Query-dependent compression changes the prefix and likely destroys cache hits, which may cancel the savings.
- Compression is not explicitly conditioned on the question when selecting demonstrations or tokens (ordering is by perplexity alone).
- Exact numbers and code are fragile (see the table example). No evaluation on code, JSON, tool schemas or agent traces.
- The text claims a 51.55-point gain over zero-shot on GSM8K, but the tables give 77.33 − 48.75 = 28.58. The Table 3 token count (439) also differs from Table 2 (446) for the same setting.
- The conclusion's suggestion that this compresses the KV cache is not tested.

## Open questions and hooks (summarizer's ideas)

- **Prompt caching:** compare compression with cached prefixes. Make compression cache-stable (static part compressed once, deterministic, append-only segments) and find the break-even number of reuses. The segment-wise left-to-right conditioning already preserves earlier compressed segments when text is appended, if thresholds are per-segment.
- **Semantic caching:** use compressed prompts as cache keys or stored context; measure whether compression raises false hits.
- **Speculative decoding:** n-gram or suffix drafting relies on copying spans from the prompt, which compression destroys. Measure the acceptance-rate loss and the net latency trade-off.
- **Cascades/routing:** the compressor's perplexity statistics are free features for routing. Alternatively, retry with the full prompt when a compressed-prompt answer has low confidence, and adapt the ratio per query (BBH shows large task dependence).
- **Reasoning budgets:** output length falls as compression rises. For reasoning models, test whether compression lowers or raises thinking tokens at fixed accuracy.
- **Quantization / KV cache:** run a quantized tiny compressor, or apply perplexity-based selection to KV eviction inside a self-hosted model.
- **Benchmarking:** report accuracy per dollar and per second including compressor overhead, against a shorter hand-written prompt (the "1-shot" baseline already gets 77.10 vs 79.08 at about the same token count).
