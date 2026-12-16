# RouteLLM: Learning to Route LLMs with Preference Data

- **Authors:** Isaac Ong*, Amjad Almahairi*, Vincent Wu, Wei-Lin Chiang, Tianhao Wu, Joseph E. Gonzalez, M Waleed Kadous, Ion Stoica (UC Berkeley, Anyscale, Canva; *equal contribution)
- **Venue / year:** ICLR 2025; arXiv v4, 23 Feb 2025 (first posted 2024)
- **Link:** https://arxiv.org/abs/2406.18665

## Problem and core idea

Strong models are good but expensive; weak models are cheap but worse. The paper learns a binary router that picks, **before generation**, one of two models per query, so only one LLM is called (unlike cascades such as FrugalGPT or AutoMix, or ensembles such as LLM-Blender). The router is trained on human preference data (Chatbot Arena), augmented with extra labels, and is claimed to transfer to model pairs never seen in training.

## Method

**Preference data:** D_pref = {(q, l_{s,w})}, where l ∈ {strong wins, tie, weak wins}.

**Router:** a win-prediction model P_θ(win_s | q), trained by maximizing Σ log P_θ(l_{s,w} | q), plus a threshold α ∈ [0,1]:

- R^α(q) = weak if P(win_s|q) < α, otherwise strong.

Higher α sends more traffic to the weak model.

**Data handling.** Source: 80K Arena battles; 5k held out for validation; prompts under 16 characters pruned, leaving 65k comparisons among 64 models (81% English, 3.1% Chinese, 2.2% Russian, over 100 languages). Fewer than 0.1% of labels exist between any two given models, so models are clustered into 10 tiers by leaderboard score (dynamic programming, minimizing intra-tier variation). Top two tiers = strong class (GPT-4 variants, mistral-medium, claude-1, qwen1.5-72b); third tier = weak class (includes Mixtral-8x7B, GPT-3.5, Claude 2, Llama-2-70b-chat). Response texts are discarded; only winner identity is used.

**Augmentation:**
- D_gold: MMLU validation split (about 1,500 questions); labels from comparing both models' answers with the gold answer. Under 2% of training data.
- D_judge: about 120K samples; queries from the Nectar dataset that already had GPT-4 responses, Mixtral-8x7B responses generated, GPT-4 as pairwise judge (with de-biasing practices). Cost about $700.

**Four routers:**
1. **Similarity-weighted (SW) Bradley-Terry ranking.** Embeddings from text-embedding-3-small. Similarity S(q,q') = cos(q,q') divided by the maximum cosine similarity of q to any training query; weight ω' = γ^(1+S), γ = 10. Fit ξ_s, ξ_w by minimizing Σ ω' · BCE(l, 1/(1+e^(ξ_s−ξ_w))), solved **at inference time** (no training).
2. **Matrix factorization (MF).** P = σ(δ(M_s,q) − δ(M_w,q)), δ(M,q) = w2ᵀ(v_M ⊙ (W1ᵀ v_q + b)). 8GB GPU, about 10 epochs, batch 64, Adam, lr 3e-4, weight decay 1e-5.
3. **BERT-base classifier** on CLS embedding; full fine-tune, 2×L4, about 2000 steps, batch 16, max length 512, lr 1e-5, weight decay 0.01.
4. **Causal LLM (Llama 3 8B)**, instruction prompt, win probability read from added label tokens at the next position; 8×A100 80GB, about 2000 steps, batch 8, max length 2048, lr 1e-6.

## Metrics

- Cost c = fraction of queries sent to the strong model.
- PGR (performance gap recovered) = (r_router − r_weak) / (r_strong − r_weak).
- APGR = ∫ PGR d(c), approximated by the mean of PGR over 10 cost levels (α chosen to meet each). Random router is about 0.5.
- CPT(x%) = minimum share of strong-model calls needed to reach PGR = x% (lower is better).

## Experimental setup

