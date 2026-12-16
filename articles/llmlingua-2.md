# LLMLingua-2: Data Distillation for Efficient and Faithful Task-Agnostic Prompt Compression

- **Authors:** Zhuoshi Pan, Qianhui Wu, Huiqiang Jiang, Menglin Xia, Xufang Luo, Jue Zhang, Qingwei Lin, Victor Rühle, Yuqing Yang, Chin-Yew Lin, H. Vicky Zhao, Lili Qiu, Dongmei Zhang (Tsinghua University, Microsoft)
- **Year / version:** 2024, arXiv:2403.12968v2 (12 Aug 2024). The PDF read does not state a venue.
- **Link:** https://arxiv.org/abs/2403.12968 (code: https://aka.ms/LLMLingua-2)

## Problem and core idea

Earlier task-agnostic compressors (Selective-Context, LLMLingua) drop tokens by information entropy from a small causal LM. The authors argue that entropy is (i) not aligned with the compression objective and (ii) uses only left context. Their alternative: have GPT-4 compress texts by **deleting words only**, turn this into per-word keep/drop labels, and train a small bidirectional encoder as a token classifier. The output is extractive, so no new words can be introduced, and it works with black-box LLMs.

## Method

**Data distillation.** GPT-4-32k (temperature 0.3, top_p 1.0, max 4096 output tokens) compresses MeetingBank transcripts. The instruction says: only remove unimportant words; do not reorder or change words; no abbreviations, emojis or new symbols; compress as short as possible while keeping as much information as possible. No target ratio is given, because GPT-4 ignores ratios and information density varies by text.

**Chunking.** GPT-4 compresses long inputs far too aggressively, so each transcript is split into chunks of at most 512 tokens ending at a period, compressed independently.

**Annotation (Algorithm 1).** GPT-4 still disobeys (changes inflection, reorders, repeats ambiguous words). For each word of the compressed text, the algorithm searches the original around the previous match, alternating right and left up to 2s steps (window size s; its value is not given), with fuzzy matching after spaCy lemmatization, and marks the match as "preserve".

**Quality control.**
- Variation Rate: VR = (1/|S_comp|) Σ_{w∈S_comp} I(w ∉ S_ori). The top 5% are discarded.
- Matching rate MR = (1/|S_ori|) Σ_{w∈S_ori} I(l(w)=True); hitting rate HR = (1/|S_ori|) Σ_{w∈S_comp} I(w∈S_ori); Alignment Gap AG = HR − MR. The top 10% are discarded.

**Resulting dataset:** 5,169 examples, 41,746 chunks. Average sentences 232 → 132, tokens 3,635 → 1,415 (2.57x).

**Compressor.** Encoder f_θ plus a linear layer: h = f_θ(x), p(x_i) = softmax(W h_i + b), mean cross-entropy loss. Two variants: LLMLingua-2 (xlm-roberta-large, 355M parameters as reported, about 23 h training) and LLMLingua-2-small (multilingual BERT, 110M, about 16 h). 10 epochs, Adam, lr 1e-5, batch 10.

**Inference.** τ = compressed words / original words; keep the top Ñ = τN words by p(preserve), in original order. Subword probabilities are averaged per word. It can replace the perplexity-based token compressor inside LLMLingua's coarse-to-fine framework (keeping its budget controller) for ratios around 15x.

## Experimental setup

- **Target LLM:** GPT-3.5-Turbo-0613 (greedy, temperature 0) by default; also Mistral-7B-v0.1.
- **In-domain:** MeetingBank test set (862 transcripts). QA: GPT-4 generated 10 pairs per transcript, filtered to 3 (Exact Match). Summarization: GPT-4-32K summaries as ground truth (BLEU, ROUGE, BERTScore).
- **Out-of-domain:** LongBench, ZeroSCROLLS, GSM8K, BBH.
- **Baselines:** Selective-Context and LLMLingua (both on LLaMA-2-7B); task-aware SBERT, OpenAI embeddings, LongLLMLingua (numbers copied from the LongLLMLingua paper).
- **Hardware:** V100-32G for latency.

## Results

**MeetingBank, GPT-3.5-Turbo** (original: 3,003 tokens)

| Method | QA EM | BLEU | R1 | R2 | RL | BERTScore | Tokens | Ratio |
|---|---|---|---|---|---|---|---|---|
| Selective-Context | 66.28 | 10.83 | 39.21 | 18.73 | 27.67 | 84.48 | 1,222 | 2.5x |
| LLMLingua | 67.52 | 8.94 | 37.98 | 14.08 | 26.58 | 86.42 | 1,176 | 2.5x |
| L2-small | 85.82 | 17.41 | 48.33 | 23.07 | 34.36 | 88.77 | 984 | 3.0x |
| L2 | 86.92 | 17.37 | 48.64 | 22.96 | 34.24 | 88.27 | 970 | 3.1x |
| Original | 87.75 | 22.34 | 47.28 | 26.66 | 35.15 | 88.96 | 3,003 | 1x |

**Mistral-7B** (MeetingBank QA EM / summary R1): L2 76.22 / 30.18, L2-small 75.97 / 29.93, Selective-Context 58.13 / 26.84, LLMLingua 50.45 / 23.63, original 66.95 / 26.26. So compression **beats the full prompt** here. LongBench single-doc at 2,000 / 3,000 tokens: L2 26.8 / 27.3, original 24.5. On the subset with inputs under 8K tokens: MeetingBank QA L2 81.75 vs original 71.27; LongBench single-doc 35.0 / 36.3 vs 31.4. The gain therefore is not only context overflow.

**LongBench averages** (original 44.0, 10,295 tokens; zero-shot 23.5):

