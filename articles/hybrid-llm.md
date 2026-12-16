# Hybrid LLM: Cost-Efficient and Quality-Aware Query Routing

- **Authors:** Dujian Ding, Ankur Mallick, Chi Wang, Robert Sim, Subhabrata Mukherjee, Victor Rühle, Laks V.S. Lakshmanan, Ahmed Awadallah (UBC, Microsoft, Hippocratic AI)
- **Year / venue:** 2024, arXiv:2404.14618v1 (22 Apr 2024). The PDF names no venue; I believe it appeared at ICLR 2024 (background knowledge, verify before citing).
- **Link:** https://arxiv.org/abs/2404.14618 ; code: https://github.com/m365-core/hybrid_llm_routing

## Problem and core idea
Large LLMs are expensive; small ones are cheaper but usually worse. Many queries are "easy": the small model answers about as well as the large one (Llama-2 13b matches or beats GPT-3.5-turbo on about 20% of queries). A small encoder router looks only at the query and sends it to exactly one model, before any generation. A threshold set at test time trades quality for cost. This contrasts with ensembles (LLM-Blender) and cascades (FrugalGPT), which may call several models.

## Method
- Small model S, large model L, quality q(.) = BART score (higher is better, values are negative).
- Quality gap: H(x) = q(S(x)) − q(L(x)). It is a random variable because generation is stochastic.
- Router p_w(x) in [0,1]; queries with score above the threshold go to S.
- **r_det:** hard label y = 1[q(S(x)) ≥ q(L(x))] from one sample per model, binary cross-entropy.
- **r_prob:** soft label y = Pr[H(x) ≥ 0], estimated from 10 sampled responses per model, same BCE loss. The argument is that the single-sample label is a higher-variance estimate.
- **r_trans:** relaxed label y(t) = Pr[H(x) ≥ −t], t > 0. Motivation: when L is much stronger, Pr[H ≥ 0] is 0 for almost 90% of queries (FLAN-T5 800m vs Llama-2 13b), so there is little training signal.
- t is chosen by grid search to maximize the mean pairwise label spread: t* = argmax_t (1/N²) Σ_{i,i'} |y_i(t) − y_i'(t)|. For FLAN-T5 800m / Llama-2 13b, t* = 1.3 (Fig. 4). The labels then become bimodal with mass at both ends, and the objective rises from below 0.1 (t=0) to about 0.45.
- **Cost advantage** = percentage of queries routed to S. This is the only cost measure.

## Experimental setup
- **Data:** MixInstruct (from LLM-Blender): 10k training queries sampled uniformly, 5k validation, 5k test. Appendix Table 5 lists sources: Alpaca-GPT4 4,179; Dolly-15K 1,381; GPT4All-LAION 13,547; ShareGPT 567 ("20K").
- **Models:** FLAN-T5 (800m), FLAN-T5 (11b), Llama-2 7b, Llama-2 13b, GPT-3.5-turbo. 10 responses per training query from each.
- **Router:** DeBERTa-v3-large (300M), 5 epochs, best checkpoint chosen on validation.
- **Hardware:** one NVIDIA A100 80GB.
- **Baselines:** all-at-large, all-at-small, random routing. No learned or heuristic router baseline (authors say no prior LLM routing work existed).

## Results (BART-score drop vs all-at-large, %, at a given % of queries sent to S)

Table 1:

| Cost adv. | 7b→13b: det / prob / trans | 13b→GPT-3.5: det / prob / trans | FLAN 800m→13b: det / prob / trans |
|---|---|---|---|
| 10 | 0.1 / −0.1 / 0.1 | 0.1 / −0.1 / 0.2 | 2.3 / 2.2 / 2.1 |
| 20 | 0.1 / 0.0 / 0.0 | 1.0 / 0.8 / 0.8 | 5.8 / 5.8 / 4.7 |
| 40 | 0.2 / 0.1 / 0.0 | 3.5 / 3.4 / 2.9 | 13.8 / 13.1 / 10.3 |

Appendix Table 4:

| Cost adv. | FLAN 800m→FLAN 11b | 7b→GPT-3.5 | FLAN 800m→GPT-3.5 | FLAN 11b→GPT-3.5 |
|---|---|---|---|---|
| 10 | −0.2 / −0.3 / −0.2 | 0.3 / 0.3 / 0.6 | 3.6 / 3.4 / 3.6 | 3.8 / 3.6 / 3.3 |
| 20 | −0.2 / −0.2 / −0.2 | 1.5 / 1.3 / 1.2 | 8.7 / 8.7 / 7.9 | 9.0 / 8.9 / 7.3 |
| 40 | 0.0 / −0.1 / 0.0 | 4.1 / 4.1 / 3.6 | 19.3 / 19.8 / 17.4 | 19.2 / 19.4 / 16.5 |

- The headline "up to 40% fewer large-model calls with no quality drop" holds for the **small-gap pairs** only. The medium pair loses 2.9–3.5% at 40%; large gaps lose 10–20%.
- Negative drops mean routing beats all-at-large, because S is better on some queries.
- For large gaps, r_det and r_prob are only marginally better than random; r_trans is clearly better.

**Router check (Fig. 6, 10):** the mean quality gap of S-routed minus L-routed queries stays positive across cost levels, while random routing stays near 0.

**Latency (Table 2, 200 queries, ± one standard error):** router 0.036 ± 0.002 s; FLAN-T5 800m 0.46 ± 0.039 s; Llama-2 7b 7.99 ± 0.15 s; Llama-2 13b 14.61 ± 0.27 s. GPT-3.5 latency not measured (API).

**Threshold calibration (Table 3):** threshold grid-searched on 500 validation samples for a drop of at most 1%, then applied to test (drop / cost advantage on test):

| Router | 7b→13b | 13b→GPT-3.5 | FLAN 800m→13b |
|---|---|---|---|
| det | 1.60 / 98.56 | 0.55 / 15.15 | 0.69 / 4.89 |
| prob | 1.42 / 96.80 | 0.11 / 8.38 | 0.57 / 4.44 |
| trans | 1.39 / 96.45 | 0.49 / 15.68 | 1.02 / 5.05 |

So under a 1% budget, the medium and large pairs save only about 4–17% of large calls.

**Other metric (GPT-4 ratings 1–10, Fig. 7):** routers are still trained on BART. Correlation between BART gap and GPT-4 gap is only r = 0.46 (ρ = 0.44) for 7b/13b, 0.38 for 13b/GPT-3.5, 0.26 (ρ = 0.27) for FLAN/13b. In the best case, 20% cost advantage costs up to 1% and 40% up to 2.1%. In the other two cases the curves are close to random.

**Transfer to other model pairs (Fig. 8):** when quality gaps of the training and target pairs correlate at r = 0.76 (ρ = 0.71), 20% costs up to 1.6% and 40% up to 4.1%. Performance decays at r = 0.55 and r = 0.06. The authors propose this correlation, measured on a sample, as a transferability test.

## Ablations and negative results
- The three routers are the only ablation (hard vs soft labels vs relaxed labels).
- r_prob's gain over r_det is often 0–0.3 points, and it is sometimes slightly worse (FLAN 800m→GPT-3.5 at 40%).
- At 10% or less with small or medium gaps, r_trans can lose to r_det or r_prob. The authors blame noisy estimation of t and the grid search.
- Calibrated test drop for 7b/13b exceeds the 1% target (1.39–1.60%).
- No ablation over router backbone, number of samples (fixed at 10), training-set size, or t.

## Limitations

**Stated by the authors (mostly as future work):** routing uses only the query text (no task labels); only two models, not N; model pair and data distribution are fixed between train and test; better quality metrics with higher agreement with humans are needed; generalization depends on gap correlation; t is chosen by simple grid search.

**My observations:**
- For 7b/13b the models barely differ: Fig. 5a shows roughly −3.31 (all-large) vs −3.36 (all-small), about 1.5% by my reading of the plot. The 96–98% cost advantages in Table 3 are then essentially "use the small model", and even all-small nearly meets the budget.
- BART score is the training label and main metric. Its support is one five-response anecdote and a citation, and its gap correlates weakly with GPT-4 (0.26–0.46). "No quality drop" may not mean no human-visible drop.
- A relative % change of a negative log-likelihood-style score is hard to interpret and not comparable across pairs.
- Cost is a count of queries. Tokens, response length, money, energy and the cost of 10-sample labelling are not measured. Easy queries may also be short ones, so real savings could be far below the query fraction.
- Labelling cost: 10 responses × each model × 10k queries, plus retraining per pair and metric. No break-even analysis.
- No simple baselines (query length, task type, kNN on embeddings, small-model confidence), so the need for a 300M fine-tuned router is untested.
- Decoding settings (temperature, top-p, max tokens) do not appear in the text, although soft labels depend directly on them.
- t* maximizes label spread, not routing quality on validation; this proxy is not tested against a sweep of t.
- No confidence intervals on routing results; one dataset; no multi-turn, code or math breakdown; no per-task analysis.
- Latency was measured per single query with no batching or serving load.
- Section 4.2 text says "20% cost advantages without any quality drop" where Table 1 suggests 40% was meant for r_trans.

## Open questions and hooks
- **Speculative decoding** (suggested by the authors): route easy queries to S and use speculative decoding for the L-routed ones. Open: does routing change draft acceptance rates on the hard subset? Can the router score choose draft length or whether to speculate?
- **Reasoning budgets:** replace the binary S/L label with Pr[quality at budget b ≥ quality at full budget − t]; one model with several thinking budgets becomes the "pair". The soft-label and relaxation recipe carries over directly.
- **Quantization:** S = quantized version of L. This is the extreme small-gap case, where per-query routing could decide precision. Gap-correlation transfer could test whether one router works across quantization levels.
- **Semantic caching:** add "reuse cached answer" as a zero-cost third arm, with soft label Pr[q(cached) ≥ q(fresh) − t]. The stochasticity of LLM answers gives the natural tolerance reference.
- **Cascades:** combine the pre-generation score with post-generation signals from S (confidence, agreement among samples), and measure when the extra S call pays off.
- **KV cache / serving:** routing per turn breaks prefix-cache reuse when conversations jump between models. A cache- and load-aware threshold is unexplored (authors only mention load balancing).
- **Labelling efficiency:** how few samples per query are needed for soft labels? Adaptive sampling only where the label is uncertain.
- **Guarantees:** replace the 500-sample grid search with conformal or risk-controlled threshold selection, since the 1% budget was violated on test.
- **Transfer:** predict router applicability to a new pair from a small probe set, or learn per-model difficulty curves so a new model needs no relabelling.
