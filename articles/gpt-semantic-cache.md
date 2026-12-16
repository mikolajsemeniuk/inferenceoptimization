# GPT Semantic Cache: Reducing LLM Costs and Latency via Semantic Embedding Caching

- **Authors:** Sajal Regmi, Chetan Phakami Pun
- **Year / venue:** 2024, arXiv preprint 2411.05276 (v3, 9 Dec 2024, cs.LG); no peer-reviewed venue is stated
- **Link:** https://arxiv.org/abs/2411.05276
- **Length:** 9 pages, including references and a short appendix

## Problem and core idea

Applications such as customer-service chatbots receive many near-duplicate questions, and each one costs a separate LLM API call. The paper embeds each query, searches an in-memory store for a similar earlier query, and returns the stored response if cosine similarity passes a threshold. Otherwise it calls the LLM and caches the result. This is essentially the GPTCache design (Bang, 2023), which the paper cites. It is a system description with a small evaluation, not a new algorithm.

## Method

- **Embeddings:** the OpenAI API (e.g. text-embedding-ada-002, 1536 dimensions) or a local ONNX model via @xenova/transformers, pooled and normalized. The experiments use all-MiniLM-L6-v2 (384 dimensions).
- **Storage:** Redis holds embeddings and responses, partitioned by embedding size. Each entry has a TTL (no value is given).
- **Search:** an HNSW index (hnswlib-node), top-k by cosine similarity, claimed about O(log n) instead of O(n). The index starts small, is resized as needed and is "periodically rebalanced" (not specified). The value of k is not given.
- **Similarity:** cos(u, v) = u·v / (||u|| ||v||).
- **Decision rule:** return the cached response if similarity >= 0.8, a single fixed global threshold. Otherwise call the LLM and store query, embedding and response.

There is no reranker, verifier or other second stage at serving time, and no eviction policy beyond TTL.

## Experimental setup

- **Cache population:** 8,000 question-answer pairs in four categories: basic Python programming, network technical support, order and shipping questions, customer shopping QA.
- **Test set:** 2,000 additional generated queries, 500 per category. Misses are added to the cache during the test.
- **Validation of hits:** GPT-4o Mini receives the test query and the cached question and returns a binary verdict on whether they are semantically similar and whether the cached response is accurate. A "positive hit" is a hit judged valid.
- **Baseline:** only "traditional" handling with no cache.
- **Metrics:** cache hit rate, API calls, positive hit rate, average response time.
- **Not stated:** the LLM that produces responses, hardware, how the data and test paraphrases were generated, HNSW parameters.
- **Code and data (appendix):** github.com/sajalregmi/gpt-semantic-cache-test; npm package gpt-semantic-cache.

## Results

Table 1 of the paper (500 queries per category, threshold 0.8). The percentages are computed from the table counts.

| Category | Cache hits | Hit rate | Positive hits | Positive / hits |
|---|---|---|---|---|
| Python basics | 335 | 67.0% | 310 | 92.5% |
| Network support | 335 | 67.0% | 326 | 97.3% |
| Order and shipping | 344 | 68.8% | 331 | 96.2% |
| Shopping QA | 308 | 61.6% | 298 | 96.8% |

- API calls fall from 100% to 33%, 33%, 31.2% and 38.4% respectively.
- **Aggregate (computed by me):** 1,322 hits of 2,000 (66.1%); 1,265 positive (95.7% of hits); 57 hits judged wrong (2.85% of all queries).
- **Response time** (approximate, read by eye from the bars of Figure 3; no numbers are printed): about 0.85 vs 2.5 s (Python), 0.65 vs 2.3 s (network), 0.65 vs 2.05 s (shipping), 0.8 vs 1.95 s (shopping), with cache vs without.
- **Inconsistency in the paper:** the abstract, discussion and conclusion say positive hit rates are "exceeding 97%". Section 4.3 says 92.5% to 97.3%, which matches Table 1. Only one category exceeds 97%.

These numbers hold only for this generated dataset, MiniLM embeddings, threshold 0.8, and correctness as judged by GPT-4o Mini.

## Ablations and negative results

- **Threshold sweep:** the authors say they varied it from 0.6 to 0.9 in steps of 0.05 on a validation set. Below 0.8, hits rose but positive hit rate fell; above 0.8, hit rate dropped significantly. **No numbers, table or curve are reported**, and the validation set is not described.
- Shopping QA had the lowest hit rate (61.6%), which the authors attribute to more varied language and the fixed threshold.
- No ablation of embedding model, k, index type, TTL or cache size.

## Limitations stated by the authors

- A fixed 0.8 threshold may not generalize and may miss valid matches.
- HNSW maintenance overhead at millions of entries; latency and consistency problems under frequent updates.
- Domain-specific queries may need tailored embeddings.
- TTL is insufficient for rapidly changing data.
- No handling of context-dependent multi-turn conversations.
- Cache management overhead in constrained settings; distributed deployment would need more work.

## Limitations I noticed (my assessment, not the authors')

- The only baseline is no cache: no exact-match cache, no GPTCache, no other embedding model or threshold.
- The hit rate depends on how the test queries were generated relative to the 8,000 cached ones. This is undocumented and may be paraphrasing by construction, so it says little about real traffic.
- The judge is a single small LLM with no human check. Its own error rate is unknown, and "similar question" and "accurate answer" are merged into one verdict.
- Misses are never scored, so there is no false-negative rate, precision/recall or ROC.
- No confidence intervals or repeated runs; order effects of inserting misses during the test are not examined.
- Latency has no breakdown (embedding, search, LLM), no hit/miss split and no tail percentiles. The with-cache average of roughly 0.65-0.85 s mixes about a third slow misses with hits.
- No money cost is computed, despite the cost claims.
- 8,000 entries is far too small to test the scalability or O(log n) claims; memory use and search time are not measured.
- TTL, multi-turn, RAG and code-assistant uses are discussed but never evaluated. One proposed example ("reverse a string" matching "reverse text") shows how risky such matches can be for code.

## Open questions and possible hooks

These are my suggestions; the paper does not test any of them.

- **Per-category or per-entry thresholds with an error guarantee:** positive rates differ at one global threshold (92.5% vs 97.3%). Compare with vCache-style verified caching.
- **Cascade/routing:** send borderline similarities to a cheap verifier or small model, or use the cached answer as context. The threshold then becomes a three-way decision (reuse, verify, regenerate). The verifier's cost and error would need measuring against the saved calls.
- **Speculative decoding:** use a near-hit cached response as a draft for the target model, so reuse is checked token by token instead of trusted. The paper mentions speculative sampling only as complementary related work.
- **KV/prefix cache:** for near-hits or multi-turn and RAG settings, combine semantic lookup with prefix reuse; the cache key must include context.
- **Reasoning budgets:** a near-hit could signal that a query needs less reasoning effort.
- **Quantization:** quantized or smaller embeddings would trade index memory and search time against false-hit rate.
- **Evaluation methodology:** a benchmark that controls paraphrase hardness and includes adversarial near-duplicates (same wording, different answer), with judge error measured. This paper's gaps show the need.