- Strong = gpt-4-1106-preview, weak = Mixtral-8x7B.
- Benchmarks: MT Bench (160 open-ended questions, LLM judge), 5-shot MMLU (14,042 questions, 57 subjects), 8-shot GSM8K (over 1,000 problems).
- Decontamination: evaluation examples with embedding similarity above 0.95 to any training example are dropped.
- Baseline: **random router only** (commercial routers only in an appendix).

## Results

Format: CPT(50%) / CPT(80%) / APGR.

**MT Bench** (random 49.03±4% / 78.08±3% / 0.500±0.02)

| Router | Arena only | Arena + D_judge |
|---|---|---|
| BERT | 78.09 / 87.64 / 0.391 | 19.58 / 34.02 / 0.751 |
| Causal LLM | 28.82 / 77.53 / 0.573 | 31.50 / 48.75 / 0.679 |
| MF | 25.32 / 74.26 / 0.580 | **13.40 / 31.31 / 0.802** |
| SW | 37.85 / 58.99 / 0.610 | 23.21 / 36.04 / 0.759 |

At CPT(50%) the MT Bench score is 8.8, 95% of GPT-4's 9.3.

**MMLU** (random 50.07 / 79.93 / 0.500)

| Router | Arena only | Arena + D_gold |
|---|---|---|
| BERT | 49.43 / 77.80 / 0.502 | 41.30 / 72.20 / 0.572 |
| Causal LLM | 48.88 / 77.93 / 0.499 | 35.49 / 70.31 / 0.600 |
| MF | 45.00 / 76.86 / 0.524 | 35.46 / 71.40 / 0.597 |
| SW | 55.82 / 80.25 / 0.473 | 35.40 / 71.55 / 0.603 |

At CPT(50%): score 75, 92% of GPT-4's 81.

**GSM8K** (random 50.00±2 / 80.08±1 / 0.497±0.01)

| Router | Arena only | Arena + D_judge |
|---|---|---|
| BERT | 58.78 / 83.84 / 0.438 | 44.76 / 79.09 / 0.531 |
| Causal LLM | 56.09 / 83.56 / 0.461 | **33.64 / 63.26 / 0.622** |
| MF | 53.59 / 85.24 / 0.475 | 38.82 / 72.62 / 0.565 |
| SW | 54.43 / 82.11 / 0.475 | 41.21 / 72.20 / 0.568 |

At CPT(50%): score 75, 87% of GPT-4's 86.

**Transfer without retraining** (MT Bench, routers trained on Arena + D_judge):

| Router | Claude 3 Opus / Sonnet | Llama 3.1 70B / 8B |
|---|---|---|
| Random | 49.89 / 72.27 / 0.493 | 47.52 / 76.26 / 0.512 |
| BERT | 34.85 / 39.04 / 0.682 | 30.15 / 38.91 / 0.673 |
| Causal LLM | 28.12 / 50.00 / 0.656 | 34.05 / 45.96 / 0.689 |
| MF | 31.86 / 36.43 / 0.762 | 25.83 / 37.30 / 0.738 |
| SW | 23.27 / 51.85 / 0.772 | 21.18 / 29.39 / 0.767 |

**Cost-saving ratios** (random calls / best router calls), CPT50 and CPT80: MT Bench 3.66× and 2.49×; MMLU 1.41× and 1.14×; GSM8K 1.49× and 1.27×. Assumed prices: GPT-4 $24.7 per million tokens (average prompt 95, response 264 tokens; $10 input, $30 output), Mixtral $0.24.

**Commercial routers** (appendix, plot only; strong = gpt-4-turbo-2024-04-09, weak = Mixtral or Llama-2-70b-chat): MF and causal LLM match Unify AI and Martian performance with up to 40% fewer GPT-4 calls.

**Routing overhead** (cost per million requests; requests/s; VM $/hour):

| Router | $/M requests | req/s | Hardware |
|---|---|---|---|
| SW | 39.26 | 2.9 | CPU n2-standard-8, $0.39 |
| MF | 3.32 | 155.16 | 1×L4, $0.8 |
| BERT | 3.19 | 69.62 | 1×L4, $0.8 |
| Causal LLM | 5.23 | 42.46 | 1×L4, $0.8 |

