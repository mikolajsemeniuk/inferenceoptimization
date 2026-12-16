# Matryoshka Representation Learning

- **Authors:** Aditya Kusupati, Gantavya Bhatt, Aniket Rege, Matthew Wallingford, Aditya Sinha, Vivek Ramanujan, William Howard-Snyder, Kaifeng Chen, Sham Kakade, Prateek Jain, Ali Farhadi (Univ. of Washington, Google Research, Harvard)
- **Venue / year:** NeurIPS 2022 (arXiv v4, Feb 2024)
- **Link:** https://arxiv.org/abs/2205.13147 ; code: https://github.com/RAIVNLab/MRL

## Problem and core idea

An embedding is computed once and reused by many downstream tasks whose cost grows with its dimension d. A fixed d is too large for some uses and too small for others. MRL trains one d-dimensional vector so that each prefix z[1:m], for a few nested sizes m, is itself a good representation. One forward pass gives many fidelities, chosen at query time by truncation.

## Method

Nested sizes M by consistent halving, |M| <= floor(log d):
- ResNet50 (d=2048): {8,16,32,64,128,256,512,1024,2048}
- ViT-B/16 and BERT-Base (d=768): {12,24,48,96,192,384,768}

Loss (Eq. 1), one classifier W(m) per size:

min over {W(m)}, θ of (1/N) Σ_i Σ_{m∈M} c_m · CE(W(m) · F(x_i;θ)[1:m], y_i)

- c_m = 1 by default.
- **MRL-E** (efficient) ties classifier weights, W(m) = W[:,1:m]. For masked language modelling MRL reduces to MRL-E.
- For contrastive learning the loss is applied to both contrasted embeddings, and normalisation is done separately per nested size.
- MRL adds 8 MB of classifier heads on ResNet50; MRL-E adds none.

**Adaptive Classification (AC):** cascade 8→16→...→2048 on one embedding. Move up when max softmax probability is below a per-size threshold. Thresholds are grid-searched (100 values) on 10K ImageNet validation images and evaluated on the other 40K. Test-time augmentation is used "to improve reliability".

**Adaptive Retrieval (AR):** shortlist k=200 with a short prefix D_s, re-rank with a longer prefix D_r.

**Funnel retrieval:** repeated re-ranking with growing dimension and shrinking shortlist, e.g. 200→100→50→25→10.

## Experimental setup

- **Models and data:** ResNet50 on ImageNet-1K (1,281,167 train / 50K val); ViT-B/16 on JFT-300M (300K steps); ALIGN (ViT-B/16 + BERT, 1.8B image-text pairs, 1M steps); BERT-Base on Wikipedia + BooksCorpus (450K steps).
- **Retrieval sets:** ImageNet-1K (database about 1.3M, 50K queries) and a new ImageNet-4K (4,202 classes, about 4.2M database, about 200K queries).
- **Baselines:** FF (an independently trained model per dimension), SVD, random features / random linear probe, Johnson-Lindenstrauss projection, slimmable networks. At web scale only the full-size FF model was trained; low dimensions use random features or truncation.
- **Hardware:** ResNet50 on 2x A100 (FFCV, 40-epoch config, no hyper-parameter search for MRL); TPU pods for web scale. Exact search with FAISS on 2x A100; HNSW32 on a 24-core Xeon 2.20 GHz CPU.
- **Metrics:** top-1, 1-NN accuracy, mAP@k, P@k, MFLOPs/query, wall-clock search time. No error bars for training seeds (cost).

## Results

### Classification, ImageNet-1K, ResNet50, top-1 %

| dim | FF | MRL | MRL-E | SVD | Rand. |
|---|---|---|---|---|---|
| 8 | 65.29 | 66.63 | 56.66 | 2.34 | 4.56 |
| 16 | 72.85 | 73.53 | 71.94 | 7.17 | 11.29 |
| 64 | 75.27 | 75.82 | 75.35 | 48.10 | 49.47 |
| 512 | 76.18 | 76.65 | 76.36 | 76.78 | 74.94 |
| 2048 | 76.87 | 76.80 | 76.51 | – | 76.87 |

