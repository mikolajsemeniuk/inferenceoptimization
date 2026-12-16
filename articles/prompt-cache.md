# Prompt Cache: Modular Attention Reuse for Low-Latency Inference

- **Authors:** In Gim, Guojun Chen, Seung-seob Lee, Nikhil Sarda, Anurag Khandelwal, Lin Zhong (Yale; Sarda at Google)
- **Venue/year:** MLSys 2024 (arXiv 2311.04934, v2 April 2024)
- **Link:** https://arxiv.org/abs/2311.04934 (code: github.com/yale-sys/prompt-cache)
- **Version note:** the v2 PDF mentions an appendix but does not contain it. Appendix numbers below come from v1.

## Problem and core idea

Many prompts share text (system messages, templates, context documents) at *different positions*. Ordinary KV cache reuses attention states only within one request, and simple prefix sharing needs an identical prefix. Prompt Cache precomputes (key, value) states of reusable text segments ("prompt modules") once, then concatenates them for new requests, computing only the uncached tokens. The enabling empirical claim is that LLMs tolerate KV states with **discontinuous position IDs**, as long as relative order within a segment is preserved.

## Method

**Prompt Markup Language (PML).** A *schema* declares modules (`<module>`); each prompt is derived from a schema, imports modules by name and adds free text. So reuse is explicit and user-declared, not discovered by text matching.

- Unmarked text becomes anonymous modules that are always included.
- `<param name len>`: a slot inside a module, filled with `len` `<unk>` tokens at encoding time. At inference the argument takes those position IDs and its states replace the `<unk>` states. Shorter arguments are allowed; argument states are not cached.
- `<union>`: mutually exclusive modules share a starting position ID; the union reserves the length of its largest child.
- Nested modules, `<system>/<user>/<assistant>` tags mapped to the model's chat template, and compilation from Python prompt programs (if → module, if/else → union).

**Schema encoding.** A module's starting position ID is its absolute location in the schema (two preceding modules of 50 and 60 tokens give start 110). Each module is encoded **independently**, so there is no cross-module attention among cached segments.

**Cached inference.** (k_C, v_C) = (concat(k_A, k_B), concat(v_A, v_B)). New text and parameter arguments get position IDs in the gaps, and are computed with the concatenated cache as past KV. This replaces prefill only; decoding is unchanged. The authors state that concatenation order does not matter due to "permutation invariance".

**Masking approximation and scaffolding.** Independent encoding amounts to a block-local attention mask (likened to locally masked attention). It can help (filters irrelevant text) or hurt (dependent modules), so modules should be self-contained. Optional "scaffolds" (module sets encoded jointly, overriding the individual states) trade memory for output consistency.

**Implementation.** About 3K lines of Python on HuggingFace transformers/PyTorch; about 20 lines per model. RoPE (Llama2, Falcon) and ALiBi (MPT) need position-ID lookup tables. A buffered concatenation operator avoids reallocations. Modules live in GPU HBM, or in CPU DRAM and are copied to the GPU on demand. There is no replacement or prefetching policy.

## Experimental setup

- **Models:** Llama2 7B/13B, MPT 7B, Falcon 7B (accuracy); Llama 7B (latency); CodeLlama 7B (code demo). Single GPU, 40 GB.
- **Hardware:** RTX 4090, A40, A100; CPUs Intel i9-13900K (128 GB DDR5-5600) and AMD Ryzen 9 7950X (128 GB DDR4-3600).
- **Data:** LongBench (4K-10K context, samples averaging 5K tokens). Documents are modules; task instructions stay uncached. All modules are assumed cached.
- **Baseline:** standard KV cache with full prefill (identical pipeline otherwise).
- **Metrics:** TTFT; F1, ROUGE-L, accuracy with greedy decoding.

## Results

**TTFT speedup on GPU (8 datasets, Fig. 3):**

| GPU | modules in CPU memory | modules in GPU memory |
|---|---|---|
| RTX 4090 | 2.6-3.0x | 7.5-11.7x (Passage Retrieval 8.3x) |
| A100 | 1.5-1.8x | 3.7-5.4x |
| A40 | 2.6-2.8x | 6.7-9.6x |

Appendix (12 datasets): 1.5-3.1x (CPU memory), 3.7-11.7x (GPU memory). Main text summarizes 1.5-3x and 5-10x. Baseline TTFT is roughly 0.6-0.9 s on 4090/A100 and 1.2-1.6 s on A40.

**CPU inference:** baseline TTFT is roughly 60-75 s. Intel reaches up to about 70x (appendix: up to 63.7x), AMD about 20x (10.8-25x). TriviaQA (more uncached text) is worst: 9.3x Intel, 10.8x AMD. The Intel/AMD gap is *surmised* to come from memory bandwidth. The abstract quotes 8x GPU and 60x CPU.

**Scaling (Fig. 5, synthetic, fully cached, modules in CPU memory):** KV prefill grows quadratically with length and the copy cost linearly, up to about 3K tokens. Reported memcpy for 5K-token states: host-host 3.79 ms, host-device 5.34 ms, device-device 0.23 ms. Going 7B→13B at 3K tokens adds 220 ms to the baseline but 30 ms with Prompt Cache.

