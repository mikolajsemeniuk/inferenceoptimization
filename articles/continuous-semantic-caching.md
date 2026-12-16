# Continuous Semantic Caching for Low-Cost LLM Serving

- **Authors:** Baran Atalar, Xutong Liu, Jinhang Zuo, Siwei Wang, Wei Chen, Carlee Joe-Wong (CMU, UW Tacoma, CityU Hong Kong, Microsoft Research Asia)
- **Year / venue:** 2026, MobiHoc '26 (Tokyo, November 23-26, 2026)
- **Link:** https://arxiv.org/abs/2604.20021

## Problem and core idea

Which k query-response pairs should an LLM operator keep in a semantic cache when queries come from a continuous embedding space and both arrival probabilities and serving costs are unknown? Earlier work (notably the authors' INFOCOM 2026 paper, CUCB-SC / CLCB-SC-LS) assumed a finite, known query set. Here the space is discretized with an ε-net (Voronoi cells), costs are generalized across neighbours with kernel ridge regression (KRR), and the cache is chosen by a greedy oracle over the cell representatives. There is also a "reverse feedback" issue: a cache hit hides the true LLM cost of that query.

## Method

**Model.** Query x ~ density f; unknown expected cost c(x) in (0,1], observed with sub-Gaussian noise only when the LLM is called. Mismatch cost φ(d(x,u)) in [0,1], non-decreasing (example: min(ζd,1)). Serve from the LLM if c(x) ≤ φ(d(x,M)), else return the nearest cached response. Loss: L(M) = ∫ f(x) · min{c(x), φ(d(x,M))} dx, |M| ≤ k. Discretized: L̂(M) = Σ_i w_i · min{c(x_i), φ(d(x_i,M))}, w_i = probability mass of cell i.

**Theory basics.** The problem is NP-hard. If g_M(x) = min{c(x), φ(d(x,M))} is L_g-Lipschitz, then |L - L̂| ≤ L_g·ε.

**Continuous Reverse Greedy (oracle).** Start with all candidates cached; repeatedly remove the item whose removal gives the smallest loss, until k remain. The guarantee follows from supermodularity, with factor α depending on curvature; including discretization, L(M) - α·L(M*) is within the discrete gap plus (1+2α)L_g·ε.

**Offline: CUCB-SC-Cont.** Split the logs: D1 builds the ε-net, D2 estimates w_i by frequency. Fit KRR (RBF kernel) on all observed costs: ĉ(x) = κ_x^T(K+λI)^-1 y, with posterior std σ_λ(x). Use pessimistic costs min{1, ĉ + (B + R·sqrt(2 log(6m/δ)/λ))·σ_λ}, then run Reverse Greedy. The gap bound has three terms: arrival error O(sqrt(m/n2)), cost error O(n2^(-1/(p+2))) (p = intrinsic dimension; depends on local probability of observing a cost), and discretization O(m^(-1/d_e)). The finite discrete case recovers the n^(-1/2) rate. Balancing gives ε* = n2^(-1/(d_e+2)). A Laplacian kernel would give n2^(-1/(2(p+1))).

**Online: CLCB-SC-LS-Cont (low switching).**
1. If a new query is farther than ε from all centers, add it as a center and force a cache rebuild.
2. Otherwise, rebuild only when a stage ends: per-center stage length ≥ 1 + sqrt((T/m_t)·Σ previous stage lengths), plus a global arrival stage with threshold 1 + sqrt(T·Σ previous).
3. On rebuild, use optimistic costs ĉ - (B + R·sqrt(2(γ_t + ln(2/δ))))·σ (γ_t = information gain) and empirical weights in Reverse Greedy; call the LLM for newly added cache items.
4. Routing: if the lower confidence bound of the center's cost ≤ φ(d(x, cache)), call the LLM and add the cost to the KRR data; else serve from cache.

**Online theory.** Under Assumption 2 (arrivals cluster; distance to the nearest center decays as O(1/sqrt(t)); at most m_eff relevant centers), Reg(T) ≤ O(β_T·sqrt(Tγ_T) + sqrt(m_eff·T·log T)) + O((1+2α)L_g·sqrt(T) + k·m_max·log log T), i.e. Õ(sqrt(T)). Cache switches are O(m_max log log T).

**Variant (appendix): CLCB-Frozen-Cont.** A frozen candidate pool per stage, membership radius ρ_s = e_s/(2L_g), tolerance e_s = 2^(-2^s); rebuild only when both arrival-weight and cost uncertainty fall below e_s. O(log log T) switches, Õ(sqrt(T)) regret.

**Implementation note.** Experiments use a rank-r Nyström approximation (O(ℓr² + r³) instead of O(ℓ³)); the regret theory does not cover it.

## Experimental setup

- **Embeddings:** sentence-transformers, d_e = 384; all-MiniLM-L6-v2 main, multi-qa-MiniLM-L6-cos-v1 for sensitivity. Euclidean distance on normalized embeddings, rescaled to [0,1].
- **Cost c(x):** min-max normalized GPT-2 token length **of the query**.
- **No LLM is run in the described setup**; no hardware is reported.
- **Synthetic:** m = 50 natural-language prompts; arrivals are uniform samples with Gaussian noise added to embeddings.
- **Real:** 2,500 Natural Questions + 2,500 TriviaQA; bursty stream alternating datasets, log-normal(0,1) popularity within each.
- **Offline:** k = 5, 20 seeds; stream length sweep (ε = 0.4) and ε sweep (t = 1000).
- **Online:** plots span 300 rounds.
- **Baselines:** CUCB-SC / CLCB-SC-LS (discrete prior work), Greedy, Epsilon-Greedy, LFU, and NN-LRU (threshold reuse of the nearest cached response, LRU eviction).
- **Metrics:** suboptimality gap to an oracle, true loss, average regret, runtime (s).

## Results

**Offline (synthetic):**
- At ε = 0.4: 52.95% smaller suboptimality gap than CUCB-SC.
- Stream length 100: 73.32% improvement over CUCB-SC. CUCB-SC improves with more data and eventually becomes competitive; other baselines do not improve consistently.
- The gap is lowest for small and moderate ε and degrades when ε is too large.
- k from 3 to 20 (t = 500): loss falls for all methods, the gap to oracle grows, CUCB-SC-Cont stays best and its gap grows most slowly.

**Online:**
- Synthetic: final average regret 0.0083, 72.41% below CLCB-SC-LS, at 47.8% more runtime.
- NQ+TriviaQA: 0.0061; 63.27% below Greedy, 43.14% below CLCB-SC-LS; runtime about 250 s, similar to CLCB-SC-LS but far above the simple baselines.
- NN-LRU: 0.0329 vs 0.00613 (about 5.4x); runtime similar to Greedy.
- Encoder swap: 0.00613 (MiniLM, 45.5% below CLCB-SC-LS) vs 0.00924 (multi-qa, 44.4% below).
- Frozen variant: competitive with the discrete baseline on synthetic; on NQ+TriviaQA higher regret but much lower runtime, and lower variance.

**Assumption checks (NQ+TriviaQA):**
- Spearman correlation between embedding distance and |cost difference| over 200K pairs: ρ = 0.412; farthest bin has about 3x the cost difference of the closest.
- Empirical Lipschitz ratio over 20M tuples: 95th percentile 0.645; over 99.999% ≤ 1.
- Covering: ε = 0.575 (smallest with ≥ 90% validation coverage) gives 520 representatives (10.4% of queries) and 92% coverage of 2,500 held-out queries. Growth fit m(n) ≈ 3.92·n^0.576.
- Median pairwise distance 0.854, median nearest-neighbour distance 0.537. Synthetic: 0.879 (stream pairwise) vs 0.074 (stream nearest neighbour).

## Ablations and negative results

- Coarse ε hurts; CUCB-SC-Cont's advantage is mainly in the small-data regime.
- KRR error (RMSE, MAE, max) falls quickly but plateaus above zero; authors attribute this to per-center cost changing as cluster members differ and new centers appear. Max error fluctuates more.
- The better regret costs runtime, especially on real data (more frequent switches).

## Limitations

**Stated by the authors:**
- Embedding distance is not a perfect measure of response equivalence.
- Bounds are informative only when the query distribution has low effective covering complexity.
- Guarantees assume exact KRR; low-rank approximations are future work.
- Online theory needs the cluster assumption; in a uniform space the rate would be O(T^((d_e+1)/(d_e+2))).
- The switching-cost model (re-generation cost) is conservative.

**My observations (not from the authors):**
- Cost is input-query token length, not output length, latency or energy. It is computable before inference, so learning it with KRR and bandit exploration is unnecessary in practice. Real inference cost is mostly set by output and reasoning length.
- Response correctness and hit quality are never measured; "mismatch cost" is only a function of embedding distance. φ's ζ is not reported.
- The Lipschitz and smoothness checks concern a cost proxy and a distance function, not whether a reused answer is right.
- Assumption 2 (bounded m_eff, distance to center shrinking as 1/sqrt(t)) conflicts with the algorithm's fixed radius ε and with the measured growth 3.92·n^0.576, which is unbounded. With fixed ε the discretization term would be linear in T.
- With d_e = 384, the O(m^(-1/384)) discretization term, ε* = n^(-1/386) and m_max ≤ (sqrt(d_e)/ε)^d_e are practically vacuous.
- At ε = 0.575 with median nearest-neighbour distance 0.537, many real queries have no close neighbour; cells are coarse. Reported ε is in the covering sense, not a safety threshold for reuse.
- Online runs are very short (300 rounds); about 250 s of runtime over such a run would be a large per-query overhead, and per-query latency is not reported.
- NN-LRU's threshold, online k, kernel bandwidth, λ and noise level are not reported in the text. No GPTCache/vCache-style verified or adaptive-threshold baseline.
- The synthetic set has only 50 base prompts, so it is close to the discrete setting.
- Small inconsistency: the reduction vs CLCB-SC-LS on real data is 43.14% in the main text and 45.5% in Table 3.

## Open questions and hooks

- **Semantic caching with real correctness:** replace φ(d) by a learned probability that the cached answer is wrong (judge or agreement check), with KRR / GP-UCB over that error; optimize an explicit error budget.
- **Real cost heterogeneity / reasoning budgets:** c(x) = output or thinking tokens, truly unknown before inference and noisy; cache admission then prioritizes long-reasoning queries. Include truncated runs as censored observations.
- **Cascades / routing:** make the choice three-way (cache, small model, large model), sharing one kernel model of cost and error; or use a near hit as context for a cheap model.
- **Speculative decoding:** use a near-hit cached response as a draft, so mismatch is paid in rejected tokens rather than wrong answers. This gives a natural continuous, measurable φ.
- **KV / prefix cache:** jointly allocate memory between response cache and KV cache; cost would depend on what is already cached.
- **Quantization / self-hosted serving:** costs shift with load, batching and precision, which calls for a non-stationary bandit.
- **Theory:** replace the cluster assumption with an analysis using the measured covering growth m(n) ~ n^0.58; adaptive, non-uniform ε; regret for Nyström or incremental KRR.
- **Empirical question:** does KRR-based generalization beat a trivial length predictor or nearest-neighbour average of costs? The paper has no such ablation.
