# Draft & Verify: Lossless Large Language Model Acceleration via Self-Speculative Decoding

- **Authors:** Jun Zhang, Jue Wang, Huan Li, Lidan Shou, Ke Chen, Gang Chen (Zhejiang University), Sharad Mehrotra (UC Irvine)
- **Year / venue:** arXiv 2309.08168 (v2, 20 May 2024). The PDF text names no venue (published at ACL 2024 to my knowledge, not verified from the PDF).
- **Link:** https://arxiv.org/abs/2309.08168

## Problem and core idea

Autoregressive decoding is memory-bandwidth bound. The paper says decoding 128 tokens one by one with LLaMA-2-13B on an A100 can take up to 100x longer than one forward pass over the same number of tokens. Standard speculative decoding needs a separate draft model, which costs memory and is hard to obtain for fine-tuned models (Chat, CodeLLaMA).

**Self-speculative decoding:** the same LLM is both drafter and verifier. The drafter is the model with a fixed subset of intermediate attention and MLP sub-layers skipped. The full model verifies the draft tokens in one forward pass. No training, no extra weights, and the output matches the full model (identical for greedy, same distribution for sampling).

## Method

**Loop (greedy).** Draft up to K tokens with `p(x | z*, context)`, where z* is a binary skip vector. Verify them with `p(x | 0, context)` (all layers). At the first mismatch, replace the token with the full model's choice and restart drafting. If all are accepted, the full model emits one extra token. The sampling variant accepts a draft token with probability `min(1, p_full/p_draft)` and otherwise resamples from the normalized `max(0, p_full - p_draft)`.

**Choosing skipped layers (offline, once per model).**
`z* = argmin f(z), z in {0,1}^L`, where f is the average inference time per verified token on a small development set. It is solved by Bayesian optimization (Gaussian process surrogate, 1000 iterations). L counts sub-layers: 80 for LLaMA-2-13B, 160 for 70B. The development set is 8 random training instances (4 for GSM8K; 8 GPT-3.5-generated examples for MT-bench). BO takes about 2.5 h for the 13B models and about 6 h for 70B. The paper suggests task-level search when target tasks differ a lot.

**Adaptive draft-exiting.** Drafting stops when the draft model's top probability is below a threshold γ. After each verification:
- `AR <- β1·AR + (1-β1)·AR_e` (β1 = 0 at the first step)
- `γ~ = γ + ε` if `AR <= α`, else `γ - ε`
- `γ <- β2·γ + (1-β2)·γ~`

Settings: K = 12, T = 512, γ0 = 0.6, ε = 0.01, β1 = 0.5, β2 = 0.9. The target acceptance rate α is tuned per model and dataset (0.70 to 0.90).

## Experimental setup

- **Models:** LLaMA-2-13B, LLaMA-2-13B-Chat, CodeLLaMA-13B (and -Instruct for GSM8K), LLaMA-2-70B.
- **Data:** CNN/DailyMail and XSum (1-shot, 1000 random test instances each, ROUGE-2), HumanEval (pass@1, pass@10), GSM8K (1318 test questions), MT-bench (GPT-4 judge).
- **Baseline:** only plain autoregressive decoding.
- **Hardware:** one A100-40GB for the 13B models; two A100-80GB with HuggingFace accelerate for 70B. PyTorch 1.13.1 (40GB) or 2.0.1 (80GB), Transformers 4.33.1.
- **Sampling:** temperature 0.2 with top_p 0.85 for summarization; temperature 0.6 with top_p 0.95 for code.
- **Metric:** speedup in average inference time per token.

## Results

**Summarization speedup (Table 1)**

| Model | Temp | CNN/DM | XSum |
|---|---|---|---|
| LLaMA-2-13B | 0.0 | 1.572x | 1.429x |
| LLaMA-2-13B | 0.2 | 1.529x | 1.377x |
| 13B-Chat | 0.0 | 1.409x | 1.224x |
| 13B-Chat | 0.2 | 1.383x | 1.210x |
| LLaMA-2-70B | 0.0 | 1.992x | 1.598x |
| LLaMA-2-70B | 0.2 | 1.964x | 1.560x |

ROUGE-2 is essentially unchanged (e.g. 13B greedy CNN/DM 0.106 vs 0.108; the authors attribute greedy differences to numerical rounding).

**Other tasks**
- HumanEval, CodeLLaMA-13B: 1.456x with pass@1 (0.311 to 0.317, greedy); 1.345x with pass@10 (0.659 both, temperature 0.6).
- GSM8K: CodeLLaMA-13B 1.351x (accuracy 0.104 to 0.101); Instruct 1.263x (0.223 to 0.213).
- MT-bench, 13B-Chat: 1.269x (score 6.940 to 6.930).

**Time breakdown (Table 5, 13B, 10 CNN/DM instances, per token)**
- Autoregressive: 56.3 ± 1.23 ms (attention 39.7, MLP 14.3).
- Self-speculative: 36.8 ± 3.23 ms (attention 22.2, MLP 12.2).
- Drafting 25.5 ms (attention 14.6, MLP 9.46); verification 10.7 ms (attention 7.55, MLP 2.73). Drafting dominates.
- γ update: 0.61 µs.

**Which layers get skipped.** More attention than MLP sub-layers, clustered in the second half of the network. The authors read this as redundancy in late layers. The peak speedup is at about half of the sub-layers skipped, and it drops noticeably above 42 (13B). 70B gains most, which the authors attribute to more redundancy in larger models.

## Ablations and negative results (13B, CNN/DM unless noted)

**Skip strategy, same number of skips (Table 7)**

