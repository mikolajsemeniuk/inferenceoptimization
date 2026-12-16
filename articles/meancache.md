# MeanCache: User-Centric Semantic Caching for LLM Web Services

- **Authors:** Waris Gill (Virginia Tech); Mohamed Elidrisi, Pallavi Kalapatapu (Cisco); Ammar Ahmed, Ali Anwar (University of Minnesota); Muhammad Ali Gulzar (Virginia Tech)
- **Venue/year:** IEEE IPDPS 2025 (arXiv v4, 7 Mar 2025)
- **Link:** https://arxiv.org/abs/2403.02694 (code announced at github.com/SEED-VT/MeanCache)

## Problem

Keyword caches miss paraphrases. Server-side semantic caches (GPTCache, Zhu et al.) need a large central store of all users' queries, raise privacy issues, still cost a network round trip (and query quota) on a hit, use one non-personalised embedder and threshold, and ignore conversation context: a follow-up such as "Change the color to red" matches the same follow-up asked in a different conversation, giving a false hit.

**Core idea:** a cache on the user's device, using a small embedding model fine-tuned with federated learning (FL), a learned similarity threshold, context chains to verify contextual hits, and PCA to shrink embeddings.

## Method

**Lookup (Algorithm 1).** Embed query Q; retrieve the top-k cached queries by cosine similarity (SBERT semantic search); for each candidate, check that its context chain (parent queries, stored as links in the cache) matches the context of Q. If one matches, return the cached response. Otherwise call the LLM and store query, response, embedding and context. Cosine similarity is E1·E2 / (||E1||·||E2||). The paper does not specify k or precisely how two context chains are declared a match; it describes matching by embeddings against the conversation history.

**FL training of the embedder.** The server sends global weights and threshold τ to a sample of clients. Each fine-tunes locally with two losses (multitask): contrastive loss (pushes non-duplicates apart) and multiple-negatives ranking loss (pulls duplicates together). Weights are combined with FedAvg, W^{t+1} = Σ_k (n_k/n)·w_{k,t}; local thresholds are simply averaged into τ_global, which also serves cold-start users.

**Threshold.** Each client sweeps τ to maximise F-score on validation data. The design also describes user feedback: if the user re-requests from the LLM after a cached answer, this counts as a false positive and τ is adjusted.

**Compression.** PCA is fitted on query embeddings and appended to the model as an extra projection layer, 768 → 64 dimensions.

**Implementation.** Python, Flower (FL), Sentence-BERT (MPNet, ALBERT), DiskCache for persistence. SBERT search is said to handle up to 1 million entries. Figure 1 shows LRU as eviction policy; eviction is not evaluated.

## Experimental setup

- **Models:** MPNet and ALBERT embedders (768-d); Llama 2 (7B) as LLM service and as an alternative embedder (4096-d). Responses limited to 50 tokens.
- **Data:** the GPTCache benchmark dataset, split into train/validation (distributed non-overlapping across clients) and a server-side test set. Contextual data: a synthetic GPT-4-generated set of 450 queries (no public set existed).
- **Standalone test:** cache of 1000 queries; then 1000 new queries, 700 unique and 300 duplicates.
- **Contextual test:** cache of 200 (100 standalone + 100 follow-ups); 250 probes: 150 duplicates (75 standalone + 75 contextual) and 100 non-duplicates.
- **FL:** 20 clients, 4 sampled per round, 50 rounds, 6 local epochs; batch 128 (MPNet), 256 (ALBERT).
- **Baseline:** GPTCache with ALBERT and threshold 0.7.
- **Hardware:** cluster with 128 cores, 504 GB RAM, four A100 80 GB GPUs (each client on a dedicated A100 for training).
- **Metrics:** precision, recall, accuracy, F-beta. The end-to-end comparison uses beta = 0.5 (precision weighted over recall, since a false hit forces the user to resend, while a false miss just goes to the LLM).

## Results

**Table I**

| Metric | GPTCache (standalone) | MeanCache MPNet (standalone) | MeanCache ALBERT (standalone) | GPTCache (contextual) | MeanCache (contextual) |
|---|---|---|---|---|---|
| F score | 0.56 | 0.73 | 0.68 | 0.67 | 0.93 |
| Precision | 0.52 | 0.72 | 0.66 | 0.66 | 0.98 |
| Recall | 0.85 | 0.78 | 0.77 | 0.71 | 0.79 |
| Accuracy | 0.72 | 0.85 | 0.81 | 0.61 | 0.86 |

**Confusion matrices (standalone, 1000 queries).** MeanCache (MPNet): TN 611, FP 89, FN 66, TP 234. GPTCache: TN 467, FP 233, FN 46, TP 254. So GPTCache has higher recall but far more false hits.

**Contextual (250 probes).** MeanCache: TN 97, FP 3, FN 31, TP 119. GPTCache: TN 46, FP 54, FN 43, TP 107.

