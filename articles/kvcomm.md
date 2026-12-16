# KVCOMM: Online Cross-context KV-cache Communication for Efficient LLM-based Multi-agent Systems

- Authors: Hancheng Ye, Zhengqi Gao, Mingyuan Ma, Qinsi Wang, Yuzhe Fu, Ming-Yu Chung, Yueqian Lin, Zhijian Liu, Jianyi Zhang, Danyang Zhuo, Yiran Chen (Duke, MIT, NVIDIA)
- Year and venue: 2025, NeurIPS 2025 (arXiv 2510.12872v2)
- Link: https://arxiv.org/abs/2510.12872
- Code: https://github.com/FastMAS/KVCOMM

## Problem and core idea

In multi-agent systems, agents read largely the same text (user question, tool results, peers' outputs), but each behind a different prefix (role prompt, earlier messages). Prefix caching cannot reuse it, so every agent prefills it again, about O(M^2) work for M fully connected agents. The KV of the same text differs across prefixes ("offset variance").

The idea is to reuse the cache computed for the text on its own ("base") and add an estimated correction for the new prefix. The correction is interpolated from corrections observed on similar earlier inputs ("anchors"). It is training-free, online, and needs identical RoPE checkpoints for all agents.

## Method

A prompt is a template s = [p0, phi1, p1, ..., phi_i, p_i], with fixed segments p and runtime placeholders phi.

Each anchor stores (1) the base KV of a placeholder sample, (2) per agent, offset = real KV in context minus base KV, (3) per agent, the offset of the fixed segment that follows the placeholder. Keys are first RoPE de-rotated and re-rotated to the new position. Values have no positional term.

Approximation (Eqs. 6, 7):

- KV_hat(phi) = KV_base(phi) + sum over anchors a of w_a * Delta(a)
- KV_hat(p) = KV_base(p) + sum of w_a * Delta_p(a)
- w = softmax(-||h_phi - h_a||), h being embeddings

Decision rule (Eq. 5): the sample is NOT reusable (it becomes a new anchor) if it is longer than every anchor, or if the entropy H of the weights over the longer anchors exceeds gamma * log|A_phi|. As printed, H = sum w log w has no minus sign; presumably a typo.

Flow: base KVs are computed in parallel; if all placeholders of an agent pass, prefill is skipped and decoding starts; otherwise dense prefill, and the true offsets are stored as anchors. Responses go through the same test. When a pool exceeds V, the least frequently used of the earliest anchors is pruned. Defaults: gamma = 0.3, V = 20.

Theory: Propositions 1 and 2 bound the KV difference (and offset difference) of two tokens by their embedding distance times a product of (1 + sigma_j) over layers, using Lipschitz assumptions.

## Experimental setup

- Models: Llama-3.1-8B-Instruct (MMLU, GSM8K), Qwen-Coder-2.5-7B-Instruct (HumanEval); in the appendix also DeepSeek-R1-Distill-Qwen-7B (MATH500, AIME).
- System: fully connected, 2-5 role agents (GPTSwarm/AgentPrune prompts), HuggingFace, one H100, max 512 generated tokens.
- Baselines: no reuse ("Original") and a re-implementation of CacheBlend that always recomputes the top 20% of tokens with the largest KV deviation.
- Metrics: accuracy, Pass@1, TTFT, reuse rate. KVCOMM's reuse rate is the frequency of agents reusing all KV caches; CacheBlend's is the fraction of tokens (fixed at 80%). They are not comparable.

## Results

Accuracy in % for 2 / 3 / 4 / 5 agents:

| Data | Original | CacheBlend | KVCOMM | KVCOMM reuse % |
|---|---|---|---|---|
| MMLU | 47.1 / 66.7 / 68.0 / 69.9 | 65.4 / 65.4 / 65.4 / 67.3 | 64.7 / 68.6 / 68.0 / 69.9 | 74.5 / 69.9 / 70.1 / 67.6 |
| GSM8K | 81.1 / 82.4 / 82.1 / 81.7 | 82.0 / 75.1 / 65.1 / 57.1 | 81.5 / 81.7 / 80.6 / 79.6 | 79.6 / 77.0 / 73.4 / 71.0 |
| HumanEval | 86.3 / 83.9 / 84.5 / 85.1 | 31.1 / 21.1 / 30.4 / 32.9 | 81.4 / 83.2 / 83.2 / 83.2 | 87.6 / 84.7 / 81.1 / 77.8 |

TTFT per agent (5 agents, 512 prefix tokens, 512 output tokens, 1K user input, Llama-3.1):

| ms | A1 | A2 | A3 | A4 | A5 |
|---|---|---|---|---|---|
| Original | 125.8 | 192.4 | 258.3 | 330.9 | 428.6 |
| KVCOMM reuse step | 5.5 | 7.7 | 10.2 | 13.5 | 17.5 |
| First-token decode | 21.4 | 21.2 | 21.2 | 21.3 | 21.1 |
| Others | 86.6 | 9.1 | 10.7 | 13.5 | 16.2 |
| Speedup | 1.11x | 5.06x | 6.14x | 6.85x | 7.82x |

Mean TTFT speedup with 3 agents grows with both lengths: from 2.24x (prefix 64, output 128) to 6.72x (prefix 1024, output 1024); at prefix 1024 and output 128 it is 4.45x. The conclusion calls ~6.7x an "average", but it is the largest cell of this table.

### Harder benchmarks (appendix), 2 / 3 / 4 agents

| Benchmark, model | Original acc | KVCOMM acc | KVCOMM reuse % |
|---|---|---|---|
| MATH500, Llama | 41.6 / 39.6 / 42.6 | 38.0 / 38.6 / 44.2 | 59.4 / 40.9 / 30.7 |
| MATH500, DeepSeek-Qwen | 51.4 / 49.6 / 42.8 | 50.8 / 50.8 / 45.8 | 76.7 / 60.4 / 45.3 |
| AIME, DeepSeek-Qwen | 19.2 / 17.5 / 17.5 | 11.7 / 10.8 / 8.3 | 71.3 / 78.1 / 74.6 |

On AIME accuracy falls by up to about half (17.5 to 8.3), though the text calls it "comparable". The authors blame the extra KV memory, which shortens the decoding length per agent.

## Ablations and negative results

Alignment steps (MMLU, 4 agents; baseline 68.0%): key rotation only 43.1; placeholder offset only 58.8; prefix offset only 60.1; rotation + placeholder 38.6; rotation + prefix 62.1; placeholder + prefix 56.9; all three 68.0. With rotation + prefix the final letter can still be right while agents' reasoning is visibly broken (they analyse agents that do not exist).

Matching rule (MMLU, 4 agents): length only gives 62.1% accuracy at 93.3% reuse; length + entropy gives 68.0% at 70.1%.

Interpolation (HumanEval, 4 agents; dense 84.45%): nearest anchor 47.20% (reuse 78.9); cosine-weighted 83.23 (82.5); L2-weighted 83.23 (81.1). Reported cosine similarity to the true KV is about 0.92 (keys) and 0.95 (values); unaligned reuse is below 0.8.

gamma (GSM8K, 4 agents, V=20):

| gamma | 0 | 0.1 | 0.3 | 0.5 | 0.7 | 0.9 |
|---|---|---|---|---|---|---|
| Accuracy | 82.1 | 83.1 | 80.6 | 80.0 | 78.9 | 78.8 |
| Reuse | - | 34.3 | 73.4 | 94.9 | 97.5 | 98.2 |

V = 5/10/15/20/25 gives reuse 44.0/60.3/66.2/73.4/73.4 and accuracy 82.0/81.4/81.2/80.6/80.6.

Request order (MMLU, 4 agents; baseline 68.0): two random orders 68.0 and 72.5, ascending length 67.3, descending 66.0.

Anchor statistics (GSM8K, 4 agents): long-tailed, mostly under 100 activations and under 200 tokens. Python execution results (under 10 tokens) were reused over 1000 times.

Cost (appendix):

- Simulated softmax latency, no competing load: at 1024 / 4096 tokens, 0.894 / 3.552 ms with 5 anchors and 3.933 / 15.624 ms with 20; 18.1 ms at 25 anchors and 4096 tokens.
- Real 4K-token MMLU run with anchors offloaded to CPU, 3 / 4 agents: softmax 104 / 122 ms, offloading 1260 / 1300 ms per agent, reuse only 49.7 / 51.0%, memory 68.5 / 95.1 GB, accuracy 66.7 / 68.0.
- About 50% of offset elements have magnitude below 0.1. The authors see room for compression.

## Limitations stated by the authors

Text only; decoding latency is not reduced; homogeneous agents only (different weights or attention types unexplored); requires segmentable template-style shared text, not fully dynamic or unstructured dialogue; extra memory (compression is future work); data movement dominates at long context.

## Limitations I noticed (mine, not the authors')

- The long-context table implies over 1 s of offloading per agent, above the 428.6 ms dense TTFT of the short setting. There is no dense TTFT for the same 4K setting, so a net speedup at long context is not shown.
- The speedup tables appear to describe the reuse path. With 70% reuse, the expected latency including dense fallbacks, anchor creation, base-KV precomputation and cold start is not reported. No end-to-end latency or throughput under concurrency.
- Whether the 86.6 ms "Others" for agent 1 (base KV of the input) is amortized correctly matters for total speedup.
- No baseline of ordinary prefix caching, or of reordering the prompt so shared text comes first (which gives exact reuse). Only one approximate competitor, re-implemented outside its native system, with scores (21-33% Pass@1) suggesting a poor fit or a bug.
- One run each, no confidence intervals, MMLU sample size not stated. KVCOMM beating dense (for example 47.1 to 64.7 with 2 agents, 68.0 to 72.5 by order) shows the accuracy noise and prompt fragility are large. The 2-agent gain is explained by the final agent answering without analysis.
- Gamma and V are tuned on the evaluation benchmark itself; no held-out split.
- Weights are per position; the method requires an anchor at least as long and seemingly pairs tokens by index. Token i of two unrelated texts is generally not "similar", so it is unclear whether interpolation beats a mean offset. That control is missing.
- The propositions are loose upper bounds that grow exponentially with depth and do not guarantee small error. The definition of sigma also differs between main text and proof.
- No per-token or logit-level fidelity (KL, output agreement), and errors compounding over several turns are not measured.
- Reuse is all-or-nothing per agent: one failing placeholder forces full prefill.

## Open questions and hooks (my suggestions)

- **Semantic caching:** the anchor pool is a semantic cache of KV corrections. Could calibrated or conformal thresholds with an error budget replace the fixed entropy gate? Which signal best predicts a harmful reuse?
- **Partial fallback:** reuse per placeholder or per token; recompute only uncertain tokens or layers (combine with CacheBlend or DroidSpeak).
- **Speculative execution / verification:** decode from the approximate KV while a dense prefill runs in the background, and check or switch on divergence.
- **Quantization / compression:** offsets look sparse; low-rank, quantized or per-layer shared offsets could cut the 68-95 GB and the offload cost. Does KV quantization noise exceed the approximation error?
- **Null baselines:** zero offset for values plus rotated keys, a mean offset per agent and placeholder, or a small learned offset predictor.
- **Cascades/routing:** route by risk between approximate reuse and dense prefill; use reuse only for intermediate agents and dense for the final decider.
- **Reasoning budgets:** the AIME drop suggests KV memory competes with thinking length. There is a trade-off between prefill savings and reasoning tokens worth measuring.
- **Serving integration:** does the gain survive vLLM/SGLang with chunked prefill and automatic prefix caching, where prefill is much faster than in HuggingFace?