Embedding cost is included where needed. Even SW adds at most 0.4% of GPT-4 generation cost.

## Data similarity analysis

S(B, D) = mean over benchmark prompts of the maximum cosine similarity to any training prompt.

| Benchmark | Arena | +D_judge | +D_gold |
|---|---|---|---|
| MT Bench | 0.6078 | 0.6525 | – |
| MMLU | 0.4823 | – | 0.5678 |
| GSM8K | 0.4926 | 0.5335 | – |

Higher similarity goes with better router performance; the authors propose using it to guide data augmentation.

## Negative results and ablations

- On Arena only, BERT is **worse than random** on MT Bench (APGR 0.391), and causal LLM is near random at CPT(80%); attributed to high-capacity models in a low-data regime.
- On Arena only, all routers are about random on MMLU and at or below random on GSM8K (APGR 0.438–0.475).
- Augmentation is the only real ablation. It helps nearly everywhere, but causal LLM on MT Bench at CPT(50%) gets slightly worse (28.82 to 31.50), although its APGR improves.
- No router wins everywhere; the authors state they cannot explain the large differences between routers on the same data and benchmark.
- No ablation of tier count, γ, embedding model or router size.

## Limitations stated by the authors

- Real traffic may differ from the benchmarks; a little in-domain data is suggested.
- Only two-model routing; N-way is future work.
- Router choice should depend on latency, cost and query types; variance between routers is unexplained.

## Limitations noticed by me (not stated in the paper)

- **Weak baselines:** no query-length or difficulty heuristic, no kNN or plain embedding + logistic regression, no cascade or self-verification, no reproduced prior router (Hybrid-LLM, Zooter), no oracle upper bound.
- **Headline selection:** Table 6 takes the best router per cell, chosen on test results. "2× without sacrificing quality" corresponds to 87–95% of GPT-4 quality; MMLU and GSM8K savings are only 1.14–1.49×.
- **Savings are call ratios**, not measured dollars; output length differences and judge/augmentation cost are not amortized.
- **Small MT Bench:** 160 questions, judge-based; no confidence intervals for learned routers.
- **Threshold calibration:** α seems to be set per evaluation set to hit a given call rate. Choosing α online, under distribution shift, is not studied.
- **Transfer claim** is tested only on MT Bench. A query-only, strong/weak-agnostic score may mostly measure "difficulty"; transfer to pairs with different specialties or a small quality gap is untested.
- **Contamination:** number of removed examples is not reported.
- **Correlation claim** between similarity and performance rests on six points, with no coefficient; augmentation changes both size and distribution.
- **Latency** per request and multi-turn or long-prompt behavior are not measured. The cost model assumes single-turn short prompts.

## Open questions and hooks (my suggestions)

- **Semantic caching:** the SW router already does embedding lookup over past queries. One index could decide among cache hit, weak model and strong model, with a shared error budget; cached strong answers change the optimal α.
- **Cascades / verification:** combine the pre-generation score with a post-generation signal (weak-model logprobs, self-consistency) and escalate only in an uncertain band.
- **Reasoning budgets:** replace weak/strong with the same model at different thinking budgets; learn P(more thinking helps | q). Labels are cheap on gold-answer data, and KV cache is preserved because the model is the same.
- **Speculative decoding:** a router score could set draft length, or choose between weak-only and weak-as-draft-for-strong.
- **KV/prefix cache:** in multi-turn use, switching models loses the cached prefix; a cache-aware routing threshold is not addressed.
- **Quantization:** route between quantized and full-precision variants, where the quality gap is small and query-dependent.
- **Online calibration:** pick α with statistical guarantees under drift (conformal risk control, bandit feedback), or use unlabeled-traffic similarity S(B,D) to decide which queries to send to the judge for labeling (active augmentation).
- **N-way routing:** the MF scoring function δ(M,q) extends naturally to many models; the paper does not evaluate this.
