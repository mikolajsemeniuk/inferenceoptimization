# Serving-systems lens: candidates, prior art, kill-tests (2026-12-22)

Folder: `scratch/explore/ideas-systems/`. CPU only, Python 3 standard library (`python3 -I <script>`). No GPU, no docker, nothing written outside this folder.

## Verdict in four lines

1. The two ideas that looked most natural from this lens are dead: load-adaptive early exit is published (LASER, arXiv 2606.31580; theory in 2601.10274) and loses to a fixed cheap arm in our own simulation; probes in idle slots are what Dynasor-CoT already does, and buy 1-2% once probes are 20 tokens long.
2. One idea has both a large predicted effect and room in the literature: **the prompt re-read tax** (prompt compression pays in decode speed for a thinking model on a batched, memory-bound server; prefix caching cannot remove it). Its speed side is backed by a recorded GPU test on thinking context, but not yet on long prompts, and its accuracy side is unmeasured.
3. Two more survive only as narrow or low-novelty items: a cost-profile cache (near misses predict thinking length) and a configuration law (useful slot count, decay of the quantization gain).
4. Nothing here is a clear win. If one thing is run on the GPU, run the 10-minute smoke test of item 2.

## Caveats that apply to everything below

* **Prior-art search was weaker than the brief asks.** The session's web-search quota was already used up; all keyword searches of my three search sub-agents were refused. Replacement: 71 keyword queries against the public arXiv API (`arxiv.py`, queries in `queries_*.txt`, results in `prior_*.out`), plus direct reads of known papers by the sub-agents (marked "body" / "abstract" below). Not covered: non-arXiv venues, Google Scholar, GitHub issues. Every "not found" below means "not found on arXiv with these queries".
* **Cost law.** All GPU-second and latency numbers use the hard-coded law `step = 35.8 ms + 0.87 ms x active streams + 1.14 ms per 1000 context tokens held by active slots` (`common.py`). Kill-tests 1 and 2 first ran reading `cross/stepmodel.json`; I re-ran both with the hard-coded constants and the outputs differ only in the last printed digit, so they were not affected by the temporary wrong fit. Nothing is imported from `cross/`.
* The law was fitted on 1-16 slots. Every number for more than 16 slots is an extrapolation (9-21% off at 40 slots).
* All simulations use one recorded thinking run per request (seed 1, cap 8192) and its forced-answer probes at 250/500/1000/2000/4000 tokens. GSM-Symbolic: 600 requests, 100 templates. MMLU-Pro: 480 requests, 120 questions. CIs are bootstrap over templates / questions.

## Candidates (10) and what happened to each

| # | candidate (composition + own element) | status | closest prior work |
|---|---|---|---|
| C1 | load-priced thinking: exit rule / thinking cap set by queue length or marginal GPU price | **taken + failed kill-test 1** | LASER 2606.31580; 2601.10274; ATEST 2610.25519 |
| C2 | probes in idle slots, probe density by load | **taken + failed kill-test 1** | Dynasor-CoT 2412.20993 (code: parallel prefix-cached probes, `max_tokens=20`, interval 64); SpecExit 2509.24248; Cadence 2612.04294 |
| C3 | deferred thinking: serve a short-thinking answer under load, finish the thought in idle slots, upgrade the cache entry | mechanism not found; small ceiling in our data; not tested | Sleep-time Compute 2504.13171; ConServe 2410.01228; Krites 2602.13165 |
| C4 | speculative decoding loses on deep thinking traffic under load (draft KV is 78% of target KV) | crowded; not testable offline | MagicDec 2408.11049; SPIRe 2504.06419; 2601.11580 (same model pair); ASPIRE 2609.17943; Cadence 2612.04294 |
| C5 | optimal compaction period for thinking, W* = sqrt(2 s (a/k + b) / c) | mechanism taken; formula not found; W* (650-3000 tokens) is below every chunk size shown to keep accuracy; our own window test lost 10 points | InftyThink 2503.06692; Delethink 2510.06557; Accordion 2602.03249 |
| C6 | configuration law: useful slots k_half = a / (b + c x depth), quantization gain decays with slots x depth, early exit raises the useful slot count | **kill-test 3: visible in recorded data; low novelty** | Tokenomics 1, 2612.19087; LIMINAL 2507.14397; Mind the Memory Gap 2503.08311; EdgeReasoning 2511.01866; Kinetics 2506.05333 |
| C7 | prompt re-read tax: compression x thinking x slots x prefix cache | **kill-test 4: large predicted effect; partly open in literature** | Prompt Compression in the Wild 2604.02985 (says the opposite at batch 1); Kinetics 2506.05333 (term in formula); Fast to Start, Slow to Finish 2611.41720 |
| C8 | cost-profile cache: a near miss cannot give the answer but predicts how long to think | **kill-test 2: predictor visible; gain small and only near saturation** | Magnus 2406.04785; PARS 2510.03243; TRAIL 2410.01035; Predictive Scheduling 2602.01237; 2506.08390 |
| C9 | depth-weighted GPU-second accounting of efficient-reasoning methods, "re-rooting" the write-up | taken in substance | Kinetics 2506.05333; Tokenomics 1, 2612.19087 |
| C10 | T=0 twin disagreement as a routing signal in idle slots | dead by BRIEF (no-think probe routing loses 1-4 points) | - |

