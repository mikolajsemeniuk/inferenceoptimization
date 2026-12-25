# r3-gaps: wide net over 2026 literature, driven by gaps the authors admit (2026-12-23)

CPU only. No requests to local servers. Everything here is in `scratch/explore/r3-gaps/`.

## Bottom line

* The sweep found no training-free gateway method in this scope that is both unclaimed and supported by our data. Every mechanism I could derive from an admitted gap already has an owner at the engine level, usually from the last 3-6 months.
* What the area still leaves open is measurement: results on an unmodified engine, in wall-clock time, under concurrency, with a thinking model. Section 4 lists six such results; four we already have.
* Two candidates are worth one cheap GPU check each. Both are "known mechanism, new setting", not new mechanisms:
  1. **Warm budget**: question-aware context budget that keeps the document's cached KV, on a stock server, through `--cache-reuse` (KV shifting) and slot restore. Cost known offline (1.43x over the text budget, 1.77x over full document + prefix cache, at 12 busy slots). Accuracy not known offline.
  2. **Marker brake**: a negative `logit_bias` on restart words ("wait", "but", "alternatively") after the reading phase, strength set by load. Offline we only know the target is right: 90% of these words sit in the long runs that take 53-67% of server time and score F1 0.43.
* Honest probability that either is both new and confirmed: about 15% and about 7%.

## 1. What was done

* arXiv API, date-sorted, 74 queries over 9 topics (`sweep.py`, log `api/sweep1.log`): 1724 unique papers from 2026-03-01 on (`api/sweep1.jsonl`). Four scheduling queries failed with HTTP 429 and returned nothing; 28 queries hit the 50-result cap, so older months are thinner for those.
* Ranked by keywords (`triage.py`), titles read for the top ~600, abstracts for ~60.
* 50 PDFs downloaded and converted (`pdf/`, `raw/`); limitations / future-work / conclusion text extracted with `gaps.py` and read. In the table: L = limitations or conclusion text read, P = part of the paper read, A = abstract only.
* Second, adversarial pass for the two candidates: 15 more arXiv queries (`q2.json`, `api/sweep2.jsonl`, 31 papers), 9 papers by id (`api/ids1.jsonl`), 4 web searches, the llama.cpp server README.
* Offline checks on our data: `cite.py`, `cost.py`, `markers.py` (outputs `out_*.txt`), plus one check on `output/explore/reread-smoke2.jsonl`.

## 2. Gap table

"Needs" = what closing the gap requires. "Ours" = can our setup and recorded data test it. GPU time is for the cheapest decisive run at 12 workers.