- 1-NN: MRL 62.19 vs FF 58.93 at 8-d; 70.97 vs 71.19 at 2048-d.
- **AC:** 76.30% at an expected dimension of about 37, matching a 512-d FF model (about 14x smaller). Held-out results over 30 random splits: 13.43±0.81 dims → 73.79%; 25.87±2.41 → 76.05%; 36.26±4.78 → 76.28%; 118.85±33.37 → 76.56%.
- If every visited head is counted cumulatively (8+16+...), the expected size is 62 (8.2x).

### Retrieval, ImageNet-1K, mAP@10 %, exact L2

| dim | MFLOPs | FF | MRL |
|---|---|---|---|
| 8 | 10 | 53.42 | 56.74 |
| 16 | 20 | 61.63 | 62.94 |
| 64 | 82 | 63.26 | 64.69 |
| 2048 | 2624 | 62.90 | 65.20 |

- MRL saturates early: 64.94 at 128-d. FF is not monotonic (63.35 at 32-d, 61.13 at 1024-d).
- **Interpolation:** non-trained sizes work (MRL 12-d 60.84, 24-d 63.64, 48-d 64.58).
- **AR:** D_s=16, D_r=2048 gives top-1 70.90 and mAP@10 65.27 at 21 MFLOPs, vs 70.97 / 65.20 at 2624 (about 128x fewer). D_s=8, D_r=2048 gives 70.81 / 64.90 at 10 MFLOPs.
- **Funnel:** 16-d shortlist, re-rank 32→64→128→256→2048: top-1 70.90, mAP@10 65.19 at 20.54 MFLOPs.
- **ImageNet-4K is harder:** single-shot mAP@10 is 5.32 (8-d), 11.36 (32-d), 17.20 (2048-d, 8606 MFLOPs). AR needs D_s=64 (269 MFLOPs, 17.10), about 32x fewer FLOPs.
- **Wall-clock:** the paper claims about 14x (1K) and 6x (4K) with HNSW. Search times for all 50K queries: exact 0.57 s (16-d) vs 7.31 s (2048-d); HNSW 0.18 s vs 2.05 s.
- **HNSW cost:** the index is much larger than a flat one (8-d: 381 vs 40 MB; 2048-d: 10590 vs 10249 MB on 1K).

### Web scale and other modalities

- ViT/JFT 1-NN: 12-d 53.61 (MRL) vs 27.07 (FF truncated); 768-d 71.85 vs 72.10.
- ALIGN 1-NN: 12-d 43.57 vs 11.90; 768-d 67.85 vs 68.00.
- ALIGN positive text-image cosine rises from 0.27 to 0.49; random text-text falls from 0.22 to 0.07.
- BERT MLM accuracy: MRL is slightly **below** FF at every size (12-d 59.92 vs 60.12; 768-d 65.00 vs 65.54).

### Robustness, few-shot, long tail

- ImageNetV2 retrieval: MRL above FF at all sizes (up to about 3-5 mAP points in Table 9; the text says up to 3%).
- ImageNet-A: 2048-d 3.59 vs 2.93.
- Few-shot (nearest class mean): MRL equals FF. Fewer shots saturate at lower dimension (1-shot: 32-d is as good as 2048-d).
- FLUID long tail: up to about 2% gain on novel tail classes (2048-d 12.88 vs 10.77). On pretrain-head classes 64-d is near 2048-d (84.46 vs 85.60); on novel-tail it is far lower (6.22 vs 12.88).

### Disagreement between sizes

- Fraction of validation images first correctly classified at each size: 8-d 67.46%, 16-d 8.78%, 32-d 2.58%, 64-d 1.35%, 128-d 0.64%, above that <1% in total; 18.46% are wrong at every size.
- An oracle router reaches 81.5% vs 76.9% for FF-2048 (+4.6). On ImageNet-A: 8.7 vs 3.6.
- Per class: 244 improve monotonically with d, 177 improve then dip slightly, 49 dip then improve, the rest show no clear trend.
- Superclass (31-way) accuracy is already 85.57% at 8-d vs 90.21% at 2048-d.

