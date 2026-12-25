# lit-b: adversarial prior-art search for "share or select" (2026-12-25)

Candidate: a gateway policy that chooses between SELECT (private ~3k-token retrieval per question), SHARE (full document once in KV, read once per decode step for all m concurrent askers) and UNION (shared union of retrieved chunks), from m, document length, retrieval budget and a measured per-step decode cost law, with a measured crossover m* ~ document_tokens / selected_tokens.

Verdict in one line: **partly published.** Each ingredient is published separately (cost law, "cache vs query-aware selection" crossover in dollars, union-of-retrieved-contexts sharing, run-time gates for shared-prefix kernels). I did not find the decision itself (share full document vs per-question retrieval as a function of the number of CONCURRENT sharers, on decode time) nor a measured crossover m* for it.

All arXiv ids below were checked with the arXiv API (id_list) and the titles match. PDFs/texts: `scratch/explore/r5-sharevsselect/papers/` (new) and `scratch/explore/r4-forkprior/papers/` (reused).

## 1. Ranked table of the closest sources

| # | Source | id / URL | Level read | What it decides | By what signal | Decode time under concurrency in the cost? | Shared part read once per step? | How much of the candidate it takes |
|---|---|---|---|---|---|---|---|---|
| 1 | Cache-Aware Prompt Compression: A Two-Tier Cost Model for LLM API Caching | arXiv 2607.15516 | read (§1, §4, §7 limitations) | cache the full document (B) vs query-aware compression per query (C) vs cached query-agnostic compression (D) | API prices (write α, read β), compression ratio r, number of queries N, measured cache hit rate ρ | No (API dollars only; no concurrency, no decode) | n/a (API) | **Large on the decision shape**: a "cache-all vs per-query selection" crossover as a function of r and N, with crossover N of 5.6–12.2 for r=2–8. Takes "there is a crossover between sharing a full cached document and query-dependent selection, and it scales with the compression ratio". Does not take concurrency, decode-step time, self-hosted engine. |
| 2 | RelayAttention for Efficient LLM Serving with Long System Prompts | arXiv 2402.14808 | read (§3.4, Limitations, Broader Impact) | nothing at run time; gives the per-step memory-access law | batch size b, shared length s, private length c | Yes (decode phase only, batch b) | Yes | **Large on the cost law**: Eq. (10) p = (s+c+2)/(s/b+c+7). The candidate's m* ≈ s/k follows from Eq. (8)–(9) in one line (share: s + b·c; select: b·(k+c)). States "the shared prefix is much cheaper than request-specific contexts". No retrieval alternative, no policy. |
| 3 | SubGCache: Accelerating Graph-based RAG with Subgraph-level KV Cache | arXiv 2505.10951 | read (§1, §3.3, §3.4, §4.3) | which in-batch queries share ONE merged (union) retrieved context whose KV is computed once | clustering of retrieved-subgraph embeddings; number of clusters is a hand-set hyperparameter | No (TTFT / prefill reuse; queries of a cluster are served from the cached prefix; no read-once decode kernel) | No | **Takes the UNION option**: "taking the union of all nodes and edges from the subgraphs retrieved by the queries within a specific cluster", plus the trade-off "fewer clusters → more reuse but longer prompts". Graph RAG, offline batch, no cost-law policy, no m*. |
| 4 | Hydragen: High-Throughput LLM Inference with Shared Prefixes | arXiv 2402.05099 | read (§1, §3, §4.3, §5, App. D.3) | nothing at run time (user specifies the shared part) | — | Yes | Yes | Takes (iv) in words: shared prefix can grow 1K→16K with <15% throughput loss at large batch; "can influence algorithmic decisions on how to use LLMs". No retrieval comparison, no rule. |
| 5 | Read Once, Answer Many: Parallel Prompting for Shared-Context LLM Inference | arXiv 2611.15130 | read (abstract, §1, §5, §6, Limitations, App.) | number of streams per request P (offline, on a calibration seed) | measured wall time vs P (U-shaped) | Yes | Yes | Takes the workload (many questions, one long document) and the Q·L per-step law, and a measured sign change (PP 5–7% slower than stock at 64 questions on a small-KV model, faster at 256). Compares only against stock batching; retrieval is named only as a source of shared prefixes. Offline; "an engine can fall back to standard batching". |
| 6 | METIS (RAGServe): Fast Quality-Aware RAG Systems with Configuration Adaptation | arXiv 2412.10543 | read (§1, §4.3, §8) | per query: number of retrieved chunks and synthesis method (stuff / map-reduce / map-rerank), jointly with batching | query profile from an LLM + **currently available GPU memory** (best-fit) | Partly (end-to-end delay under load; no decode law) | No (no KV sharing: "We do not measure the KV Cache reuse") | Takes "context amount per query is chosen from a live load signal". No shared full document, no sharers count. |
| 7 | Beyond Static RAG: Adaptive Tri-Metric Routing Framework (commodity GPUs) | arXiv 2609.17564 | read (abstract, §3, §5 limitations) | Raw full context vs neural compression vs BM25 selection, per request | document length L vs a calibrated latency crossover L* (≈4,332 words on T4), VRAM headroom, lexical statistics | No — explicitly batch size B=1 | No | Takes "hardware-calibrated latency crossover between full context and selection". Crossover is in document length, single request, no sharing. |
| 8 | Beyond the Context Window: Fact-Based Memory vs Long-Context LLMs | arXiv 2603.04814 | read (abstract, §3.5.2, §4.4) | long context with prompt caching vs retrieval-based memory | number of turns N, context length L, API prices | No | n/a | Takes "break-even count between cached long context and retrieval" (≈10 turns at 100k tokens), in dollars, sequential turns of one user. |
| 9 | PAT: Prefix-Aware Attention with Resource Efficient Multi-Tile Kernel | arXiv 2511.22333 | read (§3, §5.1, §9) | per decode batch: how to pack queries and shared KV blocks into CTAs (split vs merge), tile sizes | profit model in memory reads (merge when 4·s_j > l_u), online decision tree | Yes | Yes | Takes "a run-time memory-read cost model decides how sharing is exploited". Does not decide what context to use. |
| 10 | Don't Do RAG: Cache-Augmented Generation (CAG) | arXiv 2412.15605 | read (§2) | nothing (static: preload everything) | — | No | No | Takes "full document KV once for all queries vs RAG"; amortisation stated qualitatively only. |
| 11 | KaleidoKV 2611.19253; Prefix Sharing Is a Sorting Problem 2609.13692; ContextPilot 2511.03475; CacheWeaver 2606.19667 | arXiv | KaleidoKV/Sorting: abstract + grep of full text; others: grep | order of retrieved chunks across a batch so that prefixes are shared; admission order | prefix trie / planned prefill | No (prefill only; CacheWeaver: "ordering affects prefill rather than decode") | No | Takes "retrieval-aware batching for prefix sharing". All keep each request's own evidence set ("preserving each request's evidence set and content") — no union, no full-document alternative. |
| 12 | KVzip: Query-Agnostic KV Cache Compression | arXiv 2505.23416 | abstract only | nothing at run time | — | decode latency, single request | No | Supplies a 4th option a reviewer will raise: a shared, shorter, query-agnostic context reusable across queries (3–4× smaller). |
| 13 | Token Tax (RAG vs long context) 2606.20898; RAGO 2503.14649; OpenRouter "RAG vs CAG" blog; CAGE (WPerformance 2026) | arXiv / https://openrouter.ai/blog/insights/rag-vs-cag / https://sol.sbc.org.br/index.php/wperformance/article/download/43183/42949/ | Token Tax: grep; RAGO: §5.2 read; blog: fetched summary; CAGE: abstract only | static comparison RAG vs full context | token / dollar / TTFT | No | No | Baseline comparisons only; no caching-aware crossover, no concurrency. |
| 14 | Engine gates for shared-prefix kernels: TensorRT-LLM docs; vLLM RFC #76280; GraniKV 2608.15584 | https://nvidia.github.io/TensorRT-LLM/latest/features/sampling-shared-prefix-attention.html ; https://github.com/vllm-project/vllm/issues/76280 ; arXiv | docs: fetched summary; RFC: fetched summary; GraniKV: abstract only | whether to use the shared-prefix kernel for a group | group size, shared tokens, "saves enough KV reads"; "gated by group fan-out / prefix length" | Yes | Yes | Takes "a gate on number of sharers × prefix length"; it gates the kernel, not the context choice. |

