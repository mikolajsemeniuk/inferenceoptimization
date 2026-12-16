# CacheGen: KV Cache Compression and Streaming for Fast Large Language Model Serving

- **Authors:** Yuhan Liu, Hanchen Li, Yihua Cheng, Siddhant Ray, Yuyang Huang, Qizheng Zhang, Kuntai Du, Jiayi Yao, Shan Lu, Ganesh Ananthanarayanan, Michael Maire, Henry Hoffmann, Ari Holtzman, Junchen Jiang (University of Chicago, Microsoft, Stanford)
- **Venue / year:** ACM SIGCOMM 2024 (arXiv v6, July 2024)
- **Link:** https://arxiv.org/abs/2310.07240 ; code: https://github.com/UChi-JCL/CacheGen

## Problem and core idea
Long contexts make prefill, and so time-to-first-token (TTFT), slow. Reusing a cached KV cache skips prefill, but the cache often is not on the local GPU (memory limits, offloading to storage, requests landing on other machines). It must then cross a network, typically single-digit Gbps between cloud servers, and it is large: an ~80,000-token annual report gives a 19 GB cache with Llama-34B. Fetching can be as slow as, or slower than, recomputing.

Core idea: the cache in transit need not keep tensor shape. It can be encoded into compact bitstreams like video, using its statistics, and streamed with a bandwidth-adaptive compression level, with text plus recomputation as a fallback. No model change and no knowledge of the future query is needed.

## Method

### Three empirical observations (Llama-7B/13B, 100 LongChat contexts of 9.2K-9.6K tokens)
1. **Token-wise locality:** within one layer and channel, nearby tokens have similar K/V values. Deltas between consecutive tokens have 2.4-2.9x lower variance than raw values.
2. **Layer-wise loss sensitivity:** rounding the shallow layers hurts accuracy much more than rounding deep layers.
3. **Grouping:** grouping values by channel or layer lowers entropy much more than grouping by token position.

### Encoder
- Split the context into groups of 10 tokens. The first is the **anchor**; the other nine are stored as deltas from the anchor (not from the previous token), which allows parallel encoding and decoding.
- **Layer-wise quantization** of deltas: layers in three equal groups, quantization bins 0.5, 1 and 1.5 (early to late) at the default level. Vector-wise quantization as in LLM.int8(). Anchors stay at 8-bit.
- **Arithmetic coding** with a separate symbol distribution per (layer, channel), separately for anchors and deltas. Section 5.2 says these are profiled offline once per LLM and reused; section 6 says frequencies are counted "for the corresponding context". The two statements differ.
- Custom CUDA arithmetic coder; each CUDA thread handles one token's KV.

### Streaming adapter
- Offline: prefill the whole context, split K/V by tokens into chunks (default **1.5K tokens**, chosen empirically), and encode each chunk at several levels. Chunks decode independently.
- Online, per chunk (Algorithm 1): estimate throughput from the previous chunk; remaining = SLO - elapsed. If recomputing from text fits in the remaining time, send text (lossless). Otherwise take the least lossy level with size(remaining chunks, level) / throughput <= remaining, and send it. Recomputed chunks use the previously decoded KV as their prefix.
- The first chunk uses prior bandwidth knowledge, else a medium level (140 MB per chunk for Llama-7B).
- Decoding of chunk i-1 is pipelined with transmission of chunk i.
- Concurrent requests arriving within T seconds are batched (up to B), KV caches padded; expected delay is scaled by the number of requests holding that chunk.

Implementation: ~2K lines of Python, ~1K lines of CUDA, PyTorch 2.0; HuggingFace interfaces `calculate_kv` and `generate_with_kv`; `store_kv`/`get_kv`; LangChain integration.

## Experimental setup
- **Models:** long-context (up to 32K) fine-tunes of Mistral-7B, Llama-34B (labelled 33B in figures) and Llama-70B.
- **Data (662 contexts, 1.4K-16K tokens):** LongChat (200; median 9.4K), TriviaQA (200; 9.3K), NarrativeQA (200; 14K), WikiText (62; 5.9K).
- **Metrics:** accuracy (LongChat "first topic" string match), F1 (TriviaQA, NarrativeQA), perplexity (WikiText); compressed KV size; TTFT (loading plus prefill of the new question).
- **Baselines:** uniform KV quantization (3/4/8-bit); text context recomputed with vLLM/xFormers; H2O (idealized: given the query tensors offline) and LLMLingua; in the appendix a smaller model (Llama-3B), Scissorhands* (idealized) and gisting.
- **Hardware:** NVIDIA A40 server, 4 GPUs, 384 GB RAM, 2x Xeon Gold 6130. Headline TTFT at 3 Gbps.

## Results
**Table 1 (Mistral-7B, LongChat): KV size MB / accuracy**

| Method | MB | Acc. |
|---|---|---|
| 8-bit quantization | 622 | 1.00 |
| CacheGen | 176 | 0.98 |
| H2O | 282 | 0.97 |
| CacheGen on H2O | 71 | 0.97 |
| LLMLingua | 492 | 0.94 |
| CacheGen on LLMLingua | 183 | 0.94 |

