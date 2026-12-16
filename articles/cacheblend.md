# CacheBlend: Fast Large Language Model Serving for RAG with Cached Knowledge Fusion

- **Authors:** Jiayi Yao, Hanchen Li, Yuhan Liu, Siddhant Ray, Yihua Cheng, Qizheng Zhang, Kuntai Du, Shan Lu, Junchen Jiang (UChicago, CUHK Shenzhen, Stanford, Microsoft Research)
- **Venue / year:** EuroSys 2025 (arXiv 2405.16444v3, April 2025)
- **Link:** https://arxiv.org/abs/2405.16444 (code: https://github.com/LMCache/LMCache)

## Problem and core idea

RAG prompts contain several retrieved chunks that recur across requests. Prefill dominates time to first token (TTFT): about 3 s for Llama-34B and 6 s for Llama-70B on a 4K-token input on one A40.

- **Prefix caching** (vLLM, SGLang) is lossless but only reuses the leading chunk.
- **Full KV reuse** (PromptCache) concatenates independently precomputed chunk KV caches with position correction. It is fast but never computes cross-attention between chunks, so quality drops. Example: asked to compare Messi's and Ronaldo's World Cup goals from two chunks, the model rambles.

CacheBlend reuses all chunk KVs and **selectively recomputes, layer by layer, the KV of a small fraction of tokens** (typically under 15% is enough), so that cross-attention is partly restored. It pipelines this with loading the next layer's KV from RAM or SSD, which can hide the recompute cost.

## Method

**Goal.** Make the forward attention matrix A_i^new (context tokens to last tokens) close to A_i^full of full recompute on each layer i.

- KV deviation of token j: Δkv(KV_i, KV_i^full)[j] = |KV_i[j] − KV_i^full[j]|.
- Attention deviation: Δattn(A_i, A_i^full) = L2 norm of the difference.

**Position correction.** With RoPE, a precomputed K vector is moved to its new position by one rotation-matrix multiplication (negligible cost). Appendix A shows that the RoPE query-key score depends only on the relative distance.

**Selective recompute, per layer:** (1) mask the layer input down to the selected tokens; (2) compute Q, K, V only for them; (3) expand K and V with the cached entries of unselected tokens, so selected tokens attend to all tokens; (4) produce the next layer's input. Compute cost is proportional to the fraction: r% of tokens means r% of full prefill.

**Choosing HKVD (high-KV-deviation) tokens.** Three observations:
- Recomputing the highest-deviation tokens gives the biggest drop in attention deviation (Fig. 6, Musique).
- Only about 10–15% of tokens have much higher deviation than the rest (Fig. 7), explained by attention sparsity.
- Per-token deviation has a high Spearman rank correlation between neighbouring layers (Fig. 8), attributed to embeddings changing slowly across layers.

True full-recompute values are unknown, so CacheBlend uses **gradual filtering**: choose r1% (slightly above r) on the first layer (the implementation section says by the deviation between freshly computed and loaded KV); on each following layer recompute only those and keep the top r2% (slightly below r1) for the next, and so on. The text alternates between "KV deviation" and "token-wise attention deviation" as the selection score. The exact schedule r1, r2, ... is not given.

**System (about 3K lines of Python on vLLM, PyTorch 2.0).**
- Loading controller: T_recompute(r) = r × Prefill(LLM, L), with Prefill profiled offline; T_load = PerTokenKVSize × L / device throughput. It picks r so that T_recompute matches T_load, then takes max(r, r*) with r* = 15% as the quality floor.
- Alternatively, with r fixed (15%), it picks the cheapest storage device that adds no delay.
- Interfaces: `fetch_kv(text, layer_id)`, `prefill_layer(input_dict, KV)`, `synchronize()`. Two threads overlap recompute of layer i with loading of layer i+1.
- KV store: chunks are hashed as in vLLM block hashing; LRU eviction; a single storage tier; new chunk KVs are written back in the background. Hash tables take 16 MB per million chunks.
- Pipelining example, 4K context: Llama-7B recomputes 15% in 3 ms per layer while NVMe loads a layer in 16 ms (fully hidden). Llama-70B needs 7 ms against 4 ms of load (not hidden).

