# Cache-Aware Prompt Compression: A Two-Tier Cost Model for LLM API Caching

- Author: Yan Song (PayPal Inc.)
- Year / venue: 2026, arXiv preprint 2607.15516v1 [cs.LG], 17 Jul 2026
- Link: https://arxiv.org/abs/2607.15516

## Problem and core idea
Prefix caching discounts re-used token prefixes. Query-aware prompt compression (LLMLingua family) produces a different prefix per query, so every call misses the cache. The paper proposes CAPC: compress the static document once, query-agnostically, cache the result with `cache_control`, append the query after the marker, and do not compress so far that the prefix falls below a measured cache-size threshold.

## Cache characterization (claude-sonnet-4-6, 5-minute TTL, May 2026, $1.91)
- Prices per MTok: input $3.00, output $15.00, cache write $3.75, cache read $0.30. Billing matched within 1%.
- Hit rate rho at 2.4k-token prefix (n=3): 0.47 at N=5 calls, plateau 0.89 at N=50 (sigma <= 0.01).
- Size sweep, rho at N = 5 / 10 / 30: 2,053 tokens: 0.53 / 0.63 / 0.83 (all trials exactly 25/30). 4,096, 6,139 and 8,182 tokens: 1.00 throughout. The author reads this as a "hot" tier and a "persistent" tier with threshold T ~ 3,500 tokens.
- Invalidation is token-strict (4/4 mutation tests), but leading/trailing whitespace is normalised away (a prepended space still hit).
- Exception found later: a large `tools=` array is cached implicitly without `cache_control` (vanilla showed ~106k cache-read tokens per call).

## Method
Per-query costs (|D| document, r ratio, Dq dynamic block, O output):
- A vanilla: N(|D|+Dq)p_in + O p_out
- B cache-only: N[(1-rho)|D| c_w + rho |D| c_r + Dq p_in] + O p_out
- C query-aware compression, no cache: N(|D|/r + Dq)p_in + O p_out
- D CAPC: B with |D|/r in place of |D|, and rho evaluated at |D|/r

Crossover where B equals C: rho_cross(r) = (c_w - p_in/r)/(c_w - c_r) = (alpha - 1/r)/(alpha - beta), with alpha = c_w/p_in = 1.25, beta = c_r/p_in = 0.10. Values for r = 2, 3, 4, 6, 8, 10: 0.652, 0.797, 0.870, 0.942, 0.978, 1.000. Claimed crossover N under "empirical" rho: about 5, 24, 38, never (r=6), never (r=8).

Ratio bound: r_max = floor(|D|/T), T = 3,500.

**AdaptiveCacheBoundary** (evolving documents): split into sentences; per position, hash the normalised sentence (dates, numbers, amounts masked) over K versions; mutation rate mu = 1 - (count of most common hash)/K. STATIC if mu <= 0.05, QUASI if <= 0.30, else DYNAMIC; min_calls = 3. Cache the maximal contiguous STATIC/QUASI prefix.

## Experimental setup
API only, no self-hosted hardware. Agent/answer model Sonnet 4.6; Haiku 4.5 as judge (self-consistency, x3) and tau-bench user simulator. Workloads: four LongBench-v2 documents (12,191 to 24,576 tokens), r in {2,3,4,6}, N=10; a Pareto sweep on three documents (12,191 / 20,246 / 27,917), r in {1.5,2,3,4,6,8}, N=6; an internal enterprise tool-using assistant (EA; 1,312-token system prompt plus 287 MCP tools, ~94,401 tokens), 15 queries; graphify knowledge-graph RAG on FastAPI and httpx, 40 queries each; tau-bench retail, first 50 tasks. Metrics: USD per query, hit rate, judge quality, tool-name set-IoU, Recall@10, tau-bench 0/1 database-state reward. Total API spend $98.96.