## Ranked survivors

### 1. Prompt re-read tax (C7)

**Statement.** On a batched, memory-bound server every generated token re-reads the whole prompt KV of every busy slot, so for a thinking model with a long prompt most GPU time is spent re-reading the prompt; prefix caching removes the prefill but not this, prompt compression removes both.

**Own element.** The characterised quantity (share of GPU time that is prompt re-read, as a function of slots and thinking length) and the rule for the compression ratio that follows from it; the two techniques are complements, not substitutes.

**Kill-test 4** (`kt4_longprompt.py`, `kt4.out`). LongBench, mean full prompt 12 723 tokens, recorded F1 (no thinking, n=50 per task), GPU-seconds from the law:

| arm | mean F1 (3 tasks) | prompt tokens | GPU-s, 1000 generated tokens, 12 slots, prefix cache warm | same, 3000 tokens |
|---|---|---|---|---|
| full prompt | 0.431 | 12 723 | 18.9 | 60.2 |
| embedding 0.50 | 0.470 | 6 425 | 11.7 | 38.7 |
| embedding 0.25 | 0.464 | 3 281 | 8.2 | 27.9 |
| embedding 0.10 | 0.454 | 1 370 | 6.0 | 21.4 |
| LLM extract 0.03 | 0.494 | 152 | 4.6 | 17.2 |

* Share of a thinking request's GPU time that is prompt re-read (12 slots, warm prefix cache): 78% at 300 generated tokens, 77% at 1000, 72% at 3000.
* Decode slowdown of the full prompt against a 0.25 prompt, per token: 1.27x at 1 slot, 1.81x at 4, 2.45x at 12, 2.62x at 16. Step time with 12 full prompts: 220 ms (4.5 tokens/s per stream).
* F1 differences between arms are not significant at n=50 (earlier report: embedding-0.25 +0.033 [-0.023, +0.092]).

**What is and is not confirmed.**
* Confirmed physically, for thinking context: the recorded `deep` GPU test (12 streams x 8.3k tokens) ran at 158 ms per step; the law says 160.
* **Not confirmed on long prompts.** In the recorded LongBench runs 226 of 237 usable requests overlap another slot's prompt processing, which dominates their per-token time (median 114-725 ms per token); only 11 clean requests remain. The recorded data cannot show the tax.
* Not measured: LongBench with thinking (whether compression lengthens or shortens thinking, and what it does to F1).