## 2. Per-source notes with exact quotes

**1. CAPC, 2607.15516** (read).
- Abstract: "The compression literature has standardized on query-aware methods that produce a different compressed prefix per query, mechanically invalidating the prefix-strict cache on every call." and "Our cost model predicts, and experiments confirm, that under realistic rho, query-aware compression beats naive caching at high compression ratios (r>=6)."
- §4.1 Notation: "Let |D| be the document size in tokens, r the compression ratio, N the number of queries"; strategies "B — Cache-only Full document marked with cache_control, no compression. C — Query-aware compress Per-query compressed prefix, no caching."
- §4.3: ρcross(r) = (α − 1/r)/(α − β); Table 3 "B beats C if ρ > 0.65" (r=2) … "B never beats C" (r=10). §4.4 Table 4 "Crossover N under ideal vs. empirical ρ": r=2 → 5.6, r=3 → 7.0, r=4 → 8.3, r=6 → 10.5, r=8 → 12.2 (ideal ρ=1).
- No occurrence of "concurren" in the full text; cost is billed dollars; N is sequential calls to one cached prefix.

**2. RelayAttention, 2402.14808** (read).
- §3.4 Theoretical Speedup: "Without RelayAttention, given a batch of b request tokens, the number of elements n to transfer between DRAM and SRAM is: n = bd + b(s + c)d + bd … where d is the embedding dimension, s is the length of the shared system prompt, and c is the length of request-specific context." "Therefore, the speedup p is: p = n/n′ = (s+c+2)/(s/b + c + 7)" (Eq. 10).
- Limitations: "it helps batched inference (b > 1). The larger the batch size, the more efficient RelayAttention is." and "when the request-specific contexts (including user prompts and responses) are long (e.g., 2× longer than the shared system prompt), the computation time is dominated by the processing of them; thus the efficiency gain will diminish."
- Broader Impact Statement: "the inference cost caused by a shared prefix can be amortized by a batch of requests. As a result, the shared prefix is much cheaper than request-specific contexts."

