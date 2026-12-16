# Confident Adaptive Language Modeling (CALM)

- **Authors:** Tal Schuster, Adam Fisch (project leads), Jai Gupta, Mostafa Dehghani, Dara Bahri, Vinh Q. Tran, Yi Tay, Donald Metzler (Google Research; CSAIL, MIT)
- **Venue / year:** NeurIPS 2022 (arXiv v2, 25 Oct 2022)
- **Link:** https://arxiv.org/abs/2207.07061
- **Code:** https://github.com/google-research/t5x/tree/main/t5x/contrib/calm

## Problem and core idea
Autoregressive decoding runs the full layer stack for every token, although many tokens are easy. CALM exits early per token (predicting from an intermediate layer), and calibrates the local exit threshold so that a **global, sequence-level** quality constraint holds with high probability. Three challenges: which confidence measure to use, how to link sequence-level constraints to per-token decisions, and how later tokens attend to hidden states that early-exited tokens never computed.

## Method

**Exit rule.** At layer i for token t, compute a confidence c_t^i in [0,1]; if c_t^i >= λ_t^i, output argmax softmax(W_i d_t^i); otherwise compute the next layer. The last layer is the fallback.

**State propagation.** If token s exited at layer j, set d_s^k = d_s^j for all k > j (as in Elbayad et al.'s Depth-Adaptive Transformer). Layer i still applies its own K/V projections to the copied state; these can be computed concurrently for all skipped layers.

**Decaying threshold.** Earlier errors hurt more, so the threshold is stricter early and more permissive later:
λ'(λ, t) = clip_[0,1]( (9/10)·λ + (1/10)·e^(−τ·t/N) ),
where N is the maximum output length. τ = 4 for the softmax and classifier measures on CNN/DM and WMT; τ = 0 otherwise.

**Confidence measures.**
1. *Softmax response*: difference between the top two softmax probabilities. FLOP-heavy with a large vocabulary, but the next layer can start in parallel.
2. *Hidden-state saturation*: cos(d_t^i, d_t^(i−1)), parameter-free, first possible exit at layer 2.
3. *Learned classifier*: a linear head on d_t^i (|d|+1 parameters, shared across layers) predicting whether layer i's top-1 equals layer L's top-1. Trained afterwards with the backbone frozen, using per-layer independent cross-entropy.

**Training.** Loss = Σ ω_i L_i with ω_i = i / Σ_j j (favours higher layers). Training does not simulate the state copying used at inference.

**Guarantees.** Two options, for tolerance δ and failure probability ε:
- *Textual consistency*: E[D(Y_early, Y_full)] <= δ, needing only unlabeled calibration prompts.
- *Risk consistency*: E[R(Y_early, Z) − R(Y_full, Z)] <= δ, needing references Z.

Each holds with probability >= 1−ε over the calibration draw.

**Calibration (Learn then Test).** Per-example loss L_i is D(early, full), or max(0, R(early) − R(full)) for risk (improvements are not credited). The p-value is p_j = exp(−2n·max(0, δ − mean L(λ_j))^2); in practice the tighter Hoeffding-Bentkus bound is used. Fixed sequence testing walks thresholds in descending order (e.g. steps of 0.05), stops at the first p_j > ε, and returns the last accepted λ (or 1, which equals the full model).

## Experimental setup
- **Models:** T5 1.1 encoder-decoder, 8+8 layers, 6 heads of dimension 64, embeddings 512, MLP 1024, vocabulary 32,128; unshared input/output embeddings, with the output embedding shared across exit heads. Appendix: 12-layer T5-base (12 heads, 768, 2048). Early exit is analysed and measured on the decoder.
- **Training:** fine-tuned per task, up to 500K steps, batch 128, AdaFactor, learning rates 1e-3 and 1e-4 tried, 64 TPUv3 chips.
- **Datasets (mean output tokens, 5th–95th percentile):** CNN/DM summarization 82 (42–141); WMT15 EN-FR 39 (10–82); SQuAD 1.1 open-book QA 5 (1–13).
- **Metrics:** ROUGE-L, BLEU, Token-F1. For calibration D and R are 1 − metric, with BLEURT replacing BLEU on WMT.
- **Efficiency:** average decoder layers per token (main metric), decoder FLOPs reduction, and whole-model speedup (encoder plus all decoding steps), batch size 1, 200 examples per configuration, JIT-compiled, TPUv3 in Colab. Appendix C also says inference used a single TPUv4 chip.
- **Calibration protocol:** 50 random trials, 80% calibration / 20% test, ε = 0.05. SQuAD uses the validation set only.
- **Baselines:** static exit (same number of layers for all tokens), a local oracle upper bound, and, for classifier training only, the geometric objective of Elbayad et al.

## Results

**Analysis (CNN/DM).**
- Oracle (earliest layer whose top-1 matches the final one, with state copying): ROUGE-L 38.24 vs 38.32 for the full model, at 1.53 layers per token (up to ×5.2 compute saving).
- A variant that always uses d^1 for previous tokens gets 38.31.
- Copying the projected K/V states to skipped layers instead of the hidden states drops ROUGE-L to **23.02**.
- Local perturbations (rank-10 token, or first-layer prediction, at one step) hurt more the earlier they occur; layer-1 substitutions hurt much less than rank-10 ones.
- With a single threshold (τ = 0), gaining efficiency causes a drop of more than 10 points in similarity to the full output; decaying thresholds expose intermediate trade-off points.
- Oracle average layers: 1.5 (summarization), 1.3 (WMT), 1.2 (QA), with no performance loss.

**Calibrated test results (Table 2; ε = 0.05).** Each cell is layers / FLOPs reduction / speedup. A FLOPs ratio below 1 means *more* FLOPs than the full model.

| Constraint, δ | Measure | CNN/DM | WMT | SQuAD |
|---|---|---|---|---|
| Textual 0.1 | softmax | 5.73 / 0.44 / 1.41 | 3.35 / 0.66 / 2.01 | 1.65 / 3.15 / 1.63 |
| | state | 8.00 / 1.00 / 1.00 | 7.68 / 1.01 / 1.00 | 2.00 / 3.65 / 1.68 |
| | classifier | 7.16 / 1.03 / 1.42 | 5.50 / 1.06 / 2.05 | 2.59 / 2.37 / 1.10 |
| Textual 0.25 | softmax | 2.62 / 0.49 / 2.57 | 1.76 / 0.91 / 2.83 | 1.03 / 5.68 / 1.88 |
| | state | 7.97 / 1.00 / 1.01 | 2.84 / 1.93 / 1.55 | 2.00 / 3.65 / 1.68 |
| | classifier | 4.51 / 1.15 / 2.04 | 2.97 / 1.22 / 2.00 | 1.37 / 5.09 / 1.11 |
| Risk 0.02 | softmax | 3.75 / 0.47 / 1.96 | 3.19 / 0.67 / 2.10 | 1.65 / 3.15 / 1.63 |
| | state | 7.97 / 1.00 / 1.01 | 7.68 / 1.01 / 1.00 | 3.13 / 2.11 / 1.68 |
| | classifier | 6.49 / 1.06 / 1.71 | 5.05 / 1.08 / 1.97 | 3.36 / 1.55 / 1.11 |
| Risk 0.05 | softmax | 1.73 / 0.50 / 3.53 | 1.96 / 0.85 / 2.73 | 1.65 / 3.15 / 1.63 |
| | state | 5.22 / 1.11 / 1.64 | 2.72 / 2.01 / 1.58 | 2.00 / 3.65 / 1.68 |
| | classifier | 2.30 / 1.25 / 2.09 | 3.08 / 1.21 / 1.98 | 2.59 / 2.37 / 1.10 |

- Softmax mostly gives the fewest layers and the highest speedup (up to about ×3; maximum in the table ×3.53). The classifier sometimes beats it on speedup despite using more layers.
- State saturation often falls below the static baseline.
- Speedups are smaller on SQuAD because decoding is not much longer than encoding.
- Measured risk stays at or below δ, often well below for risk consistency (conservative clipping).

**Qualitative.** One CNN/DM article: 2.1 layers, ×2.9, D 0.02; or 1.9 layers, ×3.6, D 0.33, with risk 0.3 *lower* than the full model. One WMT sentence: 3.3 layers, ×2.1; or 1.2 layers, ×4.7. Hard tokens often seem to be sentence beginnings and verbs (left to future work).

## Ablations and negative results
- K/V state copying fails badly (above).
- Geometric-like classifier training is worse than independent per-layer training. F1 for "don't exit" at layers 1/4/7: CNN/DM .59/.35/.24 vs .62/.49/.37; WMT .33/.18/.11 vs .51/.34/.24; SQuAD .73/.16/.11 vs .76/.26/.18. Even the better classifier is weak at higher layers.
- 12-layer T5-base shows similar trends. Exception: on SQuAD, static 1–2 layer exits fail completely, and the local oracle scores slightly below the full model.
- Softmax confidence often increases total decoder FLOPs.

## Limitations

**Stated by the authors:** conservative bounds and risk clipping leave efficiency unused (larger calibration sets would help); softmax over the vocabulary is FLOP-heavy; inter-layer conditionals add overhead; better confidence measures are needed (large gap to the oracle); training for global consistency was not attempted.

**Noticed by me (not from the authors):**
- Only small T5 encoder-decoders; nothing on large decoder-only LLMs, sampling or beam search (the exit rule is greedy), or long outputs.
- Batch size 1 only. Per-token exit depth is hard to exploit in batched serving; no throughput or memory results.
- Speedup, layers and FLOPs disagree. E.g. the classifier on CNN/DM at textual δ = 0.1 uses 7.16/8 layers yet reports ×1.42; state on SQuAD shows ×1.68 both at 2.00 and at 3.13 layers. The paper does not explain this.
- The cost of the vocabulary projection at each exit is not broken down in latency.
- No end-to-end comparison with distillation, quantization or a smaller model; the static baselines are the main comparator.
- The guarantee is marginal (in expectation over i.i.d. prompts), not per output, and breaks under distribution shift. δ = 0.25 in textual distance is a loose tolerance.
- Fixed sequence testing relies on roughly monotone behaviour for power (not for validity).
- The absolute quality of the calibrated outputs (ROUGE/BLEU/F1) is not tabulated.

## Open questions and hooks
- **Semantic caching:** use LTT/FST to calibrate the cache similarity threshold with guarantees on D(cached answer, fresh answer) or on added risk. The recipe is model-agnostic given a knob with a safe fallback.
- **Cascades/routing:** calibrate small-vs-large model routing the same way; extend to several knobs jointly (the paper tunes one scalar).
- **Reasoning budgets:** apply a δ, ε guarantee to truncating or disabling chain-of-thought; position-dependent schedules like the decaying threshold may transfer, although in reasoning traces early errors could be recoverable.
- **Speculative decoding:** use early layers as the drafter and the full model as verifier, removing approximation error; the classifier could set the draft length.
- **KV cache:** skipped layers reuse an exit-layer state; one could skip storing K/V for them or reconstruct them lazily.
- **Quantization:** calibrate per-token or per-layer precision escalation using the same confidence signals, and test whether exit confidence stays calibrated after quantization.
- **Theory:** sequential or anytime calibration under drift, per-group guarantees, and crediting negative risk differences.