## Results
**LongBench-v2 grid.** CAPC cheapest in 16/16 cells. Mean USD/query: A 0.0741, B 0.0144, C 0.0238, D 0.0073. Savings of D: 89.6% vs A (83.6-93.8%), 48.5% vs B (23.8-67.4%), 64.4% vs C (41.8-76.3%). Mean quality: A 0.73, B 0.75, C 0.67, D 0.66; at r=2 all within 0.04. C beat B in all 4/4 cells at r=6.

**Pareto sweep.** 28k doc: no CAPC point dominated (0/6). 12k doc 2/6 and 20k doc 3/6 CAPC points dominated. Matched quality: 12k, B $0.0122 (q 0.77) vs CAPC r=3 $0.0057 (q 0.77), -53%; 28k, $0.0323 (q 0.77) vs r=6 $0.0070 (q 0.72), -78%. Tier cliff on the 12k doc: r=3 (4,067 tokens) $0.0057, r=4 (3,119 tokens) $0.0101, +77%.

**EA simulator** (USD/query, hit rate, tool IoU vs vanilla):

| Strategy | Cost | Hit | Quality |
|---|---|---|---|
| Vanilla | 0.13323 | 93% | 1.000 (reference) |
| Cache-only | 0.10888 (-18.3%) | 100% | 0.703 |
| Query-aware r=2 / r=3 | 0.12863 / 0.09768 | 100% / 100% | 0.680 / 0.603 |
| CAPC r=2 / r=3 | 0.12785 / 0.06428 (-51.7%) | 87% / 100% | 0.680 / 0.700 |

**EA production path** (lazy tool loading, multi-round loop). Total USD / rounds / $ per round: vanilla 5.55 / 147 / 0.0378; query-aware 3.80 / 128 / 0.0297; cache-only 3.59 / 102 / 0.0352; CAPC 3.03 / 107 / 0.0283. CAPC: -45.5% vs vanilla, -16% vs cache-only, 99.1% hit.

**graphify, FastAPI** (8,610 nodes, ~2.0M-token raw graph). CAPC = cached Layer 1 (god nodes, community summaries, inferred edges; ~11.5k / 9.8k / 5.2k tokens at r = 2 / 3 / 5) plus per-query bge-small top-5 retrieval with ~40 source lines per node.

| Strategy | FastAPI cost / quality | httpx cost / quality |
|---|---|---|
| Vanilla (no graph) | 0.0114 / 0.647 | 0.0105 / 0.300 |
| Cache-all | 0.2248 / 1.000 (ref) | 0.0486 / 1.000 (ref) |
| Embedding RAG (top-15) | 0.0319 / 0.655 | 0.0312 / 0.705 |
| graphify native BFS (no source code) | 0.0180 / 0.613 | 0.0178 / 0.637 |
| CAPC r=3 | 0.0242 / 0.655 | 0.0202 / 0.725 |

CAPC vs cache-all: 9.3x cheaper (FastAPI), 2.4x (httpx); hit rate about 85%. The benefit depends on the model's prior knowledge: +0.8 points over vanilla on familiar FastAPI, 0.300 to 0.725 on httpx. Recall@10: FastAPI 0.80 (CAPC) vs 0.88 (RAG) vs 0.25 (BFS).

**tau-bench retail** (~4k wiki + ~5k tool tokens):

| Strategy | Total USD | Reward | vs vanilla cost |
|---|---|---|---|
| Vanilla | 6.222 | 36/50 | - |
| Cache-only | 6.257 | 37/50 | +0.6% |
| Query-aware r=3 | 8.718 | 38/50 | +40.1% |
| CAPC r=3 | 5.727 | 36/50 | -7.9% |

Query-aware wrote 1.64M cache tokens vs vanilla 0.87M, and read 3.56M vs 4.67M. 95% intervals overlap. The author concludes that the query-aware penalty is monotone in the *fraction of the cached prefix that is mutated* (+40% on retail, -31% on EA, where tools stay untouched). Two workloads do not establish monotonicity.