**3. SubGCache, 2505.10951** (read).
- §3.3: "we introduce a simple and effective representative subgraph as the shared structural input and natural cached unit for each query cluster. It is constructed by taking the union of all nodes and edges from the subgraphs retrieved by the queries within a specific cluster."
- §3.4: "pre-computes attention states once and reuses them across all queries within the same cluster … SubGCache appends query-specific question tokens to the cached subgraph prompt".
- §4.3 Impact of Cluster Number: "Fewer clusters enable more frequent reuse but lead to larger representative subgraphs, increasing prompt length and cache overhead. More clusters reduce reuse opportunities but produce shorter prompts." and "On Scene Graph, the 1-cluster setting achieves 5.69× speedup in TTFT while surpassing baseline's accuracy."
- §4, paragraph "Understanding why SubGCache works": "In rare cases, the merged context may introduce minor noise, leading to slight degradation in effectiveness." Metric is TTFT/response time of sequentially served queries; cluster number swept by hand.

**4. Hydragen, 2402.05099** (read).
- §1: "We also demonstrate that Hydragen's efficient processing of shared prefixes can influence algorithmic decisions on how to use LLMs most effectively. With a large batch size, Hydragen allows the shared prefix to grow from 1K tokens to 16K tokens with less than a 15% throughput penalty whereas vLLM throughput decreases by over 90%."
- §3: "with small batch sizes or short sequence lengths, decoding speed is often bottlenecked not by attention, but by reading the parameters of the model from GPU memory. The benefits of Hydragen in this scenario will therefore be minimal."
- §4.3: "Hydragen can process 256 questions in less time than it takes the FlashAttention baseline to process 64 questions."
- §5 Discussion: "Our proof-of-concept implementation of Hydragen requires that the user specifies where sharing occurs" and "Hydragen's ability to significantly expand the shared prefix without a significant throughput penalty should allow models to be provided with much more context than was previously practical."

