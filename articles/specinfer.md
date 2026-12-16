# SpecInfer: Accelerating Large Language Model Serving with Tree-based Speculative Inference and Verification

- **Authors:** Xupeng Miao, Gabriele Oliaro, Zhihao Zhang, Xinhao Cheng, Zeyu Wang, Zhengxin Zhang, Rae Ying Yee Wong, Alan Zhu, Lijie Yang, Xiaoxiang Shi, Chunan Shi, Zhuoming Chen, Daiyaan Arfeen, Reyna Abhyankar, Zhihao Jia (CMU and others)
- **Year / venue:** ASPLOS 2024 (arXiv 2305.09781v4, April 2024)
- **Link:** https://arxiv.org/abs/2305.09781 ; code: https://github.com/flexflow/FlexFlow/

## Problem and core idea
Incremental (autoregressive) decoding produces one token per full pass over the LLM. This leaves the GPU under-used at small batch sizes and makes offloaded inference pay a full CPU-to-GPU weight transfer per token. Sequence-based speculative decoding drafts one chain with one small speculative model (SSM), and the chance of long alignment decays exponentially with length. SpecInfer drafts a **tree** of candidate continuations (100-1000x smaller SSMs) and verifies all of them in **one** LLM pass, so the LLM acts as a "token tree verifier". Output distribution is claimed to be identical to incremental decoding.

## Method
**Tree construction**
- *Expansion-based* (used in all experiments): one SSM, a static vector <k1..km> giving how many tokens to branch at each depth. Default <1,1,3,1,1,1,1,1> (branch 3 ways at the third token, depth 8). Dynamic expansion is left as future work.
- *Merge-based:* several SSMs, each yields a sequence or tree; trees are merged by shared prefixes. SSMs are made diverse by adaptive boosting on OpenWebText: fine-tune SSM 1, drop prompts where it already matches the LLM, fine-tune SSM 2 on the rest, and so on. All SSMs run in parallel (data parallelism), so no added latency.

**Tree attention.** TreeAttention(u) = Attention(S_u), where S_u is the root-to-u token path. Implementation: all tree nodes go into one kernel and one shared KV cache (nodes laid out in depth-first order), with a **topology-aware causal mask** so a node attends only to its ancestors. This replaces one kernel and one KV cache per branch and avoids recomputing shared prefixes.

**Verification**
- Greedy: walk from the root; while some child equals the LLM's argmax at the current node, accept and descend; then append the LLM's own token.
- Stochastic, *multi-step speculative sampling (MSS)*: at node u, pick a random child s (token x_s); accept if r ~ U(0,1) <= P_LLM(x_s|u) / P_SSM(x_s|u). On rejection set P_LLM <- norm(max(0, P_LLM - P_SSM)), remove s, and try the next child. If all children fail (or at a leaf), sample from the current residual P_LLM.
- Theorem 4.2: the output distribution equals the LLM's. Theorem 4.3: P(reject | MSS) <= P(reject | naive sampling), where naive sampling draws from the LLM and checks membership in the tree. Both proofs are deferred to an extended version [28].

**System.** Built on FlexFlow with a FasterTransformer-based attention kernel; Orca-style continuous batching; SSMs data-parallel across GPUs; LLM with tensor parallelism inside a node and pipeline parallelism across nodes. Only token IDs move between request manager and workers. Extra memory per SSM is below 1%.

## Experimental setup
- **LLM / SSM:** LLaMA-7B, OPT-13B, OPT-30B, LLaMA-65B; SSMs LLaMA-68M and OPT-125M.
- **Prompts:** Chatbot Instruction Prompts (CIP), ChatGPT Prompts (CP), WebQA, Alpaca, PIQA (prompts only); up to 128 new tokens.
- **Hardware:** two AWS g5.12xlarge (4x NVIDIA A10 24GB, 48 vCPU, 192 GB each), 100 Gbps Ethernet.
- **Baselines:** vLLM, HuggingFace TGI, FasterTransformer; FlexGen for offloading; own incremental and sequence-based modes.
- **Metrics:** average per-token latency; average verified tokens per LLM step.

## Results
**Draft hit rate (LLaMA-7B target, LLaMA-68M draft; success = LLM's token is in the SSM's top-k)**

| | k=1 | k=2 | k=3 | k=4 | k=5 |
|---|---|---|---|---|---|
| Greedy, range over 5 datasets | 62-70% | 72-81% | 77-85% | 80-88% | 82-89% |
| Stochastic, range | 52-57% | 80-84% | 90-92% | 94-95% | 96-97% |

**Distributed inference**
- 1.5-2.5x over incremental systems on a single node (1 or 4 GPUs); 2.4-2.8x on two nodes (LLaMA-65B).
- A further 1.2-1.5x over sequence-based speculation.
- SpecInfer with empty trees (incremental mode) is on par with the other systems.
- Greedy output is the exact same token sequence as incremental decoding for all prompts.
- Gains **shrink as batch size grows** (tested 1-16): less spare compute for verifying trees.

