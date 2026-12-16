# Don't Break the Cache: An Evaluation of Prompt Caching for Long-Horizon Agentic Tasks

- **Authors:** Elias Lumer, Faheem Nizar, Akshaya Jangiti, Kevin Frank, Anmol Gulati, Mandar Phadate, Vamse Kumar Subbiah (PricewaterhouseCoopers, U.S.)
- **Year / venue:** 2026, arXiv preprint 2601.06007 (v2, 31 Jan 2026)
- **Link:** https://arxiv.org/abs/2601.06007

## Problem and core idea

Providers sell prompt caching (reuse of prefill KV tensors for an exactly matching prefix, billed at a lower rate), but its effect on long multi-turn tool-using agents had not, according to the authors, been quantified. The paper measures API cost and time to first token (TTFT) under different *cache boundary* strategies on three providers. The thesis: cache only stable, reusable content; naive full-context caching may write dynamic tool calls and results that are never reused, and can even raise latency.

## Method

The boundary is controlled from the client by inserting UUIDs, which break the exact-prefix match at chosen points (Appendix C).

| Mode | Implementation |
|---|---|
| No cache (baseline) | UUID prepended to the start of the system prompt |
| Full context | No UUIDs; provider caches automatically (Anthropic needs explicit breakpoints) |
| System prompt only | UUID appended after the system prompt |
| Exclude tool results | UUIDs after the system prompt and after each tool result |

There are no formulas or algorithm. Cost per session is the sum of standard input, cached input, cache-write (and output) token counts from API responses times list prices. TTFT is measured with streaming, from request start to the first chunk.

Prices used (USD per 1M tokens: input / output / cached / write):

- GPT-4o: 2.50 / 10.00 / 1.25 / none
- GPT-5.2: 1.75 / 14.00 / 0.175 / none
- Claude Sonnet 4.5: 3.00 / 15.00 / 0.30 / 3.75
- Gemini 2.5 Pro up to 200K: 1.25 / 10.00 / 0.125 / none; above 200K: 2.50 / 15.00 / 0.25; cache storage $4.50 per 1M tokens per hour, "accounted for separately"

Minimum cacheable prompt: 1,024 tokens (OpenAI, Anthropic), 4,096 (Gemini 2.5 Pro).

## Experimental setup

- **Models:** GPT-5.2, GPT-4o, Claude Sonnet 4.5, Gemini 2.5 Pro (provider APIs; no control of hardware).
- **Benchmark:** DeepResearch Bench (100 PhD-level research tasks, 22 fields). Agent built with LangChain Deep Agents, calling a web search tool.
- **Sessions:** 40 per model per cache condition, each a different question; 10,000-token system prompt; fresh context per session. The text says "over 500 agent sessions".
- **Protocol:** warm-up calls before each condition (cache creation recorded separately); more than 24 h between cache modes to avoid cross-contamination.
- **Statistics:** independent-samples t-tests against no cache, alpha = 0.05.
- **Metrics:** cost and TTFT. No quality metric.

## Results (10k system prompt, reduction vs no cache; negative = worse)

| Model | Full context cost / TTFT | System prompt only | Exclude tool results |
|---|---|---|---|
| GPT-5.2 | 79.3% / 9.5% | 81.4% / 10.5% | 79.6% / 13.0% |
| Claude Sonnet 4.5 | 77.8% / 21.8% | 78.5% / 22.9% | 78.1% / 20.9% |
| Gemini 2.5 Pro | 38.3% / 6.0% | 41.4% / 6.1% | 27.8% / -2.9% |
| GPT-4o | 47.8% / **-8.8%** | 45.9% / 30.9% | 46.8% / 28.1% |

