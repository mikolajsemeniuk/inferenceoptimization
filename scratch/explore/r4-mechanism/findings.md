# r4-mechanism: what the context term of the step law physically is

2026-12-25. CPU only. Source read: llama.cpp tag b12444 (commit 47fe133, 2026-11-16), shallow clone in `results/llama.cpp/`; three files of b12902 in `results/b12902/`. Data: `output/explore/reread-smoke2.jsonl` (old), `output/explore/kvprec.jsonl` (45 new rows), `logs/kvprec-power.csv`. Scripts: `fit.py` (`fit.out`), `power.py` (`power.out`). Nothing here sent a request to a server.

Marking used below: **[code]** = read in the source, not run by me; **[measured]** = in the recorded rows; **[predicted]** = follows from the code, not yet measured.

## Verdict in six lines

1. **The context term is byte traffic at memory bandwidth.** Not arithmetic, not masked attention over the whole pool. Three context coefficients follow from one bandwidth number (240 GB/s) and the bytes the code path moves, with no fitted constant, within 0.5-3%.
2. **Quantised KV is slower because of where b12444 dequantises.** With `--kv-unified`, the CUDA path converts the whole used part of the K and V buffers to f16 in a scratch buffer, in every layer, in every decode step, and then attends on the f16 copy. Bytes moved per cell rise from 147 KB to 373 KB (q8_0) or 336 KB (q4_0). Predicted 2.53x and 2.28x, measured 2.60x [2.47, 2.69] and 2.37x [2.16, 2.72].
3. **The earlier "+8% faster" point was a different code path.** Without `--kv-unified` the engine picks another kernel that reads quantised cells in place. That measurement was also mixed with prefill of other slots, so it is weak.
4. **Not new.** The slowdown of quantised KV in llama.cpp is public, including on this exact machine class (March-April 2026), and the whole-buffer conversion was fixed upstream on 2026-12-01 (b12889, b12902). "KV precision does not buy decode speed on this class of machine" would be wrong as a general claim: a paper on a DGX Spark gets 1.19-1.27x from 1.4x fewer KV bytes with a kernel that reads compressed cells directly.
5. **What is ours:** a step law with no free context constant, validated on three KV types and 1-12 slots, and the rule "count bytes moved, not bytes stored". Good as a section, not as the novelty.
6. **Levers:** no flag of b12444 cuts the f16 context term for independent requests. For requests that share a prompt there is one, and the first row of the main session's test confirms it: 12 answers on one 11.5k prompt through `n_cmpl` decode at 63.3 ms per step against 125.0 ms for 12 slots that each hold their own copy of the same text (one run). I had predicted no gain on the default path, so the size is not explained by the source alone (section 2).

## 1. What the engine does in one decode step [code]

Model: Qwen3-8B, 36 layers, 8 KV heads, 32 query heads, head size 128. One cached token ("cell") is 36 x 8 x 128 x 2 values (K and V) = 73,728 values: 147.5 KB in f16, 78.3 KB in q8_0, 41.5 KB in q4_0.

**`--kv-unified`** (`src/llama-kv-cache.cpp`, constructor: `n_stream = unified ? 1 : n_seq_max`). One buffer per layer holds the cells of all slots.

