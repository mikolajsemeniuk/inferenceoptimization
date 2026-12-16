# FrugalGPT: How to Use Large Language Models While Reducing Cost and Improving Performance

- Authors: Lingjiao Chen, Matei Zaharia, James Zou (Stanford University)
- Year/venue: 2023, arXiv:2305.05176v1 [cs.LG], 9 May 2023 (preprint; this summary is based on that version, 13 pages, no appendix)
- Link: https://arxiv.org/abs/2305.05176

## Problem and core idea
Commercial LLM APIs have heterogeneous prices that differ by up to two orders of magnitude, so sending every query to the strongest model is expensive. The paper's example: a small business with 15,000 customers, each asking 3 questions twice a week (360,000 queries/month), 1800 prompt tokens and 80 output tokens per query, pays about $21.2K per month on GPT-4 ($0.03 input, $0.06 output per 1K tokens).

Core idea: treat LLM use as a budget-constrained optimization over strategies. Three families are outlined; only one (the cascade) is implemented and evaluated, under the name FrugalGPT.

## Method

### Problem statement
Maximize E[r(a, â(s,q))] subject to E[c(s,q)] ≤ b, where s is a strategy (prompts, APIs, aggregation), r a reward against the true answer a, and b the average per-query budget. API cost for model i and prompt p: c_i(p) = c̃_{i,2}·|f_i(p)| + c̃_{i,1}·|p| + c̃_{i,0} (output length, input length, fixed per-request fee).

### Three strategy families
1. **Prompt adaptation**: prompt selection (keep only a few in-context examples, possibly chosen per query); query concatenation (send shared few-shot context once and ask several questions in one call).
2. **LLM approximation**: a completion cache (reuse a stored response if a similar query was answered); fine-tuning a cheap model on an expensive model's answers (the authors note this also shortens prompts and improves latency).
3. **LLM cascade**: call APIs in sequence and stop when the answer is judged reliable.

Compositions are suggested (joint prompt + LLM selection; cascades mixing APIs and fine-tuned models), at the price of higher training compute. None of families 1, 2 or the compositions is measured.

### The cascade
Two components: a scoring function g(q, answer) ∈ [0,1] and a router that picks an ordered list L of m APIs (m = 3 in experiments) and thresholds τ. Return the answer of the i-th model if g ≥ τ_i, otherwise query the next one.

    max_{L,τ}  E[ r(a, f_{L_z}(q)) ]
    s.t.       E[ Σ_{i=1..z} ( c̃_{L_i,2}|f_{L_i}(q)| + c̃_{L_i,1}|q| + c̃_{L_i,0} ) ] ≤ b
               z = first i with g(q, f_{L_i}(q)) ≥ τ_i   (printed as "arg min")

This is a mixed-integer problem. The authors' optimizer (i) prunes candidate lists, ignoring lists of LLMs whose answers rarely disagree, and (ii) approximates the objective by interpolating it from a few samples. No algorithm box, complexity analysis or further detail is given.

Scorer: a small regression model that predicts from (query, answer) whether the generation is correct; the case study uses DistilBERT, argued to be much cheaper than any of the LLMs.

## Experimental setup
- **12 APIs, 5 providers**, prices retrieved March 2023. USD per the table's column headed "10M tokens" (input / output / per request):
  - OpenAI: GPT-Curie 2/2/0; ChatGPT 2/2/0; GPT-3 20/20/0; GPT-4 30/60/0
  - AI21: J1-Large 0/30/0.0003; J1-Grande 0/80/0.0008; J1-Jumbo 0/250/0.005
  - CoHere Xlarge 10/10/0; ForeFrontAI QA 5.8/5.8/0
  - Textsynth: GPT-J 0.2/5/0; FAIRSEQ 0.6/15/0; GPT-NeoX 1.4/35/0
- **Datasets** (size, few-shot examples in prompt): HEADLINES (financial news, gold price trend up/down/neutral/none; 10,000; 8), OVERRULING (legal sentence classification; 2,400; 5), COQA (conversational reading comprehension turned into direct QA; 7,982; 2). Each split randomly into train (to learn the cascade) and test; ratio not stated.
- **Baselines**: each individual API only.
- **Metrics**: accuracy and total dollar cost. Hardware and latency: not reported.

## Results

### Matching the best single model (Table 3, cost in $)

| Dataset | Best single model | Its cost | FrugalGPT cost | Saving |
|---|---|---|---|---|
| HEADLINES | GPT-4 | 33.1 | 0.6 | 98.3% |
| OVERRULING | GPT-4 | 9.7 | 2.6 | 73.3% |
| COQA | GPT-3 | 72.5 | 29.6 | 59.2% |

### Case study (HEADLINES, budget $6.5, about one fifth of GPT-4's cost)
Learned cascade: GPT-J (accept if score > 0.96), then J1-L (accept if score > 0.37), then GPT-4. FrugalGPT: accuracy 0.872 at $6.5; GPT-4: 0.857 at $33.1. So 1.5 points higher at 80% lower cost.

