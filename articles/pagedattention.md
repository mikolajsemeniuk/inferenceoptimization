# Efficient Memory Management for Large Language Model Serving with PagedAttention

- **Authors:** Woosuk Kwon, Zhuohan Li (equal contribution), Siyuan Zhuang, Ying Sheng, Lianmin Zheng, Cody Hao Yu, Joseph E. Gonzalez, Hao Zhang, Ion Stoica (UC Berkeley, Stanford, UC San Diego, independent)
- **Year / venue:** 2023, SOSP '23
- **Link:** https://arxiv.org/abs/2309.06180 (code: https://github.com/vllm-project/vllm)

## Problem and core idea

LLM serving throughput depends on batch size, and batch size is limited by KV cache memory. On an A100 40GB serving a 13B model, about 65% of memory (26 GB) holds weights and close to 30% holds request state. For OPT-13B one token's KV cache takes 800 KB (2 x 5120 hidden x 40 layers x 2 bytes FP16), so one 2048-token request can need 1.6 GB.

Earlier systems (FasterTransformer, Orca) keep each request's KV cache in one contiguous chunk sized for the maximum possible length. This wastes memory in three ways: slots reserved for future tokens, internal fragmentation from over-provisioning, and external fragmentation from the allocator (buddy allocator). In the authors' profiling only 20.4%-38.2% of KV memory holds real token states in the Orca variants, against 96.3% in vLLM. Contiguous storage also prevents sharing KV between sequences.

The idea is to borrow OS virtual memory. The KV cache is split into fixed-size blocks (pages) that need not be contiguous and are mapped through block tables (tokens = bytes, blocks = pages, requests = processes).

## Method

**PagedAttention.** With block size B, key block K_j = (k_{(j-1)B+1}, ..., k_{jB}) and value block V_j likewise:

A_ij = exp(q_i^T K_j / sqrt(d)) / sum_{t=1}^{ceil(i/B)} exp(q_i^T K_t / sqrt(d)),  o_i = sum_{j=1}^{ceil(i/B)} V_j A_ij^T

It is the same exact attention computed block by block, so model accuracy is unaffected.

**KV cache manager.** Each request has a table mapping logical to physical blocks plus the number of filled positions. Blocks are allocated only when the previous one is full, so waste is limited to the last block of a sequence. Keys and values of different heads and layers use separate block tables (the authors say one shared block would perform the same).

**Sharing.** Physical blocks carry reference counts, with block-level copy-on-write.
- *Parallel sampling:* prompt blocks are shared; a shared last block is copied at first divergence.
- *Beam search:* prompt and intermediate blocks are shared dynamically; blocks of dropped candidates are freed when their count reaches 0. Contiguous systems must copy large KV regions between beams.
- *Shared prefix:* the provider reserves blocks for predefined system prompts; requests map to them (last block copy-on-write) and run the prompt phase only on their own input.
- *Mixed decoding* methods can be batched together, since kernels only see physical block IDs.
- The programming interface is three operations: fork, append, free.

**Scheduling and preemption.** First-come-first-served. When blocks run out, the latest requests are preempted first. Eviction is all-or-nothing per sequence, because all its blocks are accessed together; sequences of one request (e.g. beams) form a group that is preempted and rescheduled together. After preempting, no new requests are accepted until preempted ones finish. Recovery is either:
- *Swapping* blocks to CPU RAM (swap space bounded by the GPU KV allocation), or
- *Recomputation:* prompt plus already generated tokens become a new prompt, processed in one prefill pass.

**Distributed execution.** Megatron-style tensor parallelism with one centralized KV manager. All workers share the logical-to-physical mapping, and each stores only its own attention heads. Block tables are broadcast each step.

**Implementation.** 8.5K lines of Python and 2K of C++/CUDA; FastAPI frontend with an OpenAI-style API. Custom kernels: fused reshape + block write; fused block read + attention (adapted from FasterTransformer, one GPU warp per block); batched block copy for copy-on-write. Default block size is 16.

## Experimental setup

- **Models:** OPT-13B, OPT-66B, OPT-175B, LLaMA-13B (translation).
- **Hardware:** Google Cloud A2. 13B: 1 A100 40GB (26 GB weights, 12 GB KV, 15.7K max KV slots). 66B: 4 A100, 160 GB total (132 / 21 GB, 9.7K slots). 175B: 8 A100-80GB, 640 GB total (346 / 264 GB, 60.1K slots).
- **Workloads:** request lengths taken from ShareGPT and Alpaca; Poisson arrivals. ShareGPT inputs are 8.4x and outputs 5.8x longer than Alpaca (mean input/output: 161.31/337.99 vs 19.31/58.45 tokens). WMT16 English-German for shared prefix. 1-hour traces (15 minutes for 175B, due to cost).
- **Baselines:** FasterTransformer with a custom dynamic batcher (Triton-like); the authors' own reimplementation of Orca (not public) with a buddy allocator, in three variants: *Oracle* (knows true output length; infeasible in practice), *Pow2* (over-reserves up to 2x), *Max* (reserves 2048).
- **Metric:** mean end-to-end latency divided by output length (s/token), as a function of request rate.

