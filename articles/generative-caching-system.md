# A Generative Caching System for Large Language Models

- **Authors:** Arun Iyengar, Ashish Kundu, Ramana Kompella, Sai Nandan Mamidi (Cisco Research)
- **Year / venue:** 2025, arXiv preprint (cs.DB), 2503.17603v1, 22 March 2025
- **Link:** https://arxiv.org/abs/2503.17603

## Problem and core idea

LLM requests are slow (a few seconds to well over a minute) and often cost money. Exact-key caching rarely hits on natural-language queries, and ordinary semantic caching returns one cached answer chosen by a rigid threshold. The system, **GenerativeCache**, adds two things:

1. **Generative caching:** several cached responses are combined to answer a query never seen before. Example: cached "What is an application-level DoS attack?" and "What are the most effective defences against DoS attacks?" together answer a compound query asking both.
2. **Adaptive similarity threshold** `t_s`, varying with content type, cost, latency, connectivity, user preference and feedback.

It is wrapped in a client for multiple LLMs (ChatGPT, Gemini, Llama 2).

## Method

### Basic hit rule
Embed queries; with similarity function S (cosine, Euclidean, dot product and so on), a hit occurs if `S(v1, v2) > t_s`. The most similar cached query's answer is returned.

### Generative caching rule
Two thresholds, with `t_single < t_s` and `t_combined > t_s`. For a new query Q:

```
X = { cached x_i : S(x_i, Q) > t_single }
if sum over x_i in X of S(x_i, Q) > t_combined: hit
else: miss
```

On a hit, the system returns the combination of the cached answers or a summary of them. The synthesized answer can itself be cached. Two modes: **primary** (the default algorithm on a miss) and **secondary** (only after regular lookup misses). The wording distinguishing the two modes is unclear in the paper.

The paper gives no values for `t_s`, `t_single` or `t_combined`, no similarity function actually used, no limit on the size of X, and no description of how combination or summarization is done (which model, what prompt, what cost).

### Threshold adaptation (qualitative rules)
- Higher `t_s` for code (needs precise matching), lower for natural-language text.
- Lower `t_s` when the request would be expensive or slow, when connectivity is poor, or when the LLM is unresponsive. Higher `t_s` for cheap models. Price example (13 May 2024): gpt-4-32k output $120 per million tokens against $1.50 for gpt-3.5-turbo-0125 (80x); input 120x.
- Cost can be estimated from the model, query size and the token limit.

### Feedback control
A cache hit is "high quality" if the user approves it, or if the user rejects it but the fresh LLM answer is not perceived as better. A "low quality" hit is one where the LLM answer is better. `quality_rate = high quality hits / total hits`, with target `t4`:

- quality_rate below t4 by more than a margin: increase `t_s`;
- above t4 by more than a margin: **decrease** `t_s` (the prose says this; the printed pseudocode says "increase" in both branches, an evident error).

The authors argue `t4` need not be very high because cache lookups are cheap.

### Cost targeting
With preferred average cost per request c1 and uncached average cost c2 > c1, tune `t_s` so the hit rate approaches `(c2 - c1) / c2`. Other cost levers: model choice and token limits.

### Architecture
- **Hierarchy:** per-client L1 and shared L2 caches. An L2 cache serves a group of clients, and L2 caches share content with each other. The paper states that `t_s(1)`, the L1 threshold, is also used at L2 and peer caches. Misses populate L1 or L2. Inclusion is optional. Several caches can contribute pieces to one generative answer, with fan-out limited to control overhead.
- **Privacy:** users can mark a response as not to be cached at L1, L2 or both.
- **Modes:** interactive (user tunes thresholds in a GUI) and automatic (proxy or CDN style, self-adjusting).
- Multiple responses per query may be cached (different LLMs, parameters or explicit re-requests).
- **Storage:** Redis Stack preferred (vectors and data in one store). Milvus is also supported, but its VARCHAR limit of 65,535 characters can force a second database. There is also an in-memory single-process option with disk backup, and Faiss is mentioned as an alternative.
- Parallel multi-LLM calls use asyncio, or multiprocessing where the API blocks. The authors say speedup is close to linear for ChatGPT and Gemini.

## Experimental setup

- **Dataset:** SQuAD (over 130,000 question-answer pairs).
- **Hardware:** Intel Core i7-12800H (printed as "24 GHz"), Ubuntu 22.04.3 LTS, no GPU, no parallelism.
- **Embedding models:** facebook/contriever-msmarco (main), intfloat/e5-large-v2 (both local); OpenAI text-embedding-ada-002, 3-small, 3-large (remote).
- **Baseline:** GPTCache.
- **Metrics:** only time (add, lookup, embedding) and throughput.

