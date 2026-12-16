# MemBoost: A Memory-Boosted Framework for Cost-Aware LLM Inference

- **Authors:** Joris Köster*, Zixuan Liu* (equal contribution), Siavash Khajavi, Zizhan Zheng (Aalto University; Tulane University)
- **Year / venue:** 2026; ICML 2026 Workshop on the Impact of Memorization on Trustworthy Foundation Models (arXiv:2603.26557v3, 17 Jun 2026)
- **Link:** https://arxiv.org/abs/2603.26557

## Problem and core idea

LLM services receive many exact or near-duplicate queries, so a large model recomputes the same answers. RAG grounds one response, semantic caches usually treat the fallback model as loosely coupled, and routers usually assume every query gets some generation pass. MemBoost combines these as "retrieve, decide, escalate if needed, write back if needed": a small LLM answers using a semantic memory of earlier question-answer pairs, escalates to a large "oracle" model when memory is insufficient, and can write the oracle's answer back into memory.

## Method

Components:
1. **Associative Memory Engine (AME).** Stores entries (question, answer, metadata such as category, plus qid and timestamp). For query x_t it returns K candidates M_t. Embeddings: all-MiniLM-L6-v2 on stored query-answer pairs; FAISS cosine (inner product) search; similarity threshold tau = 0.95; top-k = 3.
2. **Large-LLM Oracle.** y*_t = Oracle(x_t). Called when retrieval is missing, ambiguous or judged unreliable.
3. **Meta Controller (MC).** A small LLM. Given x_t and M_t it either returns y_t = MC(x_t, M_t) or calls the oracle; after escalation it decides whether to write (x_t, y*_t, m_t) to the AME.

Cost model, with c_O, c_M, c_R the oracle, MC and retrieval costs, and I_t = 1 when memory is used (0 on escalation):

    C_T = sum_t (c_M(x_t) + c_R(x_t)) + sum_t (1 - I_t) c_O(x_t)

Savings over oracle-only occur iff sum_t I_t c_O(x_t) > sum_t (c_M(x_t) + c_R(x_t)). The stated goal is mean quality (1/T) sum r(x_t, y_t) close to the oracle's with C_T below the oracle-only cost. (The text mistakenly says I_t = 1 both for memory use and for escalation; the formula implies 0 for escalation.)

The paper does **not** give the MC prompt, the rule or confidence signal for escalating, or the write-back criterion (only "newly generated high-quality entries").

## Experimental setup

- **Data:** MMLU-Pro, Business category only (768 examples), scored against ground-truth labels.
- **Workload:** 5,000 requests sampled from those questions by a Zipf distribution, alpha in {0.8, 1.1, 1.4}; random seed 1.
- **Oracle:** Qwen3-14B-FP8-dynamic.
- **MC options:** Qwen3.5-2B; Ministral-3-3B-Instruct-2512; Qwen3-4B-Instruct-2507-FP8.
- **Generation:** temperature 0.0, max 4096 tokens (to allow 5-shot chain-of-thought), no frequency/presence penalty; table lists "enable_thinking": false for the MC.
- **Serving/hardware:** vLLM; MC plus AME on one dedicated NVIDIA A100 80GB, oracle on another. Python 3.10, CUDA 12.8, driver 573.57.
- **Baselines:** each small model alone; the oracle alone.
- **Metrics:** accuracy; memory-use rate over a 200-step window, I-bar_t = (1/200) sum I_s; response time averaged over the previous 100 steps.

## Results

Accuracy (%), Table 2:

| Method | Zipf 0.8 | Zipf 1.1 | Zipf 1.4 |
|---|---|---|---|
| Qwen3.5-2B alone | 50.0 | 43.5 | 37.1 |
| Ministral-3-3B alone | 53.8 | 46.4 | 38.2 |
| Qwen3-4B alone | 74.5 | 75.6 | 80.5 |
| Qwen3-14B oracle alone | 76.4 | 79.9 | 85.0 |
| MemBoost (Qwen3.5-2B) | **76.7** | **81.8** | **87.4** |
| MemBoost (Ministral-3-3B) | 76.2 | 79.7 | 85.0 |
| MemBoost (Qwen3-4B) | 76.1 | 79.8 | 85.0 |