**Offloading (one A10; weights in CPU RAM)**: 2.6-3.5x over FlexGen. Figure 8 labels, apparently in order BS=1,2,4,8,16: OPT-13B 3.3, 3.3, 3.1, 2.7, 2.6x; OPT-30B 3.5, 3.3, 3.0, 3.0, 2.7x.

**Average verified tokens per step, width k in <1,1,k,1,1,1,1,1> (LLaMA-7B/68M)**

| Dataset | greedy k=1 → 5 | stochastic k=1 → 5 |
|---|---|---|
| Alpaca | 2.95, 3.07, 3.21, 3.33, 3.43 | 1.79, 2.11, 2.26, 2.32, 2.38 |
| CP | 2.58, 3.24, 3.46, 3.59, 3.69 | 1.69, 1.99, 2.15, 2.23, 2.28 |
| WebQA | 2.27, 2.69, 2.86, 2.98, 3.07 | 1.64, 1.93, 2.08, 2.15, 2.21 |
| CIP | 2.73, 3.40, 3.62, 3.79, 3.91 | 1.72, 2.05, 2.19, 2.28, 2.29 |
| PIQA | 2.18, 2.80, 2.97, 3.10, 3.21 | 1.67, 1.93, 2.08, 2.15, 2.21 |

The paper summarizes this as 1.2-1.5x (greedy) and 1.3-1.4x (stochastic) fewer LLM steps than a single sequence.

## Ablations and negative results
- **Width vs latency:** at BS 1-2 wider trees keep lowering latency; at BS >= 4 verification cost rises and width 2-3 is best.
- **Tree decoding vs sequence-based decoding of the same tree:** on par at small batch sizes, up to 1.8x faster at large ones.
- **MSS vs naive sampling (width 5, depth 8):** Alpaca 1.87 → 2.38 tokens (1.27x), CP 1.80 → 2.28, WebQA 1.73 → 2.21, CIP 1.79 → 2.29, PIQA 1.73 → 2.21 (about 1.26-1.28x).
- Width shows diminishing returns (visible in the table above), especially stochastic k=4 → 5.

## Limitations
**Stated by the authors**
- Benefit depends on spare GPU capacity and falls with batch size; most useful for low-latency serving.
- Expansion configuration is static; dynamic expansion is future work.
- Only boosting is explored for combining SSMs (voting, bagging, stacking left open).
- Inter-GPU communication per step is not reduced, only the number of steps.

**Noticed by me (not from the authors)**
- The evaluation uses only expansion with one SSM. The merge/boosted multi-SSM method, a headline contribution, has no numbers in this version (deferred to [28]).
- The expansion configuration is said to "provide good results"; how it was chosen (and whether on the test prompts) is not reported. Branching depth (3rd token) is never varied.
- Table 1 top-k hit rates do not directly predict tree acceptance under sampling. Figure 7 gives no numeric latencies, variance, or SSM/verification time breakdown; "negligible" overhead is asserted more than measured.
- The introduction says SpecInfer predicts the next 4 tokens on average; Table 2 shows about 2.2-3.9 (the count's definition may differ).
- Sampling equivalence with top-k expansion deserves checking: the acceptance ratio treats P_SSM as the proposal distribution, which fits sampled drafts. If children are the deterministic top-k, or drawn without replacement, the true proposal differs. The algorithm does not update P_SSM after a rejection, and the proof is not in this paper.
- No throughput, tail latency, arrival-rate or time-to-first-token results; batch size only up to 16; A10 GPUs only; no SSM larger than 125M parameters and no quantized/pruned drafts tested, although the paper mentions them.
- No output-quality measurement under stochastic decoding (relies on the theorem).
- Vocabulary/tokenizer compatibility and the KV memory held by wider trees are not analysed empirically.

## Open questions and hooks
- **Adaptive tree shape:** choose width/depth per step from draft entropy and current batch size or spare GPU capacity; the width-vs-batch result directly motivates a load-aware controller.
- **Speculative decoding policy:** allocate a node budget by path probability instead of a fixed vector; decide online when to stop speculating (empty tree) under load.
- **Semantic / response caching:** cached answers to similar prompts could supply extra branches merged into the tree (lossless reuse, unlike returning a cached answer). Related: inference with reference (Yang et al.).
- **KV cache:** tree layout plus ancestor mask is a general way to share prefixes; could be applied to multi-sample decoding, beam search, or prefix-cached requests.
- **Quantization:** use a quantized copy of the target as the drafter (or a quantized verifier, which breaks exactness); measure hit rate vs memory.
- **Cascades / routing:** route each request among several SSMs by domain instead of running all and merging; escalate draft size only when acceptance drops.
- **Reasoning budgets:** long chain-of-thought outputs may have regions of very different predictability; vary tree width by phase (thinking vs answer). Not studied here.
