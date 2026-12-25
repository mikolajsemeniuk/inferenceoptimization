# r5-sharevsselect: "share the document or select passages" as a decision rule

2026-12-25. CPU only. No request was sent to any local server. Literature: two sub-agents (reports in `lit-a/result.md`, `lit-b/result.md`; about 50 arXiv API queries, 31 web searches, 5 GitHub searches; every arXiv id checked through the API). I re-checked three load-bearing quotes myself in the converted PDFs (2607.05764 Eq. 2, 2607.15516 crossover, 2503.14649 section 5.2). Data: `output/explore/fork-smoke.jsonl`, `fork-patched.jsonl`, `reread-smoke2.jsonl`, and, only after `predictions.md` was written (checksum in `predictions.sha256`, 20:13), `output/explore/fork/`.

State of the running test when this was written (20:25): `fork-rows` and `fork-dense` complete (9 + 32 documents, 267 questions each), `separate` complete for NarrativeQA only, `select-b3000` and `union-b3000` not started. Everything about select below is therefore model, not measurement. `python3 -I scratch/explore/r5-sharevsselect/score.py` scores the missing arms as soon as their files exist (sections A, B, J).

## Verdict

* **The decision is not published in this form, but it is thin.** Nobody chooses between a shared full document and per-question retrieval by the number of concurrent askers with decode-step time as the cost. The same inequality is published in dollars (cached full document against per-query selection, crossover in the number of queries and the compression ratio), the per-step cost law it follows from is published (RelayAttention Eq. 8-10), and the shared union is published for graph RAG.
* **The arithmetic rule `m* = D / B` does not survive measurement as stated.** Three corrections, all from our data:
  1. In a lone burst the wall time is set by the longest thinker, who ends up alone with the whole document. The crossover moves to about `(D/B) x (longest / mean thinking)`, a factor of about 1.5 (QMSum bursts, measured longest / mean 1.46) to 2.6 (NarrativeQA, 2.61) later.
  2. On the default attention path the number of reads of the shared part is not smooth in the number of sharers: about 1 for 1-4 sharers, about 1.4 for 5, 6 and 8, about 2.6 for 9-12, and about 5-7 (no saving at all) at exactly 7 active sharers (11 segments from 9 documents). There is no single crossover on that path.
  3. Prefill pulls the other way: select reads `m x B` tokens at once, share reads the document once, so in latency per question sharing wins earlier than in wall time.
* **Size of the effect at D/B = 4 (our documents): small.** Model at equal thinking lengths, both tasks: total wall time select 2265 s, share-dense 2213 s, share-rows 2342 s (within 4%); mean latency share-dense 10-28% lower than select from 5 askers up. The best case on a 12-slot server is a full server of 12 askers of one document: step 52 ms against 67 ms (-22%).
* **What is solid and ours:** the step law with a unique-cell term predicts the wall time of every document of the test without any constant fitted to it: dense path 41 documents, total within 0.2%, mean absolute error per document 1.3%; own copies 9 documents, 1.5% and 3.1%; default path with the measured read table, fitted on one task and tested on the other, 0.4-2.2% and 1.8-2.0%.
* Probabilities: (a) accepted as a new method or decision rule **about 4%** (2-7%); (b) accepted as a measured result inside a benchmark paper **about 55%** (45-65%), conditional on the reproduction on current llama.cpp listed in section 4.

## 1. Prior work on the decision (not on sharing)

Levels: "read" = relevant sections of the full text read by a sub-agent; "skim" = keyword hits only; "abstract". Sharing itself (Hydragen, RelayAttention, PAT, Read Once Answer Many, llama.cpp PRs) is covered in `scratch/explore/r4-forkprior/findings.md`.