| Method | 2,000-token | 3,000-token |
|---|---|---|
| LongLLMLingua (question-aware) | 48.0 | 48.8 |
| L2 | 39.1 | 42.4 |
| L2-small | 38.2 | 41.9 |
| LLMLingua | 34.6 | 37.4 |
| OpenAI embeddings retrieval | 29.8 | 41.7 |
| Selective-Context | 24.8 | 32.0 |

Per task at 2,000 tokens, L2 vs original: SingleDoc 29.8/39.7, MultiDoc 33.1/38.7, Summ. 25.3/26.5, FewShot 66.4/67.0, Synthetic **21.3/37.8**, Code 58.9/54.2. ZeroSCROLLS: L2 33.4 (2k) and 33.5 (3k) vs original 34.7 and LongLLMLingua 32.5 / 32.8.

**GSM8K** (1-shot / half-shot constraint): L2 79.08 (5x) / 77.79 (14x); LLMLingua 79.08 / 77.41; full-shot 78.85 (2,366 tokens); zero-shot 48.75. **BBH**: L2 70.02 (3x) / 61.94 (5x); LLMLingua 70.11 / 61.60; full 70.07; zero-shot 32.32. Here L2 and LLMLingua are essentially tied.

**Latency (s, MeetingBank; 2x / 3x / 5x).** End to end without compression 14.9; with L2 9.4 (1.6x), 7.5 (2.1x), 5.2 (2.9x). Compressor alone: L2 0.5 / 0.4 / 0.4; LLMLingua 2.9 / 2.1 / 1.5; Selective-Context 15.9 / 15.6 / 15.5. Peak GPU memory: L2 2.1 GB, LLMLingua 16.6 GB, Selective-Context 26.5 GB.

## Ablations and extra experiments

- **Instruction and chunking** (LongBench single-doc QA; ratio / VR / F1): generic instructions 1-4 from LLMLingua give 123x/13.7/19.1, 27x/7.8/26.1, 78x/9.6/23.7, 49x/9.4/24.9; their instruction without chunking 21x/6.0/27.9; full method 2.6x/2.2/36.7.
- **More training data:** adding 50k TriviaQA-wiki examples moves LongBench average 39.1 → 39.5 (ZeroSCROLLS unchanged at 33.4). This small gain is a near-negative result.
- **GPT-4 itself as compressor** (MeetingBank QA): 84.86 at 2.5x, below L2's 86.92 at 3.1x. The student beats the teacher; the authors conjecture that it averages out teacher noise.
- **Chinese LongBench** (5x, English-only training): L2 38.1 vs LLMLingua 28.6 vs original 42.5.
- **With LongLLMLingua coarse stage** (NaturalQuestions, 20 documents, about 4x): average gain 25.3 over plain L2 (e.g. gold document 1st: 74.0 vs 48.6). Plain L2 is far below the original (75.7) there and below zero-shot (56.1) at most positions. The combination still trails LongLLMLingua.
- **Per-sample dynamic ratio** (one global probability threshold): LongBench single-doc 25.1 → 29.5 at 7x and 27.4 → 32.2 at 5x.
- **GPT-4 reconstruction** of compressed prompts looks close to the original (two qualitative examples only).
- **GPT-4 preference:** it favors keeping nouns, adjectives and numerals.

## Limitations

**Stated by the authors:** training data comes only from MeetingBank meeting transcripts, so generalization is a concern (argued away with four OOD benchmarks and the TriviaQA experiment). Being question-agnostic, it trails task-aware methods on LongBench.

**My observations (not from the authors):**
- MeetingBank comparisons are not at matched ratios (baselines 2.5x, L2 3.0-3.1x). This disfavors L2, but no full ratio table exists; the sweep (Fig. 15) uses only 100 samples.
- The ablation in Table 7 confounds quality with ratio (123x vs 2.6x), so it does not isolate instruction or chunking effects. There is no ablation of VR/AG filtering, the matching algorithm, or bidirectionality vs training signal (e.g. no causal model trained on the same labels).
- Gold QA pairs, summaries and training labels all come from GPT-4, a possible circularity.
- Words are scored as keep/drop independently; redundancy between duplicates, negation or coherence is not modelled. The reconstruction example turns "20 ... 28 counties" into "20 out of 28 counties", and compressed text drops "We're in. Over", so fidelity of meaning is not guaranteed even though words are.
- "Faithful" and "no essential information loss" are not measured directly; Synthetic (21.3 vs 37.8) and NaturalQuestions show large losses.
- The text says dynamic ratio gains 4.4 and 4.5; the table gives 4.4 and 4.8.
- No monetary cost, no confidence intervals, no modern target LLMs. Latency is one dataset, and interaction with provider prompt caching is not examined.

## Open questions and hooks

- **KV / prefix caching:** query-agnostic compression yields the same output for a reused document, so it should be cache-compatible, unlike question-aware methods. When does compressing beat caching the uncompressed prefix, in dollars and latency? Not measured here.
- **Semantic caching:** could the compressed form, or the set of high p(preserve) words, serve as a cache key or similarity feature?
- **Adaptive ratio / routing:** p(preserve) statistics might predict how compressible a prompt is, or when compression is unsafe (fall back to the full prompt, or route to a stronger model). The global-threshold result suggests headroom.
- **Reasoning budgets:** does input compression change output or thinking length of reasoning models? Could the same classifier compress chain-of-thought or agent history?
- **Speculative decoding and quantization:** effects of ungrammatical compressed input on draft acceptance are untested; how much can the compressor itself be quantized for CPU use?
- **Better distillation targets:** label words by downstream-answer sensitivity instead of GPT-4 imitation, or add a cheap query-conditioned head to close the gap to LongLLMLingua without losing caching.
