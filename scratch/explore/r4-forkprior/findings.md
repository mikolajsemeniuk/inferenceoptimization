# r4-forkprior: is "slot forking" new? (adversarial prior-art check, 2026-12-25)

## Verdict in five lines

* As a **method** it is not new. The effect (a shared prefix read once per decode step for many different continuations) is published since 2024 (Hydragen, RelayAttention, ChunkAttention, cascade inference), online in vLLM at ASPLOS'26 (PAT, with Qwen3-8B), and for exactly "many questions, one long document" in 2026-11 (Read Once, Answer Many).
* On **llama.cpp itself** the mechanism is also taken: the old server shared a system prompt across all slots by `seq_cp` from 2023 to 2024; PR #30970 (`--slot-attach`, opened 2026-10-22) shares prefix cells between sessions with different continuations and reports a decode gain; PR #32358 "server: allow shared-prefix prompt across slots" was **merged on 2026-12-17**. Build b12444 (2026-11-16) predates it, so the "one-line change" is already obsolete upstream.
* vLLM mainline had a read-once path ("cascade attention") from v0.7.0 (2025-01) to v0.31; it was made opt-in in v0.18.0 (2026-03) and **removed in v0.32.0 (2026-10)**. Stock vLLM and SGLang today share blocks in memory but read them once per sequence.
* Still unclaimed, narrowly: (i) the two-level measurement on a current slot engine (own copies 125 ms, shared cells through `kv_rows` 66 ms, shared cells through the dense mask 51 ms, one slot 44 ms) with its code-level explanation, and the fact that upstream's new sharing is gated on `kv_rows`, so upstream gets only the smaller gain; (ii) a fitted step law with a unique-cell term on a bandwidth-bound unified-memory device; (iii) thinking-length outputs under sharing; (iv) the crossover against per-question retrieval as a function of sharers.
* Probability a workshop / systems-track reviewer accepts it as (a) a new method: **about 5%** (3-8%); (b) a new measurement / engineering contribution inside a benchmark paper: **about 55%** (45-65%).

How sources were read. arXiv papers: PDF downloaded to `papers/`, converted with `pdftotext`, relevant sections read; every arXiv id below was fetched or confirmed through the arXiv API. vLLM, SGLang and llama.cpp code: raw files fetched at the named tags and grepped by me ("source verified"). GitHub PR / issue / discussion pages: read through a fetch tool that summarises the page, so quotes from them are as returned by that tool ("via fetch tool"). "Snippet" = seen only in a search result or a citation.

## Table: the closest sources