## Ablations and negative results

- **Finetuning a pretrained FF-2048** (10 epochs, lr 0.1): at 8-d, training only the fc layer gives 5.15%; adding the 4.2 conv3 block 36.11; conv2+conv3 54.78; full 4.2 block 60.02; end-to-end MRL 66.63.
- **Loss weighting:** c_8=2 raises 8-d from 66.63 to 69.53 and costs at most 0.1 at high dimensions. Adding c_16=1.5 is not better.
- **Smallest size:** 4-d reaches only 27.25% and 6-d 58.71%; both slightly hurt the large sizes.
- **Uniform spacing** of sizes is much worse at low dimensions (1-NN at 16-d: 61.11 vs 67.91), slightly better at 2048-d (71.44 vs 70.97).
- **Shortlist length:** on 1K, k=200 is enough (mAP@10 65.27; k=2048 gives 65.20). On 4K, gains continue: 14.38 (k=100) → 16.73 (k=2048).
- MRL-E is clearly weak at the smallest sizes and on FLUID novel classes.

## Limitations stated by the authors

Loss weights are not optimised for a Pareto trade-off; one loss type is used at all fidelities; no learned search structure is built on top; no joint optimisation of the two; a better routing policy than thresholds is left to future work; no seed error bars.

## Limitations I noticed (my own reading, not the authors')

- **AC comparison looks confounded:** test-time augmentation is used in the cascade, and nothing says the FF baselines got it. TTA also needs extra backbone forward passes, which the "expected dimension" metric ignores.
- AC saves only classifier-head compute (tiny next to the 4 GFLOPs backbone for 1,000 classes). No end-to-end latency is reported. Thresholds are tuned and tested on splits of the same validation set; no shift test.
- **"At least as accurate" does not hold everywhere:** in Table 18, ALIGN-MRL zero-shot top-1 at 768-d is 62.26 vs 66.39 baseline on ImageNet-V1 (also lower on V2, A, R, ObjectNet). In Table 17, ImageNet-R at 2048-d is 35.07 (MRL) vs 37.10 (FF).
- **Wall-clock claim:** from Table 19, HNSW 2048-d/16-d is about 11x; about 14x matches 8-d, although the text attributes it to D_s=16. Re-ranking time is not included in that table. "HNSW does not decrease accuracy" is asserted without a table.
- AR savings are against exact 2048-d search. MRL already saturates near 128-d in single-shot (64.94 vs 65.20), so against that baseline the gain from AR is far smaller. No comparison with PQ or other quantisation.
- Retrieval relevance means "same class", not instance or semantic-pair retrieval; no text retrieval benchmark is run, so BERT-MRL's usefulness for document search is untested.
- Training overhead is called minimal but training time is not reported.

## Open questions and hooks to other techniques (my suggestions)

- **Semantic caching:** cache lookup on a short prefix, verification on the full vector. The hit/miss decision is a threshold on similarity, not a class ranking; how prefix length affects false-hit rate is not studied. Per-query adaptive prefix length with a formal error bound (e.g. conformal risk control) is a natural topic.
- **Early-exit / cascades / routing:** the 67% of images solved at 8-d and the oracle gap (81.5 vs about 76.3 achieved) suggest learned routers instead of max-softmax thresholds. Prefix disagreement could be an uncertainty signal for routing between small and large LLMs.
- **Quantisation:** combine truncation with binary/int8/PQ; allocate more bits to early dimensions. Joint (dimension, bit-width) schedules in a funnel are untested.
- **KV cache / attention:** nest channel or head dimensions of keys so that coarse keys select tokens and full keys score them.
- **Speculative decoding:** a prefix of hidden states feeding a cheap tied output head (MRL-E style) as a built-in draft model. Note the weak low-dimensional results of MRL-E.
- **Reasoning budgets:** nested representations of a query as a cheap difficulty probe (instances and classes need different capacity).
- **Retrofitting:** the finetuning ablation shows nesting needs non-linear layers to be updated. Can a small adapter give the same on frozen LLM embeddings?