## Ablations and negative results
- AdaptiveCacheBoundary, synthetic drift (K=25), mu = 0.05 / 0.10 / 0.20 / 0.40: token retention 100/85/85/80%, savings 86/76/76/73%; 12/12 positive.
- Real git histories (3 files, 25 versions): 44-80% of positions DYNAMIC; adaptive prefix only 12, 17 and 749 tokens; reported savings 62.6%, 70.5%, 64.4%.
- EA at r=2 saved only 4.0% because cache writes on ~47k tokens offset the gain.
- graphify native output scored below vanilla on FastAPI.
- A quality cliff at r >= 6 appeared on the 20k-token document only.

## Limitations stated by the author
Single model and TTL; other providers untested. LLM judge with family bias, reference is not ground truth, and one run silently fell back to 0.5 scores on rate limits before being fixed. N=6 cannot separate hard documents from hard queries. Version drift mostly synthetic. The full-invalidation assumption in the crossover model is an upper bound. The ratio bound needs a quality monitor alongside it.

## Limitations I noticed (mine, not the author's)
- **The compressor is never named**, neither for CAPC nor for the query-aware baseline. LLMLingua is cited but not reported as run. Quality and "query-aware" conclusions cannot be attributed to a method.
- **Pricing sensitivity is algebraically wrong.** From the paper's own formula, rho_cross >= 1 iff r >= 1/beta, independent of alpha. So changing alpha to 1.1 or 2.0 cannot move the "never" boundary from r=10 to r=4 or r=16.
- **"Never at r >= 6" mixes tiers.** The 0.89 plateau was measured at 2.4k tokens; large documents had rho = 1.0 after the first write. With rho = 1-1/N, my calculation gives B overtaking C at about N=17 for r=6. The observed C < B at r=6 is consistent with N=10, not with an asymptotic result.
- The "two-tier architecture" rests on one size below the threshold and a gap between 2k and 4k; 3,500 is not located experimentally. The server-pool replication explanation is a hypothesis. No latency, TTL-expiry or request-rate measurements.
- **The quality metric has a low noise floor.** EA cache-only sends the same content as vanilla yet scores 0.703 IoU. A 0.700 for CAPC therefore says little either way, and no vanilla-vs-vanilla repeat is reported.
- Table 10's "vanilla" already had 93% cache hits; baselines are confounded by implicit caching. LongBench cache-only saves about 81% by Table 7, while the text says 90%.
- The adaptive-boundary real-trace savings are hard to reconcile: over 10 queries on one fixed latest version, cache-all should pay one write and then read cheaply, so a 12-token cached prefix should not be 62% cheaper. The baseline is probably defined differently than described.
- Internal inconsistencies: the 12k doc at r=4 costs $0.0073 (grid) vs $0.0101 (sweep); EA is "40 queries" in places and "15" in others; FastAPI frontier membership differs between Table 12 and Figure 7.
- tau-bench: z=0 at n=50 is not an equivalence test (intervals about +/-0.13). Single run per task.
- The code/data link is "[URLTBD]".

## Open questions and hooks (my suggestions)
- **Cache-aware compression as optimisation:** choose per segment whether to keep, compress once, or compress per query, given N, mutated fraction, TTL, prices and expected quality. A two-block design (cached agnostic core plus query-aware uncached tail) is only partly explored (graphify Layer 2).
- **Append-only query-aware compression:** never rewrite the cached prefix; add query-relevant evidence after it.
- **Self-hosted KV cache** (vLLM/SGLang): replace prices with measured prefill time, eviction and load; quantify when compression hurts throughput.
- **Semantic caching:** stack response-level caching over CAPC; each hit lowers N seen by the prefix cache and so changes the break-even.
- **Cascades/routing:** caches are per model, so switching models forfeits the warm prefix; cache-stickiness-aware routing is flagged as future work.
- **Reasoning budgets:** output cost is assumed constant across strategies; compression may change output length, rounds (147 vs 107 on EA) and reasoning tokens.
- **Online control:** estimate rho and quality live (bandit) instead of fixing r_max from T.
- **Speculative decoding / quantization:** not addressed; compressed or deleted context could affect draft acceptance (n-gram lookup especially).