| Strategy | First | Middle | Last | Random | BO |
|---|---|---|---|---|---|
| Acceptance rate | 0.091 | 0.393 | 0.508 | 0.592 | 0.919 |
| Speedup | 0.696x | 0.887x | 0.951x | 1.01x | 1.57x |

Naive skipping is **slower than or about equal to** the baseline. The combination of layers matters, not only the count.

**Fixed K, no exit (Table 3)**

| K | 2 | 4 | 6 | 8 | Adaptive |
|---|---|---|---|---|---|
| AR | 0.924 | 0.865 | 0.807 | 0.748 | 0.919 |
| Speedup | 1.37x | 1.44x | 1.42x | 1.36x | 1.57x |

**Static γ, K = 12 (Table 4).** γ = 0.2, 0.4, 0.6, 0.8 give 1.38x, 1.52x, **1.58x**, 1.55x (AR 0.749, 0.852, 0.909, 0.935). Adaptive gives 1.57x, so the best static value matches it. Adaptivity mainly removes tuning (though α is then tuned instead). Higher AR does not mean higher speedup.

**Max K with adaptive exit (Table 10).** K = 10 to 18 gives 1.57x to 1.58x, so it is insensitive.

**BO iterations (Table 8).** 200/400/600/800/1000 give 1.35x/1.52x/1.58x/1.57x/1.57x. The 800 and 1000 runs picked identical layers.

**Aggressive skip plus training the draft sub-network (Table 9).** Skips 30 attention (75%) and 13 MLP (32.5%) sub-layers, trained on Pile (50,000 texts of up to 512 tokens, 3 epochs).

| Training tokens | 0 | 20M | 40M | 60M | 75M |
|---|---|---|---|---|---|
| AR | 0.695 | 0.902 | 0.901 | 0.900 | 0.893 |
| Speedup | 1.15x | 1.91x | 1.94x | 1.96x | 1.85x |

The drop at 75M is blamed on overfitting. This variant needs extra weights in memory, so it gives up the zero-memory property.

**Quantization, LLM.int8() library (Table 11)**

| Format | bf16 | fp8 | fp4 | nf4 |
|---|---|---|---|---|
| VRAM (GB) | 37.2 | 27.5 | 19.6 | 19.7 |
| Latency (ms) | 32.4 | 113 | 152 | 126 |
| Speedup | 1.53x | 1.61x | 1.36x | 1.35x |
| ROUGE-2 | 0.107 | 0.105 | 0.101 | 0.114 |

Quantized runs save memory but are 3.5x to 4.7x slower in latency than bf16 (ratio computed from the table).

**Wanda sparsification, ratio 0.5 (Table 12).** Dense / unstructured / 4:8 / 2:4 give latency 32.4 / 30.4 / 29.2 / 30.9 ms and speedup 1.57x / 1.50x / 1.47x / 1.48x. VRAM barely changes (37.2 vs 35.9 GB).

## Limitations

**Stated by the authors**
- BO takes several hours (one-time, offline).
- Without training, the number of skippable layers is limited by the falling acceptance rate. Fine-tuning the draft helps but adds memory.
- Batched decoding is not handled (left to FlashAttention/vLLM-style adaptation).

**My observations (not from the authors)**
- No comparison with any other acceleration method: no separate-draft speculative decoding, reference copying, or early exit.
- Only batch size 1 on HF Transformers; no optimized serving stack, compiled kernels or FlashAttention in the measurements, so the speedup may not transfer.
- The KV cache is barely discussed. Skipped layers have no cache entries from drafting; how these are filled or rolled back, and what that costs, is not described. "No extra memory" is not measured for the self-speculative vs baseline pair.
- BO development sets are tiny (4 to 8 samples), with one search run reported and no variance across seeds or development sets. Transfer of z* across tasks is not tested.
- α is tuned per model and data, so "adaptive" still has a per-workload knob.
- The exit test uses the top probability (also in the sampling algorithm, where the sampled token may differ). Draft confidence calibration is not analysed.
- Internal inconsistencies: Table 15 lists greedy speedups of 1.429x (CNN/DM) and 1.377x (XSum), while Table 1 gives 1.572x and 1.429x. Figure 6 text says BO skips 24 attention + 12 MLP sub-layers, Figure 7 says 24 + 10. The text reverses the order of the two HumanEval speedups. Latency is 56.3/36.8 ms in Table 5 and 32.4 ms in Table 11 (different setups, not explained).
- "Lossless" holds up to floating-point differences; token-level identity is not measured.

## Open questions and hooks

- **Better skip selection:** per-input or per-token dynamic skipping (router picking among several z vectors, a cascade of depths) in place of one static z*. Cheaper search than BO (gradient gates, layer-similarity scores). Since late layers dominate the skips, how does this relate to early-exit heads?
- **Speculative decoding:** combine with tree drafts, n-gram/retrieval drafting (REST, reference copy), or EAGLE-style heads; compare on equal footing.
- **KV cache:** design of cache sharing between the draft and full paths; prefix caching; quantized or evicted KV only on the draft path, where verification protects quality.
- **Quantization:** the paper quantizes both paths with a slow library. Low precision only in the draft path, with fast kernels (GPTQ/AWQ), is untested.
- **Reasoning budgets:** acceptance rate and γ dynamics over long chain-of-thought (T is only 512 here). Figure 5 shows γ varies strongly across models and data.
- **Semantic caching:** use cached responses as drafts, or cache per-cluster z*, α and γ for similar queries.
- **Serving:** with batching, draft cost (25.5 of 36.2 ms) versus verification changes; when does self-speculation stop paying off?
- **Theory/measurement:** predict speedup from layer-skip cost and AR, and choose K and γ by expected cost instead of a target AR (AR is visibly not the objective).