| Source | Level | What is decided or compared | Signal | Decode time under concurrency in the cost? | Shared part read once per step? | What it takes from the candidate |
|---|---|---|---|---|---|---|
| **Cache-Aware Prompt Compression**, 2607.15516 | read (sections 1, 4, 7) | cache the full document, or query-aware compression per query (uncacheable), or cached query-agnostic compression | API prices, compression ratio r, number of queries N, measured cache hit rate | no (dollars, sequential calls) | no (provider cache) | **The shape of the rule**: crossover between "cacheable full document" and "private per-query subset" in N and r (N = 5.6-12.2 for r = 2-8) |
| **Inject or Navigate?**, 2607.05764 | read (sections 7, 10) | cached full-corpus injection or retrieval | corpus size against retrieval payload, cache price ratio, repeated questions | no (dollars) | no | **Closed form**: "inject is cheaper per query exactly when C < R p_in/p_r = 10 R"; break-even "after about seven repeated questions". Ours is the same inequality with 1/m in place of p_r/p_in |
| **RelayAttention**, 2402.14808 | read (3.4, limitations, impact) | nothing at run time; per-step memory-access count | batch b, shared length s, private length c | yes | yes | **The cost law**: without sharing `b(s+c)d`, with `sd + bcd`. `m* = s / k` is one line from it. "the shared prefix is much cheaper than request-specific contexts" |
| **SubGCache**, 2505.10951 | read (3.3, 3.4, 4.3) | which batched queries share one merged retrieved context | clustering of retrieved subgraphs, cluster count set by hand | no (TTFT) | no | **The union option**: "taking the union of all nodes and edges from the subgraphs retrieved by the queries within a specific cluster"; trade-off reuse against prompt length. Graph RAG, prefill only |
| RAGO, 2503.14649 | read (2, 3.3, 5.2) | RAG serving schedule; "RAG vs. long-context LLMs" | analytical cost model with decode batch 1-1024 | yes (TPOT, QPS per chip) | no, every request owns its KV | "RAG vs long context under batched decode" with the opposite fixed answer (RAG wins by 10^3) because nothing is shared |
| METIS, 2412.10543 | read | per query: number of chunks and synthesis method, with batching | LLM query profile, then **free GPU memory of the current batch** | end-to-end delay under Poisson arrivals, no decode law | no ("We do not measure the KV Cache reuse") | "context amount chosen from a live load signal"; never a shared full document |
| Read Once, Answer Many, 2611.15130 | read | streams per request P, offline on a calibration seed | measured wall time, U-shaped in P | yes | yes | decode cost law in the number of sharers, and a measured sign flip (5-7% slower than stock at 64 questions on a small-KV model). No retrieval baseline; offline |
| PAT, 2511.22333 | read (3, 5.1, 9) | per decode batch: how to pack queries and shared blocks | memory-read profit model ("preferred when 4 s_j > l_u") | yes | yes | a run-time read-count model decides how sharing is executed, not which context is sent |
| Hydragen, 2402.05099 | read | nothing at run time | - | yes | yes | "can influence algorithmic decisions on how to use LLMs"; prefix 1K to 16K under 15% loss at large batch. No rule |
| Tri-Metric Router, 2609.17564 | read (abstract, 3, limitations) | raw context, neural compression or BM25 selection | document length against a calibrated latency crossover, VRAM headroom | no ("All experiments assume B = 1") | no | a hardware-calibrated latency crossover between full context and selection, single stream, in document length |
| Memory vs long context, 2603.04814 | read (abstract, 3.5.2, 4.4) | cached long context or retrieval memory | turns, context length, prices | no | no | break-even count (about ten turns at 100k tokens), dollars, one user |
| CAG "Don't Do RAG", 2412.15605; CAG + adaptive compression, 2505.08261 | read; skim | preload everything as KV against RAG; hybrid by knowledge gap | none; content | no (single stream) | no | "incurred only once, regardless of the number of subsequent queries"; hybrid named as future work. No number of queries, no concurrency |
| Self-Route 2407.16833; Pre-Route 2605.10235; EDAR 2609.35831 | read; skim; skim | per query RAG or long context | model self-assessment; metadata; entropy | no (tokens, dollars) | no cache | "a RAG / long-context router exists"; signal is the query |
| LongRAG 2406.15319; 2501.01880; 2310.03025; LaRA 2502.09977; OP-RAG 2409.01666; Token Tax 2606.20898 | read or skim | accuracy (and tokens or dollars) of RAG against long context | static | no | no | accuracy only |
| RAGCache 2404.12457 | read | which document KV to keep, request order | frequency x cost / size; cached length / computed length | no (TTFT; outputs of 1-6 tokens) | no | prefill only; no full-context arm |
| TurboRAG 2410.07590; Cache-Craft 2502.15734; CacheBlend 2405.16444; KVCOMM 2510.12872 | read | chunk-KV precompute and reuse | static; chunk reuse statistics; storage speed; anchor similarity | no (TTFT, prefill) | no | prefill only. Cache-Craft states the opposite premise: "for RAG-systems prefill phase typically dominates" |
| ContextPilot 2511.03475; KaleidoKV 2611.19253; 2609.13692; CacheWeaver 2606.19667 | skim / abstract | order of retrieved chunks across a batch so that prefixes match | prefix trie | no ("ordering affects prefill rather than decode") | no | retrieval-aware batching; each request keeps its own evidence set, no union, no full document |
| Closed-Book Thinking, 2612.28085 | read | hide the document after note taking, inside one stream | learned | modelled, single request | no | third alternative; App. C: "When cached document KV is reused across questions, document prefill is amortized and decoding dominates the remaining cost." |
| Engine gates: vLLM cascade attention (removed in v0.32), TensorRT-LLM docs, vLLM RFC #76280 | source (r4) / fetch summary | use the shared-prefix kernel for a group or not | group size and prefix length | yes | yes | a gate in sharers x prefix length; gates the kernel, not the context |
| KVzip 2505.23416 | abstract | - | - | single request | no | a fourth option a reviewer will raise: a shared, shorter, query-agnostic context |

