# Prior art: "progressive thinking cache" (answer now, think later)

Searched 2026-12-22. 41 web searches (mechanism phrasings, not our name), 22 arXiv abstracts read, 1 paper text read (pdftotext + grep). No simulation, no data touched.

Reading level per paper: **A** = arXiv abstract page read; **P** = paper text read; **S** = search snippet only.

## Decision in one paragraph

**Partly taken.** No paper or system was found that does the whole thing: a semantic cache in front of a reasoning model that serves a no-think answer on the first request and then deepens the *same entry* with resumed thinking in idle slots, stopping at answer convergence. But every component has a published owner, and one 2010 search-engine paper (Cambazoglu et al., WWW 2010) is the same architecture with "recompute stale result" in place of "think deeper": idle back-end cycles, refresh rate tied to back-end load, priority = hot x old. A reviewer will describe the candidate as "stale-while-revalidate + sleep-time compute + Dynasor early exit + ConServe idle harvesting". What is left is the composition and its measurement: (a) the quantity "accuracy gained per idle GPU-second as a function of entry depth and popularity", (b) a popularity-weighted marginal-gain priority index for cache entries, (c) the knee in idle budget / load / repetition rate. The mechanism alone is not defensible as new; a characterised sweet spot could be.

## Closest papers

### 1. Idle-time / sleep-time compute

| paper | what it does | what it leaves open | read |
|---|---|---|---|
| Sleep-time Compute: Beyond Inference Scaling at Test-time, Lin et al. (Letta, Berkeley), arXiv 2504.13171, 2025, https://arxiv.org/abs/2504.13171 | Model reasons offline over a *context* before queries arrive; ~5x less test-time compute at equal accuracy; amortises across related queries on one context (2.5x lower cost per query); benefit tracks query predictability | Precompute is over a context for *anticipated* queries, not deepening of an answer already served for an *observed* query; no cache of answers, no convergence stop, no priority across entries, no serving load | A |
| Do Language Models Need Sleep? Lee et al., arXiv 2605.26099, 2026, https://arxiv.org/abs/2605.26099 | "Sleep" consolidates context into fast weights; shifts compute offline, wake latency kept | Weight updates, unrelated mechanism | S |
| Anticipate and Learn: Idle-Time Compute in Proactive Agents (ProAct), arXiv 2605.25971, 2026, https://arxiv.org/abs/2605.25971 | Agent uses idle time to predict next user needs and gather evidence | Anticipates future needs; does not revisit or upgrade answered questions | A |
| Scaling Proactive Compute: When Agents Anticipate the Task, Talaei et al., arXiv 2612.00191, Nov 2026, https://arxiv.org/abs/2612.00191 | Idle "study" phase (budget forcing, up to 128k tokens) before the task; halves test-time reasoning | Agent/context setting; no answer cache, no repeated traffic, no upgrade of served answers | A |
| StorInfer, Park et al., arXiv 2509.25919, 2025, https://arxiv.org/abs/2509.25919 | Offline: LLM generates predicted queries + answers into a vector store; online match returns stored answer | Entries never upgraded; no reasoning depth; no idle scheduling | A |
| InstCache, arXiv 2411.13820, https://arxiv.org/abs/2411.13820 | Predictive cache pre-populated with likely instructions | Same as above | S |

### 2. Asynchronous improvement of what a cache serves

| paper | what it does | what it leaves open | read |
|---|---|---|---|
| Krites: Asynchronous Verified Semantic Caching for Tiered LLM Architectures, Singh et al. (Apple), arXiv 2602.13165, Feb 2026, https://arxiv.org/abs/2602.13165 | Serving path unchanged; off-path LLM judge checks grey-zone static neighbours and *promotes* approved static answers into the dynamic cache; later requests get the better (curated) answer; critical-path latency unchanged | The closest structural match for "serve now, improve the entry off-path, later requests benefit". But it only verifies/points to existing answers; it never regenerates or deepens an answer; no reasoning model; no priority rule; no idle-capacity model | A |
| Synchronous Verified Semantic Caching: An Empirical Study, Xin & Abouelseoud, arXiv 2611.40702, Nov 2026, https://arxiv.org/abs/2611.40702 | Synchronous verifier on grey-zone hits; label-noise audit | Gate only; nothing on answer upgrade | A |
| FreshCache: Risk-Constrained Freshness-Aware Semantic Caching, arXiv 2607.04281, 2026, https://arxiv.org/abs/2607.04281 | Staleness-risk decision before serving a cached RAG answer | Staleness = world changed, not "answer shallow"; no background deepening | S |
| MemBoost, Köster et al., arXiv 2603.26557, 2026, https://arxiv.org/abs/2603.26557 | Light model reuses stored answers; uncertain queries escalated to strong model; "continual memory growth" (strong answers written back) | Escalation is synchronous on the request; entries are not upgraded off-path | A |
| TweakLLM, arXiv 2507.23674, https://arxiv.org/abs/2507.23674 | Small model tailors a cached answer to the new prompt | Opposite direction (adapt, not upgrade) | S |
| **A Refreshing Perspective of Search Engine Caching, Cambazoglu et al. (Yahoo), WWW 2010**, https://dl.acm.org/doi/10.1145/1772690.1772710 | Result cache serves possibly-stale entries; a refresh mechanism "takes into account idle cycles of back-end servers", adjusts the refresh rate to back-end availability, and "give[s] higher priority to hotter and older queries" (frequency x age buckets) | **Same architecture as the candidate with "stale" in place of "shallow".** Leaves open only what is specific to reasoning: depth as a continuous quantity, resume vs recompute, convergence stop, expected-gain term | P (grep of full text) |
| Restless-bandit / Whittle-index cache refresh (age of information), e.g. arXiv 1908.10438, 2410.18627 | Index policies for which cached item to refresh under a budget | Networking setting; maps directly onto "which entry gets idle compute"; no LLM instance found | S |
| Practitioner posts (HackerNoon "LM Cache"; dev.to "The agent that answers before you ask"; Spheron blog) | "Scheduled background jobs can recompute and update the top cache entries ... popular answers get better generations"; SWR flag with async LLM call | Blog-level, no measurement; but the sentence is the candidate's idea in plain words | S |