**Closest prior work.**
* Prompt Compression in the Wild, https://arxiv.org/abs/2604.02985 (sub-agent read the body; I read the abstract): batch 1, three GPU classes; body states that decode latency is not affected by compression. Leaves open: concurrency, memory-bound hardware, thinking, prefix cache.
* Kinetics, https://arxiv.org/abs/2506.05333 (body): cost formula has a prompt-KV-read term per generated token. Not tied to compression or serving.
* Tokenomics 1, https://arxiv.org/abs/2612.19087 (abstract): roofline with a KV-fetch term, critical batch size. No compression study.
* Fast to Start, Slow to Finish, https://arxiv.org/abs/2611.41720 (abstract): for reasoning models, first-token gains of KV reuse do not carry to completion time. About position-independent caching, not compression.
* EdgeReasoning, https://arxiv.org/abs/2511.01866 (body): one stream, decode time changes 3.1% from 1k to 4k input tokens. Counter-evidence at one slot; says nothing at 12.
* SCBench, https://arxiv.org/abs/2412.10319 (abstract): KV-centric benchmark of long-context methods, accuracy side.
* Cache-Aware Prompt Compression 2607.15516 (repo summary only): complements in API dollars, not decode speed.
* 11 arXiv queries on "prompt compression" x {KV cache, batch, throughput, thinking, reasoning, prefix caching, memory-bound}: no paper stating the decode-side consequence.

**Sweet-spot parameter.** Compression ratio r as a function of busy slots k and thinking length T. Curve available now: GPU-s versus r from the law (table above) with no-think F1. Missing: F1 and thinking length versus r with thinking on.

**GPU grid.**
* Smoke (10 minutes): 12 slots, `--kv-unified`, 12 thinking requests with the full prompt, then the same 12 with embedding-0.25; prefix cache warm; record tokens/s per stream. Prediction: about 4.5 against 11.
* Full: 3 LongBench tasks x n=50 x {full, embedding 0.50 / 0.25 / 0.10, LLM 0.10} x {no thinking, thinking cap 4096} x slots {1, 4, 12} x prefix cache {cold, warm}, per-token timings stored. Roughly 4-9 GPU-hours, depending on thinking length.

**Probability a full run confirms.** Speed side (at least 2x fewer GPU-seconds per thinking request at 12 slots for ratio 0.25): 85%. Whole claim including "no F1 loss with thinking" and a usable ratio rule: 55%. That a proper keyword search finds no paper making the same point: about 50%.

**Main risk.** A reviewer reads it as "Kinetics' prompt term plus LLMLingua, on a slow box"; the effect needs many slots and memory-bound hardware. Second risk: compression changes thinking length in the wrong direction.

### 2. Cost-profile cache (C8)

**Statement.** A semantic cache entry also stores how long the model thought; a request that the cache must reject for answer reuse (same template, other numbers) still inherits that length, which a scheduler can use.

**Own element.** Using rejected cache hits as a free, training-free predictor of thinking length.

**Kill-test 2** (`kt2_profile.py`, `kt2_ci.py`, `c8_profile.py`; GSM-Symbolic, the only data with near misses).

