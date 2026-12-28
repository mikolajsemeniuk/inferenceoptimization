# Open problems

Problems of LLM inference that are stated in public and not solved, found by the `scout` subagents. One line per problem; append, do not reorganise. When a round starts from a problem, add `(round N)` at the end of its line; when a fix turns up, add `(solved: link)`. A line that ends with `(dropped)` is a problem a scout found and left out; it stays here so that it is not found again.

* [Long prompt stalls running answers - 5.1 -> 0.25 tok/s for 105 s during a 24k prompt; caps on prompt tokens per batch are unmerged, leave about 3 tok/s on Strix Halo and slow the prompt 9-14%; seen 2026-12](https://github.com/ggml-org/llama.cpp/issues/34922)
* [Small draft model slows Qwen3 down - x0.82-0.90 at 56% acceptance (4B target, 0.6B draft, one request); patches cover only hybrid models and the cost split for plain Qwen3 is unprofiled; seen 2026-11](https://github.com/ggml-org/llama.cpp/issues/32776)
* [Cache hit and recompute give different greedy answers - 37% of episodes at F16, 60% at Q8_0, 83% at Q4_K_M; one kernel fix merged, the Q8_0 floor remains, no net accuracy loss shown; seen 2026-11](https://arxiv.org/abs/2609.04748)
* [GPU idles as slots are added - busy 88% at 1 slot, 41% at 32; GPU sampling recovers +48% but llama-server stays 26% below vLLM, rest unexplained, off under a grammar; seen 2026-08](https://github.com/ggml-org/llama.cpp/issues/27050)
* [Saving or restoring a KV state blocks all slots - about 0.5 s per save at 32k tokens; the open fix shortens it to 0.17 s but still blocks, as does the disk cache; seen 2026-12](https://github.com/ggml-org/llama.cpp/issues/35061)
* [RAM tier of the KV cache is useless on unified memory - hit rate 3.2% -> 1.5% on a DGX Spark at equal memory; NVMe fixes it in SGLang (71%), llama.cpp's disk cache still needs the RAM tier; seen 2026-11](https://github.com/sgl-project/sglang/issues/51733)
* [Re-rendered reply breaks the cached prefix - 7,260 tokens (41 s) re-read for a prompt 25 tokens longer (hybrid model); the open fix excludes all requests with tools; seen 2026-12](https://github.com/ggml-org/llama.cpp/issues/30357)
* [N-gram drafting fails on JSON-escaped code - working prototypes of a fix are posted](https://github.com/ggml-org/llama.cpp/issues/33299) (dropped)
* [Grammar blow-up - an open pull request (34241) limits it](https://github.com/ggml-org/llama.cpp/issues/34240) (dropped)
* [Speculation length by load and context - covered by entries of `occupiedideas.md`; also vLLM 54691](https://github.com/vllm-project/vllm/issues/49548) (dropped)
* [KV admission cliffs - covered by entries of `occupiedideas.md`](https://github.com/vllm-project/vllm/issues/68546) (dropped)