### 3. Harvesting idle GPU capacity without hurting foreground

| paper | what it does | what it leaves open | read |
|---|---|---|---|
| ConServe: Fine-Grained GPU Harvesting for LLM Online and Offline Co-Serving, Qiao et al., arXiv 2410.01228 (ICML 2026), https://arxiv.org/abs/2410.01228 | Co-serves latency-critical online and latency-tolerant offline requests; token-level scheduler, layer-wise preemption, incremental KV checkpointing so offline requests are preempted and **resumed** at near-zero cost; 2.2x throughput, 2.9x lower online tail latency | Offline work is generic batch; says nothing on *what* to compute. Owns "idle work must not slow foreground" and "resume preempted work from KV" | A |
| HyGen, arXiv 2501.14808; Valve, arXiv 2604.07874, https://arxiv.org/abs/2604.07874 | SLO-aware online/offline co-location; bounded preemption latency | Same | S |
| Stint: Making Preemption Productive in Long-Output LLM Serving, Shi et al., arXiv 2611.20106, Nov 2026, https://arxiv.org/abs/2611.20106 | Preempted *reasoning* requests keep KV snapshots in CPU memory and resume; victim selection by remaining-length estimate; Qwen3-32B | Preemption inside one request's life, not deepening an entry days/requests later | A |
| PASCAL, Cho et al., arXiv 2602.11530 (HPCA 2026), https://arxiv.org/abs/2602.11530 | Phase-aware scheduler: reasoning phase prioritised for TTFT, answering phase paced | Does not answer before reasoning | A |
| LASER, arXiv 2606.31580; ACER (Princeton thesis, 2026); queueing-aware token budgets, arXiv 2601.10274 | Reasoning budget shrunk as a function of load / remaining latency budget; early exit | Load-aware *shortening* inside the request; no post-serve deepening, no cache | S |
| ATEST, Kashaniyan & Jannesari, arXiv 2610.25519, 2026, https://arxiv.org/abs/2610.25519 | Stops self-consistency sampling on plurality-answer stability weighed against live GPU load/energy | Reduces work when busy; does not bank idle time into a cache | A |

### 4. Answer first, think after (inside one request or dialogue)

| paper | what it does | what it leaves open | read |
|---|---|---|---|
| Asynchronous Reasoning: Training-Free Interactive Thinking LLMs, Yakushev et al., arXiv 2512.10931, https://arxiv.org/abs/2512.10931 | Training-free: model thinks and writes at once; first non-thinking token in <=5 s instead of minutes | Single request; no cache; shows "answer before thinking finishes" is already claimed, training-free | A |
| When to Think, When to Speak (SxS interleaved reasoning), Wei et al., arXiv 2605.03314 (ICML 2026), https://arxiv.org/abs/2605.03314 | Model discloses partial answer early, keeps reasoning, refines | Trained (SFT+RL); single request | A |
| Sandwich Reasoning (answer-reasoning-answer), arXiv 2601.03672 (CIKM 2026), https://arxiv.org/abs/2601.03672 | Fast initial answer, reasoning, refined answer; 40-70% latency cut | Trained; single request | A |
| ThinkJev: One Thought, Every Budget, Ding et al., arXiv 2610.37732, Oct 2026, https://arxiv.org/abs/2610.37732 | Training-free System 1 (no-think letter probabilities) then System 2 on the same cached prompt ("escalating repeats no work"); answer readable after any number of thought tokens; each thought stops once its answer is confident | Closest single-request analogue of no-think-first + probes at every depth + confidence stop + prefix reuse. Escalation is synchronous; no cross-request cache; multiple-choice only | A |
| Talker-Reasoner, arXiv 2410.08328; MIRROR, arXiv 2506.00430; PMFR, arXiv 2510.08175 | Fast talker answers now, slow reasoner works asynchronously and improves later turns via memory | Dialogue agents; no shared cache across users, no convergence stop, no cost model | S |
| OpenAI Responses API background mode / completion windows (docs) | Long reasoning run asynchronously, polled later, discounted windows | Product feature; no provisional answer, no cache | S |

