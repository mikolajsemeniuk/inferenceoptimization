# Prior-art check: three ideas on context length and batched decoding

Date of search: 2026-12-23. Sources: web search, arXiv API (keyword and id lookups), arXiv PDFs converted to text, Semantic Scholar (mostly rate-limited, see "Searches I could not run").

## Bottom line

| Idea | Verdict | Confidence |
|---|---|---|
| A. Read once, think on notes | **Core taken** (a paper from 2026-12-17 makes the same argument); the serving measurement and the load rule are only partly taken | High that the core is published; medium that the remainder is free |
| B. Context-length-aware admission and scheduling | **Taken** in all main parts; only a narrow single-server variant remains | Medium-high |
| C. Benchmark claim (decode cost of prompt length grows with concurrency) | **Mostly taken**; two sub-claims remain unmeasured in print | Medium-high |

None of the three is free as stated. The strongest remaining angle is a measured, engine-free version of A with a load rule, positioned as a follow-up to "Closed-Book Thinking".

How to read the evidence: "read" means I opened the PDF text and checked the passage; "abstract" means I only saw the abstract. Dates are as returned by the arXiv API; a few ids do not match their listed month and I did not resolve that.

---

## Idea A — read once, think on notes

### Closest works

1. **Closed-Book Thinking: Cutting the Decoding Cost of Long-Context Reasoning with Notes** (2026-12-17, arXiv 2612.28085) — read. A tool call records notes from the document; the engine then hides the document and skips its KV blocks for all remaining steps, so thinking runs on notes only.
   - Same starting observation, almost word for word: "every generated token reads the document's KV cache, even after the model has found the facts it needs", and long inputs and long reasoning "compound one another".
   - Targets thinking models: on Qwen3.6-27B with thinking, 0.19× modeled decode time zero-shot and 0.17× after training, at vanilla accuracy after training (83.5% zero-shot vs 87.3% vanilla).
   - States that prefill and prefix caching are unchanged, and that decoding dominates once the cached document KV is reused across questions.
   - Limits it admits: cost is modeled with a large-batch roofline, "not measured in wall-clock time"; hidden KV blocks stay allocated; it needs a vLLM plugin; best results need fine-tuning.
