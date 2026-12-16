# Token-Budget-Aware LLM Reasoning (TALE)

- **Authors:** Tingxu Han, Zhenting Wang (equal contribution), Chunrong Fang, Shiyu Zhao, Shiqing Ma, Zhenyu Chen (Nanjing University, Rutgers, UMass Amherst)
- **Year / venue:** 2024 (arXiv 2412.18547; version read: v6, dated 16 Oct 2026). The PDF text names no venue.
- **Link:** https://arxiv.org/abs/2412.18547. Code: https://github.com/ControllableModel/TALE

## Problem and core idea

Chain-of-Thought (CoT) improves accuracy but produces long outputs. The paper claims much of this length is redundant and can be cut by writing a numeric budget into the prompt: "Let's think step by step and use less than *B* tokens". The right *B* depends on the question and the model.

The key observation is **"token elasticity"**: models often ignore a budget that is too small and produce *more* tokens than under a moderate one. In the running example (GPT-4o-mini), direct answering takes 15 tokens (wrong answer), vanilla CoT 258, a 10-token budget 157, and a 50-token budget 86. So the goal is not the smallest requested budget but the one giving the smallest *actual* output while staying correct.

## Method

### Offline budget search (needs the ground truth)

- The upper bound is the token count of the vanilla CoT answer. The search repeatedly halves the budget.
- **Implicit monotonicity assumption:** wrong at budget *B* implies wrong below it; correct at *B* implies correct above it. It held for 90.91% of randomly sampled GSM8K items (sample size not given).
- Greedy feasibility check (Algorithm 2): accept a smaller budget β only if `M(x, β) == y` and actual tokens `t(β) < t(β0)`, where β0 is the previous feasible budget. Stop at the first failure.
- Objective: β* = argmin T(x, β) subject to LLM(x, β) = y, with 0 < β ≤ T_vanilla(x).
- Cost: about 354 minutes on an A100 for 7473 GSM8K samples.

### TALE-EP (estimate and prompt, training-free)

1. By default the reasoning LLM itself estimates the budget zero-shot: "Analyze the given question and estimate the minimum number of tokens required to generate a complete and accurate response", answered as `Budget: [[N]]`.
2. That N is inserted into the CoT-with-budget prompt and the model answers.

Settings: temperature 0.1, a single reasoning path, seed 1024.

### TALE-PT (post-training)

Targets y_i are the outputs generated under the searched β*.

- **SFT:** cross-entropy on y_i. LoRA rank 8, alpha 32, 3 epochs, batch 16, lr 1e-4, weight decay 0.01.
- **DPO:** y_i is the positive, the vanilla CoT output the negative; loss −(1/N) Σ log P(y_i ≻ y'_i), with P = exp s(y)/(exp s(y) + exp s(y')) and s the summed token log-probability. Same LoRA, 2 epochs, batch 16, lr 3e-5, weight decay 0.001.

At inference TALE-PT needs no budget in the prompt.

## Experimental setup

- **Models:** GPT-4o, GPT-4o-mini, Yi-lightning, o3-mini (EP); Llama-3.1-8B-Instruct (PT, latency, EP-vs-PT).
- **Data:** GSM8K; GSM8K-Zero (answers are embedded in the questions, built to expose over-reasoning); MathBench Arithmetic, Middle, High, College. For generalization: code summarization (CodeSearchNet), empathetic response generation, code generation (Austin et al. 2021).
- **Baselines:** direct answering and vanilla CoT only.
- **Metrics:** exact-answer accuracy, mean output tokens, expense per sample in 10⁻⁵ USD (input plus output tokens), BLEU for open-ended tasks.
- **Hardware:** only the A100 for the search is stated.

## Results

### TALE-EP on GPT-4o-mini (Table 3): accuracy / output tokens / expense

| Dataset | Direct | Vanilla CoT | TALE-EP |
|---|---|---|---|
| GSM8K | 28.29 / 12.46 / 39.43 | 81.35 / 318.10 / 541.09 | 84.46 / 77.26 / 279.84 |
| GSM8K-Zero | 97.21 / 18.85 / 91.69 | 99.50 / 252.96 / 886.79 | 98.72 / 22.67 / 276.12 |
| MB-Arithmetic | 59.67 / 41.10 / 9.78 | 75.00 / 313.51 / 78.58 | 73.67 / 39.60 / 18.62 |
| MB-Middle | 33.33 / 5.00 / 3.58 | 84.67 / 553.93 / 68.22 | 79.33 / 238.14 / 42.95 |
| MB-High | 51.33 / 5.00 / 4.07 | 84.00 / 653.24 / 82.44 | 80.00 / 254.82 / 47.61 |
| MB-College | 44.00 / 5.00 / 3.68 | 78.00 / 675.78 / 81.56 | 70.00 / 259.85 / 45.60 |
| Average | 52.31 / 14.57 / 25.37 | 83.75 / 461.25 / 289.78 | 81.03 / 148.72 / 118.46 |

The text reports tokens at 32% and expense at 41% of vanilla CoT. The loss is small on easy data and largest on College (−8 points).

### Across models, MathBench-College (Table 4): accuracy / tokens / expense

| Model | Direct | Vanilla CoT | TALE-EP |
|---|---|---|---|
| Yi-lightning | 66.67 / 80.01 / 3.09 | 79.33 / 998.10 / 21.55 | 76.67 / 373.52 / 17.25 |
| GPT-4o-mini | 44.00 / 5.00 / 3.68 | 78.00 / 675.78 / 81.56 | 70.00 / 259.85 / 45.60 |
| GPT-4o | 57.33 / 5.00 / 61.34 | 84.00 / 602.29 / 1359.42 | 80.00 / 181.61 / 759.95 |
| o3-mini | 96.00 / 601.51 / 336.69 | 97.33 / 1163.55 / 638.46 | 96.66 / 677.65 / 385.12 |