* Since b12059 (PR #29510) attention is computed **per sequence, not over the union**. `get_n_kv_slices()` returns one slice per sequence when every sequence brings the same number of tokens (decode: one token per slot). `set_input_attn_mask()` fills a list of cell indices per slice (`kv_rows`, `llama-kv-cells.h: get_seq_cells`) and a mask over that list only. The graph calls `ggml_flash_attn_ext_rows` (`src/llama-graph.cpp: build_attn_mha`). It is on by default when flash attention is on and the backend supports it (`llama-context.cpp: resolve_fused_ops`, log line "Flash Attention over K/V rows enabled").
* On CUDA with `kv_rows`, `ggml-cuda/fattn.cu: ggml_cuda_get_best_fattn_kernel` always returns the tensor-core kernel (`BEST_FATTN_KERNEL_MMA_F16`). It loads each listed cell once per KV head and serves the 4 query heads of that KV head from the same load. The list is padded to the longest sequence, and a mask scan (`flash_attn_mask_to_KV_max`) cuts the padding per sequence. So the work is the **sum of each generating sequence's own cells**: k x C.
* The fallback is a dense mask over the whole unified buffer for every token. It is used when flash attention is off or the environment variable `LLAMA_KV_ROWS_DISABLE` is set (`llama-context.cpp`, line 386).

**What `-ctk/-ctv q8_0|q4_0` change.** The cache is stored quantised (plus a Hadamard rotation of q, k, v when the head size is a multiple of 64, `llama-kv-cache.cpp` line 303). The tensor-core kernel only reads f16, so `fattn-common.cuh: launch_fattn` is called with `need_f16_K = need_f16_V = true` and runs

```
to_fp16(K_data, K_f16, ggml_nelements(K), main_stream);   // line 1095, same for V at line 1129
```

* **Where:** on the GPU, into a scratch area behind the output of the attention node (`ggml_cuda_flash_attn_ext_get_f16_extra_data`).
* **When:** in every call of the attention node: every layer, every decode step, every prefill batch. Nothing is kept between steps.
* **Granularity:** the whole K view and the whole V view. The view is `get_k(ctx, il, n_kv, sinfo)` with `n_kv = get_n_kv()` = the highest used cell index of the unified buffer, rounded up to 256. That is the cells of **all** slots, idle ones included, not the cells of the generating sequences and not per sequence.
* After the conversion the kernel reads the f16 copy through `kv_rows`.
* b12902 says it in a comment at the same place: "the vec kernel reads quantized/bf16/f8 K/V in place, the MMA kernel would convert the whole cache to f16" (`results/b12902/fattn.cu`, line 778).

**Without `--kv-unified`.** One stream per slot, the K view covers streams s0..s1 of the batch. For decode with quantised types the dispatcher takes the vector kernel (`Q->ne[1] <= 2`, compute capability above Ada), which has native q8_0 / q4_0 dot products and converts nothing. It runs one block per query head, so the 4 query heads of one KV head each read the same cells (`fattn-vec.cuh` line 112). For f16 and 2 or more streams it takes the tensor-core kernel, for f16 and one stream the vector kernel.

| layout | KV type | decode kernel in b12444 | bytes moved per cell and step |
|---|---|---|---|
| unified | f16 | tensor-core, through `kv_rows` | 147.5 KB, own cells only |
| unified | q8_0 | whole-view conversion, then tensor-core | 78.3 read + 147.5 written + 147.5 read = 373.2 KB, over the whole used buffer |
| unified | q4_0 | same | 41.5 + 147.5 + 147.5 = 336.4 KB |
| not unified | f16, 2+ streams | tensor-core, dense per stream | 147.5 KB |
| not unified | q8_0 / q4_0 | vector kernel, in place | 78.3 / 41.5 KB, possibly up to 4 times (one read per query head) |

**Everything in the code that grows with k x C:**

* GPU: K and V loads of the attention kernel. This is the term.
* GPU, quantised only: the conversion pass. It grows with the used extent of the buffer, not with k.
* GPU: mask and index loads, 2 + 4 bytes per cell and layer against 4 KB of K and V. Negligible.
* CPU, one thread: building the index lists and the mask, O(k x C) per step. My estimate is 1-2 ms at 12 x 14k (1-2% of the term). Not measured.

## 2. Which reading is right

Fits of `step_ms = a + b*k + c*k*C` per KV type, all with `--kv-unified`, weights Q8_0, slots 1 / 4 / 12, five context sizes each (15 rows per type, intervals = bootstrap over rows):

| KV type | a (ms) | b (ms per slot) | c (ms per 1000 cells) | mean error | c predicted from bytes at 240 GB/s |
|---|---|---|---|---|---|
| f16 (new rows) | 36.1 [35.3, 36.9] | 0.37 [0.22, 0.46] | 0.611 [0.603, 0.657] | 1.4% | 0.614 |
| f16 (old rows, 25 rows, 5 slot counts) | 36.2 [35.7, 36.6] | 0.32 [0.23, 0.39] | 0.619 [0.605, 0.644] | 1.1% | 0.614 |
| q8_0 | 36.2 [34.6, 38.4] | 0.33 [0.00, 0.57] | 1.586 [1.568, 1.732] | 2.5% | 1.555 |
| q4_0 | 34.8 [31.9, 36.4] | 0.83 [0.14, 2.05] | 1.447 [1.353, 1.688] | 2.9% | 1.402 |

Ratio of context coefficients against f16: **q8_0 2.60 [2.47, 2.69], q4_0 2.37 [2.16, 2.72]**. Models that count stored bytes predict 0.53 and 0.28.

The 240 GB/s is not fitted by us: arXiv 2610.38210 measured "approximately 240 GB/s" on a DGX Spark. I computed the q8_0 prediction after the first q8_0 row and the q4_0 prediction before any q4_0 row existed.

| reading | test | result |
|---|---|---|
| byte traffic at bandwidth | weights 8.05-8.71 GB / a and 147.5 KB / c must give the same bandwidth | 223-242 GB/s and 241 GB/s. Holds |
| same | c must not depend on weight precision | Q4_K_M weights: c = 0.613 [0.605, 0.643] against 0.619. Holds |
| masked attention over the whole pool (cost grows with k x k x C) | add a k x k x C term; or use it alone | coefficient -0.006 [-0.019, -0.003] for f16, 0.000 for q4_0, -0.008 for q8_0: zero or slightly negative. Alone it gives 8.8-17.9% error against 1.4-2.9%. Rejected, as the code says |
| dequantisation cancels a bandwidth gain | byte ledger of the conversion | Holds, and it is itself byte traffic: 373 / 147.5 = 2.53 predicted, 2.60 measured |
| arithmetic over C positions | same kernel, same arithmetic, different physical memory: `output/explore/fork-smoke.jsonl`, 12 slots with their own copies of one 11.5k prompt against 12 `n_cmpl` children that share its cells | 125.0 ms against 63.3 ms per step; context part about 85 ms against 23 ms. Rejected (one run) |

Caveats:

* Two q4_0 rows at 12 slots sit 11-15% above the line (183.4 ms at 7k, 75.2 ms at 1.5k). This fits the conversion covering the used extent of the buffer rather than own cells, but one run cannot show it.
* The small negative k x k x C term in f16 means c falls slightly with more slots. It agrees with the earlier finding that the law overestimates at 40 slots.
* One run per cell. The a and b of q4_0 are loose.

**The shared-cell row, and a wrong prediction of mine.** In the default path each of the 12 children is its own slice and lists the shared prompt cells again [code], so the kernel does the same arithmetic over 12 x 11.7k list entries as for 12 separate slots. From that I predicted the same step time for both arms (about 126 ms; the law gives 126.4 for the separate arm, measured 125.0). Measured for the shared arm: 63.3 ms. The only difference between the arms is that the 12 lists point at the same physical K and V rows. So the cost follows distinct bytes fetched from memory, not list entries and not arithmetic. My explanation is that the GPU's cache serves reads of the same rows made at the same time by blocks working on different sequences; this is a hypothesis, nothing in the source states it. One read per shared cell would give about 49 ms, so the saving is partial. The note in `changelog.md` that `n_cmpl` children re-read the shared cells every step ("no Hydragen effect", from the source) is refuted by this row.

**The "+8%" point.** `deep` in `output/explore/scale.jsonl` ran without `--kv-unified`: f16 went through the tensor-core kernel and q8_0 through the in-place vector kernel [code]. Its speed is the server's per-request average and includes prefill of other slots (158 ms per step where the clean law gives about 112 ms). It does not contradict the byte reading; it measures another kernel, badly.

**Power** (`power.py`, GPU power once per second, decode window only):

| | value |
|---|---|
| decode power, all 45 rows | 34.4-42.9 W; means 39.1 (f16), 38.6 (q8_0), 39.5 (q4_0) |
| dependence | W = 40.0 + 0.04 k - 0.039 per 1000 cells read: 43 W with a short context, 35 W at 12 x 14k |
| prefill power | 60-85 W |
| idle | 16.6 W |
| reported GPU utilisation in decode | 88-96% in every row |
| "energy per token = step time x 39 W" | mean error 6%, worst 12% |

So energy per token is time times a constant to within about 6%. The more of the step is KV reading, the less power the GPU draws, which again says memory-bound and not compute-bound. Utilisation is useless as a load signal here: it shows 95% at half the prefill power.

**Side observation, same code path.** Cold prefill of 12 x 14k tokens took 114 s (f16), 142 s (q8_0) and 139 s (q4_0) with `--kv-unified`, and 74.5 s without it (old row). [code] In a unified cache, prompt tokens that share a micro-batch with the decode tokens of generating slots form one slice over the union of all those sequences' cells, so prefill re-reads the contexts of the slots that already generate. My byte estimate of this overshoots the measured gap about three times, so treat the mechanism as a hypothesis. The measured part: the unified layout costs about a third of cold prefill throughput at 12 slots with long prompts.

## 3. Prior work

All arXiv ids below were checked through the arXiv API.

| source | read | what it says for our question |
|---|---|---|
| LIMINAL, arXiv 2507.14397 | read (relevant parts) | (weights + KV bytes) / bandwidth; validated only in BF16 ("to ensure uniform data-type"). Precision enters only as bytes |
| SLIM, arXiv 2607.29575 | read (relevant parts) | KV traffic 2 L D_kv b_kv C; discussion: quantised KV "would require recalibration", "quantization reduces b_kv". Predicts a gain, measures none |
| Where Activation Sparsity and KV-Cache Sparsity Cross, arXiv 2609.33889 | read (relevant parts) | crossover "is multiplied by s_w / s_kv". All timings in FP16. Predicts, does not measure |
| Memory-Bound but Not Bandwidth-Limited, arXiv 2605.30571 | read (relevant parts) | the same lesson for WEIGHTS on an L4: nf4 by "dequantisation kernels followed by bf16 matmul" gives 59.4 ms against 62.3; tuned int4 kernels give 17.4. "memory savings matter only when the runtime realises them" |
| Vidur, arXiv 2405.05465 | abstract only | profiled operators, no precision term |
| Faster than FP8 Without FP4 Hardware, arXiv 2611.30027 | read (relevant parts) | vLLM's 4-bit KV caches "decode more slowly than FP8"; "a property of current kernels, not of the formats"; budget of instructions per byte |
| From Memory Savings to Decoding Speedups (ZipFusion), arXiv 2610.33719 | abstract + grep | compressed weights and KV decode slower than uncompressed unless decompression is fused into the kernel |
| GAAC, arXiv 2610.38210 | read (relevant parts) | **DGX Spark, bandwidth "approximately 240 GB/s"**; lossless KV compression 1.4x with a fused kernel speeds up decode attention 1.19-1.27x at 64K. Fewer KV bytes DO buy speed on this machine when read in place |
| vLLM blog "The State of FP8 KV-Cache", 2026-04-22 | read through a fetch tool | native FP8 KV: slope of latency per context token 54% of BF16 on H100 and B200 |
| GitHub `Memoriant/dgx-spark-kv-cache-benchmark`, March-April 2026 | read through a fetch tool | **same machine class, llama.cpp build 8399, one stream:** generation 38.0 (f16) / 25.0 (q8_0) / 24.0 (q4_0) tok/s at 110K. "Use f16 KV cache on DGX Spark". Mechanism guessed, not traced |
| sotaaz.com, three posts, Sept-Dec 2026 | read through a fetch tool | A100, Qwen3-8B: q8_0 at 55% of f16 at 64K (one stream). With `-kvu`, 40k idle tokens in another slot raise decode from 6.16 to 11.88 ms on b12888; "converted the whole K/V view to f16 on each decode step, including rows belonging to idle slots" |
| llama.cpp PR #29510 (merged 2026-11-02, b12059) | read through a fetch tool | introduces `kv_rows` |
| llama.cpp PR #32520 and #33427 (merged 2026-12-01, b12889 and b12902) | read through a fetch tool; dispatcher of b12902 read in source | vector kernel reads quantised rows in place; q8_0 conversion limited to listed rows. Fixes exactly what we measured |
| llama.cpp issue #27796 (AMD), #24485 (CPU fallback) | read through a fetch tool | quantised KV slower with depth on other backends; maintainer: "expected behavior" |

Searches run: 8 web searches, 5 arXiv API queries, 3 arXiv id lookups. Not found: any fitted multi-slot step law per KV type; any test of the published byte models against the bytes a real engine moves for quantised KV.

**Verdict on the proposed claim.**

* "KV precision changes decode speed": the analytical models predict it (as fewer bytes). Real measurements that it does not, or that it gets slower, exist for llama.cpp on a DGX Spark, an A100, 3090s and AMD, and for vLLM on Hopper. Known.
* "The context term is not byte traffic": our own data say the opposite. Do not write it.
* "On this class of machine KV precision does not buy speed": contradicted by GAAC on the same hardware. It is a property of the kernel path of builds b12059-b12888, already fixed.
* Defensible and, as far as I found, not published: the step law for a slot engine on GB10 whose context coefficient is predicted without fitting for three KV types, plus the rule that the models must count bytes moved by the chosen kernel path. This is a validation and a small correction of the input of the published models, not a new model.

## 4. Levers

Flags and options of b12444, by what the mechanism says:

| lever | prediction for the context term | basis |
|---|---|---|
| `-ctk/-ctv` q8_0 or q4_0 with `--kv-unified` | 2.4-2.6x larger; also grows with idle cells left in the buffer | measured; idle-cell part [code] and measured upstream |
| `-ctk/-ctv` without `--kv-unified` | unknown, between 0.3x and 2x; old weak point says about 0.9x for q8_0 | [code] + one weak point. Experiment E1 |
| engine b12902 or later, `--kv-unified` + q8_0 / q4_0 | same kernel as the row above, through `kv_rows` | [code]. Experiment E3 |
| `LLAMA_KV_ROWS_DISABLE=1` (dense path), independent slots | same bytes, k times the arithmetic, plus mask work that grows with k x k x C: about +10% at 12 x 14k | [predicted]. Experiment E2a |
| `n_cmpl = k` on one prompt, default path | measured 63.3 ms against 125.0 ms at 12 x 11.5k; prefill once (4.4 s against 82.5 s) | measured, one run; I predicted no gain |
| same with `LLAMA_KV_ROWS_DISABLE=1` | shared cells read exactly once per step: about 49 ms at 12 x 11.5k | [predicted]. Experiment E2b, running |
| `-fa off` | dense path with large intermediate matrices; slower | [code]. Not worth GPU time |
| `--no-kv-unified` | c 0.69 against 0.61 (old rows); cold prefill at 12 slots 1.5x faster; slots must be adjacent | measured (old rows) |
| `-b`, `-ub` | none on c. A small `-ub` adds one weight read (36 ms) per micro-batch of prefill | [code] |
| `-t`, `--poll`, `--prio` | none; only the 1-2% CPU part | [code] |
| defragmentation | there is no such option in b12444 | [code] |
| `--cache-idle-slots` (default on) | none for f16; for quantised unified it removes idle cells from the conversion | [code] |
| `--swa-full`, sliding window | not applicable, Qwen3 has no window layers | [code] |
| `--context-shift`, `n_cache_reuse`, shorter prompts | fewer cells, linear in cells removed | already measured in rounds 2-3 |
| `GGML_CUDA_DISABLE_GRAPHS`, `GGML_CUDA_GRAPH_OPT` | touch a and b (kernel launches), not c | [code] |

**Honest summary: for independent requests with f16 there is no lever in b12444.** The term is own cells x 147.5 KB / 240 GB/s; only fewer cells, fewer bytes per cell read in place, or cells shared between sequences can cut it.

Ranked GPU experiments (the script `scratch/explore/reread/smoke2.py <url> <label> <slots>` unless stated; server `MODEL=Qwen3-8B-Q8_0.gguf NP=12 CTX=240000`):

**E2b. Shared prompt cells, default against dense path. Running in the main session (`logs/fork-smoke.sh`).**
* Arms: `--kv-unified` with `n_cmpl = 12, 4, 1` on one 11.5k prompt; the same with `LLAMA_KV_ROWS_DISABLE=1`. A second script for it is `ncmpl.py` with `compose.dense.yaml` (not run by me).
* First rows (default path, k = 12): separate copies 125.0 ms, shared cells 63.3 ms.
* Prediction for the dense path at k = 12: about 49 ms (36.1 + 0.37 x 12 + 0.611 x (11.7 + 12 x 0.175)), written before any dense row existed. At k = 1 all arms about 43 ms.
* What it gives: k answers on one long prompt for one prefill and half the decode step, on the stock server with no switch at all; possibly a third of the step with the switch. Needs repeats, and rows with long own continuations (thinking), where the unshared part grows.
* Prior art for the idea: Hydragen, arXiv 2402.05099 (abstract only): attention over a shared prefix computed once for the batch. What would be ours is only the observation that a stock slot engine already gets about half of it through shared cells, and why.
* Limits [code]: one query tile holds 16 tokens, so beyond 16 children the shared cells are read once per 16; in the dense path prefill scans the cells of all slots, so it suits a server that only takes such requests.

**E2a. Bytes against arithmetic, directly. 10 minutes.**
* Arm: `--kv-unified`, `LLAMA_KV_ROWS_DISABLE=1`, `smoke2.py <url> dense-f16 12,4,1`.
* Prediction if bytes: within about +10% of the f16 rows (144 ms at 12 x 14k -> 150-160 ms). If arithmetic: several times slower at 12 slots, unchanged at 1.
* Lower value now: the shared-cell row already separates bytes from arithmetic. The "separate" arm of the dense half of `fork-smoke.sh` gives this number for free.
* Check the log for "LLAMA_KV_ROWS_DISABLE set, disabling kv_rows".

**E1. Quantised KV read in place, no rebuild. 35 minutes.**
* Arms: no `--kv-unified`, `-ctk/-ctv` f16, q8_0, q4_0; `smoke2.py <url> kvn-<type> 12,4,1` (slots 0..k-1 are adjacent, so the adjacency trap does not apply).
* Prediction: q8_0 c between 0.6 and 0.8, about equal to f16 (0.69). q4_0 unknown. A c below 0.45 for q4_0 would be a real lever: I give it 20%.
* This also tells what E3 will show, because b12902 uses the same kernel.

**E3. Rebuild the image with `LLAMA_CPP_VERSION=b12902` (or the current b13712) and repeat `logs/kvprec.sh`. 60 minutes plus the build.**
* Prediction: q8_0 and q4_0 return to about the f16 line; no 2x gain.
* Worth doing anyway if the paper reports KV quantisation at all: the present numbers describe a fixed regression window.

**E4. Prefill under generating slots. 20 minutes. Low priority.**
* Arms: unified against not unified; 11 slots generating on 14k contexts (`n_predict` 2000), then one cold 14k prompt in the last slot; measure its time to first token.
* Prediction: unified clearly slower (old cold rows: 113 s against 74.5 s for 12 prompts).

## 5. Consequences for what is already written

* The interpretation in `changelog.md` ("one read of each generating sequence's KV per step at memory bandwidth") is right for f16 and now has two independent checks.
* The line "KV quantisation: no speed-up in llama.cpp" should read: without `--kv-unified` about equal (weak point); with `--kv-unified` on b12444 2.4-2.6x larger context term, 310 ms against 144 ms at 12 x 14k; fixed upstream in b12889 / b12902.
* Do not combine `-ctk/-ctv` q8_0 or q4_0 with `--kv-unified` on builds b12059-b12888.
* The older law (1.14 ms per 1000 tokens) was fitted on per-request averages that include prefill of other slots, and, as far as `logs/explore.sh` shows, on servers started without `--kv-unified`. The clean constants are 0.61-0.62 unified and 0.69 not unified.

## 6. Probabilities

* (a) A new, defensible corrected model or negative result from this line alone: **about 15%.** As a validated section of the paper (law with physical constants, three KV types, power): about 85%.
* (b) A usable lever: **about 85%** that the 2x for k answers on one long prompt holds on repeats (it is one run now), and about 50% that the dense path adds a further 20% or more; **about 20%** that quantised KV read in place cuts the context term by 20% or more; **about 15%** that any of this helps the main workload (one question, one answer, independent requests).
