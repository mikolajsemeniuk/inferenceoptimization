# GPTCache: An Open-Source Semantic Cache for LLM Applications Enabling Faster Answers and Cost Savings

- **Authors:** Bang Fu, Di Feng (Zilliz Inc.)
- **Venue:** 3rd Workshop for NLP Open Source Software (NLP-OSS 2023), pp. 212-218, December 6, 2023
- **Link:** https://aclanthology.org/2023.nlposs-1.24.pdf
- **Code:** https://github.com/zilliztech/GPTCache
- **Type:** short system/tool paper (7 pages, no appendix). The evaluation is preliminary, as the authors say themselves.

## Problem and core idea

LLM API calls cost money (per token or per request), are slow (especially at peak load) and are rate-limited. Self-hosting also costs money. GPTCache is a **semantic cache** placed between the application and the LLM. A query is embedded, the most similar stored queries are found in a vector store, and if a similarity evaluator accepts one, its stored response is returned without calling the LLM. Unlike exact-match caches (Redis), it can hit on paraphrases.

## Method

The flow is the usual cache pattern: look up; on a miss, call the LLM, store the response, return it. There are no formulas or pseudocode in the paper. Six components:

1. **Adapter.** Turns LLM requests into the cache protocol and controls the workflow. Supports the OpenAI ChatGPT and LangChain interfaces.
2. **Pre-processor.** Builds the cache key: removes prompt boilerplate, compresses input, keeps only the last words of long texts or the last round of a multi-turn chat. The authors call it critical: if a large shared prompt stays in the key, there is a high probability that all requests hit the cache.
3. **Embedding generator.** Cloud (OpenAI, Hugging Face, Cohere) or local models.
4. **Cache manager.** Cache storage (request and response), vector storage (embeddings, e.g. Milvus), linked by a shared id; eviction by **LRU or FIFO**. Because frequent vector-store deletions degrade performance, asynchronous operations (index building, compaction etc.) run only when deletion thresholds are reached.
5. **Similarity evaluator.** Takes the Top-K candidates and decides whether one matches. The adopted choice is a fine-tuned ALBERT model. Other implemented options: vector distance, retrieval distance, Cohere rerank API, SBERT cross-encoder. LLaMa-7b is mentioned as a possible alternative.
6. **Post-processor.** Returns the most similar response, or adjusts randomness according to the request's temperature.

**Recommended use cases:** (a) domain-specific apps (law, biology, medicine, finance); (b) narrow applications such as company chatbots, chat-pdf, chat-paper (the "CVP" stack: ChatGPT + vector DB + prompt engineering); (c) large user groups with the same profile sharing one cache. A low hit rate makes the cache not worth building.

## Experimental setup

- **Embedding model:** paraphrase-albert-small-v2 (Sentence-BERT family), ONNX runtime.
- **Hardware:** local Mac, i7, 4 CPU, 32 GB memory.
- **LLM:** ChatGPT (used to create the data, to judge similarity, and as the latency reference).
- **Data:** information scraped from the web, then ChatGPT produces a "similar or exactly opposite" counterpart. Three pair types: similar (identical meaning), "opposite" (related but not identical meaning), unrelated.
- **Metrics:** cache hit, cache miss, positive hit (retrieved value confirmed similar), negative hit (found not similar), hit latency (pre-processing + search + similarity calculation + post-processing).
- **Judge:** ChatGPT rates the two questions from 0 to 1; positive if the score passes 0.7. Example prompt pair: "Which app lets you watch live football for free?" / "How can I watch a football live match on my phone?"
- **Similarity threshold of GPTCache:** 0.7, chosen as a balance between hit and positive ratios. The authors report that different similarity algorithms "had no impact on the results", so they used cosine similarity.
- **Baselines:** none (only a quoted average ChatGPT latency of 3 s).

## Results

**Experiment 1.** Cache the keys of all 30,000 positive pairs; query with the peers of 1,000 random samples.

| Hit | Miss | Positive hits | Negative hits | Hit latency |
|---|---|---|---|---|
| 876 | 124 | 837 | 39 | 0.20 s |

(Derived by me: hit rate 87.6%, precision among hits 95.5%, wrong answers 3.9% of all queries.)

**Experiment 2.** 1,160 queries, 50% positive and 50% unrelated negative.

| Hit | Miss | Positive hits | Negative hits | Hit latency |
|---|---|---|---|---|
| 570 | 590 | 549 | 21 | 0.17 s |

Hit ratio about 50% (derived: 49.1%; precision among hits 96.3%). The authors conclude that related and unrelated queries are separated.

