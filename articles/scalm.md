# SCALM: Towards Semantic Caching for Automated Chat Services with Large Language Models

- **Authors:** Jiaxing Li, Chi Xu, Feng Wang, Isaac M. von Riedemann, Cong Zhang, Jiangchuan Liu (Simon Fraser University, University of Mississippi, Jiangxing Intelligence, University of Hong Kong)
- **Year / venue:** 2024, arXiv:2406.00025v1 [cs.CL], 24 May 2024. The PDF names no peer-reviewed venue.
- **Link:** https://arxiv.org/abs/2406.00025

## Problem and core idea

Chat services pay per processed token. Embedding-based response caches (GPTCache style: embed the query, approximate search, return the stored answer on a hit) use generic eviction policies (LRU, LFU). Earlier work on caching and multiplexing assumed ideal lookup, and the authors say caches had not been studied under real query workloads.

Core idea: cluster queries into **semantic patterns**, separately for each conversation round, rank the patterns by token saving, and use the rank to decide what to store and what to evict. They also propose **token saving ratio** as a metric beside hit ratio, because Q&A pairs differ widely in length.

## Data observations

- Datasets: LMSYS (300,000 conversations, 1.8 rounds on average) and MOSS (1 million conversations, 6.7 rounds on average). OpenAssistant was rejected (manually written pairs), as was ShareGPT (partly fragments without full context).
- 4.5% of MOSS queries and 7.5% of LMSYS queries can be answered with responses from similar queries.
- With 1,000 sampled conversations and a cache of 100 Q&A pairs, hit ratios are only **3.8% (MOSS)** and **6.4% (LMSYS)**. The authors say scale and cache size variations give consistent results.
- MOSS has categories: Brainstorming and Writing reach about 13% hit ratio, well above the all-query figure.
- Average query length is 69.5 tokens, answer 214.5 tokens.
- LMSYS Q&A pair token counts: [42, 1.1K] 70.9%; [1.1K, 2.19K] 22.3%; [2.19K, 3.27K] 4.9%; [3.27K, 4.23K] 0.7%; [4.23K, 5.42K] 0.1%; [5.42K, 6.49K] <0.1%.
- Similarity threshold: **cosine 0.90** with `text-embedding-3-small`, chosen by prompting GPT-4 on samples. The illustrative pairs are at 0.87 (different intent), 0.90 ("may require slightly different answers"), 0.93 and 0.96 (interchangeable).

## Method

**Clustering objective** (within-cluster sum of squares over rounds r and patterns i):
J = Σ_{r=1..R} Σ_{i=1..K} Σ_{x∈S(r,i)} ||x − μ(r,i)||², with μ(r,i) the mean of the embeddings in S(r,i).

**CO-HSC (comprehensive):** for each round r, embed that round's queries, cluster into K patterns, compute each pattern's token saving ratio, store metadata, rank in decreasing order. All clusters are kept. Stated complexity O(R·K log K).

**SE-HSC (selective):** round 1 is clustered into Tp patterns; in later rounds each surviving pattern of round r−1 is extended with ⌈Tp/r⌉ clusters (an N-ary tree). Patterns are pruned using a token saving threshold Ts and a proportion threshold Te; the loop stops when a round is empty. Stated complexity O(R·K). The recommended setting: a pattern must reach a 20% token saving ratio and more than 5% of the dataset weight to be extended.

**Clusterer:** DBSCAN is chosen; k-means was fastest but inaccurate (no numbers given). 20 initial clusters, following the LMSYS categorisation.

**Ranks:** high / mid / low = top 25% / 50% / 75% of patterns.

**Admission:** a new query is embedded and assigned to a pattern. During cold start low-rank patterns are stored; as the cache fills, only mid- and high-rank ones.

**Eviction** (LFU variant): initial priority 3 (high rank), 2 (mid), 1 (other). Hits raise the value. When full, evict the lowest value; on a tie, the older entry.

**Similarity preprocessing:** remove excessive stop words and use newer embedding models (ada-002, text-embedding-3-small).

**Metrics:** R_hit = N(H)/N(Q). R_ts = Σ_{q∈H} C(q) / Σ_{q∈Q} C(q), where C(q) counts tokens the LLM would process (query, response, and earlier conversation context).

## Experimental setup

- Prototype inside GPTCache, plus a query-level simulator. On a miss the answer is taken from the dataset record; no LLM is called.
- Embedding: text-embedding-3-small; threshold 0.90.
- Methods: CO-HSC-LFU, SE-HSC-LFU. Baselines: LFU, LRU (GPTCache).
- Conversation scale 1,000 to 10,000; cache size 20 to 200 entries.
- No hardware, latency, clustering overhead or monetary cost is reported.