The paper reports average reductions of 64.63% in output tokens and 45.30% in expense.

### TALE-PT on Llama-3.1-8B (Table 5): accuracy / output tokens

| Dataset | Direct | Vanilla CoT | PT-SFT | PT-DPO |
|---|---|---|---|---|
| GSM8K | 21.00 / 38.54 | 77.56 / 241.51 | 78.57 / 139.63 | 74.11 / 149.93 |
| GSM8K-Zero | 70.32 / 13.49 | 65.04 / 251.08 | 78.43 / 77.85 | 78.41 / 113.41 |

SFT beats DPO on both accuracy and length. On GSM8K-Zero, vanilla CoT is *worse* than direct answering (overthinking).

### Appendix results

- **EP vs PT** (Llama-3.1-8B, GSM8K): EP 71.82% at 112.21 tokens; SFT 78.57% at 139.63; DPO 74.11% at 149.93. The zero-shot estimator tends to predict low budgets.
- **Estimator quality:** only 60.61% of estimates fall in the "ideal budget range" (a window of one third of the answer-preserving budgets with minimal token use). Out-of-range estimates miss by 109.64 tokens on average.
- **Latency** (Llama-3.1-8B, GSM8K-Zero, estimation call included): 2.3 s per sample vs 10.2 s for vanilla CoT.
- **Larger budgets:** multiplying the estimate by α from 1 to 2 raises accuracy from 67.33% to 72.66% and tokens from 210.97 to 279.78 (model and dataset not stated).
- **Open-ended tasks** (BLEU / tokens, EP vs CoT): code summarization 0.07/44.39 vs 0.2/134.05; empathetic response 0.005/60.34 vs 0.006/175.37; code generation 0.24/171.08 vs 0.267/461.77.

## Ablations and negative results

- Too-small budgets rebound into longer outputs (the elasticity curves in Figure 2, GPT-4o-mini and Yi-lightning on MathBench-College).
- Budget sweep (Table 8), at 2⁻⁵, 2⁻⁴, 2⁻², 1 times the vanilla CoT length: accuracy 69.23, 75.82, 75.82, 76.92; actual output tokens 222.69, 222.42, 244.61, 653.53.
- DPO internalization is weaker than plain SFT.
- There is no ablation of the estimator model, prompt wording, or greedy versus plain binary search.

## Limitations

### Stated by the authors

Only text-in, text-out models were studied; multimodal output (for example interleaved images and text) would need modality-specific budgets.

### Noticed by this reader (not claimed by the authors)

- **Weak baselines:** no comparison with "be concise" style prompts, a fixed constant budget, `max_tokens` truncation, or other CoT compression methods. So the value of *per-question* estimation is not shown. Table 8 suggests that merely stating any reduced budget gives most of the saving.
- **The number may barely matter:** budgets 8 times apart (2⁻⁵ vs 2⁻²) produce 222.69 and 244.61 tokens.
- **BLEU claim contradicts its table:** the text says "comparable or even better" than CoT, but all three tasks are lower (0.07 vs 0.2 for code summarization). BLEU also does not measure code correctness.
- **Internal inconsistencies:** the Table 3 caption says 80.22% accuracy and 138.53 tokens, the table says 81.03 and 148.72. The 64.63% token reduction matches the mean without o3-mini (about 59% with it). The 45.30% expense reduction does not follow from Table 4 (my mean is about 37%). A.2 calls 60.61% "more than two-thirds".
- **Algorithm 1 as printed looks wrong:** the first accepted step re-tests the same budget, only the upper bound moves, and on break it returns the β that just failed.
- **Cost accounting:** it is unclear whether tokens and expense include the estimation call. It matters for short answers (GSM8K-Zero: 22.67 reported tokens).
- **No statistics:** single run, no confidence intervals or test-set sizes. With sampling at temperature 0.1, a single correct answer is a noisy feasibility label for the search.
- **Selection effect:** the search keeps a budget on one lucky correct answer. Questions vanilla CoT gets wrong have no feasible budget, and their handling in PT training is not described.
- Reasoning models get only one test (o3-mini), and hidden reasoning-token accounting is not discussed. Evaluation is mostly math.

## Open questions and hooks (reader's ideas)

- **Cascades/routing:** the self-estimated budget is a free difficulty signal. Could it choose between a small model, a large one, or no CoT? Is it better than a small trained length or difficulty predictor, which would avoid the extra call?
- **Semantic caching:** reuse β* (or the realised answer length) from nearest-neighbour past queries instead of estimating. A budget cache could also learn from accept/reject feedback when no ground truth exists.
- **KV cache / serving:** the estimate and answer calls share the question prefix. A predicted length could drive scheduling (shortest-job-first) and KV memory reservation; this needs a calibration study of predicted vs actual length.
- **Speculative decoding:** compressed CoT is denser and may be less predictable. Does draft acceptance fall, eroding the latency gain?
- **Quantization and small models:** the authors suggest GPT-4o-mini loses more under budgets because it is small. Untested: how elasticity and compliance change with model size or bit width.
- **Reasoning budgets:** model the whole curve (requested budget → actual length, accuracy) per question. Choose budgets under a global error or cost constraint, with escalation when the answer looks unreliable, and compare with hard truncation and native "reasoning effort" controls.
- **Control experiment:** separate "any conciseness instruction" from "the specific number" using constant, shuffled and random budgets against per-question estimates, with repeated runs.