## Results (exact numbers)

**Operation latency** with contriever (Figure 6):

| Operation | Average time |
|---|---|
| Query embedding | 22 ms |
| Add, 1,000 pairs | 0.19 ms |
| Add, 130,000 pairs | 0.88 ms |
| Lookup, 1,000 cached | 0.3 ms |
| Lookup, 130,000 cached | 0.3 ms |

- Add time grows with cache size (Figure 4, about 0.2 to 0.9 ms). Lookup time shows no growth up to 130,000 entries (Figure 5, noisy, about 0.21 to 0.33 ms).
- **Embedding time** (Figure 7): contriever 22 ms; e5-large-v2 69 ms; ada-002 164 ms; 3-small 196 ms; 3-large 322 ms. The OpenAI figures include remote calls.
- **Throughput:** the text states about 45 requests/s and, in the GPTCache comparison, 5 lookups/s with 0.2 s average response, concluding that GenerativeCache is about 9 times faster. The sentences naming which system does which appear garbled: the 45/s sentence says "GPTcache". Given the 22 ms embedding time and the 9x claim, 45/s is evidently GenerativeCache and 5/s GPTCache (this reading is mine).

**No results are reported on hit rate, answer quality, cost savings, the generative caching mechanism, or threshold adaptation.**

## Ablations and negative results

- No ablations. The only comparisons are embedding-model latency and cache size.
- Observation: the newer 3-small model has higher latency than ada-002 although it is cheaper and stronger.
- Practical remarks: MTEB rankings do not tell the whole story and some listed models do not work as claimed. GPTCache's default SQLite storage is criticized as a poor fit. Milvus is weak for storing non-vector data.

## Related work figures quoted by the paper

Portkey claims 99% accuracy at about 20% hit rate, and 18-60% hit rates for RAG. MeanCache reports 31% of a user's queries are similar to a previous one by the same user. Search-engine caching hit rates approach 50% (earlier studies: 29-43%).

## Limitations

**Stated by the authors:** semantic similarity is inaccurate even with the best models; embedding computation dominates overhead; the in-memory version does not scale to many clients. They give essentially no other limitations.

**Noticed by me:**
- The central claim (synthesized answers are good) is never evaluated: no quality metric, no human study, no precision or false-hit rate.
- A sum of similarities is not a coverage measure. Several near-duplicates of one sub-question can exceed `t_combined` while another part of the query stays unanswered. No diversity, complementarity or redundancy test exists. With enough weak matches the sum passes any threshold.
- No handling of contradictory, stale or differently sourced answers (different models, token limits).
- The cost of summarization is ignored; if an LLM does it, part of the saving disappears.
- The hit-rate target formula assumes hits cost nothing and that `t_s` can reach any required hit rate, regardless of quality or workload.
- The feedback loop needs explicit user judgements and paired LLM answers, which automatic mode does not have. No convergence or stability analysis; one global `t_s`.
- The GPTCache comparison does not state embedding model, storage or configuration parity. The 9x figure may reflect these choices and not the design.
- SQuAD questions have no real repetition or temporal locality, so they suit only latency tests.
- The hierarchy, L2 cooperation and Redis or Milvus backends are described but not measured.

## Open questions and hooks (my suggestions)

- **Coverage-aware composition:** decompose the query into sub-questions and require each to be covered (NLI, set cover, submodular selection) in place of the similarity sum. A benchmark of compound queries with known parts would allow measuring false hits, which this paper does not do.
- **Cascades/routing:** let a small local model synthesize or verify from retrieved entries and escalate to a large model on low confidence. This is a three-way decision: reuse, compose, generate.
- **Reasoning budgets:** give cached partial answers to the model as context and reduce its thinking budget or max_tokens for the uncovered part only.
- **Speculative decoding:** use retrieved answers as draft text (retrieval-based or lookup drafting), so wrong cache content costs speed and not correctness.
- **KV cache:** reuse precomputed KV states of frequently combined cached answers when synthesizing.
- **Quantization:** quantized embedders or vectors, since the 22 ms embedding dwarfs the 0.3 ms lookup.
- **Adaptive thresholds with guarantees:** per-entry or per-category thresholds learned online with a bounded error rate, using implicit or sampled judge feedback instead of user ratings.
- **Cost-aware policy:** choose `t_s` from predicted price, latency and false-hit risk, and evaluate the whole cost-quality frontier.
