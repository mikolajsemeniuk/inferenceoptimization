# DeeBERT: Dynamic Early Exiting for Accelerating BERT Inference

- **Authors:** Ji Xin, Raphael Tang, Jaejun Lee, Yaoliang Yu, Jimmy Lin (University of Waterloo, Vector Institute)
- **Year / venue:** 2020; ACL 2020 (venue from general knowledge, the arXiv v1 PDF does not state it)
- **Link:** https://arxiv.org/abs/2004.12993 · code: https://github.com/castorini/DeeBERT

## Problem and core idea
BERT-style encoders are slow at inference. Many inputs may be classifiable from intermediate-layer features. DeeBERT puts a small classifier ("off-ramp") after every transformer layer and lets each sample stop at the first off-ramp that is confident enough. Pre-training is unchanged; only fine-tuning and inference change.

## Method
Off-ramp *i* has a cross-entropy loss over the fine-tuning set D:

L_i(D; θ) = (1/|D|) Σ_(x,y)∈D H(y, f_i(x; θ))

**Two-stage fine-tuning:**
1. Train embeddings, all transformer layers and the last off-ramp on L_n (ordinary BERT fine-tuning).
2. Freeze everything from stage 1. Train the other n−1 off-ramps on Σ_{i=1}^{n−1} L_i.

The freeze keeps the full-depth model's quality intact, at the cost of early off-ramp capacity.

**Inference (Algorithm 1):**
```
for i = 1..n:
    z_i = f_i(x; θ)          # output distribution at off-ramp i
    if entropy(z_i) < S: return z_i
return z_n
```
A single global threshold S is shared by all layers. S = 0 is the baseline; larger S is faster and less accurate. S is picked per dataset on the dev set.

**Design choice:** ensembling several layers' outputs was tried and gave no significant gain. The authors' explanation is that layer predictions are highly correlated, so a wrong prediction is unlikely to be fixed by other layers. No numbers are given.

**Expected saving** (hardware-independent efficiency metric):

1 − (Σ_i i·N_i) / (Σ_i n·N_i)

with N_i the number of samples exiting at layer i, n the number of layers.

## Experimental setup
- **Models:** BERT-base, RoBERTa-base (main table); BERT-large, RoBERTa-large (curves only, SST-2 and MRPC).
- **Data:** GLUE SST-2, MRPC, QNLI, RTE, QQP, MNLI (matched/mismatched).
- **Implementation:** HuggingFace Transformers, library default hyperparameters, no early stopping.
- **Hardware:** one NVIDIA Tesla P100.
- **Runtime:** wall clock over the whole test set, samples fed one by one (batch size 1), CPU + GPU time.
- **Quality:** accuracy, or F1 for MRPC and QQP, on the test set via the GLUE server. Trade-off curves and layer analyses use the dev set.
- **Baselines:** unmodified BERT/RoBERTa; DistilBERT; LayerDrop (SST-2 and MNLI only). The time savings of DistilBERT and LayerDrop are **estimated from reported model size reduction, not measured**.

## Results (Table 1, test set)
Each cell is quality change in points / runtime change. A, B, C are three thresholds per dataset, from conservative to aggressive.

**BERT-base**

| | SST-2 | MRPC | QNLI | RTE | QQP | MNLI m/mm |
|---|---|---|---|---|---|---|
| Baseline | 93.6, 36.72 s | 88.2, 34.77 s | 91.0, 111.44 s | 69.9, 61.26 s | 71.4, 145 min | 83.9/83.0, 202.84 s |
| DistilBERT | −1.4 / −40% | −1.1 / −40% | −2.6 / −40% | −9.4 / −40% | −1.1 / −40% | −4.5 / −40% |
| DeeBERT A | −0.2 / −21% | −0.3 / −14% | −0.1 / −15% | −0.4 / −9% | −0.0 / −24% | −0.0/−0.1 / −14% |
| DeeBERT B | −0.6 / −40% | −1.3 / −31% | −0.7 / −29% | −0.6 / −11% | −0.1 / −39% | −0.8/−0.7 / −25% |
| DeeBERT C | −2.1 / −47% | −3.0 / −44% | −3.1 / −44% | −3.2 / −33% | −2.0 / −49% | −3.9/−3.8 / −37% |

**RoBERTa-base**

| | SST-2 | MRPC | QNLI | RTE | QQP | MNLI m/mm |
|---|---|---|---|---|---|---|
| Baseline | 94.3, 36.73 s | 90.4, 35.24 s | 92.4, 112.96 s | 67.5, 60.14 s | 71.8, 152 min | 87.0/86.3, 198.52 s |
| LayerDrop | −1.8 / −50% | – | – | – | – | −4.1 / −50% |
| DeeBERT A | +0.1 / −26% | +0.1 / −25% | −0.1 / −25% | −0.6 / −32% | +0.1 / −32% | −0.0/−0.0 / −19% |
| DeeBERT B | −0.0 / −33% | +0.2 / −28% | −0.5 / −30% | −0.4 / −33% | −0.0 / −39% | −0.1/−0.3 / −23% |
| DeeBERT C | −1.8 / −44% | −1.1 / −38% | −2.5 / −39% | −1.1 / −35% | −0.6 / −44% | −3.9/−4.1 / −29% |

