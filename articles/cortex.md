# Cortex: Achieving Low-Latency, Cost-Efficient Remote Data Access For LLM via Semantic-Aware Knowledge Caching

- **Authors:** Chaoyi Ruan, Chao Bi, Kaiwen Zheng, Ziji Shi, Xinyi Wan, Jialin Li (NUS, USTC, University of Toronto, Sea AI Lab)
- **Year:** 2025 (arXiv 2509.17360; this summary uses v2, 3 Feb 2026)
- **Venue:** not stated in the PDF (the acknowledgments thank a "shepherd")
- **Link:** https://arxiv.org/pdf/2509.17360

## Problem and core idea
LLM agents call remote tools (search APIs, RAG services) on the critical path, often across regions. Motivating numbers: external retrieval is about 40-50% of Search-R1 execution time on one H100; a Google Search API call costs $0.005; remote access takes 300-500 ms; APIs have rate limits (e.g., 100 queries/min per user). Exact-match caches miss paraphrases, and embedding-only semantic caches return false positives.

Cortex caches **tool results** (not LLM answers), keyed by the agent's tool query. A hit requires ANN candidate retrieval plus validation by a small LLM "semantic judge".

The motivation is that accesses are near-Zipfian and bursty: Google Trends topics, and SWE-Bench sqlfluff file access frequencies 1.0, 0.28, 0.22, 0.14, 0.1, 0.08, 0.04, ...

## Method
**Semantic Element (SE):** key = query parsed from the `<search>`/tool tag, value = returned result. Metadata: embedding, frequency, cost, size, latency, and **staticity** (1-10), estimated by the judge. For example, "who painted the Mona Lisa" scores 10, "current US President" 5, "today's weather" 1. Staticity influences TTL and eviction priority.

**Seri (two-stage lookup):**
1. Faiss ANN with cosine similarity >= tau_sim (0.9).
2. The judge scores whether the cached *result* sufficiently answers the new query; hit iff S_lsm >= tau_lsm (0.9).

Objective: minimize E[L] = P_hit·L_hit + (1−P_hit)·L_miss, with L_hit = L_agent + L_ANN + L_LSM and L_miss = L_hit + L_tool, subject to a precision target.

**Threshold recalibration (offline, asynchronous):** sample recent logged queries (5 per minute), re-issue them to the live tool, label cached against fresh results, compute the judge's precision curve on a validation set, and pick the tau_lsm meeting P_target (e.g., 0.99). The labels could also be used to fine-tune the judge.

**LCFU eviction ("Least Cost-Efficient and Frequently Used"):**
score = log(Freq+1) · log(Cost·10^3+1) · log(Lat+1) · log(Staticity+1) / Size.
Expired (TTL) entries are purged first; then the lowest scores are evicted until within capacity.

**Prefetching:** a first-order Markov model over confirmed hits, P(q_{i+1}|q_i). Above a confidence threshold the next query is fetched asynchronously and inserted with frequency 0, so unused prefetches are evicted early.

**Co-location:** agent (~7B) and judge (~1B class) share one GPU through CUDA MPS, compute split 80/20. A priority scheduler serves the judge queue only when the agent queue is empty or lacks memory for dispatch. A delayed judgement can be treated as a miss. The judge emits one token, so its KV footprint is small.

## Experimental setup
- **Hardware:** on-premise H100 cluster; remote data service in a separate region. Built on vLLM.
- **Models:** search agent Search-R1-7B (from Qwen2.5-7B); coding agent Qwen3-8B; embedding and judge are Qwen3 0.6B models (Qwen3-Embedding-0.6B; the references also list Qwen3-Reranker-0.6B).
- **Tools:** Google Cloud Search API (300-500 ms); for coding, a self-hosted FAISS RAG service at 300 ms.
- **Workloads:**
  - Skewed (Zipf 0.99): Zilliz-GPT, HotpotQA, Musique, 2Wiki. k-means on questions, 10 clusters kept, about 250 questions, 1000 total per the text.
  - Trend-driven: 12-hour Google Trends series for four topics mapped to HotpotQA questions, compressed into a 10-minute trace.
  - SWE-Bench_oracle subset on the sqlfluff repo.
- **Baselines:** Agent_vanilla (no cache), Agent_exact (exact-match KV), Agent_ANN / "w/o judger" (accuracy only).
- **Metrics:** throughput, latency, hit rate, cost (API + GPU), Exact Match.

## Results
Values marked "~" are read from figures.

**Skewed workload, cache size ratio 0.1-0.8:**
- Up to 3.6× throughput over exact match (Musique), hit rate above 85% against below 20% for exact match, latency up to 4× lower.
- Musique throughput ~2.6 to ~3.7 req/s; baselines ~1.
- HotpotQA hit rate ~73% to ~92%; 2Wiki ~57% to ~91%.
- **Zilliz-GPT is weak:** hit rate only ~42-48%, throughput ~1.3 req/s, barely changing with cache size.

**Trend-driven:** up to 3.8× over vanilla; Cortex hit rate ~95%, exact match ~43-47%. Both are nearly flat across cache ratios.

**SWE-Bench:** about 20% throughput gain; hit rate ~22% at ratio 0.1 rising to ~43% at 0.8; exact match near 0% hits. Throughput ~2.3 to ~2.6 against ~2.05.

**Concurrency (Musique, ratio 0.4):** at request rate 8, Cortex 4.89 req/s, exact 1.09, vanilla 0.86 (4.5× and 5.7×). Cortex stays ~5 req/s up to rate 32 with under 3% degradation.

