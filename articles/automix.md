# AutoMix: Automatically Mixing Language Models

- **Authors:** Pranjal Aggarwal*, Aman Madaan*, Ankit Anand, Srividya Pranavi Potharaju, Swaroop Mishra, Pei Zhou, Aditya Gupta, Dheeraj Rajagopal, Karthik Kappaganthu, Yiming Yang, Shyam Upadhyay, Manaal Faruqui, Mausam (*equal contribution; CMU, IIT Delhi, Google, Google DeepMind, xAI, USC)
- **Venue / year:** NeurIPS 2024 (arXiv v5, January 2025; first posted 2023)
- **Link:** https://arxiv.org/abs/2310.12963 (code: github.com/automix-llm/automix)

## Problem and core idea
Given N black-box LMs ordered by size, with cost C_i and unknown per-query performance P_i, maximize quality for any total cost. Only API access is assumed, plus a small train set of (context, question, gold, model answer). AutoMix is a cascade: (1) the small model answers; (2) the **same** small model verifies its own answer against the context (framed as entailment); (3) a router accepts the answer or escalates. The verifier is noisy and ill-calibrated, so routing is modelled as a POMDP. It should also learn that some queries are unsolvable by any model and not pay for escalating them.

## Method
**Self-verification.** A generic few-shot prompt (no training, same for all tasks) asks for reasoning and a Correct/Incorrect verdict. It is sampled k times at high temperature; v = (1/k) Σ 1{correct}. k = 8, so v takes 9 discrete values.

**Threshold router (N=2).** Return the SLM answer if v ≥ t, else call the LLM. Sweeping t traces the cost–quality curve.

**POMDP router.**
- State: ⟨i, Perf_LM1, …, Perf_LMN⟩ (current model index plus the true, unobserved score of every model on this query).
- Actions: keep the current answer, or route to a larger LM_j (which also runs its verifier, except for LM_N).
- Observation: the verifier value v from the current model.
- Reward: R = P − λ·C; λ sets the user's trade-off. Discount γ = 1.
- Transitions are deterministic (only the stage index changes).
- Observation model: Gaussian KDE over training points for P(s,o) and P(s), then P(o|s) = P(s,o)/P(s).
- Solver: AdaOps (online particle-filter search), starting from a uniform belief. The appendix also gives a simple particle filter plus tree search; with finitely many observation sequences the policy can be precomputed as a lookup table.

**Metric.** IBC_M = (P_M − P_SLM)/(C_M − C_SLM). IBC_BASE is the same for "always LLM". ΔIBC = (IBC_M − IBC_BASE)/IBC_BASE × 100. Positive means the method lies above the straight SLM–LLM line (random mixing). Table values are averaged over five equally sized cost regions.

## Experimental setup
- **SLMs:** GPT-3.5, Llama-2-13B, Mistral-7B-instruct-v0.2. **LLM:** GPT-4. **Three-model:** an SLM, Llama-2-70B, GPT-4.
- **Cost model (fixed per call, not per token):** SLM = 1; verifier = 1 (all 8 samples counted as one call, because long context dominates); LLM = 60, 100, 200 for GPT-3.5, Llama-2-13B, Mistral-7B (as listed, "respectively"). Total C = C_SLM + C_ver + w·C_LLM. Baseline routers cost 0.
- **Datasets (1000 sampled validation instances each):** QASPER (F1), CoQA (F1), QuALITY (accuracy), MuTual (accuracy), DiPlomat (accuracy). All are context-grounded; context is cut to at most 3500 tokens by retrieval with all-MiniLM-L6-v2.
- **Generation:** greedy, one sample. Verification: 8 samples.
- **Baselines:** FrugalGPT (fine-tuned DistilBERT confidence router), HybridLLM (DeBERTa router choosing SLM or LLM before generation).
- **Serving:** vLLM for open models. No GPU type is reported for the experiments.

## Results
ΔIBC (%) as DiPlomat / MuTual / CoQA / QASPER / QuALITY. +T = threshold, +P = POMDP.

| SLM | Method | DiPl | MuTual | CoQA | QASPER | QuALITY |
|---|---|---|---|---|---|---|
| Mistral-7B | FrugalGPT | 16.8 | 20.3 | -16.7 | 7.7 | 8.1 |
| | HybridLLM | 67.1 | 3.4 | 10.5 | 0.4 | 2.7 |
| | AutoMix+T | 149.7 | 46.7 | 12.1 | 67.9 | 33.6 |
| | AutoMix+P | 156.8 | 46.7 | 12.4 | 69.3 | 51.6 |
| Llama-2-13B | FrugalGPT | -7.0 | -8.7 | 2.6 | 9.4 | -4.7 |
| | HybridLLM | 3.8 | 2.2 | -0.5 | 7.2 | 6.5 |
| | AutoMix+T | 50.1 | 11.8 | 86.5 | -0.2 | 9.4 |
| | AutoMix+P | 58.5 | 12.4 | 83.1 | 8.5 | 10.3 |
| GPT-3.5 | FrugalGPT | 30.1 | 11.1 | 37.0 | 87.2 | 10.1 |
| | HybridLLM | 8.3 | 1.8 | 20.1 | 21.7 | 11.8 |
| | AutoMix+T | 168.2 | 18.3 | 62.7 | 109.8 | 23.5 |
| | AutoMix+P | 151.2 | 18.8 | 65.0 | 114.7 | 24.1 |