**5. Read Once, Answer Many, 2611.15130** (read).
- §1: "With Q questions about a document of L tokens, every decode step therefore moves Q · L tokens' worth of KV, and the step is limited by memory bandwidth rather than compute."
- §5 (cross-model results, Table 5 discussion): "On Qwen2.5-1.5B, the smallest KV in our study, PP is 1.6–1.9× faster with 256 questions per document but 5–7% slower than stock FlashInfer with 64; there, re-reading a 28 KB-per-token document is cheap".
- Experimental setup: "PP's P is chosen on the calibration seed."; Fig. 5 caption: "The curve is U-shaped, with its minimum at P = 16–64 on every setting."
- Limitations: "Our engine targets batch and offline workloads, in which the requests that share a document are known in advance; serving requests as they arrive requires integration with an online scheduler, which we leave to future work." "For such workloads, an engine can fall back to standard batching."

**6. METIS, 2412.10543** (read). §4.3: "If the available GPU memory is low, stuff doesn't fit in memory and needs to be queued." "Jointly considering the available GPU memory with choosing the RAG configuration knob avoids this pitfall." §8: "We do not measure the KV Cache reuse".

**7. Tri-Metric Router, 2609.17564** (read). Abstract: "a deterministic, training-free policy that selects among Raw, Neural (LLMLingua-2), and Lexical (BM25) pipelines" and "our dispatch signal is hardware-physical, based on VRAM headroom and a latency crossover point … yielding an operating crossover near 4,332 words on T4". Results: "the dominant cost of autoregressive decoding at batch size B=1 on a 16 GB T4."

**8. Memory vs long context, 2603.04814** (read). Abstract: "At a context length of 100k tokens, the memory system becomes cheaper after approximately ten interaction turns, with the break-even point decreasing as context length grows."

**9. PAT, 2511.22333** (read). §5.1: "The incremental profit of Scheme 2 over Scheme 1 is 4s_i d − l_u d. Hence Scheme 2 is preferred when 4s_j > l_u." §9 Prospects and Limitations: "High concurrency with cross-request shared prefixes amplifies PAT's advantage, whereas small batches or workloads without shared prefixes limit the improvement". RAG appears only as a source of shared prefixes (§1: "System prompts, RAG documents, and agent templates introduce …").

**10. CAG, 2412.15605** (read). §2: "The computational cost of processing D is incurred only once, regardless of the number of subsequent queries."

**11. Retrieval-aware prefix sharing.** KaleidoKV abstract: "plans evidence orders across the batch and controls when requests enter the engine while preserving each request's evidence set and content." Sorting paper abstract: "the order chosen for those pieces determines how much computation can be shared … reduces prefill by 17-36% against production RAG ordering". CacheWeaver (full-text grep): "ordering affects prefill rather than decode". No hit for "union of / superset / full document" as a shared alternative in the four texts.

**13. Token Tax, 2606.20898** abstract: "Long-context prompting achieved the highest correctness (73.1% vs. 65.4% for semantic RAG), but at 26 times the per-query token cost." No caching model (single passing mention of "caching"). RAGO §5.2: "RAG is significantly more efficient than processing the entire long context as a prompt" (1M-token context, no cache reuse, no concurrency).

**14. Engine gates.** TensorRT-LLM docs (fetched): "When unset, a group with full multi-head attention shares only if it saves enough KV reads; a GQA group always shares." vLLM RFC #76280 (opened 2026-12-21, open): "Multi-level cascade: wire FlashInfer's cascade wrapper in `FlashInferImpl`, gated by group fan-out / prefix length." Neither mentions RAG or context choice.