## Results

- Headline: relative improvement over LFU of **63% in hit ratio** and **77% in token saving ratio** (conversation scale 3,000, cache size 100, 10 runs). In absolute terms about +5.5 points hit ratio and +4.6 points token saving. The authors say optimal content-distribution caching is around 20%.
- At scale 5,000: hit ratio 11.7% (CO) and 11.6% (SE), over 4.3 points above LFU; token saving 8.4% and 8.2%.
- Read approximately from Fig. 5 (scale 1,000 to 10,000): CO/SE hit ratio rises from about 11% to 13%, LFU from 6.5% to 9%, LRU stays at 4-5%. Token saving: ours about 7% to 9.7%, LFU 4% to 6%, LRU 2-3%.
- Read approximately from Fig. 6 (cache 20 to 200): ours about 10% to 12.5% hit ratio, LFU 4.5% to 8%, LRU 2% to 5.7%. Token saving: ours 6% to 9%, LFU 2.7% to 5.4%, LRU 0.8% to 3.3%. The absolute gain persists at all sizes, and even 20 entries give most of the benefit of 200.
- CO-HSC is slightly better than SE-HSC, which the authors attribute to pruning.

## Ablations and negative results

Token-saving improvement over LFU:
- cache strategy alone: **35.2% to 38.1%**
- enhanced preprocessing alone: **46.2% to 48.2%**
- the combination is larger (Fig. 8, approximately 100% for CO and 80% for SE).

So preprocessing and the embedding side contribute **more** than the semantic pattern policy, which is the paper's main contribution. From Fig. 8, the policy alone adds only about 20% relative hit ratio, preprocessing about 53%.

Other negative points: baseline hit ratios are very low (3.8% and 6.4%), and k-means was inaccurate.

## Limitations

**Stated by the authors:** the design is empirical and performance is sub-optimal (they suggest Belady as an upper bound and learned eviction); single machine only; no multimodal caching; semantic-graph storage left for future work.

**Noticed by this summariser (not stated in the paper):**
- **No answer quality evaluation.** A hit at cosine ≥ 0.90 counts as a saving whether or not the reused answer is right. There is no false-hit rate, precision or threshold sweep.
- **Context-blind hits are possible.** Multi-round queries such as "What do you think of him?" depend on history; it is not shown that the cache key includes it.
- **Ablation confound.** It is unclear whether the baselines get the same preprocessing and embedding model. Gains from preprocessing (stop-word removal) may come from looser matching, hence more false hits.
- **Possible train/test leakage.** No split is described between the conversations used to mine patterns and those replayed.
- **Which dataset** produces Figs. 5-8 is not stated.
- **Numbers do not quite agree.** At scale 3,000, Fig. 5 implies roughly 55-60% relative gain, not 63%/77%; Fig. 7 bars (about 0.69/0.66 hit, 0.88/0.80 token) do not obviously average to 63%/77%.
- **Method is under-specified or inconsistent.** DBSCAN takes no K or Tp and does not minimise Eq. (1). Algorithm 2 removes patterns with saving ratio **≥ Ts**, while the text says patterns must reach 20% to be kept. "Top 25/50/75%" ranks overlap as written.
- Weak baselines: only LRU and LFU; no GDSF or other size/cost-aware eviction, no TinyLFU admission, no Belady bound, no infinite-cache ceiling.
- Token saving weights input and output tokens equally and ignores embedding, lookup and clustering cost, and prefix/KV caching that already discounts repeated context.

## Open questions and hooks

- **Cost-and-correctness-aware eviction:** value = P(reuse) × tokens (or GPU seconds, output weighted) × P(reused answer acceptable). The paper only approximates the first two, through pattern rank.
- **Per-cluster similarity thresholds** learned from a judge: the 0.87-0.96 examples suggest one global 0.90 is crude.
- **Semantic caching plus prefix/KV caching:** response hits for round 1, prefix reuse for later rounds; R_ts should be measured net of prefix-cache savings.
- **Near-hit reuse:** below the threshold, use the cached answer as a speculative-decoding draft or as a hint for a small model (verify or edit), instead of a binary hit/miss.
- **Routing/cascades:** cluster rank and cluster difficulty could decide between cache, small model and large model.
- **Reasoning budgets:** for reasoning models, hits or near-hits save far more output tokens, which changes which patterns are worth caching; cached traces might shorten thinking on similar queries.
- **Quantized models:** cache answers from the expensive model, serve misses from a cheap quantized one.
- A clean replication with held-out traffic, a quality-judged hit precision and Belady/GDSF baselines would test whether clustering-based admission still helps.