2. **Language Models Can Control Their Own Attention (Declarative Attention)** (2026-09-02, arXiv 2609.02737) — abstract. The model declares which context region to read; the engine skips the rest of the KV cache. Source of the roofline cost model used by Closed-Book.
3. **CoMem: Context Management with a Decoupled Long-Context Model** (2026-05-29, arXiv 2605.30842) — read. A separate memory model summarises long agent history so the agent decodes over a short context; motivated by decode latency under high throughput, and shows the speedup grows with concurrency (1.02× at 16, 1.70× at 64).
4. **METIS: Fast Quality-Aware RAG Systems with Configuration Adaptation** (2024-12-13, SOSP'25, arXiv 2412.10543) — read. Chooses per query between putting all chunks in one prompt ("stuff") and summarising chunks first then answering ("map_reduce"), and picks the option that fits the currently free GPU memory. This is a load-aware switch between full context and summarise-then-answer.
5. **Focused Chain-of-Thought** (2025-11-27, arXiv 2511.22176) — abstract. Extracts the essential information into a short structured context, then reasons only over it; reports 2–3× fewer generated tokens. Short arithmetic problems, no serving argument.
6. **Notes Writing for iterative RAG** (2025-05-22, arXiv 2505.16293), **Chain-of-Note** (2023, arXiv 2311.09210), **RECOMP** (2023, arXiv 2310.04408), **CompAct** (2024, arXiv 2407.09014), **Refiner** (2024, arXiv 2406.11357), **Highlight-Then-Summarize** (2026-09-25, arXiv 2609.31382), **ALR²** (2024, arXiv 2410.03227) — abstracts. All write notes or a summary from the documents and answer from that. Motivation is quality or token count, not batched decode cost.
7. **Cache-Aware Prompt Compression** (2026-07-17, arXiv 2607.15516) — read in part. States that query-aware compression produces a different prefix per query and so invalidates the prefix cache; proposes query-agnostic compression plus explicit cache control. Cost model is API price, not decode speed.
8. **KV eviction after reading**: H2O (2306.14048), SnapKV (2404.14469), FastKV (2502.01068), KV-Compress (2410.00161), KVzip (2505.23416) — abstracts, KV-Compress read in part. They drop most document KV after prefill, which also cuts per-token reads; KV-Compress reports up to 5.18× throughput from larger decode batches. They need engine support and are lossy at the KV level.

Also relevant to the motivation: **Reasoning Shift** (2026-04-01, arXiv 2604.01161) reports that reasoning models think up to 74% less when the problem sits inside a long context, which supports thinking on isolated notes for quality reasons. In practice, agent frameworks already issue their summary call on top of the cached prefix (found as open-source pull requests and issues, not papers).

### What remains unclaimed

- **A wall-clock measurement under real concurrency.** Closed-Book models cost; nobody I found measured notes-then-think on a live batched server with per-slot tokens/s.
- **An engine-free version.** Two plain requests on a stock server (no plugin, no fine-tuning). This is weaker as a novelty claim, because it is the RECOMP / Chain-of-Note pipeline with a new motivation.
- **The load rule** (skip phase 1 when few slots are busy). Partly anticipated: METIS switches on free GPU memory, CoMem shows the concurrency crossover, Closed-Book gives a break-even share of KV reads. None states an online rule keyed on busy slots.
- **Notes written with thinking off**, and actually freeing the document KV in phase 2 (Closed-Book keeps it allocated).

### Verdict

**Core taken; remainder partly taken.** The contribution "thinking tokens should not pay the document's per-token cost, and this stays compatible with prefix caching" was published six days before this search. A paper on idea A would have to be framed as measurement plus a load-adaptive policy on top of Closed-Book, and must cite Closed-Book, CoMem and METIS.

---

## Idea B — context-length-aware admission and scheduling

### Closest works

1. **CascadeInfer: Length-Aware Scheduling of LLM Serving** (2025-12-22, arXiv 2512.19179; an earlier title "L4" appears in Semantic Scholar) — read. Partitions instances into length-specialised groups and migrates requests between them, because decode iteration latency is attention-dominated and mixed-length batches are slow (1.1–2.1× kernel latency at equal total tokens). Its cost model has a per-iteration term linear in sequence length. Reports up to 67% lower latency and 69% lower tail latency. Multi-instance only.
2. **Aladdin: Joint Placement and Scaling for SLO-Aware LLM Serving** (2024-05-11, arXiv 2405.06856) — read. Models decode iteration time as `t_d = (k2·l_ave + c2)·b + c3`, i.e. linear in batch size times average context length, and caps the total context length per batch to meet the decode SLO when placing requests. This is our step-time formula used as a placement constraint, in 2024.
3. **Andes** (2024-04-25, arXiv 2404.16283) — read. Token-level preemptive scheduler formulated as a knapsack where a request's weight is its context length; long-context requests are deprioritised. It notes token latency depends on batch size and total tokens in the batch, then drops the total-tokens term as an approximation.
4. **Medha** (2024-09-25, arXiv 2409.17264) — read. Length-Aware Relative Slack scheduler against convoy effects from long-context requests; says decode latency grows linearly with sequence length. Its convoy problem is mainly prefill; decode is handled by KV-cache parallelism across GPUs, not by ordering.
5. **PEACE (earlier PecSched)** (2024-09-23, arXiv 2409.15104) — read. Prioritises short-input requests, gives them dedicated decode replicas, and co-locates long-request decode with short-request prefill. Segregation by input length, motivated mostly by head-of-line blocking.
6. **Lightweight Scheduling Policies for Continuously Batched LLM Serving** (2026-10-11, arXiv 2610.15899) — read. Compares eight policies on one GPU; shortest-prompt-first with aging is the strongest practical baseline. Prompt length is used as a proxy for job size, not for decode interference.
7. **Token-Budget-Aware Pool Routing / Dual-Pool Token-Budget Routing** (2026-03/04, arXiv 2604.09613, 2604.08075) — abstracts. Route each request to a short-context or long-context pool by estimated token budget; motivation is memory configuration and concurrency, 17–42% fewer GPU-hours.
8. **VelServe** (2026-11-13, arXiv 2611.18392), **SLAI** (2025-08-01, arXiv 2508.01002), **LAPS** (2026-01-04, arXiv 2601.11589), **FastServe** (2023, arXiv 2305.05920) — abstracts. All use the known prompt length as a scheduling key, for prefill time or time to first token.

Not using prompt length as the key: Fu et al. learning-to-rank (2408.15792), S3 (2306.06000) and SSJF (2404.08509) use predicted output length; VTC (2401.00588) counts input and output tokens for fairness; Llumnix (2406.03243) balances memory load; the Intelligent Router (2408.13510, read) penalises mixing but found decode iteration time "varies slowly" with total tokens and attributes the penalty to prefill.

One counter-measurement: **Inference for Reasoning Models** (2026-11-07, arXiv 2611.10845, read in part) found that adding 8 concurrent long requests inflated short-request latency by only 2–7% on its engine. Its "long" requests were 800 tokens, so it does not test our regime, but it shows the effect is engine- and length-dependent.

### What remains unclaimed

- A **single-server** gateway that segregates in time (not across instances) by context length, with an explicit rule based on the slowdown a request inflicts on its co-batched neighbours.
- Evaluation on a reasoning workload, where long thinking multiplies the externality.

Both are increments on CascadeInfer and Aladdin, not a new idea.

### Verdict

**Taken.** Prompt length as a scheduling key is common, and two papers (Aladdin, CascadeInfer) use it specifically because of decode-time cost. A new paper here would be a single-node engineering variant.

---

## Idea C — benchmark claim

### Closest works

1. **CoMem** (2026-05-29, arXiv 2605.30842) — read. Its profiling figure shows exactly our effect: at batch 1, time per output token does not scale with context; at batch 16 it grows linearly past ~8K tokens; at batch 64 it is linear throughout. It also states that the point where compressed context beats full context "depends on the serving regime": comparable at concurrency 16, faster past ~25K tokens at 32, past ~12K at 64.
2. **SLIM: Saturation-Aware Lightweight Performance Modeling** (2026-07-31, arXiv 2607.29575) and **Mind the Memory Gap** (2025-03-11, arXiv 2503.08311) — read in part. GPU profiling on vLLM showing throughput saturation comes from decode attention and is driven by "active context" (sum of input plus generated tokens over the batch), not by batch size alone.
3. **Tokenomics 1** (2026-11-11, arXiv 2612.19087) — read. Roofline formula for per-user speed, `tokens/s ≈ BW / (W_bytes + B·L·κ)`, and the statement that larger batches reach the context-length decline sooner. Same functional form as our fit.
4. **Aladdin** (2024, arXiv 2405.06856) — read. Measured decode iteration time linear in batch size × average context length; at batch 1 "nearly constant".
5. **Prompt Compression in the Wild** (2026-04-03, arXiv 2604.02985) — read in part. 30,000 queries measuring whether compression overhead is paid back; up to 18% end-to-end speed-up. All at **batch size one**.
6. **Less is More / CORE** (2026-04-27, arXiv 2606.20571) — read in part. Measures time to first token of compressors as concurrency rises on an edge device; not decode speed of the served model.
7. **METIS** (2024, arXiv 2412.10543) — read. The best number of retrieved chunks is chosen per query given currently free GPU memory, i.e. a context budget that depends on load.
8. **KV4-RL** (2026-10-10, arXiv 2610.14448) and **The KV Cache Is the New Memory Wall** (2026-09-25, arXiv 2609.30854) — abstracts, the second read in part. KV4-RL reports that under sustained concurrency KV-cache quantization accelerates much more than weight-only quantization. The second derives the context length where KV traffic overtakes weight traffic.

Also: **Cartridges** (2025, arXiv 2506.06266, read in part) reports peak throughput of an 8B model dropping 77× when context grows from 1k to 120k tokens.

### Shared-prefix attention work and how it relates

- **Hydragen** (2402.05099), **Bifurcated Attention** (2403.08845), **RelayAttention** (2402.14808), **ChunkAttention** (2402.15220): all start from the same fact as us — in a large batch, decode is bottlenecked by reading the prefix KV once per sequence — and remove the redundancy when the prefix is **shared** across the batch. Bifurcated Attention reports 2.1× at 16 sequences and 6.2× at 32 for contexts over 8k tokens.
- **BatchLLM** (2412.03594): groups requests with a common prefix for offline batch jobs and reuses the prefix KV; a batching and cache-management contribution.
- **Requests of a Feather / Feather** (2026-05-07, arXiv 2605.06046, read in part): smaller prefix-homogeneous batches beat larger mixed ones because of KV-read locality.
- Relation to our ideas: they already document that the decode cost of a long prefix grows with batch size. They only help when slots share the same document; with a different document per slot they give nothing, and that is the case A and C address. If all 12 slots read the same 14k document, this family removes most of the cost without notes.

### What remains unclaimed

- **Token-level prompt compression (LLMLingua class) evaluated under concurrency.** The one systematic latency study runs at batch size one. A measured "slower at 1 busy slot, ~2× faster at 12" result is not in print for this class; CoMem shows the same crossover for summarisation-based context management.
- **The best context budget as an explicit function of busy slots**, with quality on the other axis. METIS adapts to memory, not to decode speed.
- **A long prompt cancelling the gain of weight quantization**, as a measured end-to-end result. It follows from the roofline and is implied by KV4-RL, but I found no paper that states and measures it directly.
- The specific stack (llama.cpp slots, unified memory, a thinking model). This is a replication setting, not a novelty.

### Verdict

**Mostly taken.** The headline mechanism and its concurrency dependence are published several times, with the same formula. The benchmark can still contribute the three measured gaps above, but as a confirmation study.

---

## Searches I could not run or that were limited

- **Semantic Scholar public API**: rate-limited (HTTP 429) on about 9 of 11 queries despite backoff. The two that succeeded found CascadeInfer and Closed-Book Thinking, so more hits there are possible.
- **Google Scholar, OpenReview, ACL Anthology, conference proceedings search**: not queried directly; covered only through web search results.
- **WebFetch on arXiv PDFs** returned binary; I downloaded PDFs with curl and converted them with pdftotext instead. One PDF (2604.09613) failed to download, so that paper is abstract-only.
- **Full text** was read only for the papers marked "read"; the rest are judged from abstracts.
- **Engine issue trackers and practitioner blogs** (llama.cpp discussions, vLLM issues) were not searched systematically; web search surfaced only a few.
- arXiv keyword search is literal, so papers using different wording for the same idea can be missed. Closed-Book Thinking was missed by six arXiv keyword queries and found only through Semantic Scholar.