## 3. Task B

| | (1) decided at run time, by what | (2) decode under concurrency in cost/eval | (3) shared part read once per step | (4) retrieval / shorter private context / compression as an alternative | (5) what is left of the candidate |
|---|---|---|---|---|---|
| Hydragen 2402.05099 | Nothing. User marks the shared part; dynamic detection is future work. | Yes: throughput vs batch size (up to thousands) and prefix length; attention-only and end-to-end. | Yes (prefix attention as one matrix–matrix product). | None. Only the opposite hint: more context becomes affordable. "Long document retrieval" in App. D.3 is the name of the QA task. | The choice of context and any rule in m; a crossover against retrieval. |
| RelayAttention 2402.14808 | Nothing about using RA or not; batching is dynamic (batch sizes 1–32 by load). Analytical speedup Eq. (10) in b, s, c. | Yes: decode phase only ("we focus our investigation on the autoregressive generation phase"), request-rate sweeps. | Yes. | Compression of the system prompt is mentioned in related work as needing finetuning; no retrieval comparison. Limitation gives a ratio rule (gain fades when private context is ~2× the shared one). | The decision and the measurement. Note: m* ≈ s/k is a one-line corollary of Eq. (8)–(9); the paper does not draw it. |
| PAT 2511.22333 | Yes: per-batch pack scheduler (profit model in memory reads; merge if 4·s_j > l_u), online tile selector, lazy update. | Yes: kernel benchmarks over batch configs and end-to-end online serving on traces. | Yes ("reduce redundant global memory accesses"). | None. RAG only as a source of prefixes; "compress" only for MLA-type architectures. | Everything about which context to send; PAT decides only how to execute a given batch. |
| Read Once, Answer Many 2611.15130 | P (streams per request) chosen offline on a calibration seed; no online rule; suggests falling back to standard batching. | Yes: Q questions × L tokens, 64–256 questions, 8k–16k documents; continuous batching table. | Yes ("every step reads the shared document once for all P streams"). | None as an alternative. Batch prompting is compared (answers interact). Retrieved documents named as a kind of shared prefix. | The share-vs-select decision, the online gateway, the crossover against a 3k-token retrieval; it does show the sign can flip with few questions and small KV. |

## 4. Task C

- Preble 2407.00023 (grep + abstract): schedules requests to GPUs by prefix reuse vs load (exploit/explore); no retrieval/pruning rule; no hit for crossover/break-even/compress.
- BatchLLM 2412.03594 (grep): groups requests of a large offline batch by global common prefix; "compresses the multi-level prefixes into a single level prefix"; no context choice, no rule in the number of sharers beyond grouping.
- CoDec 2505.17694, IPPD 2609.05707 (grep): no retrieval/compression alternative. IPPD notes that with few questions per context the baseline with prefix caching "fails to provide a substantial throughput increase, likely due to the short average context length".
- Token Tax 2606.20898: static RAG vs long context, 26× token cost; no caching, no concurrency.
- Don't Break the Cache 2601.06007 (grep): API cost/TTFT of caching strategies in single agent sessions; no concurrency in any rule.
- Mark Now, Sweep Later 2612.28038 (grep, §"Several sessions at once", App. B): rent-or-buy rule per session; concurrency appears only as a robustness replay ("Replayed four at a time (Table 6), the rules keep their order") and as memory pressure (evictions counted as rent). The rule has no number-of-sharers term and no decode-step term ("0.2% on decode time per token").
- Residency Is Not Enough 2612.11419 (grep): rewrites vs evictions under concurrent sessions sharing one cache; no "prune vs keep" rule in the number of sharers.
- CADOC 2609.37012 (abstract only): EOQ batching of context edits, single session.
- Evaluating KV-Cache Eviction Policies… Shared System Prompt 2612.00909 (abstract only): the nearest statement with sharers in it — "Under prefix caching, keeping the whole prefix costs no extra memory per session" — is about MEMORY (never evict the shared prefix), not decode time and not retrieval.
- Result for C: no source states a "prune vs keep cached" rule that depends on the number of concurrent sharers or on decode-step cost.