Not found, after the searches listed in the two reports: any work whose decision variable is the number of concurrent askers of one document; any crossover between retrieval and a shared full context measured on decode time; any text-chunk union shared under read-once decode; any 2026 work that picks between full-context caching and retrieval by load. Not searched: Google Scholar forward citations of Hydragen / Read Once / RAGO, OpenReview, ACL Anthology.

**What is left, exactly.** (1) The discount is physical and comes from concurrency at decode time (about 1/m), not from a price card. (2) The measurement on a real slot engine with a thinking model. (3) Three measured deviations from the arithmetic (verdict above). (4) The comparison of a text-chunk union against both. The rule itself (`share iff m > D/B`) is a corollary that a reviewer will write down in one line and attribute to RelayAttention plus 2607.15516.

## 2. Cost model with a unique-cell term

### 2.1 Reads of the shared part per step

Step law (r4): `step_ms = a + b K + c x (cells read, thousands)`, a = 36.1, b = 0.37, c = 0.611, K = generating slots. With m slots sharing S thousand cells and private tails t_i:

`step = a + b K + c [ r_p(m) S + sum_i t_i + (cells of unrelated slots) ]`

`r_p(m)` = effective number of reads of the shared part, by attention path p.

From the smoke rows (one 11.5k document; `model.py` section 1):

| sharers | default path, identical prompts | default path, different questions | dense path, identical | dense path, different |
|---|---|---|---|---|
| 1 | 0.92-1.11 | 0.94-1.12 | 1.21-1.41 | 1.18-1.38 |
| 4 | 1.05-1.23 | 1.20-1.37 | 0.96-1.15 | 1.00-1.20 |
| 12 | 2.94-3.06 | 3.31-3.42 | 0.87-1.06 | 1.20-1.41 |

(range = constants fitted on the same session's own-copy rows, or the law's constants). Three slot counts could not tell the shape; I pre-registered `r = 1 + 0.018 (m-1)^2` for the default path and `r = 1` for the dense path.

From the test itself (post hoc; `score.py` section D): the gaps between consecutive finishes inside a burst give the step time with exactly k active sharers, for document lengths 2.6k-26k. 147 segments (default path) and 170 (dense) from 41 documents:

| active sharers k | default path: r(k) [95% over documents] | mean step, ms | dense path: r(k) | mean step, ms |
|---|---|---|---|---|
| 1 | 1.23 [1.17, 1.29] | 48.0 | 1.10 [1.01, 1.14] | 49.4 |
| 2 | 1.11 [1.07, 1.16] | 48.2 | 0.86 | 47.5 |
| 3 | 1.22 [1.20, 1.25] | 50.4 | 0.91 | 47.8 |
| 4 | 1.27 [1.19, 1.31] | 50.1 | 0.89 | 47.5 |
| 5 | 1.59 [1.47, 1.70] | 51.0 | 0.84 | 46.5 |
| 6 | 1.67 [1.57, 1.74] | 54.9 | 0.82 | 47.3 |
| **7** | **6.38 [5.75, 6.86]** | **88.3** | 0.83 | 46.1 |
| 8 | 1.59 [1.53, 1.66] | 51.6 | 0.82 | 47.2 |
| 9 | (one segment: 3.11) | 72 | 0.91 | 50.9 |
| 10 | 3.10 [3.05, 3.15] | 74.1 | 0.91 | 51.5 |
| 11 | 3.03 [2.95, 3.14] | 62.7 | 0.83 | 48.1 |
| 12 | 3.15 [3.10, 3.19] | 65.5 | 0.91 | 49.3 |

