# When to Reason: Semantic Router for vLLM

- **Authors:** Chen Wang (IBM Research), Xunzhuo Liu (Tencent), Yuhan Liu (University of Chicago), Yue Zhu (IBM Research), Xiangxi Mo (UC Berkeley), Junchen Jiang (University of Chicago), Huamin Chen (Red Hat)
- **Year / venue:** 2025, NeurIPS 2025 Workshop MLForSys; arXiv:2510.08731v1 (9 Oct 2025)
- **Link:** https://arxiv.org/abs/2510.08731
- **Size:** short paper (about 4.5 pages of body, references, figure appendix)

## Problem and core idea

Reasoning (chain-of-thought, inference-time scaling) raises accuracy on some tasks but costs latency and tokens, and is unnecessary for many simple prompts. Open-source engines such as vLLM have no built-in semantic routing to control this. The proposal is a router in front of vLLM that classifies the intent of each prompt and turns reasoning on only when it is expected to help. Unlike FrugalGPT or RouteLLM, which route between models, the decision here is about the reasoning mode.

Related work as cited by the paper: FrugalGPT reports up to 98% cost reduction; Wilhelm et al. report CoT can raise energy cost up to 150x with little benefit on knowledge tasks; Sprague et al. find CoT helps mainly math and symbolic reasoning.

## Method

Pipeline: prompt -> embedding + intent classifier -> "simple" goes to a non-reasoning path, "complex" to a reasoning (CoT-enabled) path -> answer. The paper gives **no formulas, no algorithm, no decision threshold, and no table mapping category to reasoning on/off**.

Components:
- **Classifier:** fine-tuned ModernBERT, multi-task. Training data: MMLU-Pro (~12K samples, ~14 domains), Microsoft Presidio (~50K token-level PII examples), jailbreak datasets (JailbreakBench is cited).
- **Rust core** on Hugging Face Candle: category classification, PII detection and jailbreak detection, run as multi-stage parallel inference with batching; CPU or GPU.
- **Integration:** Go layer over CGO (statically linked), exposed as an Envoy External Processing (ext_proc) filter over gRPC; fits Kubernetes, service meshes and API gateways.

The background section describes semantic routing as cosine similarity between query and route-utterance embeddings; the implemented system is described as a fine-tuned classifier.

## Experimental setup

- **Model:** Qwen/Qwen3-30B-A3B (name as printed), used for all modes.
- **Serving:** vLLM v0.10.1, NVIDIA L4 GPU, tensor parallelism degree 4.
- **Dataset:** MMLU-Pro, 14 domains. The number of test questions is not stated.
- **Baselines:** the same model in six modes: "neutral reasoning" (NR) and "explicit chain-of-thought" (XC), each as base, reason_on and reason_off.
- **Metrics:** accuracy, average latency (s), average total tokens.

## Results

Table 1 (all exact numbers the paper reports):

| Method | Accuracy | Latency (s) | Tokens |
|---|---|---|---|
| Semantic Router | 58.57% | 13.09 | 887.5 |
| Direct vLLM | 48.33% | 24.76 | 1,722.1 |
| Change | +10.24 pp | -47.1% | -48.5% |