## 5. Queries run

arXiv API (export.arxiv.org, sorted by date). "—" = nothing relevant returned.
1. all:"cache-augmented generation" → 2412.15605, 2505.08261
2. all:"prefix sharing" AND all:retrieval → 2609.13692
3. all:"shared prefix" AND all:RAG → 2611.19253, 2510.10129
4. abs:"KV cache" AND abs:RAG AND (concurrent OR batch OR batching) → 2610.18925, 2502.15734
5. abs:"long context" AND abs:RAG AND (throughput OR "serving cost" OR concurrency) — 
6. abs:"prompt caching" AND (retrieval OR RAG OR compression) → 2607.15516, 2607.12161, 2603.04814, 2606.13361
7. abs:"same document" AND ("KV cache" OR prefix) AND (questions OR queries) → 2612.28039
8. abs:"cache-augmented" AND (retrieval OR RAG) — (same as 1)
9. abs:"break-even" AND ("KV cache" OR "prompt caching" OR "prompt cache" OR "prefix cache") → 2603.04814
10. abs:crossover AND (KV cache / prompt caching / prefix caching) AND (retrieval OR RAG OR compression) → 2609.17564, 2607.15516
11. "query grouping"/"request grouping"/"group queries" AND RAG AND (cache OR prefix) — (2505.01164 is vector-search grouping)
12. "retrieval-augmented" AND batch AND ("shared context"/"shared prefix"/"shared documents"/"prefix sharing"/"overlapping documents") → 2611.19253
13. ("context compression"/"prompt compression"/"context pruning") AND ("prompt caching"/"prefix cache"/"KV cache reuse"/"cache invalidation") → 2607.15516, 2412.10319
14. "multi-query" AND ("same context"/"shared context"/"same document") AND (inference OR decoding) → 2504.13171
15. (representative OR union OR merged OR merge) AND "KV cache" AND (retrieved OR retrieval) AND (queries OR batch) → 2505.10951, 2609.11209
16. "document question answering" AND ("KV cache"/"prefix caching"/"prompt caching") —
17. ("multiple questions"/"many questions"/"multiple queries") AND ("same document"/"shared document"/"shared context"/"same context") AND LLM AND (cost/throughput/latency) —
18. "retrieval-augmented" AND ("load-aware"/"under load"/"system load"/"resource-aware") AND (number of chunks / context length / configuration / retrieval depth) —
19. ("long-context") AND (RAG OR retrieval) AND (router/routing/route) AND (cost OR latency) → 2609.35831, 2605.10235, 2407.16833, 2609.17564 (all route on query/confidence/length, none on load)
20. ("shared prefix"/"prefix sharing") AND (decode/decoding) AND attention AND (memory OR bandwidth) → known kernels only
21. "cache-friendly" AND (RAG/retrieval/context) AND (KV/prefix/"prompt cach") —
22. (amortize/amortized/amortization) AND ("KV cache"/"prompt caching"/prefill) AND (queries/requests) AND (document/context) → 2506.06266 (Cartridges)
23. title "cache or / to cache / cache versus …" AND LLM AND (retrieval/compression/RAG) — (noise)
24. ("prefix caching"/"prompt caching"/"KV cache") AND ("long-context"/"full context"/"full document") AND RAG AND (cost/economics/throughput) —
25. ("multi-tenant"/"multi-user"/"multiple users") AND ("same document"/"shared document(s)"/"shared context") AND ("KV cache"/"prefix cach"/LLM) —
26. ("context selection"/"context pruning"/"passage selection") AND ("prefix cache"/"prefix caching"/"KV cache reuse"/"cache reuse") AND (trade-off/tension) —
27. (decode/decoding) AND "memory bandwidth" AND (shared prefix/context/document) AND (policy/scheduler/gateway/admission/"cost model") — (0 results)
28. (subagent/fork/forking) AND (prefix/prompt/KV cache) AND context AND (summary/brief/inherit/compact/"fresh context") → 2611.35172 (launch policy; not this decision)
29. parallel AND "shared context" AND (KV cache/prefix) AND (break-even/crossover/"pays off"/"cost model") — (0 results)
30. (RAG) AND (SLO/overload/"load shedding"/"arrival rate") AND (context length/budget/top-k) AND adaptive — (0 results)
31. ("concurrent requests"/"concurrent queries"/"concurrent users") AND ("same document"/"same context"/"shared context"/"shared document"/"common context") AND LLM —
32. ("common-context"/"shared-context") AND "question answering" AND (throughput/decoding) AND (retrieval/RAG) — (0 results)
33. ("KV cache"/"prefix caching") AND ("retrieval granularity"/"coarse-grained retrieval"/"document-level retrieval"/coarser) AND (reuse/"cache hit") —
34. "token reduction" AND cache AND cost AND (agent/RAG) → 2607.12161
35. ("cache-hostile"/"cache-unfriendly"/"breaks the cache"/"invalidates the cache") AND (retrieval/RAG/compression/pruning) → 2609.37012
36. ("query-agnostic"/"query-independent") AND (prefix cach/prompt cach/cacheable/KV cache reuse) AND (compression/selection/retrieval) AND (multiple queries/across queries/requests) — (0 results)
37. ("batch prompting"/"multi-question") AND (retrieval/RAG) AND (shared/"same context") —
38. ("semantic operators"/"semantic query"/"document analytics") AND (prefix/KV cache/prompt cach) AND (optimizer/"cost model") —
39. ("multiple/many/several questions"/"multi-question") AND ("long document"/"same document"/"per document") AND (prefix cach/KV cache/prompt cach/shared prefix) —
40. all:retrieval AND all:"prefix sharing" AND all:concurrency — (0 results)