**End to end:** RTX 4090, Llama 7B, 3K context: TTFT 900 → 90 ms; each later token costs 32 ms either way (the saving equals about 25 output tokens). So the relative gain shrinks as outputs grow.

**Accuracy (Table 1, baseline → cached, Llama2 7B):**

| Dataset | Metric | Base | Cached |
|---|---|---|---|
| NarrativeQA | F1 | 19.93 | 19.38 |
| 2WikiMultiHopQA | F1 | 16.63 | 13.95 |
| MuSiQue | F1 | 7.31 | 8.57 |
| GovReport | ROUGE-L | 24.67 | 25.37 |
| QMSum | ROUGE-L | 19.24 | 19.46 |
| MultiNews | ROUGE-L | 24.33 | 24.22 |
| TriviaQA | F1 | 13.04 | 12.33 |
| Passage Retrieval | Acc | 7.50 | 4.25 |

Notable elsewhere: Llama2 13B Passage Retrieval 9.08 → 6.50, 2Wiki 14.59 → 17.69; MPT 2Wiki 10.44 → 13.70; Falcon TriviaQA 13.31 → 11.42. Appendix: 13B Qasper 20.90 → 17.79, MPT Qasper 10.08 → 13.71. Scores move in both directions; the authors call them comparable. Accuracy was measured without scaffolding.

**Memory (16-bit), MB per token:** BERT 0.03, Falcon 1B 0.18, Llama 7B 0.50, 13B 0.78, MPT 30B 1.31, Falcon 40B 1.87, Llama 70B 2.5, Falcon 180B 4.53. A 1K-token module on Llama 70B needs 2.5 GB.

**Demos (Llama2 7B; CodeLlama for code), TTFT baseline → cached, GPU / CPU:**

- Code generation: 924 → 93 ms / 75,976 → 861 ms
- Personalization (6 unions of traits): 216 → 65 ms / 22,449 → 686 ms
- Parameterized travel plan: 75 → 54 ms / 4,725 → 479 ms

## Ablations and negative results

- There is essentially no ablation. The only contrast is CPU versus GPU module storage, where host-to-device copy removes most of the GPU gain.
- Negative signals: drops on Passage Retrieval (Llama2), 2Wiki (7B), Qasper (13B). Gains are small for short cached contexts (75 → 54 ms) and on A100 with CPU-resident modules (about 1.5x).

## Limitations

**Stated by the authors:**
- Only TTFT improves.
- Cross-module masking can degrade quality when modules are semantically dependent.
- Large KV memory footprint; compression is future work.
- No GPU cache replacement, CPU/GPU tiering or prefetching.
- Users must write (or compile) schemas and derive prompts from them.

**Observed by this summary (not from the authors):**
- The position-discontinuity and order-independence claims have no dedicated experiment. Transformers with positional encodings are not permutation invariant in general, and module reordering is never tested.
- Table 1 has no confidence intervals or sample counts, and absolute scores are very low (many under 20), so degradation could be hidden. Passage Retrieval falling 43% contradicts a blanket "no accuracy loss".
- Multi-hop or cross-document reasoning is exactly where independent encoding should fail. Its effect is not isolated (e.g., against a joint-encoding oracle), and scaffolding is never measured.
- 21 datasets are claimed, but at most 12 are reported.
- The baseline is plain prefill: no prefix sharing (vLLM-style), no FlashAttention comparison stated, no other KV-reuse method.
- The stated 5.34 ms host-device copy for 5K tokens (about 2.5 GB at 0.50 MB/token) would imply hundreds of GB/s, and does not obviously match the CPU-memory curves in Fig. 5 or Fig. 3. Worth re-measuring.
- No throughput or batching experiment; the "50% memory saving" with paged attention is a worked hypothetical.
- Demo quality is judged by eyeballing truncated outputs.
- Encoding cost, break-even reuse count and hit rates under a real workload are not measured.

## Open questions and hooks (suggestions of this summary)

- **Semantic caching:** let an embedding retriever pick modules (the authors mention in-context RAG), or match paraphrased segments to cached KV. What quality risk does approximate reuse add?
- **When is independent encoding safe?** A cheap predictor of cross-module dependence that chooses among splicing, partial recomputation (only boundary tokens or upper layers) and full prefill. This is a cascade/router over reuse fidelity, ideally with an error budget.
- **Reasoning budgets:** with long reasoning outputs TTFT savings vanish. Does splicing error increase reasoning length or wrong answers, cancelling the saving?
- **Quantization/compression:** quantized or evicted module KV (the authors point to H2O and CacheGen) reduces copy time and footprint. How do the splicing and quantization errors compound?
- **Cache management:** replacement, prefetching (unions are natural hints), cost-aware HBM/DRAM placement based on reuse frequency and recompute cost.
- **Speculative decoding:** draft and target both need module states; a small draft could tolerate spliced or compressed KV while the target verifies with exact ones.
- **Modern stacks:** repeat against FlashAttention/SDPA and vLLM/SGLang prefix caching, where the baseline prefill is much faster and the break-even point may move substantially.