### 5. Anytime / convergence / resumable reasoning

| paper | what it does | what it leaves open | read |
|---|---|---|---|
| Dynasor / Certaindex, Fu et al., arXiv 2412.20993 (NeurIPS 2025), https://arxiv.org/abs/2412.20993 | Answer stabilisation as a signal; probes; scheduler reallocates tokens across queries and terminates early; up to 50% compute saved | Owns (iii) and the in-flight half of (iv). No cache, no post-serve work | A |
| Answer Convergence as a Signal for Early Stopping, arXiv 2506.02536; DEER; FlashThink 2505.13949 | Stop when forced answers stop changing | Same family; owns (iii) | S (already in changelog) |
| AnytimeReasoner (BRPO), Qi et al., arXiv 2505.13438, https://arxiv.org/abs/2505.13438 | RL training so answers at every budget are good; search snippet of the paper: "allows for continued thinking and reuses the computation already spent" when the budget is raised | Trained; no cache/serving; but "raise budget incrementally, continue not restart" is stated | A (+S for the continue claim) |
| Budget-Aware Anytime Reasoning / Anytime Index, arXiv 2601.11038 (Findings ACL 2026) | Metric for how intermediate answers improve with budget, via truncated-prefix forced answers | Evaluation metric; no serving | S |
| Are Large Reasoning Models Interruptible?, arXiv 2510.11713 | Hard interrupts cause reasoning leakage / panic | Risk for forced-answer probes, already seen here ("rebound") | S |
| Self-Speculation for Faster Reasoning Models (SSR), arXiv 2608.20359, 2026, https://arxiv.org/abs/2608.20359 | Partial-CoT answer as draft, full-CoT answer as verifier, same model, two budgets | Single request speed-up | A |
| Iterative Deepening Sampling, arXiv 2502.05449 | Budget grown geometrically between trigger sentences | Single request | S |
| MEMENTO, arXiv 2604.09852 | Restart ablation: recomputing KV from text without the earlier block's states loses 15 pts | Supports "resume KV, do not re-read text"; different setup | S |
| Continue-vs-restart of a truncated thinking run as a measured quantity | **Not found** after 3 phrasings | Our 40.6% vs 27.1% number has no published twin; small standalone observation | - |

### 6. Caches for reasoning; popularity-aware compute

| paper | what it does | what it leaves open | read |
|---|---|---|---|
| SpeedupLLM: Can Past Experience Accelerate LLM Reasoning?, Pan & Zhao, arXiv 2505.20643, https://arxiv.org/abs/2505.20643 | Memory of past questions cuts reasoning compute up to 56% on similar later questions | Speeds later requests; does not use idle time; first request pays full | A |
| Retrieval-of-Thought, arXiv 2509.21743; SemanticALLI, arXiv 2601.16286; ReasonCache, arXiv 2507.21433; CPU-ARC, arXiv 2611.09891 | Reuse of thoughts / intermediate reasoning / KV blocks across queries | Reuse, not deepening | S |
| "Fast to Start, Slow to Finish": position-independent caching for reasoning models, arXiv 2611.41720, Nov 2026, https://arxiv.org/abs/2611.41720 | Prompt-chunk KV reuse hurts reasoning length/accuracy | Prompt cache, unrelated to answer cache | A |
| Redis blog "token-budget-aware reasoning" (2026) | Notes a cache hit skips reasoning tokens | Blog; no cache-aware effort policy | S |
| Cache-aware thinking budget / popularity-weighted test-time compute | **Not found** after 4 phrasings | Open, but it is a one-line weighting of an existing rule | - |

### 7. Priority rule (value of computation across a pool)