### Trade-off curves (Figure 5)
- At equal cost, accuracy improves over the best single model by "up to 4%" (abstract) or "up to 5%" (Figure 5 caption).
- OVERRULING: 1% accuracy gain together with 73% cost reduction relative to GPT-4.
- HEADLINES curve rises steeply at very low cost and is then flat at about 0.87: extra budget buys nothing (read from the figure).
- COQA is hard for all models (absolute accuracy stays below 0.5); GPT-3 beats the much costlier GPT-4, and ChatGPT is at about 0.2 (read from the figure).
- Price ranking of APIs depends on the workload (J1 is second most expensive on HEADLINES, GPT-3 on the other two), because J1 charges only for output while others charge for input too. A costlier API can be less accurate (J1 vs GPT-3 on HEADLINES).

### Complementarity: MPI (Figure 4)
MPI = fraction of queries where model A is right and model B wrong; an upper bound on the gain from adding A to B. On HEADLINES, GPT-C, GPT-J and J1-L are each right on about 6% of queries where GPT-4 is wrong. On COQA, GPT-3 is right on 13% of queries where GPT-4 is wrong. On OVERRULING, the headroom over GPT-4 is only about 1-3% for most models, whereas weak models such as GPT-J miss up to 46% that GPT-3/GPT-4 get right.

### Example cascades (Figure 5, right)
Thresholds differ strongly by task: about 0.96/0.37 (HEADLINES), 0.9/0.9 (OVERRULING), 0.2/0.3 with GPT-3, J1, GPT-4 (COQA).

## Ablations and negative results
- No ablations: none on the scorer, cascade length, pruning/interpolation optimizer, or number of training labels.
- Stated failure mode: in one example all three models give the same answer, yet the scorer is unsure about the first two and the query goes through the whole chain. The authors call avoiding this an open problem.

## Limitations stated by the authors
- Labelled examples are needed to train the cascade.
- Training data should come from the same or a similar distribution as test data.
- Learning the cascade costs resources; it pays off only if the served query volume exceeds the training data.
- Other methods (e.g. faster attention) are not covered; latency, fairness, privacy and environmental impact are not optimized; uncertainty quantification is left for future work.

## Limitations noticed by me (not stated in the paper)
- **Weak baselines**: only single APIs. No random routing, majority voting/self-consistency, agreement-based or log-probability confidence, query-only router, or oracle cascade. The value of the DistilBERT scorer is therefore not isolated.
- **Hidden costs**: scorer training and inference, and the labelling calls across 12 APIs, appear not to be included in the reported costs (the paper does not say).
- **Latency** of sequential calls on hard queries is not measured.
- **Scorer quality** is never reported (calibration, AUC, error rate at threshold). No variance, confidence intervals or repeated splits; train/test sizes and test-set size behind the dollar figures are missing.
- **Narrow tasks**: two are closed-label classification and one is short-answer QA. No long-form generation or code, where correctness scoring is much harder.
- **Four of the five techniques have no evidence**: prompt selection, concatenation, cache and fine-tuning are only diagrams.
- **Possible internal inconsistencies**: the price table header says 10M tokens, but the values agree with the worked example only if read per 1M (GPT-4 $0.03/1K). The text says savings "range from 50% to 98%" while the table minimum is 59.2%. The OVERRULING examples show different second models (J1-L in one, ChatGPT then GPT-3 in another), presumably different budgets, unexplained.
- **98% headline** is the best of three datasets and is for matching accuracy only; the HEADLINES case study gives 80%.
- **No drift analysis**: API versions and prices change, and the learned (L, τ) may go stale.
- Table 3 targets "match the best single model" on a curve; it is unclear whether τ was chosen on train data or the operating point was picked from test results.

## Open questions and hooks to other techniques
- **Semantic caching**: the completion cache is proposed but unevaluated. Put a cache in front of the cascade and let the same reliability scorer gate cache hits, or cache only answers accepted with high scores (cascade-verified cache entries). Joint optimization of similarity threshold and τ under one error budget.
- **Speculative decoding**: a cascade is verification at whole-answer level; segment- or step-level scoring would let the small model's correct prefix be kept when escalating instead of discarding it.
- **KV cache / prefix caching**: few-shot prefixes repeat on every call. With modern cached-input pricing or self-hosted prefix reuse, the cost model c̃·|p| changes, and query concatenation and prompt selection (which can break prefix reuse) need re-evaluation.
- **Quantization**: cascade tiers could be quantized variants of one self-hosted model; is their error complementarity (MPI) high enough to justify escalation?
- **Cascades/routing**: compare post-hoc scoring with pre-generation routing; hybrid that predicts the starting tier to avoid full-chain traversal; early exit when two cheap models agree (targets the stated failure case); label-free or online training of thresholds under distribution shift, with risk guarantees.
- **Reasoning budgets**: treat thinking-token budget levels of one model as cascade tiers, with g deciding whether to spend more; output-token cost then dominates and the fixed-length cost assumption no longer holds.
- **Self-hosted serving**: replace dollar cost with GPU time, TTFT and throughput; batching and load then change which cascade is optimal.
