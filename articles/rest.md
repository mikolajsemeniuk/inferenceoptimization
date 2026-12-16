# REST: Retrieval-Based Speculative Decoding

- **Authors:** Zhenyu He, Zexuan Zhong, Tianle Cai, Jason D. Lee, Di He (Peking University, Princeton)
- **Year:** 2023 (arXiv v2, April 2024)
- **Venue:** arXiv:2311.08252 (the PDF read here names no conference)
- **Link:** https://arxiv.org/abs/2311.08252
- **Code:** https://github.com/FasterDecoding/REST

## Problem and core idea

Autoregressive decoding needs one full forward pass per token, and each pass is bound by memory bandwidth. Speculative decoding drafts several tokens and verifies them in one pass, but needs a good small draft model: cheap, accurate, sharing the vocabulary, easy to serve, often trained per target model. REST replaces the draft model with a non-parametric datastore. It finds earlier texts that end like the current context and uses their continuations as drafts. No training is needed, and it works with any vocabulary or architecture.

## Method

**Datastore.** D = {(c_i, t_i)}: the prefix context and its continuation at every position of a corpus.

**Retrieval (Algorithm 1).** Exact longest-suffix match with a suffix array. Start with suffix length n = n_max of the context s; collect S = {t_i : suffix(c_i, n) = suffix(s, n)}; if S is empty, set n = n - 1 and retry. Dense retrieval was rejected because of its overhead. n_max = 16; continuations are truncated to m = 10 tokens.

**Draft selection (Algorithm 2).** All retrieved continuations are inserted into a Trie. Each node's weight is the frequency of that prefix among the candidates. The c highest-weight nodes are kept as a subtree (c = 64, a value taken from Medusa's findings).

**Verification.** The subtree is flattened breadth-first into one pseudo-sequence, so shared prefixes are computed once, and run through the LLM with a tree attention mask.

**Acceptance.** Tokens are sampled from the target model's own distribution at each draft position, and draft tokens are accepted only while they equal the sampled ones; everything after the first mismatch is discarded. The output distribution therefore equals standard autoregressive generation, with no draft-model probabilities involved.

**Metrics.** Mean Token Time (ms/token), and Mean Generated Length M = L / F (generated tokens / target forward passes). M is the upper bound on speedup if retrieval and draft construction were free.

## Experimental setup

- **Models:** CodeLlama 7B and 13B (max 512 new tokens); Vicuna 7B and 13B (max 1024).
- **Benchmarks:** HumanEval (164 problems; 1-shot for greedy, 10-shot for nucleus) and MT-Bench (80 multi-turn questions).
- **Sampling:** greedy and nucleus (HumanEval T = 0.8, top-p 0.95; MT-Bench T = 0.7, top-p 0.8).
- **Datastores:** code: about 2.7M Python samples from The Stack, 27 GB. Chat: about 774K UltraChat (ChatGPT) conversations, 12 GB; also a 465 MB ShareGPT store.
- **Baselines:** plain autoregressive decoding, and classic speculative decoding (an open-source reproduction, draft models sped up with torch.compile). Draft models: Llama 68M, Llama 160M, TinyLlama 1.1B, TinyLlama-Chat 1.1B; 1-15 draft tokens (performance degrades above 15). The best setting per cell is reported.
- **Hardware:** one NVIDIA A6000 GPU, 96 CPU cores, batch size 1; averages of three runs.

## Results

ms/token (speedup over autoregressive):

| Task / model | Autoregressive | Speculative (best) | REST |
|---|---|---|---|
| HumanEval greedy, CodeLlama 7B | 27.89 | 15.90 (1.75x) | 11.82 (2.36x) |
| HumanEval greedy, CodeLlama 13B | 44.32 | 19.39 (2.29x) | 19.53 (2.27x) |
| HumanEval nucleus, CodeLlama 7B | 27.99 | 18.83 (1.49x) | 13.18 (2.12x) |
| HumanEval nucleus, CodeLlama 13B | 44.46 | 22.68 (1.96x) | 20.47 (2.17x) |
| MT-Bench greedy, Vicuna 7B | 25.48 | 19.44 (1.31x) | 15.12 (1.69x) |
| MT-Bench greedy, Vicuna 13B | 44.30 | 29.80 (1.49x) | 25.08 (1.77x) |
| MT-Bench nucleus, Vicuna 7B | 25.93 | 20.65 (1.26x) | 16.02 (1.62x) |
| MT-Bench nucleus, Vicuna 13B | 44.32 | 31.78 (1.39x) | 25.92 (1.71x) |

Best speculative settings: CodeLlama 7B: Llama 68M with 4 draft tokens (greedy), TinyLlama 1.1B with 4 (nucleus). CodeLlama 13B: TinyLlama 1.1B with 10 (greedy) and 6 (nucleus). Vicuna 7B and 13B: Llama 68M with 3.