- Accuracy gain reported as significant, p < 0.01 (test not named).
- Router improves 11 of 14 domains. Gains above 20 pp in business and economics. Engineering and computer science stay hard; math and biology are "mixed".
- Appendix: latency cut over 40% even in reasoning-sensitive areas such as math and physics (the text's claim; see the figure reading below).

### Per-category values (my approximate reading of Figures 2-5, not numbers printed in the text)

Router accuracy: biology .65, business .70, chemistry .60, CS .45, economics .85, engineering .40, health .40, history .65, law .50, math .60, other .60, philosophy .50, physics .70, psychology .60.

- Biology: fixed modes reach about .85, well above the router's .65. Math: best fixed mode about .75 vs .60. Philosophy and "other": some fixed modes (about .65-.70) beat the router.
- Tokens: the router is about 250-900 in business, economics, health, history, law, other, philosophy, physics, psychology. It is about 1,300-1,500 in biology, chemistry and CS, and about 1,900 in engineering and math, close to the fixed modes (about 2,100-2,200).
- Latency: router about 3-12 s in the cheap domains, about 29 s in engineering and math, where the fixed modes are about 28-33 s. So the "over 40% cut in math" claim appears to **contradict Figure 5** for math; physics (about 12 s vs about 27 s) does fit.

## Ablations and negative results

No ablations: no classifier accuracy, no router overhead, no oracle or random router, no separate effect of the PII or jailbreak stages. Negative results are only the weaker categories listed above.

## Limitations

**Stated by the authors:** challenges remain in technical and reasoning-heavy areas (engineering, CS, math, biology); routing strategies need refining. There is no limitations section.

**My observations (not from the authors; inferences should be verified):**
1. **Likely tiny test set.** Every per-category accuracy looks like a multiple of .05, suggesting 20 questions per category (about 280 in total). The mean of the 14 router values I read is 58.57%, matching Table 1. One question is then 5 pp, so per-domain claims are very noisy.
2. **"Direct vLLM" seems to be an average, not one baseline.** 48.33% equals 812/1680, which fits the mean over six modes x 280 questions. Table 1 does not say which mode it is. If it is an average, the best fixed mode is stronger than the baseline shown, and the headline gain is overstated by an unknown amount.
3. **The reasoning toggle may not have worked in the baselines.** In Figures 4-5 all six fixed modes, on and off alike, have nearly the same tokens and latency in each domain. The savings come from the router producing much shorter outputs than any "reason_off" mode, which is unexplained if both use the same model with reasoning off.
4. **Router beats every fixed mode in some domains** (e.g., business .70 vs at most about .55). A pure on/off selector over the same prompts should not do this, so the router path probably differs in something else (system prompt, sampling, output settings). Not described.
5. **Train/eval overlap risk.** The classifier is trained on MMLU-Pro and evaluated on MMLU-Pro; no split is stated. The evaluated domains are exactly the classifier's label set.
6. Routing appears to be a static per-category rule, so within-category difficulty is ignored.
7. No load test, throughput, concurrency or tail latency, although the system is presented as high-performance. Classifier latency and memory are not reported.
8. No variance, seeds, max-token limit or sampling settings. Token split into prompt, thinking and answer is missing. PII and jailbreak detection are never evaluated.
9. Only one model, one benchmark (multiple choice), one hardware setup.

## Open questions and possible hooks

- **Honest baseline for reasoning routers:** always-off, always-on, random at matched budget, per-category oracle, per-query oracle, on thousands of questions with paired tests. This paper leaves all of them open.
- **Per-query instead of per-category gating:** use an embedding or logit-based uncertainty signal; or answer without thinking first and escalate (cascade) when confidence is low.
- **Agreement as a gate:** sample cheap no-think answers and think only on disagreement.
- **Reasoning budgets:** predict a thinking-token budget instead of a binary switch; study the accuracy-vs-budget curve per domain.
- **Semantic caching:** the router already computes an embedding per prompt; it could also serve a cache lookup, or cache routing decisions. Which is safe to reuse, the answer or only the on/off decision?
- **KV cache / prefix caching:** if think and no-think paths use different templates or system prompts, what happens to prefix-cache hit rates, and should routing be cache-aware?
- **Speculative decoding, quantization:** cheap path on a quantized or small model, expensive path on the full one; reasoning traces might suit speculation differently from short answers.
- **Under load:** shorter outputs raise serving capacity; a load-adaptive policy could trade reasoning for tail-latency targets and report goodput.
- **Robustness:** how much does accuracy drop when the intent classifier misroutes, or on inputs outside the MMLU-Pro domains (distribution shift, adversarial prompts that force reasoning to inflate cost)?