- Headline: more than 50% cost reduction at comparable performance. DiPlomat averages +122% ΔIBC across SLMs. AutoMix+P is positive in all 15 configurations; the authors call it clearly better in 13/15 curve plots.
- Task difficulty spans about 30–90% accuracy; the SLM–LLM gap spans 8% to about 50%.
- **Training size:** with 50 examples AutoMix keeps about 15% ΔIBC and beats baselines by more than 20 points absolute. FrugalGPT narrows the gap as data grows (gains most visible below 1000 examples).
- **Cost ratio:** good gains from about 1:10 (main text; the appendix says 1:25 gives non-trivial gains on most datasets). The appendix also reports wins at 20:1 and larger gains at 2000:1.
- **Out-of-domain router** (train on one dataset, test on the other four; mean ΔIBC for Mistral / Llama / GPT-3.5): AutoMix 28.3 / 31.5 / 70.9; FrugalGPT 12.5 / 0.0 / 14.3; HybridLLM 2.4 / -2.8 / 7.6.
- **Latency:** POMDP decision under 1 ms for two models. The authors argue there is no overhead relative to LM inference.
- **Three models:** AutoMix beats FrugalGPT, "Union AutoMix" (pick a two-model pair per cost region) and "Chained AutoMix". It can skip a middle model that is worse than the SLM. In one MuTual/GPT-3.5-style case it used a weaker 70B model's verifier signal and even exceeded GPT-4 at roughly half the cost.

## Ablations and negative results
- Threshold vs POMDP is the main ablation, and the difference is often tiny (MuTual/Mistral 46.7 vs 46.7; CoQA/Mistral 12.1 vs 12.4). Threshold wins on CoQA/Llama (86.5 vs 83.1) and DiPlomat/GPT-3.5 (168.2 vs 151.2). Large POMDP gains are few (QuALITY/Mistral 51.6 vs 33.6; QASPER/Llama 8.5 vs -0.2).
- Verifier precision does not rise monotonically with v on QuALITY and QASPER (Llama-2-13B).
- Failure example: the verifier rejects a correct paraphrase. Another shows the gold label itself being wrong.
- Some three-model cases show negligible or negative gains, attributed to poor verification by the middle model.
- Chained AutoMix underperforms: no direct SLM→LLM jump, and it always pays the middle verifier.

## Limitations
**Stated by authors:** results may depend on models and datasets; the design needs dialogue or context-grounded tasks, so factual QA and commonsense reasoning are not covered; cheaper strong models may reduce the need for routing; extension to subjective generation tasks is future work.

**Noticed by me (not stated as limitations in the paper):**
- Fixed per-call costs: no token accounting. Eight verifier samples with written reasoning are priced as one SLM call. With long verdicts, short answers, self-hosting or no prefix caching this may be far from true. Verification latency (serial, before escalation) is not measured, despite the "no overhead" claim.
- No end-to-end table of absolute quality and cost in the text; results are mainly ΔIBC and curves. ΔIBC is relative to a slope, so a large value can reflect a small absolute gain.
- Reporting inconsistencies: verifier temperature 1 vs 0.7; "4-shot" prompt vs a "3-shot" listing; FrugalGPT is said to be only "equalled" on QASPER/Llama while the table shows 8.5 vs 9.4; "AutoMix+P matches or exceeds +T" is contradicted by two cells above.
- How the 1000 instances are split between router training and testing is not clearly described; no confidence intervals or seeds for the table.
- Missing simple baselines: self-consistency or log-probability confidence, a logistic regression or isotonic fit on v, an oracle router. With one scalar observation with 9 values, a POMDP may be heavier than necessary for N=2. A SelfConsistency curve appears only in the GPT-3.5 figure legend.
- Models are dated (Llama-2, Mistral-7B, GPT-3.5/4); no reasoning models.

## Open questions and hooks to other techniques
- **Cheaper verification:** replace 8 sampled critiques with one forward pass (P("Correct") from logits, or a linear probe on hidden states). Compare quality per verifier token.
- **KV cache:** generator and verifier share the long context, so prefix caching and parallel sampling should make the cost assumption measurable. Placement of the context in the prompt matters.
- **Speculative decoding:** use the SLM both as drafter and verifier; on escalation feed its answer to the large model as a draft so rejected work is reused.
- **Reasoning budgets:** treat "same model with more thinking tokens" as the larger arm; the belief state could choose the budget, including giving up on unsolvable queries.
- **Quantization:** does a quantized SLM verify as well as the full-precision one? Arms could be precision levels of one model.
- **Semantic caching:** verify a cached answer against the new query and context with the same entailment check before serving it; the router then chooses between cache, SLM and LLM.
- **Routing:** combine pre-generation routing (HybridLLM-like) with post-generation verification so hard queries skip the SLM; verify without context for factual tasks, where this method does not apply.