The headline "up to ~40%" refers to minimal degradation. Stated target regimes were < 0.5% drop and 2–4% drop.

**Curve shape (Fig. 2):** quality is nearly flat up to a turning point, then falls. The turning point usually comes earlier for BERT; after it RoBERTa falls faster. There are occasional bumps above baseline (RoBERTa on SST-2, both on RTE), which the authors attribute to possible regularization from a smaller effective model.

**Expected vs measured saving (Fig. 3, SST-2 and MRPC):** close to linear, so expected saving is a good proxy. From the plot, about 90% expected maps to about 80% measured.

## Layer-wise analyses (dev set)
- **Forced exit at each layer (Fig. 4):** BERT quality rises fairly steadily with depth. RoBERTa stays flat or gets worse for the first few layers, then jumps and saturates earlier than BERT. This explains the different curve shapes.
- **Large models (Fig. 5):** the last several layers add little, and quality sometimes drops slightly.
- **Exit histograms (Fig. 6, SST-2):** layers that do not improve on earlier ones (layer 11 in BERT-base; layers 2–4 and 6 in RoBERTa-base) get very few exits. Popular layers are those with a large quality jump (7 and 9 in RoBERTa-base).

| Model | S | Saving | Accuracy drop |
|---|---|---|---|
| BERT-base | 0.01 | 25% | 0.2% |
| BERT-base | 0.05 | 34% | 0.7% |
| BERT-base | 0.4 | 61% | 5.8% |
| RoBERTa-base | 0.3 | 34% | 0.1% |
| RoBERTa-base | 0.55 | 55% | 1.3% |
| RoBERTa-base | 0.6 | 61% | 3.7% |

The useful range of S differs by more than an order of magnitude between BERT (0.01–0.05) and RoBERTa (0.3–0.55) for similar savings. RoBERTa exits concentrate heavily on a few layers (mostly layer 7 at high S).

## Negative results
- Ensembling multiple layers for the off-ramp: no significant improvement.
- Joint training that lets off-ramp losses update the transformer is said to generally worsen last-layer quality (no numbers or ablation table).

There is essentially no formal ablation: nothing on the confidence measure, off-ramp architecture, off-ramp placement or frequency, or the training schedule.

## Limitations
**Stated by the authors**
- Freezing the backbone limits the capacity available to intermediate off-ramps; a better balance across exits is needed.
- Why some layers are redundant, and why some samples are "easier", is unknown.

**Noticed by me (not stated in the paper)**
- Entropy is used as confidence without any calibration check. S has no quality guarantee and needs per-dataset, per-model tuning on labelled dev data.
- No max-softmax, patience, learned-exit or random/fixed-depth comparison. In particular, no baseline "truncate every sample at layer k" is compared in the trade-off plots, so the value of *per-sample* adaptivity is not isolated (Fig. 4 has the data but it is not put on the same axes).
- DistilBERT and LayerDrop times are estimates, so the speed comparison is not like for like.
- Batch size 1 only. No batched serving, where samples exiting at different depths break up the batch; no throughput, latency percentiles, memory or energy.
- Off-ramp overhead is not reported, and expected saving ignores it.
- Single P100, no repeated runs, seeds or variance, although the authors note runtime may be unstable.
- Only short-input classification; no generation, regression or long context.
- Dev and test behaviour may differ: the QQP test F1 in Table 1 (71.4/71.8) is far below the dev values in Fig. 4 (high 80s, read from the plot). The paper does not discuss this, and it raises the question whether dev-tuned S transfers.

## Open questions and hooks (my suggestions, not from the paper)
- **Risk control:** choose S, or per-layer S_i, with conformal or other statistical guarantees on the error rate relative to the full model. Study behaviour under distribution shift.
- **Speculative decoding / LLM early exit:** off-ramps could act as a draft model, with deeper layers verifying. Per-token exit interacts with the KV cache, because skipped layers leave missing keys and values for later tokens.
- **Semantic caching:** an off-ramp's hidden state or entropy could decide whether a cached answer is safe to reuse, or serve as the cache key at a shallow layer. Exit depth is a possible difficulty signal for cache admission.
- **Cascades/routing:** exit depth is an in-model cascade. Compare it with model cascades at equal cost, or use a shallow-layer probe to route to a small or large model before paying for depth.
- **Reasoning budgets:** the same entropy stopping rule could apply to reasoning steps or sample voting (stop when the answer distribution is confident). The correlation finding warns that aggregating correlated predictors adds little.
- **Quantization:** does low precision shift entropy and so require re-tuning S? Early layers might tolerate lower precision.
- **Batching:** exit-aware scheduling or exit-depth prediction to group samples in continuous batching.
- **Sample difficulty:** can exit depth be predicted from the input, and is it stable across models and seeds?