- KV size **3.5-4.3x** smaller than quantization at similar quality; degradation at most 2% accuracy, <0.1% F1, <0.1 perplexity.
- TTFT at 3 Gbps: **3.1-4.7x** lower than text recomputation; **3.2-3.7x** lower than default quantization; **1.67-1.81x** lower than near-lossless 8-bit quantization.
- On top of compression methods: 3.5-4x smaller than quantized H2O caches, 3.3-4.2x smaller than quantized LLMLingua caches.
- **Bandwidth sweep** (16K context, Mistral-7B, 0.4-400 Gbps): CacheGen beats baselines in almost all conditions; the absolute gain over quantization shrinks above 20 Gbps.
- **Context length** (0.1K-15K, 3 Gbps): below 1K tokens CacheGen automatically falls back to text.
- **Concurrency** (9.6K context): the advantage holds and grows in absolute terms up to ~10 requests (read from figure).
- **Adaptation** (bandwidth sampled per chunk from 0.1-10 Gbps, 20 traces per point, LongChat): at SLO 0.5 s, 60% lower violation rate than quantization at equal quality; at SLO 1 s, violations drop from **81% to 8%**.
- **Overheads:** encoding ~200 ms offline. From Fig. 14 (approximate, by eye): TTFT ~2 s text, ~1.8 s quantization, ~0.6 s CacheGen on Mistral-7B; decoding is a small slice. Storing all CacheGen levels costs about the same as the single quantized version.
- **User study:** 270 MTurk ratings on 3 LongChat histories; CacheGen rated higher than other pipelines, which had longer TTFT.
- **Storage cost (appendix):** an 8.5K-token context on Llama-13B takes ~5 GB for all versions, $0.05/month on AWS, versus at least $0.00085 per recomputation; the authors say it pays off above 150 reuses per month.

## Ablations and negative results
- Fig. 15 adds in turn: uniform quantization with default AC, per-(channel, layer) AC, delta encoding, layer-wise quantization. By eye, the per-group AC gives the largest step, delta encoding a further gain, and layer-wise quantization a smaller one.
- Per-(channel, layer) distributions shrink bitstreams by up to 53% versus one global distribution.
- Low bit-width uniform quantization collapses: in Fig. 8/9 the smallest point drops to roughly 0.35-0.6 LongChat accuracy; in the Fig. 17 example quantization at a similar size answers wrongly.
- Without adaptation, CacheGen still misses SLOs often when bandwidth drops.
- Under very low bandwidth most chunks go at low levels and quality suffers (authors' admission).

## Limitations

**Stated by the authors:** gains over text may be small with very strong GPUs and low bandwidth; no very large models (e.g. OPT-175B); little evaluation of free-form generation; extremely high bandwidths not fully modelled; not all applications reuse contexts (e.g. volatile search results); evidence for reuse is anecdotal, with few industry datasets; storage choice, caching policy and cache lookup are out of scope. Appendices are not peer-reviewed.

**Noticed by me (not from the authors):**
- Quality tasks are coarse. LongChat accuracy is a single "first topic" substring match, and no multi-hop, math, code or long-generation tests exist. Divergence from the uncompressed output (KL, token agreement) is not reported.
- The main competitor is uniform quantization; stronger KV quantizers (KIVI, KVQuant, GEAR) are cited but not compared.
- Old hardware (A40) favours compression over recomputation; no prefix caching with partial local hits or CPU-DRAM tier is compared.
- The text/recompute cost and the gains depend on an engine and 3 Gbps link; concurrency beyond ~10 requests is not tested.
- The observations are derived on Llama-7B/13B and LongChat, which overlaps the evaluation data. No MQA/GQA-specific or reasoning-model analysis (fewer KV heads could change compressibility).
- Throughput estimate is just the previous chunk's; no predictor or robustness analysis. The first-chunk default is fixed.
- The algorithm checks only whether recomputing the current chunk (as I read "time_recompute") fits, which may spend budget needed later.
- Appendix arithmetic: $0.05 / $0.00085 is about 59 reuses, not the quoted 150; the difference is not explained.
- Encoding/decoding throughput in GB/s and GPU contention with inference are not clearly reported.

## Open questions and hooks
- **Semantic / RAG caching:** which cached chunks deserve which level, or storage at all? A joint admission/eviction policy over (text only, KV at level l) using reuse frequency, recompute cost and quality loss is untouched.
- **Query-aware levels:** choose per-chunk compression at fetch time from embedding similarity to the query (relevant chunks high fidelity, others coarse or dropped). This combines H2O/LLMLingua-style selection with CacheGen without retraining.
- **Progressive (SVC-like) streaming:** named as future work. Send a coarse cache first, start decoding, refine later.
- **Speculative decoding:** draft with a coarse or partial cache while refinement layers arrive, then verify with the fine cache; or fetch only the draft model's cache.
- **Verification/fallback:** use output entropy or logprob confidence to detect compression damage and refetch at a higher level (a quality cascade).
- **Reasoning budgets:** compression changes quality; does a reasoning model spend more thinking tokens to compensate, cancelling the TTFT gain? Can budget and level be chosen jointly under one latency SLO?
- **Routing:** route a request to the replica holding the cache versus fetching compressed versus recomputing, using a cost model that includes quality.
- **Quantization:** apply delta plus entropy coding after 2-4 bit KV quantizers (authors say complementary, shown only for simple quantized caches); learn per-layer or per-head bins from sensitivity instead of three fixed thirds.
- **Error accounting:** how do errors from lossy chunks propagate to recomputed text chunks that condition on them, and over multi-turn reuse when a decoded cache is extended and re-encoded?