| # | paper (arXiv id, read level) | gap the authors admit | needs | ours | GPU |
|---|---|---|---|---|---|
| 1 | Closed-Book Thinking (2612.28085, P via lit3) | cost modelled, not wall-clock; vLLM plugin; best accuracy needs fine-tuning | measurement on stock engine | yes (other agent) | 2-3 h |
| 2 | Just Redefine the Portal (2612.19499, A) | token visibility control needs a new engine primitive in SGLang | engine change, or `--cache-reuse` on llama.cpp | yes (candidate 1) | 1.5 h |
| 3 | Fast to Start, Slow to Finish: PIC for reasoning models (2611.41720, L) | standalone-compiled chunks lose accuracy and lengthen reasoning; fix needs an SGLang plugin and 20-40% recompute; "an early first token no longer measures time saved" | engine plugin; a jointly encoded document avoids the cause | partly (candidate 1) | 1.5 h |
| 4 | BridgeChain (2612.36074, L) | query-aware KV compression assumes the question at the end; "does not directly apply to multi-round shared prefix reuse or delayed question arrival"; static batching | engine | partly (candidate 1 is the delayed-question case) | 1.5 h |
| 5 | Probing the Prompt KV Cache (2605.30574, L) | serving result on one model, one GPU, paged-KV prototype | engine | no | - |
| 6 | Cache-Aware Prompt Compression (2607.15516, P) | question-aware compression breaks the prefix cache, so they give up question-awareness; cost is API price | nothing | yes (candidate 1 keeps both) | 1.5 h |
| 7 | Read Once, Answer Many (2611.15130, L) | offline batches only; online arrivals "left to future work"; attention-kernel change | engine | no (checked: stock server does not share reads, see killed 3) | - |
| 8 | ReContext (2607.02509, L) | needs attention scores; adds latency | engine access | no | - |
| 9 | Reasoning Shift (2604.01161, L) | synthetic contexts only; "in the wild" is future work; no context-management method | measurement | yes, done offline (section 4, v) | 0 |
| 10 | Think or Remember (2611.10982, L) | costs are operation counts; "elapsed time ... need not follow the counts, because decoding is limited by memory traffic"; keep-or-drop rule not deployed | measurement + multi-turn data | no multi-turn data | 4 h+ |
| 11 | Quantized Reasoning Models Think Longer (2606.00206, P) | marker penalty tested on math, code, science; other domains "open question" | nothing (`logit_bias`) | yes (candidate 2) | 2 h |
| 12 | CALM (2610.25908, A), NoWait (2506.08343, A), AlphaOne (2505.24863, A) | math / science / vision; single request, no load | nothing | yes (candidate 2) | 2 h |
| 13 | LASER (2606.31580, P) | load-aware exit threshold; single device; needs a confidence signal | engine-side probe | other agent | - |
| 14 | Joint Routing and Reasoning-Budget (2612.25546, L) | "nonstationary workloads and batched inference remains future work" | measurement | other agent | - |
| 15 | When Strong Reasoners Join the Pool (2611.04098, L) | "whether detecting [runaway generations] early would save time without losing answers was not evaluated"; cost proxy "is not measured GPU time" | nothing | already answered in changelog: length is predictable (AUC 0.80-0.85), error is not; continuing beats restarting | 0 |
| 16 | HRBench (2605.28398, L) | single-turn only; multi-turn mode switching unexplored | data | no | - |
| 17 | LLMs Decide Early and Explain Later (2604.22266, L) | small models, short traces; probes need hidden states | engine access | forced-answer data exists; family taken (Dynasor) | 0 |
| 18 | Inference for Reasoning Models (2611.10845, A) | book; batch flips, caps, budgets as evaluation hazards | - | confirms our noise notes | 0 |
| 19 | Exact on Paper (2611.29663, L) | one 4B model, one engine, three restarts; larger models untested | measurement | yes (we have Qwen3-8B flips) | 1 h |
| 20 | Noise Floor of a Quantization Comparison (2611.15671, L) | one device (a GB10), one family, few restart replicates | measurement | yes, same hardware class | 2 h |
| 21 | Same Request, Different Answer (2609.04748, P) | llama.cpp prompt cache changes outputs; unmeasured in deployment | measurement | yes | 1 h |
| 22 | What Tokens per Second Hides (2612.28002, L) | random-token prompts; future work: "independently varied input and output lengths, bursty arrivals, complete RAG pipelines" | measurement | yes (our re-read grid is this) | 0 |
| 23 | Local Inference on Long Contexts (2610.28223, A) | engine-level recommendations (attention parallelism, KV paging) | engine | no | - |
| 24 | Write, Return, Reserve (2612.02487, L) | llama.cpp CPU; proxy admission "can delay short requests behind long ones" | engine patch + proxy | not our bottleneck | - |
| 25 | Tri-Metric Router (2609.17564, L) | compression crossover calibrated on one T4, batch 1 | measurement | yes (our crossover moves with busy slots) | 0 |
| 26 | Budget-Aware Compression Pipeline (2608.30076, L) | one 70B model, one A40, 10k-token setting | measurement | partly (prompt length x quantisation) | 0 |
| 27 | The KV Cache Is the New Memory Wall (2609.30854, A) | derived crossover lengths, not measured end to end | measurement | yes | 0 |
| 28 | Mixture-of-Quants (2612.23031, P) | per-token 4-bit / 8-bit escalation; needs weight planes | engine + hardware | no | - |
| 29 | RequestRouter (2605.23057, P) | per-request mode routing on one A100; controller overhead | nothing | weak (our configurator had no interior optimum) | - |
| 30 | Synchronous Verified Semantic Caching (2611.40702, L) | benchmark labels noisy (81-88% of "wrong" hits reusable); one annotator; single-turn | measurement | taken; our label count adds size only | 0 |
| 31 | Semantic Caches Leave Their Error Budget Unspent (2611.02498, P) | risk-aware eviction left for future work | traces with time structure | no (vCache streams are shuffled) | - |
| 32 | Closing the Operational Gap in Semantic Caching (2606.19719, L) | "monitoring threshold utility without labels remains an open problem" | nothing | weak (vCache-style control calls already do it) | - |
| 33 | LaCache (2608.01718, A) | collision attacks; regenerates first tokens | nothing | already a baseline in our notes | - |
| 34 | Multi-Turn Semantic Caching (2611.01077, P) | theory; assumes conversation does not depend on serving | data | no | - |
| 35 | Residency Is Not Enough (2612.11419, P) | agent rewrites break prefix cache; router plugins | router | no agent traces | - |
| 36 | Context Has a Price (2611.22238, P) | token savings differ from cost savings under caching; API prices | measurement | partly | - |
| 37 | MiniPIC (2606.13126, P) | span reuse "causing a reduction in accuracy which requires more future work"; vLLM patch | engine | partly (candidate 1) | 1.5 h |
| 38 | Taming Speculative Search (2609.39334, A) | serving system for search-style test-time scaling | engine | other agent | - |
| 39 | Deadline-Aware Prefill Chunking (2609.07883, L) | one chunk per iteration, shared target, no preemption cost | engine | no (server-level `n_batch`) | - |
| 40 | PACE evidence frontloading (2608.25115, A) | reranker budget follows load; not context budget for decode | nothing | our budget rule differs (decode side) | 0 |
| 41 | Cross-Family Speculative Prefill (2603.02631, P) | attention-based chunk selection by a small model; code debugging fails | attention access | no | - |
| 42 | Tandem (2604.23623, P), CARGO (2607.20481, P) | small + large without training; math / QA only | nothing | our scout and agreement tests are dead | 0 |
| 43 | Local-Splitter (2604.12301, L) | 10 synthetic samples per class, one model pair | measurement | no | - |
| 44 | StepCache (2603.28795, P) | step-level reuse; CPU micro-benchmark | nothing | our n-gram draft test failed (17%) | 0 |
| 45 | Shadow Price of Intelligence (2608.23986, A) | fluid model of degrading service under congestion; no system | measurement | other agent | - |
| 46 | GrowPage (2609.03494, A) | on-demand KV budget for reasoning; PagedAttention | engine | no | - |