* r is computed with the law's constants. One stream alone on a 13k document is about 4% slower than the law (r(1) = 1.23 and 1.10; a fit of the k = 1 segments gives c = 0.70 instead of 0.611), so relative to one sharer the default path reads about 1.0 (2-4 sharers), 1.3-1.4 (5, 6, 8), 2.5-2.6 (9-12).
* **Dense path: one read at every k from 1 to 12** (0.82-1.10). It also scans the tails of slots that already finished: the model with them has 2.1% step error, without them 3.5%.
* **Default path: a step function, and no saving at k = 7.** Every one of the 11 segments with exactly 7 active sharers (9 documents, both tasks, m from 7 to 11) has r between 4.9 and 7.1; k = 6 and k = 8 in the same bursts have 1.5-1.8. The dense path shows nothing at 7. I did not find the cause in the dispatcher source (`ggml-cuda/fattn.cu`); treat it as measured, unexplained. A direct check takes 25 minutes (section 4, E0).
* The pre-registered curve underestimated the default path at 5-10 sharers and missed 7 entirely: model wall time 7% low. With the table fitted on QMSum the wall time of the NarrativeQA documents is within 2.2% (mean absolute error per document 2.0%), and the reverse 0.4% (1.8%).

### 2.2 Per-arm cost

Symbols, tokens in thousands: D document, B retrieved budget (3000 nominal; about 3.2k real tokens at the 4.1 characters per token measured here), U(m) union, q question tail (0.045), G_i generated tokens of asker i, m askers, n unrelated busy slots with context C_o. Prefill: one stream p_1 = 0.38-0.41 s per 1000 tokens (primer, measured 0.39-0.41 in the test); k streams at once `p(k, P) = 0.289 + 0.0073 k + 0.00182 k P` (fit on 16 rows, 4.4% error; 12 x 3k: 0.44, 12 x 11.5k: 0.63). E = 1.56 s to embed the chunks of one document.

| arm | read before the first token (seconds) | document part of every step (thousand cells) |
|---|---|---|
| separate | `m D p(m, D)` | `m D` |
| select | `E + m B p(m, B)` | `m B` |
| share | `D p_1` (once per residency) | `r_p(m) D` |
| union | `E + U p_1` (again whenever the set of askers changes) | `r_p(m) U(m)` |

Every arm adds `a + b (m + n) + c [ n C_o + sum over active askers of (q + tokens generated so far) ]` per step.

* Burst wall time per document: `read + sum over steps of step(k_t)`, k_t = askers still generating. Server seconds per question = that divided by m; with n unrelated slots the asker's share of a step is 1 / (m + n).
* Latency of asker i: read + the first G_i steps.
* Union size: independent selections give `U = D (1 - (1 - B/D)^m)`; a BM25 proxy on the two tasks gives 0.41-0.45 D at m = 2, 0.59-0.61 at 4, 0.70 at 6, 0.74-0.76 at 8 (`docs.py`). So where sharing pays (m >= 4) the union is already 60-85% of the document, and it must be re-read when an asker joins. On the dense path it saves at most 4-8% of the step. The three-way policy reduces to two options.

### 2.3 Crossover in closed form

Step level, all m askers active (a server whose slots are refilled, or staggered arrivals in steady state):

`share cheaper per step  <=>  r_p(m) D < m B`

* Dense path: `m* = D / B` (3.8 for 11.5k against 3k). Unrelated busy slots do not move it; they dilute the gain, because `c (m B - D)` is divided by a longer step.
* Default path, measured table: no single m*. For D/B = 4 share is cheaper only at m = 6, 8, 11, 12 and much dearer at 7; for D/B = 6 only at m = 8; for D/B <= 3 from m = 3 on except 7 (`out_after.txt`).

Lone burst on an idle server, dense path, thinking lengths with mean G and longest G_max = s G in the burst:

`W_select - W_share = E + [ m B p_m - D p_1 ] + c [ B m G - D G_max ]`

`m* = ( D (p_1 + c G s) - E ) / ( B (p_m + c G) )`,  with c G in seconds per 1000 tokens (0.41 for G = 670)

* s = 1 (equal lengths or refilled slots), E counted: m* = 2.9 for 11.5k / 3k / 670 tokens; with chunks embedded in advance 3.5.
* Prefill moves it down (select reads m B at 0.44 against one read of D at 0.38: about -0.5 asker at m near 4); the embedding call moves it down by `E / (B (p_m + c G))` = 0.6 asker at G = 670, 0.9 at G = 300, 0.4 at G = 1500.
* The straggler factor moves it up: E[s] in a burst of m drawn from recorded lengths is 1.3 (m = 2), 1.9 (4), 2.8 (8), 3.4-3.5 (12) for multi-hop QA and NarrativeQA, and 1.15, 1.3, 1.6, 1.8 for QMSum (narrow lengths). In the recorded bursts of the test: mean 2.61 (NarrativeQA), 1.46 (QMSum). With s = 2.5: m* = 5.7 for the same case.