- Headline: cost down 41-80%, TTFT up to 31% better (abstract says 13-31%).
- Cost differences between strategies are mostly 2-4 points (Gemini's exclude-tool mode is a larger exception). The authors conclude the stable system prompt drives most savings.
- TTFT depends more on strategy, mainly on GPT-4o (-8.8% vs +30.9%). Claude gains 21-23% in every mode.
- The authors recommend system-prompt-only as the most consistent choice. Their proposed (not measured) explanation for full-context slowdowns is cache-write overhead on dynamic content.

## Ablations (GPT-4o, GPT-5.2, Claude Sonnet 4.5; medians)

**Prompt size** (500, 2k, 5k, 10k, 20k, 50k tokens):
- At 50k: GPT-5.2 cost $0.253 to $0.029 (89%), Claude $0.667 to $0.080 (88%), GPT-4o $0.414 to $0.192 (54%); GPT-4o TTFT 4,290 ms to 1,699 ms (60%).
- At 500-2,000 tokens savings are about 10-45%. The authors say savings grow linearly with prompt size.
- At 500 tokens (below the threshold) TTFT is 10-18% worse on all three models; attributed to server noise.

**Tool-call count** (3, 5, 10, 20, 50):
- Cost savings stay roughly flat: GPT-5.2 77-81%, GPT-4o 42-53%.
- GPT-4o TTFT improves 16-36%; Claude's gain shrinks from 19% (3 tools) to 5% (50 tools); others mixed.
- In Figure 4 (read from the plot, approximate), Claude's no-cache cost grows to about $1.2 per session at 50 tools, against about $0.2-0.3 cached.

## Negative results

- Full-context caching slowed GPT-4o TTFT by 8.8%.
- Exclude-tool-results was clearly worst on Gemini (27.8% cost, -2.9% TTFT).
- TTFT gains are noisy and provider-dependent; Gemini's are small.
- Practical advice (argued, not tested): keep timestamps, IDs and user data out of the system prompt or put them at its end; do not change tool definitions between requests (dynamic MCP tool sets break the prefix; prefer a fixed set of general tools plus code generation); summarizing or pruning old tool calls invalidates the cached prefix.

## Limitations stated by the authors

- TTFT varies with server load, network, geography and infrastructure; the ablation is noisier than the main study.
- Pricing, thresholds and TTLs (5 min to 24 h) change over time; users should test their own workloads.
- History and tool calls were small relative to the system prompt "in our experimental setup".
- Prompt caching has timing side-channel risks (cited work, not tested).

## Limitations noticed by me (not stated in the paper)

- **Internal inconsistencies.** Figure 1 shows Gemini at 52.2% cost and 13.1% TTFT (not significant), while Tables 1-2 give 41.4% and 6.1%. Section 4.1 says all experiments are significant with TTFT 6-31%; per-test p-values are never reported. 4 models x 4 conditions x 40 would be 640 sessions, not "500".
- **Below-threshold savings.** A 10-45% saving at 500 tokens is unexplained when caching supposedly cannot activate. Either tool-loop context crosses the threshold, or session-to-session variance is large.
- **UUID semantics are underspecified.** It is unclear whether UUIDs are fresh per request or persist in the history. If the post-system UUID changes per request, "exclude tool results" cannot reuse anything after the system prompt and is effectively the same as "system prompt only". The mode therefore may not test what its name says. No token-level cache hit rates are reported to settle this.
- **The system prompt dominates by construction** (10k tokens, short sessions), so the finding that strategies barely differ in cost may not hold for coding agents with 100k+ histories, where caching history should matter a lot. The advice to maximize system prompt size is not supported: a larger prompt raises the percentage saved, not lowers the bill.
- **Weak statistics.** Unpaired t-tests although questions could be paired across modes (the paper does not say whether they were); no multiple-comparison correction or confidence intervals; skewed latency data; Table/Figure means disagree with medians (Figure 2 Gemini median TTFT looks worse with cache).
- **Confounds.** Conditions run more than 24 h apart, so TTFT differences mix with day-to-day server load. No randomized interleaving.
- **Missing:** output quality, tool-call counts per condition, hit rates, cost breakdown (writes/reads/output/storage), decode latency or total task time, TTL expiry within sessions, any self-hosted engine (vLLM/SGLang) replication. Cross-session system-prompt reuse dominates the design, yet the paper frames sessions as within-conversation benefit.

## Open questions and hooks

- **Break-even model for boundary placement:** given write premium (Claude: 1.25x input), read discount, TTL and probability of another turn, decide per block whether to mark it cacheable. An online policy could replace the three static modes.
- **Context compaction vs cache:** when does pruning or summarizing tool results save more than the broken prefix costs? A cost-aware compaction scheduler is a natural paper.
- **KV cache:** reproduce on self-hosted vLLM/SGLang with exact hit rates, eviction policies and multi-tenant load to separate the mechanism from API noise.
- **Semantic caching:** exact-prefix caching cannot reuse tool results across sessions; study combining it with semantic or result-level caching of search calls, and how reordering retrieved content canonically affects prefix hits.
- **Cascades/routing:** switching models mid-session discards the provider-side cache, so router decisions should price the lost prefix.
- **Reasoning budgets:** effect of retained or dropped reasoning tokens on prefix stability and cost.
- **Speculative decoding and quantization:** caching only cuts prefill cost/TTFT; output-side methods are complementary, and the share of cost from output tokens in agent loops after caching is unmeasured here.
- **Quality-aware benchmark:** none of the strategies was checked for effect on answer quality (e.g. UUIDs injected into context).