Rows 1-8 are one cluster ("stop paying for the document during decoding"), rows 11-15 another ("stop paying for long thinking"), rows 18-27 a third ("measure honestly"). The first two clusters are crowded with engine papers; what they all lack is the same thing: a number measured on an unmodified server.

## 3. Candidates

### Candidate 1. Warm budget: keep the cached document, decode on a question-aware subset, on a stock server

Mechanism. The document is read once and its KV is stored in a slot file. For each question the gateway restores it into a free slot (0.16 s measured) and sends, as token ids, only the retrieved 3000-4500 tokens of the document in original order plus the question; with `--cache-reuse` the server keeps the KV of those chunks by shifting them and drops the rest, so nothing is re-read and the whole thinking runs on a short context. The budget follows the busy slots (4500 at low load, 3000 at high), and switching costs no prefill.

Closest work and what is left:

| paper | what it does | difference |
|---|---|---|
| Portal (2612.19499, A) | prompt + visibility bits; engine attends only over visible tokens and keeps prefix reuse; SGLang | same effect; needs the engine primitive; agent traces, not a thinking model on documents |
| Closed-Book Thinking (2612.28085, P via lit3), Declarative Attention (2609.02737, P) | model writes notes or declares the region; engine hides the rest | subset chosen by the model, engine plugin, cost modelled |
| PIC for reasoning models (2611.41720, L) + MiniPIC (2606.13126, P), CacheBlend, EPIC, SurroKV, AgentKVShift (2607.21604, A) and about ten more in 2026 | chunks encoded alone, reused anywhere, repaired by recomputing 10-40% of tokens | here chunks are encoded inside the real document and never reordered, so the "standalone compilation" damage they diagnose does not arise; no recompute |
| SnapKV / KVzip (2505.23416, A) / BridgeChain (2612.36074, L) | evict KV after prefill by attention or reconstruction scores | engine-level scores; KVzip notes query-aware eviction cannot be reused across questions, which is why a master copy per document is needed |
| Cache-Aware Prompt Compression (2607.15516, P) | drops question-awareness to keep the cache | here both are kept |