Web search (generic queries):
W1 "cache-augmented generation" versus RAG break-even number of queries per document KV cache cost → blogs, no break-even
W2 RAG batching "shared prefix" retrieved documents grouping queries KV cache reuse scheduling → ContextPilot, CacheWeaver, RAGCache
W3 adaptive hybrid router between CAG and RAG based on load concurrency throughput → 2609.17564; nothing load-based
W4 "prompt caching" vs RAG cost break-even "queries per document" → blog analyses, 2601.06007
W5 batch RAG concurrent queries union of retrieved chunks shared context single prefix KV cache → SubGCache
W6 "context compression" OR "context pruning" vs "prompt caching" trade-off … concurrency sharers decode cost → 2607.15516, 2612.00909
W7 "long context" vs RAG serving throughput concurrent users same document prefix caching → RAGO; no crossover
W8 vLLM OR SGLang OR llama.cpp discussion RAG vs full document prefix cache many users … —
W9 "RAG" "full context" "KV cache" self-hosted "concurrent" users same document … blog benchmark —
W10 RAG serving adapt number of retrieved chunks to system load GPU memory scheduling → METIS
W11 "batch" RAG "shared retrieved" context multiple queries one prompt "union" → SubGCache only; no text-RAG union found
W12 Hydragen OR "cascade attention" … implication RAG "longer shared context" instead of per-request retrieval — (only Hydragen itself)
W13 CAG vs RAG "concurrent" requests throughput … crossover → CAGE (WPerformance 2026); no crossover
W14 "when to use RAG vs" "prompt caching" … break-even formula — (blogs; no verifiable formula)
W15 github vllm OR sglang OR llama.cpp issue "shared prefix" decode "many users" same document RAG … —
W16 RAG "cache hit" "retrieval granularity" coarser chunks OR "whole document" … —
W17 "memory bandwidth" decode "shared prefix" "number of requests" threshold gate "cascade" attention → TensorRT-LLM docs, CoDec, RKSC 2606.09937
W18 "RAG" "cache-hostile" OR "cache-unfriendly" OR "kills prefix caching" … —
W19 "query-agnostic" context compression "shared across queries" … crossover number of queries → KVzip
W20 (extended) "prefix caching" "RAG" "number of concurrent" … decision policy gateway router "shared KV" document QA multi-user —
GitHub issue search API (unauthenticated): G1 vllm "cascade attention shared prefix" → RFC #76280 and kernel PRs; G2 llama.cpp "shared prefix slots same document decode" — (only a rerank feature request #33324); G3 sglang "shared prefix decode attention many requests same document" —; G4 "RAG versus full document shared KV cache concurrent requests crossover" —; G5 vllm RAG "prefix caching" full document instead of retrieved chunks —.