| paper | what it does | what it leaves open | read |
|---|---|---|---|
| The Shadow Price of Reasoning (CLEAR), Wan et al., arXiv 2606.03092, 2026, https://arxiv.org/abs/2606.03092 | Fixed total token supply; each query gets tokens until marginal utility equals a global shadow price; abandons unsolvable queries; training-free wrapper | Owns "allocate by marginal gain across queries". No frequency weight, no cache, batch not stream | A |
| Strategic Scaling of Test-Time Compute (bandit), arXiv 2506.12721; ROI-Reasoning, arXiv 2601.03822; Predictive Scheduling, arXiv 2602.01237; Uncertainty-Aware Budget Allocation, arXiv 2605.26849 | Cross-query budget allocation by bandit / knapsack / predictors | Same | S |
| Re-FORC, Zabounidis et al. (AWS), arXiv 2511.02130 (ICML 2026), https://arxiv.org/abs/2511.02130 | Trained adapter forecasts expected reward of *more* thinking tokens given a partial trace; early stop of unpromising chains | Trained; per request. This is the "expected gain of thinking at depth d" term | A |
| Rational Metareasoning for LLMs, arXiv 2410.05563 | VOC-based reward; stop when VOC <= 0 | Trained; per query | S |
| DART (draft-agreement routing), arXiv 2606.23181 | Disagreement of K no-think drafts decides thinking and budget | Owns the "disagreement of cheap answers" term (already listed as taken in BRIEF) | S |

## Decision per component

| component | decision | owner(s) |
|---|---|---|
| (i) serve a no-think answer first, upgrade the cache entry later | **Partly taken.** Pattern is old (stale-while-revalidate; Cambazoglu 2010 refresh; Krites off-path improvement of served entries; practitioner posts on background recompute of top entries). In-request "answer first" is taken, including training-free (AsyncReasoning, ThinkJev). The exact instance, a reasoning-model answer cache whose entries are deepened after serving, was **not found in 41 searches** | Krites 2602.13165; Cambazoglu WWW'10; AsyncReasoning 2512.10931; ThinkJev 2610.37732 |
| (ii) resume, not restart, stored thinking state | **Taken as a mechanism** (KV checkpoint/resume of preempted requests: ConServe, Stint; AnytimeReasoner's continued thinking; llama.cpp slot save/restore). Using it to deepen a *cache entry* later is not found, but it is engineering. The measured continue-vs-restart gap is unpublished as far as I found | ConServe 2410.01228; Stint 2611.20106 |
| (iii) convergence-stopped deepening with forced-answer probes | **Taken.** | Dynasor 2412.20993; Answer Convergence 2506.02536; ThinkJev; ATEST |
| (iv) priority rule for idle compute over entries | **Mostly taken.** Marginal-gain allocation across queries: CLEAR, bandit/knapsack papers, Re-FORC. Disagreement term: DART. Popularity x age over cache entries with idle cycles: Cambazoglu 2010, Whittle-index AoI caching. Left: the product "popularity x expected gain at current depth" for reasoning entries; a reviewer will see it as CLEAR's rule with a frequency weight | CLEAR 2606.03092; Cambazoglu WWW'10; Re-FORC 2511.02130 |
| (v) characterisation under a KV-depth cost law and partial load | **Open as a measurement, taken as a concept.** Idle harvesting without hurting foreground is ConServe/HyGen/Valve; depth-dependent step cost is roofline. Nobody reports "accuracy bought per idle GPU-second vs entry depth, load and repetition rate" | ConServe; roofline 2601.21351 |

No single LLM paper covers (i)+(iv). Cambazoglu 2010 covers the analogues of (i)+(iv)+idle cycles+load-adaptive refresh rate for search result caches; Krites covers (i) off-path for LLM caches without regeneration; ConServe covers idle harvesting + resume; Dynasor covers (iii) + in-flight reallocation.

## What is left, stated adversarially

* The composition itself is unpublished, but every reviewer-visible verb in it has an owner. Expected review line: "sleep-time compute applied to a semantic cache with Dynasor early exit, scheduled like ConServe; the refresh policy is Cambazoglu 2010".
* The cold first request still gets a no-think answer, so the accuracy claim holds only on repeats; sleep-time compute reports the same dependence (benefit tracks query predictability). This makes the repetition-rate sweep the core of the paper, not a side plot.
* Defensible original elements, in order of strength:
  1. a **characterised quantity**: accuracy gain per idle GPU-second as a function of entry depth, popularity and load, with a knee and a recommended idle budget per entry (nobody has this number);
  2. a **popularity-weighted, depth-aware priority index** for entries (frequency x P(answer changes if deepened from d) x cost of the next step under the KV-depth law), compared against Cambazoglu-style hot x old and CLEAR-style shadow price as baselines;
  3. the continue-vs-restart measurement as a supporting observation.
* If the simulation shows no edge over "cache + early-exit thinking" (policy c) except on first-request latency, then the contribution reduces to stale-while-revalidate with a no-think stale value, which is not publishable on its own.
* Must cite and position against: 2504.13171, 2602.13165, 2410.01228, 2412.20993, 2606.03092, 2610.37732, 2512.10931, 2611.20106, Cambazoglu WWW 2010.