Left for us: no engine change; an external retriever picks the subset; wall-clock under concurrency with a thinking model; the load rule. That is an engineering realisation plus a measurement. A reviewer who knows Portal will say so.

Offline evidence (`cost.py`, step law, recorded prompt and thinking lengths of the 300 grid questions; server seconds per question, document KV already stored):

| arm | k=1 | k=4 | k=12 |
|---|---|---|---|
| full document, prefix cache | 29.6 | 11.9 | 7.93 |
| budget 3000 as text (re-read every time) | 29.3 | 10.1 | 6.40 |
| budget 3000, KV subset | 28.3 | 8.79 | 4.47 |
| budget 4500, KV subset | 25.5 | 8.29 | 4.50 |

* KV subset 3000 vs full + prefix cache: 1.04x [0.94, 1.18] / 1.35x [1.21, 1.53] / 1.77x [1.58, 2.03] at k = 1 / 4 / 12.
* KV subset 3000 vs text budget 3000: 1.04x / 1.15x / 1.43x (the prefill it removes is 4% / 15% / 34% of the text arm).
* Against the text budget it pays only when a document gets about 6 or more questions (one cold read of 12.6k tokens plus a 1.5 s save must be earned back). Against full + prefix cache it wins from the first question.
* F1 of the text arms on these questions: full 0.642, b3000 0.659, b4500 0.650. F1 of the KV-subset arms is unknown: the kept KV was computed while attending to passages that are then removed.

Not checked, must be checked first: that b12444 applies `--cache-reuse` the way the README describes (matching runs of at least N tokens, forward only) when the slot was restored from a file and `--kv-unified` is on; I read the README of the current master, not the source of our build.

Cheapest GPU test:
1. 10 minutes: restore one 12.6k-token slot file, send a token-id prompt made of 20 chunks of it plus a question, read `tokens_evaluated` and `tokens_cached`. Kill if the chunks are re-evaluated.
2. 1.5 hours: the 300 grid questions, 12 workers, arms KV-subset-3000 and KV-subset-4500 against the existing text arms. Kill if F1 drops by more than 3 points or thinking grows by more than 15% (2611.41720 reports longer reasoning under approximate reuse).
3. 3 hours: the fresh 300 questions at 1, 4 and 12 workers, wall-clock.

Probability: mechanism works on our build 75%; F1 within noise of the text budget 60%; accepted as new 25-30%. New and confirmed: about 15%. Its better use may be as the missing primitive for whatever protocol `r3-closedbook` proposes.

### Candidate 2. Marker brake: slow the long thinking with a logit bias, strength set by load

Mechanism. After the reading phase (about the first 300 thinking tokens) the gateway continues the same request with a negative `logit_bias` on restart words. The bias grows with busy slots, so thinking is shortened most when a thinking token is most expensive; nothing is cut off.