**FL training over 50 rounds.** MPNet: F-score 0.82 → 0.88, precision 0.74 → 0.85. ALBERT: F-score 0.83 → 0.86, precision 0.74 → 0.81.

**Threshold sweep** (validation data, balanced duplicates/non-duplicates). MPNet optimum τ = 0.83: F1 0.89, precision 0.92, accuracy 0.90. ALBERT optimum τ = 0.78: F1 0.88. At τ = 0.3: MPNet accuracy 57%, precision 54%; ALBERT 55% and 53%. Against GPTCache's suggested 0.7, the optimum gives +16% precision and +4% F for MPNet, +10% and +2% for ALBERT.

**Compression.** 83% less storage than GPTCache and about 11% faster semantic search, with a slightly lower F-score that remains above GPTCache (curves for 1000-3000 cached queries; no exact F values in the text). MPNet tolerates compression better.

**Llama 2 as embedder.** 0.04 s per query vs 0.005 s (ALBERT) and 0.009 s (MPNet); about 32 KB per embedding vs 6 KB; model memory 30 GB vs 43 MB and 420 MB; best F1 over thresholds only 0.75.

**Latency.** On a 100-query visualisation subset (70 new, 30 duplicates), cache lookup adds no significant overhead on misses and cuts response time on duplicates (figure only, no summary numbers).

**Query repetition study.** 20 ChatGPT users (professors, developers, graduate students), over 27K queries, about **31%** similar to earlier queries by the same user. Participants ran analysis scripts locally and shared only aggregates.

## Ablations and negative results

- Embedder: MPNet beats ALBERT end to end and under FL.
- Compression lowers F-score slightly.
- A larger LLM embedder (untuned Llama 2) is worse and costlier than small fine-tuned models.
- Lower recall than GPTCache on standalone queries (0.78 vs 0.85).
- There is no ablation separating the contributions of FL, threshold tuning, context checking and PCA.

## Limitations

**Stated by the authors:** the 31% repetition rate comes from an academic population and may differ elsewhere; only 20 FL clients because the dataset is too small (they believe results do not depend on the client count); no contextual dataset existed, so a synthetic one was used.

**Noticed by me (not from the authors):**
- Headline "17% higher F-score / 20% precision" are absolute point differences (0.73 vs 0.56, 0.72 vs 0.52), and F is F0.5 there but F1 in the FL/threshold figures.
- Even the improved system has about 28% of standalone hits wrong (precision 0.72), far from deployable. This is much below the validation precision of 0.92, which was measured on balanced data.
- The baseline is untuned (ALBERT at 0.7). No "GPTCache with tuned τ" or "off-the-shelf MPNet with tuned τ" baseline isolates the FL gain. The F1 curves suggest threshold tuning alone adds only 2-4% F.
- No comparison of FL with centralised or purely local fine-tuning; the non-IID split, personalisation benefit and privacy leakage of weight updates are not measured. "Personalisation" is really one global model plus an averaged threshold.
- Contextual evaluation is tiny, synthetic and author-generated; long chains and context paraphrasing are not stress-tested.
- Correctness is judged by query duplication only; response quality, staleness and time-sensitive answers are not checked.
- The 31% figure is self-reported through scripts, with an unstated similarity criterion in the paper, and is not the hit rate the system achieves.
- 768 → 64 is a 91.7% reduction of vector size, while the reported storage saving is 83% against GPTCache; the accounting is not explained. Figure 10 gives no detail on whether responses are included.
- Embedding cost is measured on server-class hardware (A100 cluster), not on user devices, despite the edge claim.
- Federated local training on user devices costs compute and energy that is not measured.
- A per-user cache gives up cross-user hits; this trade-off is not quantified.

## Open questions and hooks

- **Semantic caching:** replace the single averaged τ with per-user, per-entry or per-domain thresholds, learned online from re-request feedback (described but not evaluated), or with a bound on the false-hit rate.
- **Cascades/routing:** send borderline-similarity candidates to a verifier (cross-encoder or small LLM "is this answer valid for this query?") to raise precision above 0.72; use similarity as a routing feature for a small model.
- **KV cache:** context chains resemble prefix trees. On a context mismatch, the conversation prefix could still be reused as KV cache; study hierarchical response cache plus prefix cache.
- **Speculative decoding:** use a near-hit cached response as a draft for the LLM, so a false hit costs speed rather than correctness.
- **Reasoning budgets:** a near hit could justify a smaller thinking budget instead of returning verbatim.
- **Quantization:** compare binary/int8 or Matryoshka embeddings with PCA-64 on the storage/precision frontier.
- **Hybrid tiers:** device cache in front of a shared privacy-preserving server cache; measure what each tier adds.
- **Benchmarking:** a real multi-turn, per-user trace with response-level correctness labels is missing.