Askers arriving one after another (document stays cached and shared; a newcomer on select reads B new tokens while the others generate; on share it reads only the question):

`share has lower latency  <=>  G c ( m B - r D ) + B p_load > 0  <=>  m > r D / B - p_load / (c G)`

* p_load = 0.4-0.8 s per 1000 tokens (one prefill stream interleaved with decoding). The shift is about -1 asker at G = 670, -2 at G = 300, -0.4 at G = 1500. First token: 0.1 s on share against 1.2-2.6 s on select.
* Online form. Once one asker holds the full document, attaching another costs no extra document reads on the dense path, against B for a private selection; the only real decision is for the first asker, who pays `c (D - B)` per step extra (5 ms of 39, +13%, for 11.5k) if nobody joins. Serve the document shared when the expected number of concurrently active askers of that document, `arrival rate x mean latency`, is at least D/B.
* Cost of holding: on the dense path the pool is scanned whether or not its owners generate, so a cached but idle shared document adds `c D` (7 ms for 11.5k) to every step of every unrelated request, and cold prefill of unrelated slots is slower (145 s against 82 s for 12 x 11.5k in the smoke rows). The dense path suits a server that serves only such traffic.

Numbers from the model with the measured read table and the measured thinking lengths (`out_after.txt`), share / select:

| lone burst, D/B = 4 | m = 2 | 4 | 6 | 8 | 12 |
|---|---|---|---|---|---|
| wall, NarrativeQA lengths (mean 702, 2% at the 4096 limit), dense / default | 1.17 / 1.18 | 1.10 / 1.11 | 1.07 / 1.07 | 1.03 / 1.04 | 0.98 / 1.00 |
| wall, QMSum lengths (mean 458, narrow), dense / default | 1.17 / 1.17 | 1.03 / 1.05 | 0.95 / 0.98 | 0.88 / 0.93 | 0.77 / 0.86 |
| latency, NarrativeQA, dense / default | 1.17 / 1.17 | 1.04 / 1.05 | 0.94 / 0.97 | 0.85 / 0.91 | 0.71 / 0.80 |
| latency, QMSum, dense / default | 1.16 / 1.17 | 0.99 / 1.01 | 0.86 / 0.91 | 0.76 / 0.84 | 0.60 / 0.73 |

At D/B = 2 sharing wins from 2-3 askers (wall 0.67-0.89 at 12). At D/B = 6 the dense path wins in wall time only from 8 askers and only with QMSum's narrow lengths (0.87 at 12), never with NarrativeQA's; the default path never. Steady state, D = 12.8k, B = 3.2k: step select / default / dense = 46 / 47 / 47 ms at m = 4, 57 / 51 / 50 at 8, 67 / 64 / 52 at 12.

## 3. Predictions against results

`predictions.md` was written first (sha256 `535a7f22...`). Scored honestly:

| prediction | predicted | measured | verdict |
|---|---|---|---|
| Thinking length, NarrativeQA | mean 445 (300-650) | 762 / 614 / 730 (default, dense, separate) | **wrong** (two of three outside) |
| Thinking length, QMSum | mean 625 (450-900) | 452 / 464 | inside the range by 2 tokens, direction **wrong** |
| Real tokens per document | NarrativeQA 13.9k, QMSum 14.0k | 13.8k, 12.4k | right, and 12% high |
| Total wall, fork-rows | NarrativeQA 669 s, QMSum 2518 s | 1112 s, 1260 s | **wrong** (1.66x, 0.50x), because of the rows above |
| Total wall, fork-dense | 674 s, 2564 s | 798 s, 1311 s | **wrong** (1.18x, 0.51x) |
| Total wall, separate, NarrativeQA | 1569 s | 2105 s | **wrong** (1.34x) |
| fork-rows / separate, NarrativeQA | 0.43 (0.33-0.67) | 0.53 | inside the range |
| fork-dense / fork-rows | 1.01 and 1.02 (0.92-1.08) | NarrativeQA 0.72, QMSum 1.04 | **wrong** on NarrativeQA, right on QMSum |
| Dense wins only in mean latency, by under 10% | | latency dense / default 0.76 (NarrativeQA), 0.88 (QMSum) on questions under 1500 tokens | direction right, size **wrong** (12-24%) |
| Primer about 0.38 ms per token, means 4-7 s | 5.3 s, 5.4 s | 5.4-5.7 s, 4.8-5.0 s (0.39-0.41 ms per token) | right |
| Tokens computed per question in fork arms | 30-70 | 45-47 | right |
| Share against separate: F1 difference at most 2 points, interval includes 0 | | NarrativeQA: default +1.5 [-1.7, +5.0], dense +3.0 [+0.7, +5.9] | **wrong** for dense |
| Share beats select from m = 5-6 in wall time; union within 10% of share; accuracy of select | | arms not run yet | open |