| neighbour used for the prediction | Spearman with this request's thinking tokens | AUC "this run > 2000 tokens" |
|---|---|---|
| same text, other seed | 0.84 | - |
| paraphrase (nearest neighbour) | 0.74 | 0.86 |
| near miss (nearest non-paraphrase, another run's length) | 0.65 [0.55, 0.74] | 0.83 [0.77, 0.89] |
| unrelated problem | -0.01 | 0.51 |

* MMLU-Pro has no near misses; the nearest unrelated question gives Spearman 0.37, AUC 0.69.
* Convergence point (first probe from which the answer is final) transfers worse: Spearman 0.38 across near misses, so the profile is not good enough to place probes.
* As a scheduler (open system, 12 slots, full thinking, 3000 requests, 10 seeds), mean latency of "shortest predicted remaining first" using the near-miss profile:

| load | against FIFO (median, min-max over seeds) | against least-attained-service (no prediction) | against oracle shortest-remaining |
|---|---|---|---|
| 0.85 | 0.93 (0.82-0.96) | 0.97 (0.89-0.98) | 1.03 |
| 0.95 | 0.76 (0.56-0.84) | 0.83 (0.58-0.92) | 1.09 |

  At load 0.5-0.7 all policies are equal (differences under 2%).

**Closest prior work.** Magnus https://arxiv.org/abs/2406.04785 (abstract; length from semantic features), PARS https://arxiv.org/abs/2510.03243 (abstract; trained ranker for reasoning models), TRAIL https://arxiv.org/abs/2410.01035, learning to rank https://arxiv.org/abs/2408.15792, Predictive Scheduling https://arxiv.org/abs/2602.01237 (abstract; trained predictor of reasoning length), reasoning-strength planning https://arxiv.org/abs/2506.08390 (abstract; token count predictable from activations by a linear probe), Agentic Plan Caching https://arxiv.org/abs/2506.14852 (near miss reuses a plan). The near-miss-of-a-cache angle was not found in 10 arXiv queries.

**Sweet-spot parameter.** Similarity threshold below which a neighbour's length is no longer predictive. Curve from recorded data: signal holds from 0.70 to 0.95 (Spearman 0.54-0.75 per bin), weaker at 0.60-0.70 (0.45, n=40). The data has no neighbours between "unrelated" and "near miss", so the threshold itself cannot be located yet.

**GPU grid.** (a) 4 more number instances for each of the 100 GSM-Symbolic templates and one other templated set, 5 seeds: about 2 GPU-hours. (b) Live gateway at load 0.9, FIFO / least-attained-service / profile, 800 requests each: about 8 GPU-hours.

**Probability a full run confirms.** Predictor on a second templated set: 70%. Latency gain of at least 15% over least-attained-service on a live server: 40%.

**Main risk.** "kNN length regression plus shortest-job-first; the cache is just where the index lives." The gain exists only above load 0.85 and needs a head-to-head against a trained length predictor.

### 3. Configuration law (C6)

**Statement.** One step law predicts how many slots are worth running for a given traffic type and when weight quantization stops paying.

**Own element.** Little: closed forms on a known roofline law. Its value is as the benchmark frame (slots x precision x thinking cap), which is the part the owner asked for.

**Kill-test 3** (`kt3_config.py`, `kt3.out`, `speedfit.py`).
* Quantization gain decays with the context held by the batch, observed in recorded runs (Q8_0 against Q4_K_M, 12 and 16 slots):

| batch context tokens | observed speedup | predicted from the two fits |
|---|---|---|
| 0-4000 | 1.40 | 1.39 |
| 8000-16000 | 1.27 | 1.28 |
| 32000-64000 | 1.12 | 1.12 |

  Paired by question (thinking runs, n=200, 12 slots): median speedup 1.43 for requests with mean depth under 500 tokens, 1.23 at 2000-4000, 1.14 above 4000 (n=10). Q4_K_M lowers the fixed term from 40.0 to 23.6 ms and leaves the context term alone.
* Useful slot count, k_half = a / (b + c x mean depth): GSM-Symbolic no-think 27, early exit 20, full thinking 12; MMLU-Pro 16, 14, 9. Going from 12 to 16 slots adds 14% requests/s for full thinking and 19% for early exit.
* Under this law more slots never raise mean latency (open system, slot limit 4 to 32): the law has no interior optimum, so the slot count is bounded by KV memory and by where the law breaks (beyond 16 slots it is already 9-21% off).

**Closest prior work.** Tokenomics 1 https://arxiv.org/abs/2612.19087 (abstract; critical batch size from a roofline), LIMINAL https://arxiv.org/abs/2507.14397 (body), Mind the Memory Gap https://arxiv.org/abs/2503.08311 (body; batch-size advisor), EdgeReasoning https://arxiv.org/abs/2511.01866 (body; reasoning models on Jetson), Kinetics https://arxiv.org/abs/2506.05333.

**Sweet-spot parameter.** Slot count per traffic type and the context depth at which Q4_K_M stops being worth it. Curves above; missing: measured throughput beyond 16 slots.

**GPU grid.** Slots {1, 2, 4, 8, 12, 16, 24, 32, 48} x {Q8_0, Q4_K_M} x {no-think, early exit, full thinking}, closed batch of 200 requests (40 at 1-2 slots), `--kv-unified`, per-token timings: about 20-25 GPU-hours. Adding a draft model at {1, 4, 12} slots x {shallow, deep} (C4): 3 more hours.

**Probability a full run confirms.** 80% for the two measured trends; under 20% that a reviewer accepts it as new on its own.

**Main risk.** "One line of algebra on a known law."

## Killed, with numbers

### Kill-test 1: load-aware early exit and probe placement (C1, C2)

Scripts: `policy.py` (static rules, `policy.out`), `opensim.py`, `kt1_probes.py` (`kt1_np12.out`). Open system, Poisson arrivals, 12 slots, 3 seeds x 3000 requests.

Static reference (accuracy, tokens, GPU-s per request in a batch of 12; difference to full thinking with 95% CI):

| rule | GSM-Symbolic | MMLU-Pro |
|---|---|---|
| full thinking (forced answer at the 8192 cap) | 92.3 / 2106 / 12.3 | 72.1 / 3255 / 22.9 |
| no thinking | 90.5 / 264 / 1.1 (-1.8 [-3.8, 0.0]) | 64.4 / 649 / 3.4 (-7.7 [-12.9, -2.9]) |
| think 500 tokens, then forced answer | 88.5 / 702 / 3.1 (-3.8 [-6.0, -1.8]) | 69.0 / 766 / 3.6 (-3.1 [-7.7, +1.5]) |
| early exit, two probes agree | 92.2 / 1124 / 5.3 (-0.2 [-1.2, +0.8]) | 70.6 / 1642 / 9.1 (-1.5 [-5.2, +2.3]) |

* Probes that do not end the request are 26% (GSM-Symbolic) and 31% (MMLU-Pro) of early-exit tokens, because the recorded probes are full write-ups (mean 220-490 tokens).
* **Idle-slot probes.** At low load they cut mean latency from 42.3 to 34.6 s (GSM-Symbolic) and 65.4 to 55.0 s (MMLU-Pro) with recorded probe lengths, for 12-16% more tokens. With probes cut to 20 tokens the gain is 32.9 to 32.1 s and 46.5 to 45.8 s (1-2%). Probe length is the lever, not probe placement: cutting in-slot probes to 20 tokens alone gives 22-29% lower latency and raises the saturated throughput from 0.187 to 0.246 requests/s (GSM-Symbolic, `kt3.out`). This assumes a 20-token probe returns the same answer as the recorded long one, which needs a GPU check. Dynasor-CoT already uses 20-token parallel probes.
* **Queue-driven exit** (a waiting request makes running requests answer at their next probe; a queue of 12 skips thinking). It keeps latency bounded under overload, but a fixed cheap arm is as good or better:

| overload point | queue-driven exit | fixed cheap arm |
|---|---|---|
| GSM-Symbolic, 0.25 requests/s | 89.5% at 40 s | no thinking: 90.9% at 11 s |
| MMLU-Pro, 0.25 requests/s | 65.6% at 49 s | 500-token cap: 69.1% at 51 s |

  The differences are inside the CIs, and the controller has nothing to add over "switch arm by load", which is LASER.

Prior work: LASER https://arxiv.org/abs/2606.31580 (abstract by me, body by sub-agent): load-adaptive exit threshold and budget, evaluated in a single-server queue simulation. Queueing-aware optimisation of reasoning tokens https://arxiv.org/abs/2601.10274 (abstract). ATEST https://arxiv.org/abs/2610.25519 (gain per joule stopping). Late but Valuable https://arxiv.org/abs/2611.11910 (deadlines on single-GPU Qwen3-8B). Dynasor / Certaindex https://arxiv.org/abs/2412.20993 (body and code; appendix G.4 picks a static probe frequency). SpecExit https://arxiv.org/abs/2509.24248. Cadence https://arxiv.org/abs/2612.04294 (abstract; same externality accounting for speculative decoding).

### Not tested, with the reason

* C3 deferred thinking: no paper found with the mechanism, but in our data it can only matter above early-exit capacity and only for repeated questions, where the gap to close is 3-4 points (500-token cap against full thinking) with CIs of the same size.
* C4 speculative decoding at depth: no recorded run with a draft model and more than one slot.
* C5 compaction period: needs accuracy of "summarise and keep thinking", which is not recorded; the only related recorded test (sliding window) lost 10 points on long runs.

## Files

`common.py` (loader, law, bootstrap), `policy.py`, `opensim.py`, `kt1_probes.py`, `kt2_profile.py`, `kt2_ci.py`, `c8_profile.py`, `kt3_config.py`, `speedfit.py`, `kt4_longprompt.py`, outputs `*.out`; prior art: `arxiv.py`, `arxiv_abs.py`, `queries_1..3.txt`, `prior_1..3.out`.