## Experimental setup

- **Models:** Mistral-7B, Yi-34B, Llama-70B; Yi-34B and Llama-70B are 8-bit quantized.
- **Hardware:** RunPod, 2× NVIDIA A40, 128 GB RAM, 1 TB NVMe (measured 4.8 GB/s). Llama-70B uses 2 GPUs, the others 1.
- **Datasets:** 2WikiMQA (200 cases), Musique (150), SAMSum (200), MultiNews (60). 512-token chunks (SAMSum: original 200–400). Top-6 chunks by L2 distance of SentenceTransformers embeddings. QA prompts add "Answer within 5 words."
- **Throughput workload ("extended" Musique and 2WikiMQA):** 1500 original queries each, plus 3 GPT-4-generated similar queries per original (6000 queries), chunks in random order; the first 1K queries are excluded as warm-up.
- **Baselines:** full KV recompute; SGLang-style prefix caching (RAM and SSD, idealized with zero load delay); full KV reuse (PromptCache approach); LangChain MapReduce and MapRerank.
- **Metrics:** TTFT, request rate; F1 (QA), Rouge-L (summarization).

## Results

**Headline:** TTFT 2.2–3.3× lower than full recompute; throughput 2.8–5× higher at the same TTFT (abstract: versus full recompute; elsewhere "up to 5×" versus recompute and 3.3× versus prefix caching). Quality within 0.02 of full recompute and prefix caching (the takeaway bullet says 0.01–0.03). Gain over full KV reuse: stated as 0.1–0.2 F1 and 0.03–0.25 Rouge-L in the intro, 0.15–0.35 in Section 7.

**Fig. 12, approximate values I read from the chart** (quality / TTFT in s; CB = CacheBlend):

| Model, dataset | Full recompute | CB | Full KV reuse |
|---|---|---|---|
| Mistral-7B, 2WikiMQA | 0.27 / 0.60 | 0.26 / 0.21 | 0.09 / 0.12 |
| Yi-34B, Musique | 0.36 / 2.2 | 0.34 / 0.6 | 0.17 / 0.2 |
| Llama-70B, 2WikiMQA | 0.33 / 3.0 | 0.33 / 0.85 | 0.19 / 0.3 |
| Llama-70B, SAMSum | 0.40 / 3.1 | 0.40 / 1.4 | 0.17 / 0.8 |
| Yi-34B, MultiNews | 0.17 / 2.1 | 0.17 / 0.8 | 0.11 / 0.35 |

So CB's TTFT is often roughly 1.5–3× that of full KV reuse in these plots, although the intro says they are "almost the same".

**Versus RAG methods (Fig. 13, Yi-34B):** TTFT 2–5× lower than MapReduce with higher quality. MapRerank is somewhat faster but much worse (chart: F1 about 0.05 vs 0.32–0.34 on QA).

**Load (Fig. 14, chart readings):** on 2WikiMQA extended, TTFT blows up near about 1 req/s for full recompute, about 1.5–2 for prefix caching and about 4 for CB (Mistral-7B); for Yi-34B, about 0.25 for full recompute, 0.4–0.5 for prefix caching, and CB still under 2 s at 1.0. Prefix caching also has to store several versions of a chunk (one per preceding prefix), so it misses more at fixed capacity (argued, not measured).

## Ablations and sensitivity