| # | Source | Level read | What it does | What it leaves |
|---|---|---|---|---|
| 1 | **PAT**, arXiv 2511.22333 (ASPLOS'26) | read (intro, motivation, evaluation, discussion, related work) | Prefix-aware decode attention kernel, vLLM v0.9.0 plugin (`VLLM_ATTENTION_BACKEND=PAT`). Packs queries that share KV blocks so shared blocks are loaded once; multi-level prefixes; continuous batching. **Online** traces (toolagent, conversation with a 2.5k system prompt), **Qwen3-8B** and Llama-3-8B on A100: mean TPOT -17 to -93% at the same request rate; attention latency -53.5% on average. States that vLLM / SGLang prefix reuse "can not leverage intra-batch shared prefixes to reduce global memory accesses". Also shows the two-level pattern: storing shared blocks in one physical place (their "RelayAttention++") already cuts latency by 67% through L2 reuse but stays 1.7x slower than read-once packing. | Data-centre GPUs only; custom CUDA kernel (3k lines); no llama.cpp, no unified-memory device; thinking not mentioned; no comparison with retrieval. |
| 2 | **Read Once, Answer Many**, arXiv 2611.15130 (2026-11-11) | read (all sections except appendices) | P questions about one document decoded as P streams of one request, stream-id mask inside the SGLang Triton kernel (the same idea as llama.cpp's sequence-id mask over a unified buffer). 8k-16k documents, 64-256 questions: 3.7x (A100) and 5.9-6.0x (A6000) on CodeLlama-7B (MHA); **only 1.3-1.9x on GQA Qwen2.5 models**; gain falls from 3.6x to 1.9x when answers grow from 128 to 1024 tokens; slower than stock FlashInfer on LooGLE (234-token answers). States that stock SGLang and vLLM store the document once but "every step reads the document once per question". | **Offline only** ("serving requests as they arrive ... we leave to future work"); greedy; one backend; data-centre GPUs; no thinking model; no retrieval comparison. |
| 3 | **Hydragen**, arXiv 2402.05099 | read (intro, background, 4.3, discussion; tables skimmed) | Splits attention into shared-prefix part (batched, matrix-matrix) and suffix part. Up to 32x end-to-end over vLLM (CodeLlama-13b, 8xA100); prefix 1K -> 16K costs < 15% throughput at large batch while baselines lose > 90%; 256 questions on a 20k document faster than the FlashAttention baseline does 64. Says vLLM "avoids redundant prefix storage but not redundant prefix reads". | Static batches, no online serving; short outputs (128-256 tokens); no edge device. |
| 4 | **RelayAttention**, arXiv 2402.14808 | read (abstract, 3.3-3.4, 4.1-4.3, limitations, impact) | Shared system prompt read "from DRAM exactly once for a batch"; integrated into vLLM; **interactive serving with Poisson arrivals**: up to 2.2x sustainable request rate, Llama2-7B, A40 / A100. Gives a **memory-access count in which the shared prefix is counted once** (Eq. 8-10: without, `b(s+c)d`; with, `sd + bcd`). Impact statement: "the shared prefix is much cheaper than request-specific contexts ... may encourage ... longer system prompts". | Single static system prompt filled offline; limitation stated by authors: no help at batch 1, "suitable for cloud-serving", gain shrinks when request-specific context is about 2x the prefix. |
| 5 | **vLLM cascade attention**, PR #11635 (merged 2025-01-01) and source at tags v0.7.0 ... v0.36.0 | PR via fetch tool; **source verified** | Mainline vLLM V1 computed attention over the prefix common to **all** running requests once per batch. Gate (`use_cascade_attention`): common prefix >= 256 tokens, >= 8 requests, no sliding window, and a rough cost model against FlashDecoding. `disable_cascade_attn` default `False` in v0.9-v0.17, **`True` from v0.18.0 (2026-03-20)** ("preventing potential numerical issues"), and in **v0.32.0 (2026-10-18)** "cascade attention has been removed". No benchmark in the PR. | Only an all-batch common prefix; no measurement published by the maintainers; gone from current releases. |
| 6 | **Cascade inference** (FlashInfer blog 2024-02-02) and **FlashInfer**, arXiv 2501.01005 | blog via fetch tool; paper: sections on composable formats and parallel generation read | Kernel-level: up to 31x over vLLM PagedAttention at a 32k shared prefix, batch >= 128, on H100. Integrated in MLC-Serving; paper reports 13-17% end-to-end gain for the OpenAI `n` parameter (parallel generation from one prompt) in MLCEngine. | Kernel microbenchmarks; SGLang integration announced but (source verified, main branch) SGLang uses cascade merge only inside speculative-decoding tree verification, not across requests. |
| 7 | **llama.cpp PR #30970** "server : share prompt prefix cells between slots (--slot-attach)" (opened 2026-10-22, open) and **Discussion #30664** (2026-10-16) | via fetch tool | A new session takes the prefix from another slot with `seq_cp`, "which shares the KV cells instead of copying them"; different continuations; idle and busy donors. A40, 4 slots, 3 sessions, 14.1K shared prefix: TTFT 12.8 -> 0.53 s; **decode 60 -> 72 tok/s (+20%), 169 -> 200 (+18%), 95 -> 159 (+67%)**; KV cells 42.9k -> 14.7k. Reason given: duplicates "slow every decode step, because the unified cache scans the cells of all sessions". Independent port on an "RTX Spark N1X" Windows-ARM machine (b12969): TTFT 7.9 -> 0.39 s. | Decode numbers are from before `kv_rows` (#29510), as the author confirmed; only 3 sessions; no mechanism analysis; no step law; no unified-memory decode number; no retrieval comparison. Maintainer (2026-11-15): "cell-sharing is quite a headache". |
| 8 | **llama.cpp PR #32358** "server: allow shared-prefix prompt across slots" (opened 2026-11-15, **merged 2026-12-17**) | via fetch tool; **master source verified** | "Allow a slot to reuse the beginning of a prompt from another slot, even if the other slot is still busy ... process it once and share the KV cells between the 4 slots." On by default under `--kv-unified` (log: "prompt sharing between slots is enabled"). Wall time -16 to -39% on a shared-system-prompt replay; reviewer: 4 requests sharing 12k tokens 13.9 -> 3.5 s; "Decode speed with 60k tokens in context is unchanged". | Needs an active donor task (a released donor's prefix is not shared); **disabled when the model does not use KV rows** (source: reason "the model does not use KV rows"), so it cannot be combined with the dense path; no decode-gain claim. |
| 9 | **llama.cpp before 2025**: server `system_prompt` (source verified at b1500, b3500-b3800; absent at b4000), `examples/parallel`, PR #3228 (2023-09), Discussion #4130 (ggerganov, 2024-01-08) | source verified; pages via fetch tool | The server evaluated the system prompt once on sequence 0 and ran `llama_kv_cache_seq_cp(ctx, 0, i, ...)` for every slot ("assign the system KV cache to all parallel sequences"); different user turns continued from the shared cells. Maintainer: "different sequences can share a common prompt without any extra compute ... All it takes is to assign multiple sequence ids to the common tokens"; "The attention for each sequence is computed over the entire KV cache". | Removed in late 2024; never measured as a decode gain. |
| 10 | **llama.cpp `n_cmpl`**: PR #17775 (merged 2025-12-06), #18663 (2026-01-09), #18789 | via fetch tool; b12444 and master source verified | OpenAI `n`: parent processes the prompt, children get it with `llama_memory_seq_cp`; motivation: process the prompt "exactly once"; context shift disabled because `seq_add` has no copy-on-write. Comment "do not keep context of the child slots - the parent's context is enough" is still in master. In b12444 `server_task::n_tokens_shared` already exists ("the children have their own prompt and only share its first n_tokens_shared tokens"), used for decision / rerank-type tasks. | Identical prompts only for completions; no decode measurement. |
| 11 | **Bifurcated attention**, arXiv 2403.08845 (ICML'24) | abstract + intro | n samples from one context: 2.1x at 16 samples, 6.2x at 32, context > 8k, 7B MHA model. | Single prompt, sampling only; offline. |
| 12 | **vLLM paper**, arXiv 2309.06180 (SOSP'23) | read (4.4, 6.3, 6.4) | Parallel sampling and shared prefixes map logical blocks to the same physical blocks with reference counts and block-level copy-on-write, "similar to ... forking a process". Reports memory savings and avoided prefill. | Decode still per sequence (items 1-3 say so and measure it). |

Further neighbours, shorter:

* **ChunkAttention**, arXiv 2402.15220 — read (intro, 3.3, 4, limitations). Prefix-tree KV cache plus two-phase kernel; 3.2-4.8x over the PagedAttention kernel at 1k-4k shared system prompts on A100. Leaves: data-centre GPU, prefix must be at the start.
* **CoDec** (earlier "FlashForge"), arXiv 2505.17694 (SIGMOD'26) — abstract, intro, parts of evaluation. Prefix-tree decode kernel; 1.9x attention, 3.8x TPOT over vLLM; "gap notably widens on GPUs with lower memory bandwidth" (A6000). Leaves: no edge device, no slot engine.
* **IPPD**, arXiv 2609.05707 (EMNLP'26) — abstract, baselines, limitations. Several questions in one prompt with virtual positions and a mask, HuggingFace; up to 7x; "offline workloads in which the full question set is available in advance".
* **torch-spyre/spyre-inference PR #2019** (opened 2026-12-11, open) — via fetch tool. `SPYRE_ATTN_CASCADE`: reads a decode batch's shared leading pages once on an **LPDDR-based accelerator** under vLLM; "up to 55% on kernel level, 15% E2E"; only when every sequence shares the prefix; "vLLM's scheduler is not prefix-aware".
* **llama.cpp Discussion #21961**, comment of 2026-08-03 — via fetch tool. Prefix aliasing by `seq_cp` under `--kv-unified` (133 lines, server only); L4, 940-token prefix: more slots at the same memory, "At equal `n_parallel` there is no gain"; found the hazard with `--cache-reuse` / `--context-shift`.
* **llama.cpp issue #33324** (2026-11-29) — via fetch tool. Shared query prefix per batch in `/v1/rerank` by `seq_cp`; prefill only.
* **wguerlich/llama-server-slot-patches** (README dated 2026-12-20) — via fetch tool. "Two live sessions with a common prefix keep one physical copy of it"; numbers from "an APU with unified memory" and a CPU; no decode-speed number.
* **llama.cpp PR #29510** (merged 2026-11-02, b12059) — via fetch tool. Introduces `kv_rows` ("each q slice attends to its own list of K/V rows") because the unified cache "pays a big penalty due to having to filter out other sequence tokens from the mask"; multi-sequence prompt processing 2982 -> 8626 t/s. Shared cells are not discussed. `LLAMA_KV_ROWS_DISABLE` is not mentioned on the page; it exists in the source (b12444 `src/llama-context.cpp` line 386, source verified) and I found no web page that mentions it.
* **Prompt Cache** 2311.04934 (read: evaluation setup, future work): TTFT only, "same decoding latency"; names "GPU primitives for sharing attention states across concurrent requests" as future work. **Preble** 2407.00023 (relevant parts): routing for prefix reuse, calls Hydragen orthogonal. **CacheBlend** 2405.16444 and **KVCOMM** 2510.12872 (abstracts + grep): non-prefix reuse, prefill / TTFT only. **Closed-Book Thinking** 2612.28085 (abstract + grep): hides the document during thinking; no sharing across requests. **Tokenomics 1** 2612.19087 (grep of full text): roofline step law per sequence; the words "shared prefix" do not occur. **DeFT** 2404.00242, **BatchLLM** 2412.03594, **TyphoonMLA** 2509.21081, **FoldAttention** 2609.33410 (abstracts): same family of kernels / offline batching. **GraniKV** 2608.15584: **withdrawn** by the authors (error in throughput measurement); do not cite. **FastTree** (MLSys'25): snippet only, through the citations in items 1 and 2.
* RAG against long context: **CAG** 2412.15605 (read: results text) preloads the whole corpus as KV and compares with RAG for one stream; **Token Tax** 2606.20898 (abstract) compares cost per query on APIs. Neither varies the number of concurrent sharers.
* Unified-memory devices: **2611.20289** (abstract) benchmarks vLLM on DGX Spark at concurrency 1-64, no shared prefix; **vllm-mlx** 2601.19139 (abstract) and **2603.04428** (abstract) on Apple Silicon: prefix caching and KV persistence for prefill only. ExLlamaV2's dynamic generator advertises "K/V cache deduplication" (snippet); no decode measurement found. Nothing found for TGI.

## Q1. Do vLLM / SGLang already share KV physically and read the shared part once?

Physical sharing: yes, standard. vLLM maps equal blocks to one physical block with reference counts and copy-on-write (2309.06180; automatic prefix caching docs); SGLang's radix tree does the same at token granularity (2312.07104).

Read once per decode step: **no, not in the stock engines today.** Three independent papers say so and measure it:

* Hydragen: vLLM "avoids redundant prefix storage but not redundant prefix reads"; up to 32x.
* PAT: prefix reuse "can not leverage intra-batch shared prefixes to reduce global memory accesses"; FlashAttention under vLLM loads 4.3-8.7x more KV than the theoretical minimum on real traces (their Figure 6a).
* Read Once, Answer Many: stock SGLang v0.5.22 with FlashInfer reads "the document once per question"; 3.7-6.0x slower than the read-once variant on MHA, 1.3-1.9x on GQA.

So with blocks shared in memory only memory and prefill are saved; the attention kernels are query-centric (one query per thread block) and reload shared blocks per sequence. PAT adds one nuance: sharing the physical location helps somewhat through the L2 cache (their RelayAttention++ baseline), but far from the read-once result.

The exception, which a reviewer may know: vLLM mainline **did** have read-once for the batch-wide common prefix (cascade attention, v0.7.0, 2025-01-27). I verified in the source that it was default-on with a heuristic gate up to v0.17, opt-in from v0.18.0 (2026-03-20), and removed in v0.32.0 (2026-10-18). SGLang main (source verified today) has no cross-request cascade; its cascade merge serves speculative-decoding tree verification only.

## Q2. Who measured the decode-time gain of a shared prefix across different continuations?

| Work | Engine | Gain | Online? | Long / thinking outputs? |
|---|---|---|---|---|
| Hydragen 2402.05099 | own PyTorch engine against vLLM, FlashAttention | up to 32x throughput; 16x attention | offline batches | no, 128-256 tokens |
| RelayAttention 2402.14808 | vLLM fork | up to 2.2x request rate, 2.0x throughput | **yes, Poisson** | ShareGPT outputs up to 2k tokens; authors say gain shrinks with long request-specific context |
| ChunkAttention 2402.15220 | own engine against PagedAttention kernel | 3.2-4.8x kernel | end-to-end evaluation, not a serving trace | no |
| Cascade inference (blog), FlashInfer 2501.01005 | FlashInfer, MLC | up to 31x kernel; 13-17% end-to-end for `n` | no | no |
| Bifurcated 2403.08845 | own | 2.1x at 16, 6.2x at 32 samples | no | no |
| CoDec 2505.17694 | kernel + vLLM comparison | 1.9x attention, 3.8x TPOT | not stated as online | no |
| **PAT 2511.22333** | **vLLM plugin** | TPOT -17 to -93% | **yes, traces, continuous batching** | Qwen3-8B, thinking not mentioned |
| **Read Once 2611.15130** | **SGLang** | 3.7-6.0x MHA, 1.3-1.9x GQA | **offline** (says so) | gain 3.6x -> 1.9x from 128 to 1024 output tokens |
| IPPD 2609.05707 | HuggingFace | up to 7x | offline | short answers |
| llama.cpp PR #30970 | **llama.cpp server** | +18 to +67% tok/s at 3 sessions, 14.1K prefix | sessions arriving one after another | agent prompts; not analysed |
| spyre PR #2019 | vLLM on an LPDDR accelerator | 55% kernel, 15% end-to-end | bench with unshuffled arrivals | no |

Nobody reports the gain for a thinking model with reasoning-length outputs. Two papers state the direction (the gain shrinks as per-request tails grow). The candidate's law already contains this (each sharer still pays 0.61 ms per 1000 own tokens), so this is a data point, not a finding.

## Q3. llama.cpp, bandwidth-bound unified-memory devices, a step law with unique cells?

* llama.cpp: yes, the sharing itself has been done several times (items 7-10 and the discussion comment). A decode-time gain was measured once, in PR #30970 (A40, 3 sessions, before `kv_rows`). After `kv_rows`, the only public statement is a reviewer's "decode speed ... is unchanged" on PR #32358. I found **no** public measurement that separates "shared cells read once per sequence" from "shared cells read once per step", and no mention of `LLAMA_KV_ROWS_DISABLE` anywhere on the web.
* Unified-memory devices: prefix sharing was run on them (an N1X Windows-ARM machine in PR #30970; an APU in the slot-patches repository; Apple Silicon in vllm-mlx), but only TTFT or memory was reported. The spyre PR measures a read-once path on an LPDDR accelerator (15% end-to-end). RelayAttention explicitly sets devices aside ("suitable for cloud-serving"). I found **no** decode-step measurement of a shared prefix on DGX Spark / GB10, Apple Silicon, Jetson or Strix Halo.
* Step law with unique cells: the **form** is published. RelayAttention's Eq. 8-9 count transferred elements as `b(s+c)d` without sharing and `sd + bcd` with it; PAT plots the "theoretical minimum where each shared block is loaded once"; vLLM's gate was a small cost model of the same kind. What I did not find is a **fitted time law** (ms per step) on a slot engine or an edge device in which the context term is the number of unique cells, nor one that distinguishes the two sharing levels.

## Q4. "Share the full document" against "retrieve a per-question subset" as a function of sharers?

Not found. Searches on arXiv (six query forms) and the web returned nothing that varies the number of concurrent sharers. Closest statements: Hydragen (a 16x longer shared prefix costs < 15% at large batch), RelayAttention's impact statement (a shared prefix is "much cheaper than request-specific contexts"), CAG 2412.15605 (whole corpus as cached KV against RAG, one stream), Token Tax 2606.20898 (cost per query on APIs). So the crossover curve is unclaimed.

It is, however, a one-line consequence of the published traffic model: per stream the shared document costs about `C_doc / k` and a private selection costs `C_sel`, so the crossover is `k* ~ C_doc / C_sel` = 11.5k / 3k ~ 3.8, which is the claimed "about 4". A reviewer will see this. Its value depends on the accuracy side (3000 retrieved tokens = full document, measured in this project on one model and one dataset) and on the read-once path actually being available.

## Q5. What is left, and how it will be attacked

Left unclaimed, stated narrowly:

1. A measurement on a current llama.cpp build of **two distinct sharing levels** for k different questions on one document: own copies 125 ms, shared cells listed per sequence (`kv_rows`, default) 66 ms, shared cells under the dense mask 51 ms, against 44 ms for one slot; with the code-level reason, and with the observation that upstream's new prompt sharing (PR #32358) is disabled without `kv_rows`, so the stock server after 2026-12-17 gets the 66 ms level but not the 51 ms level. PAT shows the same two-level pattern on an A100 with its own kernel; nobody shows it for llama.cpp.
2. A fitted step law with a unique-cell term on a bandwidth-bound unified-memory device.
3. The same under thinking-length outputs and repeated rounds.
4. The sharers-against-retrieval crossover at equal accuracy.

What is **not** left: the idea, the mechanism (`seq_cp` cell sharing for different continuations), the gateway protocol (prefix-affinity routing is Preble and `id_slot`; a primer request is a cache warm-up), the TTFT gain (every llama.cpp PR above reports it), and the "one-line change" (upstream does more since 2026-12-17, and PR #30970 covers idle donors).

Corrections to the candidate's wording:

* "On the stock server this works only for identical prompts" holds for b12444 completions, not for master after 2026-12-17, and b12444 already carries `n_tokens_shared` children with their own prompts for decision-type tasks.
* The 51 ms path depends on an undocumented debug variable that reverts PR #29510; that PR exists because the dense path is about 2.9x slower in multi-sequence prompt processing and penalises unrelated slots.

How a sceptical reviewer attacks it:

1. "This is Hydragen / PAT / Read Once on a smaller machine." True for the effect. Read Once is the same workload and the same mask idea.
2. "llama.cpp merged prefix sharing across slots a week before your date, and had it in 2023." True. The method reduces to a configuration of an existing engine.
3. "Your best number needs a debug environment variable that the maintainers replaced on purpose." True; it also caps at 16 queries per tile for this model and slows prefill.
4. "One machine, one model, one document length, k = 12." GQA models gain least (1.3-1.9x in Read Once); the candidate's 2.45x at 12 sharers is in line and not surprising.
5. "The crossover is arithmetic, `k* = C_doc / C_sel`, and your equal-accuracy premise is one dataset." True.
6. "Retrieval also cuts prefill and memory; a union of per-question selections could be shared too." Needs an answer in the text.
7. "Sharing requires requests to coincide; under Poisson arrivals with a released donor upstream loses the prefix." This one cuts in the candidate's favour: persistence of the shared prefix across rounds (the primer) is what PR #32358 lacks and PR #30970 proposes; it is still a known open PR, not a new idea.
8. Numerical: sharing changes cell order and can change logits (noted in PR #32358 and Discussion #4130; vLLM dropped cascade attention over numerical issues).

Probabilities:

* (a) Accepted as a **new method**: about **5%** (3-8%). The only route is a reviewer who knows none of items 1, 2, 7, 8.
* (b) Accepted as a **new measurement / engineering contribution inside a benchmark paper**: about **55%** (45-65%). Conditions: cite items 1-3 and 7-8 as the origin of the effect; present the two-level result and the unique-cell law as the contribution; reproduce on current master with PR #32358 on (expected: the 66 ms level without any patch); add a second model or document length; state the crossover as a corollary. Without the master reproduction it drops to about 35%, because "outdated build" is an easy rejection.

A more durable by-product than the paper claim: an upstream issue or patch that de-duplicates shared rows across slices in the `kv_rows` path (or uses one multi-query slice for cells shared by all sequences). That closes the 66 -> 51 ms gap for everyone and is concrete, checkable engineering.

## Searches that returned nothing

* arXiv API: `"shared prefix" + llama.cpp`, `"unified memory" + "KV cache" + "shared prefix"`, `"shared context" + retrieval + "KV cache" + concurrent`, `"long context" + RAG + "prefix caching" + crossover`, `"many questions" + "same document" + "KV cache"`, `"shared prefix" + reasoning + thinking`.
* Web: `LLAMA_KV_ROWS_DISABLE`; shared-prefix decode on Apple Silicon / Jetson / DGX Spark / Strix Halo; MLX batch decode reading a shared prefix once; TGI.

## Not verified

* Quotes from GitHub pages came through a summarising fetch tool; I checked code facts in raw source but not every quoted sentence.
* vLLM issue #17652 (numerical bug of cascade attention on A100) and the blog post about it: snippet only.
* The GitHub search API was rate-limited, so the llama.cpp issue search is from web search, not exhaustive.
* I did not run anything; the candidate's own numbers (125 / 66 / 51 / 44 ms, 83 s -> 4.4 s) are taken from the task text.