What the misses mean:

* The absolute predictions failed on my guess of thinking lengths, not on the cost model. Given the tokens each arm really generated, the model (no constant fitted to this test) gives measured / model = 1.002 for fork-dense (41 documents, mean absolute error per document 1.3%), 1.015 for separate (9 documents, 3.1%), 1.071 for fork-rows with the pre-registered read curve (6.2%) and 1.00-1.02 with the measured table across tasks (1.8-2.0%).
* Wall time per document is dominated by runaway thinking. Seven of the 619 recorded answers hit the 4096-token limit; one such answer adds about 180 s to its document. The gap "dense 798 s against default 1112 s" on NarrativeQA is mostly three runaways against one. On documents with no answer over 1500 tokens in either arm: dense / default = 0.90 (NarrativeQA, 4 documents) and 1.05 (QMSum, 30 documents). **Do not compare arms by raw total wall time; compare by the model at equal lengths, by documents without runaways, or with a thinking cap.**
* My claim "dense does not beat default in a lone burst" was half wrong: it holds for wall time on QMSum (1.04-1.05) but in latency the dense path is 12-24% better, more than I predicted, because of the default path's steps at 5, 7 and 9 sharers that I did not know.
* F1 by arm (bootstrap over documents):

| task | arm | questions / documents | F1 [95%] |
|---|---|---|---|
| NarrativeQA | separate | 85 / 9 | 0.230 [0.155, 0.304] |
| NarrativeQA | fork-rows | 85 / 9 | 0.245 [0.161, 0.324] |
| NarrativeQA | fork-dense | 85 / 9 | 0.260 [0.178, 0.337] |
| QMSum | fork-rows | 182 / 32 | 0.240 [0.226, 0.255] |
| QMSum | fork-dense | 182 / 32 | 0.236 [0.222, 0.249] |

  Paired: dense - default NarrativeQA +1.5 [-0.2, +3.4], QMSum -0.4 [-1.2, +0.2], both +0.2 [-0.6, +1.0]; dense - separate NarrativeQA +3.0 [+0.7, +5.9]. All three arms send the same prompts with the same sampling settings, so these are three samples of one arm: the spread (0.230 / 0.245 / 0.260) is the run-to-run noise on 85 questions from 9 documents. **NarrativeQA after the loader's 100k-character cut has only 9 documents and cannot establish parity at 3 points**; an interval over documents from one run per arm understates the noise.
* Accuracy parity between share and select on these two tasks: **not established, the select arm had not started.** QMSum is scored with word-overlap F1 against 70-word summaries (0.16-0.32 per document), an insensitive metric; a parity found there will be weak evidence.

Wall time per document by number of questions, measured (s):

| task | questions | documents | fork-rows | fork-dense | separate |
|---|---|---|---|---|---|
| NarrativeQA | 5 | 1 | 224 | 224 | 257 |
| NarrativeQA | 7-8 | 2 | 52 | 44 | 98 |
| NarrativeQA | 9-12 | 6 | 131 | 81 | 275 |
| QMSum | 1-3 | 2 | 24 | 27 | |
| QMSum | 4 | 7 | 31 | 31 | |
| QMSum | 5-6 | 15 | 43 | 48 | |
| QMSum | 7-8 | 6 | 44 | 42 | |
| QMSum | 9-12 | 2 | 44 | 33 | |

Model at equal lengths for the same documents (select assumed at 3.2k real tokens, embedded once; `score.py` section H), wall and latency relative to select:

| questions | documents | D / B | wall: default | wall: dense | wall: separate | latency: default | latency: dense |
|---|---|---|---|---|---|---|---|
| 1-3 | 2 | 2.9 | 1.08 | 1.08 | 1.46 | 1.12 | 1.11 |
| 4 | 7 | 4.6 | 1.08 | 1.06 | 2.15 | 1.07 | 1.04 |
| 5-6 | 16 | 3.8 | 1.05 | 1.03 | 1.78 | 0.95 | 0.90 |
| 7 | 4 | 3.3 | 1.10 | 0.85 | 1.92 | 1.10 | 0.76 |
| 8 | 4 | 3.5 | 0.88 | 0.84 | 2.04 | 0.79 | 0.72 |
| 9-12 | 8 | 4.5 | 1.02 | 0.96 | 2.36 | 0.88 | 0.74 |