- **Recompute ratio (Fig. 16, Yi-34B):** 5–18% recompute. The text claims at most 0.002 quality loss versus full recompute, giving 4.1–6.6× TTFT reduction versus recompute and 3.4–6.1× versus prefix caching. The plot shows about 0.28–0.32 (2WikiMQA) and 0.33–0.36 (SAMSum) across ratios, against about 0.33 and 0.38 for full recompute. The 0.002 figure can hold at most for the best ratio, if at all.
- **Chunk count (3 to about 11) and length (300–900 tokens)** (Fig. 15, 2WikiMQA, Mistral-7B, loss at most 0.015 F1): the compute reduction ratio stays similar.
- **Batch size 2–10** (Fig. 15c): at 10, about 8 s for full prefill vs about 1.7 s.
- **Storage (Fig. 17, Yi-34B, 2WikiMQA):** RAM: CB about 0.6 s vs 2.2 s. "Slower disk (4 Gbps)": CB about 1.45 s, full reuse 1.3 s, recompute 2.2 s. The advantage shrinks a lot because loading dominates.
- **Retrieval depth (Fig. 2):** F1 rises with more chunks, then lost-in-the-middle hurts; the full-reuse gap widens with more chunks.
- **Negative points:** full KV reuse fails badly on these multi-hop and summarization tasks (acceptable only when cross-chunk attention is low, e.g. prompt templates). MapReduce and MapRerank are inferior. No ablation of the selection policy.

## Limitations

**Stated by the authors:** transformer-only (not Mamba or Griffin); more models, datasets and quantization settings untested; not integrated with newer engines (DistServe, Sarathi-style); KV sharing across nodes not studied.

**My observations (not from the authors):**
- No ablation against random-token, attention-based or first-layer-only selection, or different r1/r2 schedules, so gradual filtering is not shown to be necessary.
- r* = 15% is a single empirical constant taken from the evaluation data; no per-query or held-out tuning and no quality guarantee.
- Quality is only F1 and Rouge-L with low absolute values (about 0.2–0.4), small test sets (60–200), no confidence intervals, no agreement with full-recompute outputs, no human or LLM judge. Differences of 0.02 may be noise or may hide many changed answers.
- Only TTFT is optimized; decode latency and end-to-end time are not reported for the quality runs.
- Extended workload uses GPT-4 paraphrase queries, which favours high chunk reuse; hit rates are not reported, nor is behaviour for uncached chunks under varying miss rates.
- Old models and hardware (A40, 8-bit); FlashAttention, chunked prefill, FP8 and KV quantization are not evaluated. Faster GPUs or longer contexts change the load/compute balance.
- KV storage footprint and write-back overhead are not quantified; "memory overhead negligible" is asserted.
- Chunk boundaries must be known and stable; sliding-window attention, long-range reasoning beyond 6 chunks and order sensitivity are not studied.
- The intro says three datasets, the abstract four; baseline and quality-gap numbers differ between sections.

## Open questions and hooks (my suggestions)

- **Cheaper or learned selection:** predict HKVD tokens from embeddings, query-chunk similarity or cached per-chunk statistics, with no first-layer pass; or select only some layers.
- **Adaptive ratio / cascade:** choose r per request from a confidence signal (cross-chunk similarity, output entropy), from 0% (full reuse) through r% to full recompute. Route by task: templates and independent chunks need none; multi-hop needs more.
- **Query-aware fusion:** recompute tokens relevant to the question, not just those with high deviation.
- **Quality contract:** bound or calibrate the rate at which outputs differ from full prefill (e.g. conformal risk control) in place of a fixed 15%.
- **KV quantization / compression:** does the approximation from fusion add to 2–4-bit KV error, and can recompute repair both? Smaller KV also shortens loading, which changes the optimal r.
- **Semantic caching:** reuse KV for paraphrased or edited chunks and recompute only changed or affected tokens.
- **Speculative decoding:** draft from the full-reuse cache while CacheBlend fuses in the background; or verify on a progressively repaired cache.
- **Reasoning models:** with long chains of thought, TTFT gains matter less, but does reasoning compensate for missing cross-attention, making 0% recompute sufficient? Or does a longer budget amplify errors?
- **Pair caching:** memoize recomputed KV for frequently co-occurring chunk pairs.
- **Eviction and tiering:** value chunks by recompute cost and by how much fusion they need.