## 6. What I could not verify

- Towards AI post "How prompt caching changes the cost of RAG" (https://pub.towardsai.net/how-prompt-caching-changes-the-cost-of-rag-68d147a3ebbb): HTTP 403. Search SNIPPET only says it computes a break-even on API prices ("you break even at one cache hit"; RAG $120 vs cached long context $300 at 10,000 queries). Not read; no quote taken from it.
- SitePoint "long context vs RAG 1M token windows" (403) and DigitalOcean "prompt-caching-cost-break-even" (body not returned): snippet level only.
- CAGE (WPerformance 2026): abstract only; whether it runs concurrent load is unknown.
- KVzip, CADOC, GraniKV, 2612.00909, REVA 2609.11209, CacheSmith 2610.18925, Tessera 2609.32999, 2612.28039: abstract only (CacheSmith/Tessera decide KV recomputation/routing under load, not context choice, per abstracts).
- TensorRT-LLM docs and vLLM RFC #76280 were read through a fetch summariser, not raw; the quoted sentences are as returned by it.
- I did not search Semantic Scholar / Google Scholar / OpenReview / ACL Anthology directly; conference-only papers without arXiv versions could be missed. llama.cpp discussions (not issues) were not searchable through the API used.
- The vLLM cascade-attention gate (≥256 tokens, ≥8 requests) given in the task was not re-checked.

## 7. Judgement

**Partly published; the exact decision was not found.** After 40 arXiv queries, 20 web searches and 5 GitHub searches I found no source that chooses between keeping the full document shared in KV and per-question retrieval as a function of the number of concurrent askers, and none that measures a crossover m* on decode time. But the claim is thin once the neighbours are lined up: (a) the crossover is a one-line corollary of RelayAttention's published per-step memory-access law (Eq. 8–10: share costs s + b·c, select costs b·(k + c), so share wins when b > s/k), and Hydragen/Read-Once already show measured flat-in-prefix-length decode at high batch; (b) "cache the whole document vs query-aware selection" already has a published crossover model with crossover counts that scale with the compression ratio (2607.15516: N ≈ 5.6–12.2 for r = 2–8), only in API dollars and sequential calls instead of decode time and concurrent sharers (different numbers from the candidate's m* ≈ r, because the API law has a write premium and a 0.1× read price rather than a read-once decode law); (c) the UNION option is published as SubGCache (union of retrieved contexts per query cluster, KV computed once, with the reuse-vs-prompt-length trade-off), only for graph RAG, prefill/TTFT and a hand-set cluster count. What remains new is narrow: an online gateway rule in m for a self-hosted, bandwidth-bound engine, its measurement (including thinking-model decode lengths and llama.cpp slots), and the three-way comparison including a text-chunk union under read-once decode. A reviewer would cite against it: **(1) Cache-Aware Prompt Compression, arXiv 2607.15516** (crossover between caching the full document and query-aware selection), **(2) RelayAttention, arXiv 2402.14808** (cost law from which m* follows, plus "the shared prefix is much cheaper than request-specific contexts"; Hydragen 2402.05099 / Read Once, Answer Many 2611.15130 as the measured versions), and **(3) SubGCache, arXiv 2505.10951** (shared union of retrieved contexts across batched queries). METIS 2412.10543 would be the fourth, for "context amount chosen from a live load signal".