So my pre-registered "share ahead from 5-6 questions by 10-22% in wall time" is, by the validated model, too optimistic for wall time (dense ahead only from 7, by 4-16%; default path only at 8) and about right for latency on the dense path. The measured select arm decides.

Two things about the running select and union arms that the main session should know:

* The tool embeds all chunks of the document once per question (m parallel calls in `retrieve`). A gateway would embed once per document (1.56 s). `score.py` section J estimates the overhead from the rows and prints the ratios both ways.
* `separate` and `select` run on the stock server with the host prompt cache on, the fork arms with `--cache-ram 0`. The model needs no term for it (separate is within 1.5%), so the bias is small.

## 4. The minimum experiment that would make the rule defensible

Tool changes needed in `cmd/research/fork`: `-m N` (use N questions per document, sampled with a fixed seed), `-fixed-tokens G` (`n_predict` = G with `ignore_eos`, so that thinking length is controlled), `-doc-tokens T` (truncate the document), `-rate L` (Poisson arrivals of the questions of one document instead of a burst), `-background K` (K unrelated slots kept busy with 3k-token prompts), `-max-think` (cap), and embedding of the chunks once per document.

| # | question | arms and grid | GPU time |
|---|---|---|---|
| E0 | Is the "7 sharers" hole real, and where are the steps? | `python3 -I scratch/explore/fork/fork_smoke.py http://localhost:8101 patched-rows 2,3,5,6,7,8,9,10 1.0` on the patched default-path server; prediction: fork step about 85 ms at k = 7 against 51-52 ms at 6 and 8, about 72 ms at 9-10 | 25 min |
| E1 | Read counts on a current engine | rebuild llama.cpp at current master (PR #32358 shares prefixes without the patch). Sweep sharers 1-12 x document 4k, 8k, 12k, 20k, default path, and dense path if it still exists. Fixed 350 tokens | 1.5 h + build |
| E2 | The crossover under control | `-fixed-tokens 700`, one long document cut to 6.4k, 12.8k, 19.2k, 25.6k (D/B = 2, 4, 6, 8), m = 1, 2, 3, 4, 5, 6, 7, 8, 10, 12; arms select (embedded once), share-default, share-dense, union. Also 300 and 1500 tokens at 12.8k. Three repeats at m = 4, 8, 12 | 3.5 h |
| E3 | Arrivals one after another, with and without other traffic | Poisson arrivals on one cached document, natural thinking with a 1500-token cap, mean concurrent askers 2, 4, 8; background 0 and 6 slots; arms select, share-default, share-dense; 150 questions per cell. Check the simulator on 6 of the 18 cells first; run the rest only if it is off by more than 5% | 1.5-3.5 h |
| E4 | Accuracy parity of select and full document | QMSum (32 documents) and NarrativeQA with the loader limit raised so that all 20 documents load (share arms hold one copy; skip `separate`), full document against select-b3000 and select-b4500, **two seeds each**, thinking cap 1500. Add a metric that can see a difference on QMSum (ROUGE-L is in `pkg/metrics`) | 3.5 h |
| E5 | Does it carry to another model | step sweep of E1 (12k only) on Qwen3-8B Q4_K_M and Qwen3-1.7B Q8_0; thinking off on 8B at D/B = 4 (prefill-dominated: crossover should drop to about 3) | 1 h |

Total about 11-13 GPU hours; E0 + E1 + E2 (5.5 h) are the core, E4 is needed for any "equal accuracy" wording.

Pre-registered success criteria:

1. Dense path: measured step within 5% of `a + bK + c (D + tails)` for every m <= 12 and every D (E1/E2).
2. E2: for each D/B the smallest m at which share-dense beats select in wall time is within 1 of the model's (about 2, 3-4, 5-6, 7-8); a policy that picks by the model is within 3% of the better arm in every cell and at least 10% better than the worse arm in half of them.
3. E3: at mean concurrency >= D/B + 2 share-dense has at least 10% lower mean latency than select; at <= D/B - 2 select is equal or better.
4. E4: full - select within 3 F1 points pooled over tasks (upper end of the 95% interval over documents, both seeds pooled).
5. E1: on current master without any patch or debug variable, sharing beats select by at least 10% in latency somewhere in m <= 12 at D/B = 4.

Kill criteria:

* K1: best policy against "always select" gains under 10% in wall time and under 15% in latency everywhere in m <= 12, D/B between 3 and 6. Present state by the model: wall 4-16% from 7 askers, latency 10-28% from 5: borderline.
* K2: on current master the default path gives no cell with a 10% gain and the dense path is gone or still a debug variable: then it is a measurement about one build, not a rule.
* K3: select loses more than 3 points on NarrativeQA or QMSum: the two arms are not at equal accuracy and the "decision" becomes a cost-accuracy trade (still reportable, but a different claim).
* K4: the k = 7 hole disappears on master and the default-path table becomes smooth: fine for the rule, but then finding 2 of the verdict is a bug report, not a result.

## 5. Verdict

**(a) New method or decision rule: about 4% (2-7%).** The sharing mechanism is published several times and merged upstream; the inequality is published in dollars (2607.05764, 2607.15516) and follows in one line from RelayAttention's count; the union is SubGCache; the gain at realistic D/B is 0-16% in wall time; the path on which the rule is clean needs an undocumented debug variable that reverts a deliberate engine change.

**(b) Measured result inside a benchmark paper: about 55% (45-65%).** What carries it: the unique-cell step law that predicts 41 real bursts to 1.3% per document; the read table of the default path with its steps and the hole at 7; the straggler correction that moves the crossover by 1.5-2.6x; the statement that the two published techniques are substitutes that tie near D/B = 4. Without E1 (current master) it drops to about 35%.

Strongest reviewer attacks, and whether our data answer them:

| attack | answer in our data |
|---|---|
| "`m* = D/B` is arithmetic from RelayAttention Eq. 8-10; same inequality as the prompt-caching papers" | True for the rule. We show where the arithmetic is wrong (stragglers, step-shaped reads, prefill), which is a measurement, and it weakens the rule |
| "The gain is small" | True at D/B = 4: within 4% in total wall time. Up to -33% wall and -49% latency only for short documents (D/B = 2) with 12 askers and narrow thinking lengths, where retrieval is hardly needed |
| "Your good path is a debug variable; the default path is irregular; the build is five weeks old" | Not answered. Needs E1 |
| "One machine, one model, 12 slots, 41 documents, one run per arm, runaway answers dominate wall time" | Partly: the model at equal lengths removes the runaways; one machine and one model stay |
| "Select is not at equal accuracy on these tasks" | Open: the arm had not run. NarrativeQA (9 documents) cannot show parity; QMSum's metric is insensitive |
| "Who has 6 or more people asking about one document at the same moment on a 12-slot box?" | Not answered; offline batches are Read Once, Answer Many's case, and there the gateway rule is not needed |
| "A union, a query-agnostic compressed context (KVzip) or notes (Closed-Book) are further options" | Union: at most 4-8% of the step where sharing pays (model; arm not run). The other two: not compared |
| "Sharing changes numerics; vLLM removed its read-once path over that" | Dense - default F1 +0.2 [-0.6, +1.0] on 267 questions; no sign of a problem, weak test |

What would kill it: any of K1-K3 above; a paper with a concurrency-dependent crossover (not found in about 85 searches, forward citations not checked); upstream making read-once the default for shared prefixes, after which "share" is simply what the engine does and the remaining question "when is retrieval still worth it" has the one-line answer.

Recommendation: do not present "share or select" as the method. Keep it as one measured section: the unique-cell law validated on real bursts, the two read levels with the default path's steps, and the corrected crossover. Run E0 first (25 minutes, it decides whether the hole at 7 is real), then E1.

## Files

* `findings.md` (this file); `predictions.md`, `predictions.json`, `predictions.sha256`, `predict.py`, `out_predict.txt` (pre-registration).
* `model.py` + `out_model.txt`: read counts from the smoke rows, prefill fit, per-arm cost, closed forms, burst and steady-state tables.
* `score.py` + `out_score.txt`: accuracy with bootstrap over documents, wall time against predictions, model given real lengths, r(k) by active sharers, equal-length comparison, select / union scoring (section J runs when the arms exist). `after.py` + `out_after.txt`: model with the measured table and lengths. `docs.py` + `out_docs.txt`: document and union statistics (BM25 proxy). `equal_lengths.json`: per-document output of section H.
* `lit-a/result.md`, `lit-b/result.md`: literature reports with quotes and query lists; PDFs in `papers/` (git-ignored).

## Limits

* Select and union: no measured row. All share-against-select numbers are model output; the model is validated for share and for own copies in this test, not yet for 3k-token private contexts (the step law itself was fitted on such contexts earlier).
* r(k) from finish gaps assumes all askers start generating together; true in the fork arms (first-token spread 0.1-0.3 s). k = 9 has one segment.
* The hole at 7 sharers is unexplained.
* Literature levels are as the sub-agents reported; blog posts and the patent mentioned in `lit-a` are snippet level and not cited here.