**Latency at low concurrency:** vanilla 1.08 s (0.6 s inference + 0.48 s retrieval); Cortex 0.61 s as reported, with 0.02 s cache retrieval and 0.03 s judge.

**Rate limits:** API calls ~1300 (vanilla), ~1000 (exact, figure), 103 (Cortex, −92%); retry ratio 25% to 0.5%. With the self-hosted 300 ms service and no rate limit the gain is only **1.5×**; with a rate limit it is **4.16×**.

**Cost (Musique, peak load):**

| | Vanilla | No GPU sharing (2 GPUs) | Cortex |
|---|---|---|---|
| API $ | 6.5 | 6.5 | 0.64 |
| GPU $ | 76 | 152 | 76 |
| Total $ | 82.5 | 158.5 | 76.64 |
| req/s | 0.87 | 4.74 | 4.89 |
| req/s/$ | 0.01 | 0.03 | 0.06 |

## Ablations and negative results
**Accuracy (Exact Match; Search-R1 / no judge / Cortex):**

| Dataset | Search-R1 | No judge | Cortex |
|---|---|---|---|
| Musique | 0.20 | 0.18 | 0.20 |
| NQ | 0.42 | 0.38 | 0.41 |
| 2Wiki | 0.37 | 0.32 | 0.37 |
| HotpotQA | 0.43 | 0.38 | 0.43 |
| StrategyQA | 0.79 | 0.69 | 0.79 |

**Eviction (HotpotQA):**

| | LRU | LFU | LCFU |
|---|---|---|---|
| Hit rate | 0.88 | 0.89 | 0.86 |
| req/s | 2.14 | 2.16 | 2.35 |

LCFU loses on hit rate but gains up to ~9% throughput.

**Co-location (ratio 0.6):** dedicated 2 GPUs 2.89 req/s, p99 6601 ms; MPS 80/20 2.72 req/s, p99 7230 ms (94% throughput, +9.5% p99).

**Recalibration overhead:** 2% throughput. No accuracy benefit of recalibration is quantified.

## Limitations
**Stated by the authors:** dynamic GPU partitioning (e.g., Green Contexts) is left to future work; judge accuracy depends on the model, which they treat as pluggable and fine-tunable; diverse coding tasks give a lower hit rate.

**Noticed by this summarizer (not from the authors):**
- **Prefetching is never evaluated**: no ablation, threshold, accuracy or wasted API calls.
- **Staticity, TTL and freshness are never tested.** No stale-answer rate, no time-varying ground truth. TTL values are not given.
- **Judge not measured directly:** no precision/recall, false-hit rate, or sensitivity to tau_sim/tau_lsm. The achieved precision against the 0.99 target is not reported.
- **Weak baselines:** no tuned embedding-threshold cache, VectorQ, GPTCache or cross-encoder reranker. The throughput and hit-rate comparisons are only against no cache and exact match.
- **Workloads may be favourable:** clustered questions with Zipf 0.99; hit rates above 85% may not reflect real traffic. "Cache size ratio" is not precisely defined.
- tau_sim = 0.9 caps recall of paraphrases; the hit ceiling is not analysed.
- Accuracy is EM only, with low absolute values, no variance or sample sizes. NQ and StrategyQA appear there but not in the workload description; Zilliz-GPT is absent.
- LCFU is compared on one dataset, without single-factor ablation (e.g., cost/size-aware GDSF is missing). With a single API, cost and latency are nearly constant, so it is unclear which factor helps.
- **Internal inconsistencies:** 4.79 vs 4.74 req/s for the unshared setup; Table 5 has co-located *faster* than 2-GPU, while Table 7 has it slower; Table 7 says H100, its text says A100; cost gain stated as both 6× and ~5.6×; 0.6 + 0.05 s does not equal the reported 0.61 s.
- Single-request latency of ~1 s (Fig. 11) differs greatly from the 1.5-8 s in Fig. 7, explained only by queueing and backoff.
- Much of the headline gain comes from avoiding API rate limits (1.5× without them).
- The cost accounting omits recalibration API calls and prefetch calls (at least not shown).

## Open questions and hooks
- **Semantic caching:** judge the (new query, cached result) pair against per-item thresholds (VectorQ style), or give formal error guarantees. Measure false hits and their propagation across multi-step trajectories, where one wrong hit changes later queries.
- **Freshness:** evaluate LLM-predicted staticity against real answer change rates; learn TTL per entry; revalidate lazily.
- **Cascades/routing:** embedding score → cheap classifier → 0.6B judge → live call, choosing by cost, latency and risk. Skip the judge for very high or low similarity.
- **Speculative execution:** treat the judge as deferrable. Let the agent continue on a cached or predicted result while the live call or judgement runs, and roll back on mismatch. Prefetching could use the agent's partial reasoning instead of a Markov chain.
- **KV cache:** cached tool results are inserted into agent context; combine result caching with prefix/KV reuse of those documents. Canonicalizing to the same cached text on semantic hits should raise prefix-cache hits (untested).
- **Co-location/quantization:** quantize the judge and embedder, or batch candidates sharing a prompt prefix, to shrink the 20% compute share.
- **Reasoning budgets:** does cheaper or lower-latency retrieval change how many searches an agent should issue? Allow staleness or error budget per step depending on its importance to the final answer.
- **Eviction:** include expected judge rejection rate or predicted reuse in the value score; study admission control, which is absent here.