**Experiment 3 (hard negatives).** All negative ("opposite") samples were also cached and then queried with their peers. **None hit the cache**, although some pairs had ChatGPT similarity above 0.9. The authors suggest the evaluator was fine-tuned on this dataset and correctly scored negative pairs low. No counts are given.

**Latency and cost claims.** In the introduction: a hit takes about 0.3 s against about 3 s for ChatGPT (1/10), with no tokens consumed; with other embedding and evaluation choices the total is still about 3-4 times faster. The abstract says 2-10 times faster on a hit, and that hit latency is unaffected by network fluctuations. The tables report 0.17-0.20 s.

## Negative results and open problems reported by the authors

- Even the best hit rates do not exceed 90% with current embedding models, so negative hits are noticeable and unacceptable in production.
- A stricter evaluator raises the share of correct hits but lowers the overall hit rate.
- Positive hit rates such as 99% are unlikely without losing hits.
- Vector distance, retrieval distance, Cohere rerank and SBERT cross-encoder **do not sufficiently separate positive from negative hits**. The authors are distilling large-model similarity judgments into a small dedicated model (no results given).
- Embeddings are optimized for search: semantically opposite but structurally similar texts are acceptable there and unacceptable in caching. Cache-specific embeddings are open.
- Long inputs and conversations (context limits grew from 2k to 100k tokens) make it hard to form a representative key. Summarizing them **makes the cache unstable**, and "its effectiveness is not optimistic". Special lookup methods may be needed.
- Open idea: replace the vector DB with a SQL database plus text normalization, mapping "tell me a joke" and "I want to get a joke" to the same string or number, then use exact or range lookup.

## Limitations

**Stated by the authors:** initial experiments only; larger and more diverse real-world datasets are needed; threshold tuning needs more work; plus the problems above.

**My observations (not from the paper):**
- The dataset is synthetic, not released in the paper, and barely described (no source, domain or negative-pair counts). There is no real query stream, repetition distribution or temporal order, so the hit rates say nothing about production hit rates.
- In Experiment 1 every query has a paraphrase in the cache, so 87.6% is recall under a best-case condition.
- Ground truth is an LLM judge on question pairs with an arbitrary 0.7 threshold, with no human validation. The quality of the returned *answer* is never measured.
- Threshold 0.7 appears to be chosen on the same data used for reporting; no sweep, curve or table is shown.
- Experiment 3 conflicts in spirit with the later statement that evaluators cannot separate positive from negative hits, and the offered explanation (fine-tuning on this dataset) suggests possible train/test leakage.
- "No impact" of the similarity algorithm is asserted without numbers.
- No comparison with exact-match caching or other semantic caches, and no ablation of any of the six components.
- No end-to-end latency including miss overhead (embed + search + evaluate + LLM), no break-even hit rate, no dollar savings, no throughput or scalability numbers despite claiming both.
- Eviction (LRU/FIFO) is never evaluated; nor are staleness, personalization, privacy, cache poisoning or temperature handling.
- Latency is inconsistent (0.3 s in the text, 0.17-0.20 s in the tables), and the 30,000-entry cache is small.

## Open questions and possible hooks (my suggestions)

- **Error-controlled thresholds:** replace the global 0.7 with per-query or per-cluster thresholds with a guaranteed error rate (conformal or online calibration).
- **Cost-aware break-even:** model when p(hit) x saved cost exceeds lookup overhead plus p(wrong hit) x error cost, and when to bypass the cache.
- **Cascades/routing:** instead of binary hit or miss, use three tiers: return cached; let a small model verify or adapt the cached answer; call the large model.
- **Speculative decoding:** use a near-miss cached response as a draft or reference (the paper cites Inference with Reference), so uncertain hits still save latency without returning stale text.
- **KV/prefix cache:** the pre-processor strips shared prompts from the semantic key; those same shared prefixes are what a KV prefix cache reuses. A joint two-level design is unexplored here.
- **Reasoning budgets:** let similarity to a solved query set the thinking budget, or inject the cached solution as a hint. Cached expensive reasoning changes the break-even.
- **Verifier distillation and quantization:** a small quantized cross-encoder trained on hard negatives, with held-out evaluation; measure its latency-precision trade-off.
- **Keys for long context:** compare truncation (last words, last turn), summarization and hierarchical or multi-vector keys.
- **Canonicalization cache:** a small model normalizes queries to a canonical string for exact lookup, compared against embedding search.
- **Eviction:** semantic-aware policies (cluster popularity, coverage, recomputation cost) against LRU/FIFO.