- Code benefits much more than chat (2.12-2.36x vs 1.62-1.77x).
- Nucleus sampling gains less than greedy in most cells; the authors attribute this to randomness.
- Speculative decoding slightly beats REST on CodeLlama 13B greedy. The authors do not claim REST always wins; a better-aligned draft model could do better.
- Retrieval including Trie construction takes under 1 ms per token; the paper also states overhead below 6%.

## Ablations

**Datastore size** (CodeLlama 7B, greedy, HumanEval):

| Size | Retrieval | M | ms/token | Speedup |
|---|---|---|---|---|
| 0.9 GB | 0.2 ms | 1.96 | 15.28 | 1.83x |
| 4.4 GB | 0.5 ms | 2.18 | 13.98 | 1.99x |
| 8.7 GB | 0.6 ms | 2.35 | 13.24 | 2.11x |
| 14 GB | 0.6 ms | 2.45 | 12.99 | 2.15x |
| 27 GB | 0.7 ms | 2.65 | 11.82 | 2.36x |

Speedup grows more slowly than M, which the authors attribute to draft-construction overhead. They expect further gains from larger stores.

**Chat datastore, 465 MB vs 12 GB** (speedup): Vicuna 7B greedy 1.57x vs 1.69x, nucleus 1.53x vs 1.62x; Vicuna 13B greedy 1.63x vs 1.77x, nucleus 1.59x vs 1.71x. A store about 26 times smaller keeps most of the gain.

**Draft selection** (CodeLlama 7B; random = up to 8 retrieved sequences of length up to 8):

| Sampling | Random: M, ms/token | Trie: M, ms/token |
|---|---|---|
| Greedy | 2.51, 12.80 | 2.65, 11.82 |
| Nucleus | 2.44, 14.19 | 2.57, 13.18 |

**n_max** (CodeLlama 7B greedy): below 6, generation time rises substantially; above 6 it is largely flat.

**Matched suffix length** (same setting): lengths 2-9 cover 85% of cases, 10-16 cover 15%.

**Maximum draft tokens c** (same setting): speed improves up to about 48, then stays around 11.75 ms/token; above 200 it slows down because of verification cost on the GPU.

## Limitations

**Stated by the authors**
- Performance depends directly on the accuracy and completeness of the datastore; a store built from the LLM's own outputs might align better.
- No in-context ability: for example, personalized variable names in code cannot be retrieved from a static corpus.
- Future work: large-scale retrieval, shrinking the datastore, combining REST with a draft model (to speed up the small model).

**Noticed by me (not stated in the paper)**
- Batch size 1 only. No serving throughput, concurrency, or extra GPU compute cost of verifying 64 tokens per step under load.
- Models are only 7B and 13B; no quantized targets; one GPU.
- Datastore build time, RAM footprint and CPU usage during retrieval are not reported, although 96 CPU cores were available.
- Overlap or contamination between The Stack datastore and HumanEval solutions is not checked; it could inflate the code speedup.
- No comparison with Medusa, or with in-context retrieval drafting (LLMA / prompt lookup), which is only argued against qualitatively.
- No acceptance rates, latency variance or per-category MT-Bench breakdown.
- The random-selection ablation uses shorter sequences (8 vs 10) and at most 8 of them, so it does not isolate the effect of the Trie ranking.
- Frequency in the corpus is the only draft score; neither match length nor model confidence is used, and the draft budget is fixed at every step.
- Minor inconsistencies: the results text says 2.16-2.36x for CodeLlama while Table 1 gives 2.12-2.36x; the Vicuna 13B nucleus baseline is 44.32 in Table 1 and 44.43 in Table 5.

## Open questions and hooks (my suggestions)

- **Semantic caching:** the datastore is a token-level cache of past text. A store filled with the model's own responses (or a semantic cache's near misses, which are too different to return verbatim) could serve as a high-acceptance draft source. Measure how M grows with traffic repetition, and how to evict entries.
- **Speculative decoding:** hybrid drafting that merges datastore, prompt/context lookup and small-model drafts in one tree, choosing the source per step by matched suffix length or observed acceptance.
- **Adaptive draft budget:** choose c (possibly zero) from match length and Trie weight concentration, to reduce wasted verification, especially in batched serving.
- **KV cache:** tree verification creates and discards many KV entries; the memory cost and its interaction with paged or prefix-shared caches are unmeasured.
- **Quantization:** quantization changes the ratio of verification cost to retrieval time and may shift the best c; acceptance from a store built with the full-precision model's outputs could be compared with a corpus store.
- **Cascades/routing:** a large model verifying a small model's cached answers would turn cascade escalation into cheap drafting.
- **Reasoning budgets:** long chain-of-thought output has repeated phrasing and restated problem text; whether REST-like drafting reduces latency there, and whether the retrieval source should be the model's own earlier reasoning, is untested.