Closest work: NoWait (2506.08343, A: suppressing "wait" / "hmm" cuts reasoning 27-51%), AlphaOne (2505.24863, A: schedules "wait" then ends thinking), CALM (2610.25908, A: masks "Wait", "Alternatively", "Hmm" once trial answers agree, 18.6-25% fewer tokens), 2606.00206 (P: logit penalty on the same words, 12-23% shorter, quantised models), LASER (2606.31580, P: exit threshold follows load). Left: long-document QA (my query for long-context + reasoning models + overthinking returned no paper), and a strength derived from the step law. That is a transfer plus a schedule.

Offline evidence (`markers.py`, 300 grid questions):

* Budget 3000: runs with more than 700 thinking tokens (94 questions, F1 0.431) hold 90% of all restart words and 71% of thinking tokens; density 39.2 per 1000 tokens against 10.8 in the other 206 (F1 0.764). Full document: 38.0 against 12.0.
* Density predicts a wrong answer with AUC 0.72 (b3000) and 0.74 (full); restart words in the first 200 tokens predict a run past 700 with AUC 0.70.
* 36% of thinking characters are in sentences that open with such a word (upper bound for what a brake could remove, not a forecast).
* No offline evidence that suppressing them keeps F1 here. Our own note that "a little thinking is worse than none" on GSM says interventions on thinking can backfire.

Cheapest GPU test: 300 grid questions on budget 3000, four arms (bias 0, -2, -5, ban) applied from thinking token 300, about 35 minutes each. Kill if thinking shrinks by less than 15% or F1 drops by more than 3 points. Then the fresh questions.

Probability: saves at least 15% of server time within 3 F1 points 45%; accepted as new 15%. New and confirmed: about 7%. It fits as one arm of the `r3-deadline` study (a soft deadline next to the hard one).

### No third candidate

Nothing else survived. Padding the list would be dishonest.

## 4. What is free: measurements

Checked against this sweep; "free" means I found no paper that reports it.

1. Prompt compression under concurrency (slower at 1 busy slot, about 2x faster at 12). The query for prompt compression + concurrency / batch size + latency returned two unrelated papers. Tri-Metric Router (2609.17564) and 2604.02985 calibrate their crossover at batch 1.
2. Context budget in tokens, not ratio, and its dependence on busy slots (waits for the fresh questions).
3. A long prompt cancels the gain of weight quantisation (implied by 2609.30854, not measured).
4. Where the server time of a thinking model goes on long documents: one third of questions, 53-67% of time, F1 0.43, and 90% of restart words. No paper found on overthinking in long-context QA.
5. Reasoning Shift (2604.01161) asks for evidence "in the wild". On real documents, at equal accuracy, we see no shift: thinking is 622 / 663 / 639 tokens for 4.8k / 6.4k / 12.6k prompts, and verification phrases stay at 2.8-3.0 per 1000 tokens. Thinking only grows when evidence is missing (+233 tokens [+133, +333] at 10% of the document, F1 -9 points).
6. First wall-clock numbers on an unmodified engine for the "hide the document" family (rows 1-4 admit modelled cost or a plugin). Candidate 1 or the notes test would supply them.

Methodology references to cite for the noise bands: 2611.29663, 2612.01085, 2611.15671 (the last one measured on the same hardware class as ours).

## 5. Killed