## Results

- **Headline:** 2-4x throughput at the same latency compared with prior systems.
- **Basic sampling, ShareGPT:** 1.7x-2.7x higher sustainable request rate than Orca (Oracle), 2.7x-8x than Orca (Max), up to 22x than FasterTransformer. Alpaca shows a similar trend.
- **Batched requests, OPT-13B:** ShareGPT at 2 req/s: vLLM 30.42, Oracle 13.62, Pow2 9.81, Max 7.00 (2.2x and 4.3x over Oracle and Max). Alpaca at 30 req/s: vLLM 132.44, Oracle 72.75, Pow2 43.24, Max 7.00.
- **Parallel sampling / beam search (OPT-13B, Alpaca):** gain over Orca (Oracle) grows from 1.3x (basic) to 2.3x (beam width 6). Memory saved by sharing (blocks saved / blocks without sharing): 6.1%-9.8% parallel sampling (2 to 6 outputs), 37.6%-55.2% beam search (width 2 to 6). On ShareGPT: 16.2%-30.5% and 44.3%-66.3%.
- **Shared prefix (LLaMA-13B, WMT16):** 1.67x throughput over Oracle with a 1-shot prefix (80 tokens), 3.58x with a 5-shot prefix (341 tokens).
- **Chatbot (OPT-13B, ShareGPT history, prompt cut to last 1024 tokens, up to 1024 generated):** 2x higher request rate than all three Orca variants, which behave alike because the buddy allocator reserves 1024 slots anyway. KV is deliberately not kept between conversation turns, because it would take space from other requests.

## Ablations and negative results

- **Kernel overhead:** PagedAttention attention kernel is 20-26% slower than FasterTransformer's (block table lookups, branches, variable lengths). It affects only attention.
- **Block size:** ShareGPT works best with 16-128. Alpaca works well with 16 and 32, and degrades significantly with larger blocks because sequences are shorter than a block.
- **Swap vs recompute:** swapping is very costly with small blocks (many small PCIe transfers); recomputation cost does not depend on block size. Recomputation is better for small blocks, swapping for large ones; at 16-64 end-to-end performance is comparable.
- **Weak-gain regime:** for OPT-175B on Alpaca the advantage over Oracle and Pow2 is small, because KV memory is plentiful (264 GB), sequences are short and the system becomes compute-bound.
- **Small sharing gain:** parallel sampling on Alpaca saves under 10% memory.

## Limitations

**Stated by the authors**
- The technique helps only memory-bound workloads with dynamic memory needs. For compute-bound DNN serving or static-shape training, the indirection may even degrade performance.
- Extra kernel latency (above).
- Larger blocks increase fragmentation and reduce the chance of sharing.
- OPT-175B was evaluated on short traces only, for cost.

**Noticed by me (not from the paper)**
- The Orca baseline is a reimplementation with assumed buddy allocation; the measured gap depends on that assumption. No simpler middle ground (e.g. chunked or slab allocation in contiguous systems) is compared.
- Metric is mean normalized latency only: no TTFT, inter-token latency or tail percentiles, and no SLO-based goodput.
- Frequency and user-visible cost of preemption are not reported. Refusing new requests while any request is preempted, plus FCFS, may cause head-of-line blocking; neither is ablated.
- Prefix sharing covers predefined, provider-chosen prefixes. The paper describes no automatic prefix discovery, partial-prefix matching or cache eviction policy.
- Workloads are replayed lengths with synthetic Poisson arrivals: no burstiness, no real multi-turn timing.
- Section 7.3 says recomputation overhead is "never higher than 20% of swapping's latency" yet also that swapping is more efficient at large blocks; the wording is hard to reconcile and Figure 19a should be checked.
- Only tensor parallelism and FP16 are evaluated; quantized weights or KV, pipeline parallelism and speculative decoding are not.

## Open questions and possible hooks (my suggestions)

- **Cascades / routing:** gains depend on whether a deployment is memory- or compute-bound and on length distribution. A router could use free KV blocks as a signal, or account for escalation losing the KV cache.
- **Reasoning budgets:** all-or-nothing preemption and on-demand allocation raise the question of budgeting long chains of thought by blocks: cut, compress or summarize a trace instead of swapping or recomputing all of it.
- **Speculative decoding:** rejected draft tokens fit fork/free naturally; how to size the draft depth and draft-model cache under memory pressure is not studied.
- **Parallel reasoning / self-consistency / voting:** prompt blocks are shared but divergent outputs are not. With long outputs, sharing is small, which motivates early stopping of branches or deduplicating identical chains.
- **KV quantization and eviction:** eviction is whole-sequence only; per-block choices (quantize, drop by attention importance, offload) are open.
- **Semantic caching:** block reuse needs an exact token prefix at the same positions (KV depends on all previous tokens); combining it with response-level or approximate reuse is open.
- **Multi-turn and agents:** history is recomputed each turn here; a policy that decides when keeping KV beats recomputing it, given the expected gap between turns, is a natural follow-up.
- **Learned scheduling:** predicting output length could improve preemption order and the swap/recompute choice per request.