- MemBoost with a 2B controller beats the oracle in all three workloads (+0.3, +1.9, +2.4 points; differences computed from the table). The authors attribute this to reusing correct stored answers, avoiding new generation errors.
- The other two controllers are within 0.3 points of the oracle.
- **Memory use (Figure 2, read approximately from the plot):** rises over the stream in all settings, ending around 95-100%. At alpha 0.8 it starts near 40% or below and climbs slowly; at 1.4 it is already around 90% early. Ministral-3-3B uses memory somewhat less than the two Qwen controllers, most visibly at 0.8.
- **Latency (Figure 3, read approximately; the alpha is not stated):** oracle-only stays about 3-4 s per request; MemBoost starts around 2-3 s and falls to roughly 0.2-1 s by step 5,000.
- No aggregate numbers are reported for oracle-call rate, cost, tokens, GPU time or speedup. Cost savings are inferred from the memory-use rate under the assumption that c_O dominates.

All results hold only for this setup: one 768-question multiple-choice category, repeats that are sampled from a fixed pool, one seed.

## Ablations and negative results

There are no ablations: nothing on tau, k, the embedding model, write-back on/off or its policy, or the separate contribution of cache versus router. The only visible negative signals are that the weak small models alone get **worse** as skew grows (50.0 to 37.1; 53.8 to 38.2) while others get better, and that Ministral escalates more often than the Qwen controllers.

## Limitations

**Stated by the authors (Appendix A):**
- No evaluation on open-ended long-form QA or coding, where outputs are longer and error modes may differ.
- The workload is mostly repeats of fixed benchmark questions, not paraphrases or merely similar queries; real traffic raises the risk of false hits. Paraphrased and semantically overlapping workloads are left for future work.

**Noticed by me (not stated in the paper):**
- **Missing key baseline:** no plain exact-match or semantic cache in front of the oracle. With exact repeats and temperature 0, that would be expected to reproduce oracle accuracy while calling it only once per unique question, with no controller LLM. So the value of the MC is not demonstrated. No cascade or router baseline either.
- **Beating the oracle is unexplained.** Replaying a deterministic oracle's answers to exact duplicates cannot by itself exceed oracle accuracy. The gain must come from elsewhere: the MC answering some questions better than the oracle, non-determinism, memory containing gold answers, or a protocol difference. The paper gives no breakdown of accuracy by path (MC vs oracle vs reused), so leakage cannot be ruled out.
- The embeddings are described as covering query-answer pairs while lookup is by query; the effect on a 0.95 threshold is not studied. MiniLM's short input limit could also truncate long MMLU-Pro questions with options (my inference; not measured).
- Zipf weighting makes a few head questions dominate accuracy, which likely explains the large swing of the baselines with alpha. One seed (one mapping of questions to ranks), no error bars.
- False-hit rate, hit precision, escalation accuracy, MC token usage and retrieval overhead are not measured. The MC still generates on every request, so c_M may be far from negligible against a 14B oracle.
- The oracle is only 14B, and Qwen3-4B alone is already within 1.9-4.5 points of it, so the quality gap to bridge is small.
- Cold start, eviction, staleness, memory growth, concurrency and throughput are not addressed.

## Open questions and hooks

- **Semantic caching:** how do tau and false-hit rate trade off on paraphrased or "same template, different numbers" streams (common in Business/quantitative questions)? Could the small model verify a hit instead of using a fixed threshold?
- **Write-back policy:** which oracle or small-model answers deserve storage? Admission by expected reuse frequency and confidence; error propagation when a wrong answer is cached and replayed to popular queries; eviction and re-verification.
- **Cascades/routing:** replace the unspecified MC judgment with a calibrated escalation signal (log-probabilities, self-consistency) and compare against cache + cascade baselines at equal cost.
- **Reasoning budgets:** on near-hits, give the small model the cached reasoning and a short budget; on misses, escalate with a full budget. How much thinking does a retrieved solution save?
- **Speculative decoding:** use the retrieved answer as a draft for the large model on near-hits, which keeps verification by the strong model (retrieval-based or lookup decoding).
- **KV cache:** retrieved entries lengthen the MC prompt; prefix caching of frequent entries could reduce c_M.
- **Quantization:** the oracle and Qwen3-4B are FP8; cheaper quantized controllers or oracles change the break-even condition, which could be measured instead of assumed.
- **Evaluation:** a benchmark that reports cost and accuracy per path, includes paraphrases and adversarial near-duplicates, and always includes the trivial cache baseline.