| idea | why |
|---|---|
| Evict to the passages the thinking names (mid-thinking) | Taken: Declarative Attention elicits `<focus>` on named chunks zero-shot; Closed-Book; Portal. Weaker than candidate 1 on cost (1.36x [1.29, 1.43] at k=12 against 1.77x). In `r3-closedbook` scope. Numbers kept below. |
| Idle cached prompts slow every decode step under `--kv-unified`, so a gateway should park idle KV on disk | Nothing for a gateway to add. At 1 busy slot, after runs that left about 7.7k tokens in 11 other slots, the step was 36.0 ms (law without idle cells 36.8, with them 41.6; `reread-smoke2.jsonl`). And the current README has `--cache-idle-slots` (default on): "save idle slots to the prompt cache on new task, and clear them when using unified KV". So either there is no tax or the engine already removes it; our data cannot tell which. |
| "Read Once, Answer Many" for different questions on a stock server | Needs the attention-mask change of 2611.15130; `n_cmpl` only forks identical prompts. The identical-prompt case is open, see section 6. |
| Position-independent chunk cache on llama.cpp | `--cache-reuse` only matches forward, so no reordering; field has 12+ papers in 2026. |
| Route between Q4 and Q8 by context length | Degenerate: Q4 is never worse in our data; the gain only shrinks (+39% to +9%). |
| Per-token precision switching | Mixture-of-Quants (2612.23031); needs weight planes in the engine. |
| Noise-aware semantic cache, error against the mode | Our vote-cache study; 2610.17544 negative result; 2611.02498. |
| Label-noise correction of the cache benchmark as a contribution | 2611.40702 has blinded human review. |
| Deterministic serving at the gateway | Flips come from batch shape inside the engine (CoRun 2608.14376, SamePath 2612.11575). |
| Gateway-side chunked prefill pacing | Sarathi family, 2609.07883; and compression to 3000 tokens removes most prefill. |
| Keep or drop earlier reasoning in multi-turn history by load | 2611.10982 has the cost model including the decode premium; we have no multi-turn data; a rule, not a method. |
| Early detection of runaway generations (gap in 2611.04098) | Already measured here: length is predictable, error is not; continuing beats restarting. |
| Small + large model without training | Tandem, CARGO, DART; our scout tests are dead. |
| Risk-aware eviction for semantic caches (future work of 2611.02498) | Our streams have no time structure. |
| Isolate thinking from the document because context "shortens reasoning" | No such effect in our data at equal accuracy (section 4, item 5). |

## 6. Numbers for the other agents

* `cite.py` (full-document arm): every one of the 300 thinking traces names at least one passage; 3.0 passages on average, 5554 tokens (44% of the document). By thinking token 150 / 300 / 500 the trace has named 81% / 94% / 98% of the passages it will ever name. The gold answer string is inside the named passages for 94.8% [92.2, 97.4] of span questions, against 84.3% for BM25 chunks with the same number of tokens (+10.4 points [+6.3, +14.6]; 2WikiMQA +19.1, HotpotQA +1.1). By token 300 it is 89.2%. This is partly circular (the model names where it found the answer).
* `markers.py`: see candidate 2.
* llama-server options confirmed in the current README: `--cache-reuse` / `n_cache_reuse`, slot save / restore / erase, `--cache-ram`, `--cache-idle-slots`, `n_cmpl`, per-request `logit_bias`. Not verified on b12444.
* Open engine question for `r3-idle`, unverified, 5 minutes of GPU. The brief says an extra stream is free unless it carries context. `n_cmpl = n` generates n completions from one prompt. If, under `--kv-unified`, the children share the parent's prompt cells and a decode step reads each cell once for the whole batch, then n samples of one long-document question would pay for the document once per step (about 48 ms at n = 12 on a 12.6k document instead of about 134 ms). Our step law cannot tell "once per cell" from "once per stream per cell", because no recorded run had shared cells. Test: one 12.6k prompt, `n_cmpl` 1 / 4 / 12, against 4 / 12 separate slots with the same prompt; compare step time. If it holds, racing or voting over seeds of one question becomes nearly free; whether seeds differ enough on LongBench to make that useful is not in our data (one run per arm).

## 7. Limits of this search

* arXiv keyword search is literal; four scheduling queries were lost to rate limiting; 28 queries were capped at the newest 50 results.
* 50 papers were read at the level of limitations and conclusions, not in full; 12 rows rest on the abstract or part of the paper.
* No Semantic Scholar, OpenReview or engine issue trackers.
* Both candidates have cost or targeting evidence only. Neither has any accuracy evidence.
