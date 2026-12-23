# Cache streams and long context: what the recorded data says

Written 2026-12-21. Track: structure of the vCache request streams (LmArena 63,796 / Classification 45,000 / Search 150,000 requests) and of the LongBench runs (n=150). Everything below was computed in this folder; every number names its script. No model was run, no GPU, no docker.

## Short version

1. **Most of the "errors" that the vCache benchmarks charge to a cache are label mistakes in the benchmark.** On LmArena 326 of 3,500 classes (9.3%) contain a prompt that is character-for-character the same as a prompt of another class. A static threshold of 0.99 is recorded with 1.95% error; 97% of those wrong hits are such identical-prompt pairs (0.06% left). On Search 76.5% of the wrong hits at 0.99 are the same words in another order.
2. **On LmArena, once the cache is warm, similarity says nothing about whether a hit is right (AUC 0.29); the gap between the nearest and the second nearest entry does (AUC 0.97).** As a policy it only pays if competing entries get into the cache: with 4 checked requests per entry, +11 to +16 points of hit rate over vCache at the same error. It fails on new classes (GSM-Symbolic AUC 0.61) and adds nothing on Search.
3. **On Classification a rule with no learning ("serve when the 5-7 nearest cached answers agree") beats vCache by 9-17 points of hit rate at the same error above 0.8%, and its answers agree with the 70B model more often than the 8B model's own answers do (+1.1 to +1.4 points).**
4. vCache must call the model for 27% / 61% / 38% of the stream only because the nearest entry has fewer than 4 observations.
5. The LLM gate on GSM-Symbolic can be replaced by a regex on numbers with zero false accepts (0 of 1,765 near misses; the gate lets 11 through). The benchmark's near misses are too easy to show that the gate is needed.
6. Nulls: the streams have no temporal structure at all; no "lost in the middle"; cache hits are not biased towards cheap or costly requests; a pooled similarity threshold does not fix the cold start.

## How this was computed (and where I bent a rule)

* `dump/main.go` streams the parquet files into `<stream>.meta.jsonl` (text truncated, all scalar columns, both recorded model responses and their latencies) and float32 embeddings (kept outside the repo, in the session scratchpad, 1 GB).
* Exact nearest neighbours need 1.1e10 dot products of 1024 numbers for Search, which plain Python cannot do. So Go does two more things besides reading parquet: `knn/main.go` writes for every request its 12 nearest earlier requests, and three small simulators replay policies exactly (`sim/`, `margin/`, `knnvote/`; they reuse `semanticcache.Simulate`, `vcache.Fit`, `vcache.Tau`). All statistics are Python 3 standard library, `python3 -I`.
* "Canonical cache" = what vCache stores when it never serves a wrong hit (a request is stored when its nearest stored entry is of another class). Analyses on it (`lm_signals.py`, `margin_canonical.py`, `margin_online.py`) assume every class already has its entry, so they are **upper bounds**. Policy claims use the exact simulators only.
* "Corrected labels" = classes that share an identical normalised prompt are merged (`twins.py`, lower-case, punctuation removed). This is a lower bound on the label noise. For Search the stronger variant merges classes that share the same stemmed bag of content words.
* Split: rules are tuned on the first half and reported on the second half where a threshold is tuned. Whole-stream numbers are given for fixed, untuned settings.

## Findings, ranked by surprise x solidity

### 1. The benchmark labels, not the caches, produce most recorded errors

LmArena (`twins.py`, `noise_floor.py`, `noise_impact.py`, n=63,796):

| fact | number |
|---|---|
| classes sharing an identical normalised prompt with another class | 326 of 3,500 (9.3%), 5,802 requests (9.1%) |
| largest group of classes with the same prompt | 28 classes ("... use a content warning instead ...") |
| requests that repeat an earlier prompt exactly | 9,781 (15.3%) |
| of these, labelled with another class than the first occurrence | 872 (8.9%) |

So an exact-match cache is charged 8.9% wrong hits on LmArena.

Recorded runs re-scored (whole stream):

| policy | hit rate | error recorded | error after merging identical prompts | share of recorded errors that is noise |
|---|---|---|---|---|
| static 0.99 | 26.1% | 1.95% (n=1,244) | 0.06% | 97% |
| static 0.97 | 51.8% | 3.71% | 0.44% | 88% |
| static 0.95 | 68.0% | 4.96% (n=3,163) | 0.81% | 84% |
| static 0.90 | 85.9% | 6.86% | 2.12% | 69% |
| vCache 0.05 | 49.9% | 0.47% (n=302) | 0.22% | 53% |
| vCache 0.10 | 57.2% | 0.82% (n=520) | 0.41% | 49% |

* Manual read of 40 random remaining wrong hits of static 0.95 (`audit_residual.py 0.95 40`): 25 are still the same question with another class id, 13 are real near misses (page 5 vs page 65, "always tell the truth" vs "always lie", "and" vs "or"), 2 unclear. Estimated true error 0.30% (range 0.20-0.43% from the 95% interval of 15/40), against 4.96% recorded.
* Same read for vCache delta 0.10 (`audit_residual.py d0.100 40`): 30 real, 10 noise. Its real errors sit at low similarity: 50% of the corrected wrong hits are below 0.80, and hits below 0.70 are right only 42% of the time (`noise_floor.py`). Estimated true error 0.31%.
* vCache reacts to the contradictory labels by giving up: hit rate 5.7% in the twin classes against 54.3% elsewhere (delta 0.05). 7,142 cache entries shrink to 4,096 when the same policy learns from the merged labels, and the hit rate goes 49.9% -> 54.6% (`sim/main.go`, `eval_steps.py`).
* What it does to the comparison at equal error:
  * recorded labels: vCache 49.9% hits at 0.47%; a static threshold cannot get below 1.95% at all;
  * identical prompts merged (vCache also learning from them): vCache 62.2% at 0.47%, static 0.97 51.8% at 0.44%;
  * with the manual audit: static 0.95 68.0% at about 0.30%, vCache 0.10 57.2% at about 0.31%. One reader, n=40 per policy, so this last line is suggestive, not proven.

Search (`noise_floor.py`, n=150,000): `id_set` = `cluster_id`*10 + k, and the split inside a cluster is inconsistent.

| policy | hit rate | error recorded | wrong hits with the same stemmed bag of words | error without them | wrong hits inside the same cluster |
|---|---|---|---|---|---|
| static 0.99 | 10.3% | 1.33% (n=1,996) | 76.5% | 0.31% | 99.0% |
| static 0.97 | 26.3% | 4.55% | 44.5% | 2.52% | 94.2% |
| static 0.95 | 36.2% | 7.83% | 26.0% | 5.79% | 86.3% |
| vCache 0.10 | 17.9% | 2.94% | 4.7% | 2.80% | - |

Examples labelled as different: "dr pimple popper new videos" / "... newest videos", "does tea give you kidney stones" / "does tea cause kidney stones", "chess against computer download free" / "... free download". In 45 random wrong hits at 0.95 I count about 37 with the same intent. With the mechanical correction static 0.97 (26.3% hits, 2.52%) is ahead of vCache 0.10 (17.9%, 2.80%). 6,992 of 54,804 classes (12.8%, 20.3% of requests) share a bag of words with another class.

Classification: the label is the 8B model's own answer; it agrees with the 70B model in 82.0% (amazon 79.0%, commonsense_qa 64.3%, ecommerce 89.4%; `classif_noise.py`). The 70B rerun agrees with itself in 100.0%; exact duplicate prompts get the same 8B answer in 99.9% (5 of 6,326 differ).

Prior work: one web search returned "Synchronous Verified Semantic Caching: An Empirical Study" (arXiv 2611.40702), said to report from a blinded review of 150 pairs that LmArena labels are noisy above similarity 0.97. I have not read it and the id should be checked. Not found there (from the snippet): the mechanical cause, the size of the effect on static thresholds, the Search stream, the effect on vCache's entries.

What it enables: a corrected benchmark (the merge lists are in `lmarena.merged.json`, `search.merged.json`) and an evaluation rule "report the error of an exact-match cache first" (8.9% on LmArena). It also means section A11 of summary.txt ("vCache dominates static thresholds") is true only against the recorded labels.

### 2. On a warm cache the hit signal is the margin, not the similarity

LmArena, second half, canonical cache (`lm_signals.py lmarena orig`, n=31,898; nearest entry reusable in 93.4%):

| signal | AUC "nearest entry is reusable" | with corrected labels |
|---|---|---|
| similarity s1 | 0.291 | 0.600 |
| s1 - s2 (second nearest entry) | 0.968 | 0.931 |
| s1 - nearest entry of another class | 0.971 | 0.936 |
| prompt length | 0.457 | 0.372 |
| token overlap with the entry | 0.323 | 0.614 |

* Below 0.5 means the sign is reversed: the non-reusable neighbours are the near-identical twins, median similarity 0.977 against 0.945 for reusable ones.
* With a margin of 0.10 or more the neighbour is reusable in 99.8-100% of cases in every similarity bin from 0.70 up (n=553 to 6,698 per bin). With a margin under 0.02 it is reusable in 40-61%, whatever the similarity.
* Number equality and token overlap add nothing on LmArena.

As a policy (exact simulation, `margin/main.go`, whole stream, `margin.results.txt`):

| policy | hit rate | error recorded | error corrected |
|---|---|---|---|
| margin 0.10, no safeguard | 86.9% | 5.96% | 2.42% |
| margin 0.10, similarity floor 0.8 | 84.5% | 4.99% | 1.76% |
| static 0.90 (for scale) | 85.9% | 6.86% | 2.12% |
| margin 0.15, entry serves after 4 checked requests | 60.1% | 0.37% | 0.17% |
| margin 0.10, same | 64.5% | 0.67% | 0.41% |
| margin 0.10, same, second-neighbour version (no labels between entries) | 64.3% | 0.67% | 0.41% |
| vCache 0.03 | 43.6% | 0.34% | 0.14% |
| vCache 0.07 | 53.7% | 0.67% | 0.32% |
| vCache 0.10 | 57.2% | 0.82% | 0.41% |

* Without a safeguard the margin rule is no better than a static threshold: a wrong hit is never noticed, the competing entry is never stored, and the same error repeats for the whole class. The canonical-cache estimate (78.4% hits at 0.40%; second half 81.9% at 0.06%, `margin_canonical.py`) is what a cache with perfect knowledge of competitors would get.
* With vCache's own cold start (4 checked requests per entry) and then the margin instead of the fitted threshold: +16.5 points at 0.34-0.37% error, +10.8 points at 0.67%. Binomial standard error of a hit rate here is 0.2 points. One vCache seed.
* Limits, measured:
  * Search: no gain. AUC 0.667 (margin) against 0.675 (similarity); at a 1% budget the margin serves 1.8%, similarity 8.6% (`lm_signals.py search orig`).
  * New classes: on GSM-Symbolic, when the query's class is not in the cache and the nearest entry is its near miss, the margin cannot tell (AUC 0.61 against 0.991 for similarity; `margin_votedata.py`, n=3,600 decisions). On MMLU-Pro both are near 1.0.
  * So the margin answers "is another stored question almost as close?" and similarity answers "is this question stored at all?". They are different questions.

### 3. Consensus of cached answers: more hits than vCache and better answers than the model (Classification)

Rule: serve the majority answer of the K nearest stored requests when C of them agree and the K-th is at similarity >= T; otherwise call the model and store the request. No thresholds are learned, no verification calls. Exact simulation, whole stream, n=45,000 (`knnvote/main.go`, `knnvote_report.py`):

| policy | hit rate | error (served != model's own answer) | served: cache = 70B | served: model = 70B |
|---|---|---|---|---|
| 7 of 7 agree, T=0.70 | 34.4% | 0.79% | 96.43% | 95.34% |
| 5 of 5, T=0.75 | 28.0% | 0.92% | 95.16% | 93.81% |
| 5 of 5, T=0.70 | 41.4% | 1.49% | 94.77% | 93.39% |
| 5 of 5, no T | 49.6% | 1.68% | 94.91% | 93.78% |
| 5 of 5, T=0.80 | 13.9% | 0.36% | 95.57% | 94.64% |
| 5 of 5, T=0.75, served requests stored with the voted answer | 37.1% | 1.56% | 95.09% | 93.04% |
| 5 of 5, no T, same | 61.1% | 3.00% | 94.23% | 92.06% |
| vCache 0.015 | 21.7% | 0.76% | | |
| vCache 0.03 | 32.7% | 1.59% | | |
| vCache 0.05 | 39.6% | 2.51% | | |
| vCache 0.07 | 41.2% | 2.92% | | |
| static 0.94 | 18.2% | 0.32% | | |

* At the same error: +12.7 points over vCache at 0.8%, +8.7 at 1.5%, +16.9 at 1.6-1.7%. Below 0.5% error it loses to a plain static threshold.
* The served answer agrees with the 70B model more often than the 8B model's own answer on the same requests: +1.1 to +1.4 points (n=12,614 to 22,321 served; unpaired 95% half-width 0.4-0.6). On the canonical cache with a paired bootstrap: +1.77 [+1.40, +2.11], n=9,862 (`classif_noise.py`). Whole system against 70B: 82.54% with the cache against 81.98% without, while 49.6% of calls are skipped.
* The vote is what does it. Serving the single nearest neighbour at similarity >= 0.90 (the simulator then reproduces the recorded static run exactly: 21.9% hits, 0.86% error) gives answers that agree with 70B less often than the model's own: 90.05% against 90.87% (-0.8 points, n=9,845).
* When the nearest neighbour's answer differs from the model's own (4,092 cases, 18.2%), the 70B model sides with the cache in 37.7% and with the model in 54.3%. A good part of what vCache counts as cache error is the small model being unstable.
* Storing served requests with the voted answer (label propagation) does not blow up: 61.1% hits at 3.00% error against vCache's 41.2% at 2.92% (+19.9 points), and the whole system agrees with 70B in 83.30% against 81.98% for the model alone (+1.3 points) while 61% of the model calls are skipped. On served requests the gap grows to +2.1 to +2.2 points (n=16,677 and 27,490).
* Cost: it stores every miss, 22,679 to 32,386 entries (all 45,000 with label propagation) against 9,555 for vCache.
* It needs answers that can be compared exactly (label, letter, number). It is nearest-neighbour voting, which is old; new here is the measurement against a stronger model and the comparison with an error-bounded cache.

### 4. vCache's cold start is a large fixed tax

Recorded vCache runs, delta 0.05 (`coldstart.py`):

| | LmArena | Search | Classification |
|---|---|---|---|
| requests whose nearest entry has <4 observations (model must be called) | 27.2% | 60.8% | 38.0% |
| of the stream: such requests where the neighbour was reusable | 18.9% | 21.3% | 24.5% |
| entries with traffic that never reach 4 observations | 30% | 69% | 56% |
| cache entries that never receive any request | 27% | 46% | 34% |

Right after the 4th observation an entry serves 91% of its requests on LmArena, later only 25-53%: the entries that keep collecting observations are the troubled ones.

### 5. The GSM-Symbolic gate is a regex

`gate_lexical.py` on `output/votedata/*/gate.jsonl`:

| check (gsmsym, 3,600 pairs) | accepts paraphrases (n=1,200) | accepts near misses (n=1,765) | accuracy |
|---|---|---|---|
| LLM gate (6.2 s per check under load) | 99.3% | 0.62% (11) | 99.47% [99.22, 99.69] |
| same set of numbers | 86.7% | 0 | 95.56% [94.83, 96.28] |
| number overlap >= 0.6 and similarity >= 0.85 | 94.0% | 0 | 98.00% [97.53, 98.42] |
| similarity >= 0.93 | 98.2% | 3.85% | 97.50% |

MMLU-Pro (no near misses in the data): same numbers and similarity >= 0.80 accepts 87.9% of paraphrases and 0 of 1,440 unrelated pairs (gate 96.9%, 0). The paraphrases a regex loses are those that spell a number out ("4-sided" -> "four-sided"). Consequence: a regex in front of the gate removes 87-94% of gate calls with no false accept, and the data cannot show that an LLM gate is needed; that needs near misses with the same numbers and another question.

### 6. Cost belongs to the question on public data too; the cache is cost-neutral

LmArena carries the recorded latency of gpt-4o-mini for every request (`cost.py`):
* p90/p10 of latency 11.4x; the costliest 10% of requests hold 37% of the time.
* the class explains 72% of the variance of log latency (85% of log response length); 5% with shuffled classes.
* latency of the previous request of the class predicts this one: Spearman 0.71 (n=60,296); AUC 0.83 for "in the costliest 10%". This repeats Q10 with another model family.
* Null: hit rate and time saved are the same (static 0.95: 68.0% / 69.8%; vCache 0.05: 49.9% / 50.0%); hit rate by cost third 48.3 / 51.2 / 50.2%.

### 7. Long context (n=150, no thinking)

`longctx.py`, `longctx_views.py`:
* No "lost in the middle": F1 of the full prompt by position of the first answer occurrence 0.475 / 0.376 / 0.477 (n=71/38/22), Spearman -0.07 [-0.23, +0.11].
* Retrieval decides: BM25 keeps the chunk with the answer string in 91% / 81% / 64% of cases at ratios 0.5 / 0.25 / 0.1 (n=131, selections reproduced exactly); F1 is 0.47-0.54 when it is kept and 0.08-0.14 when it is lost. Plain truncation keeps it in 72% / 47% / 31%. For the embedding selector this cannot be checked: the kept chunks were not saved.
* The answer depends heavily on which part of the document is shown: median 5 different answers per question over the 15 recorded variants; some variant is fully right for 94 of 150 questions, the full prompt for 49. Oracle choice over variants 0.725 against 0.431.
* Agreement between two variants marks the right answers: full and embedding-0.25 agree on 88 questions with F1 0.585, disagree on 62 with F1 0.213; embedding-0.25 and llm-0.03 agree on 58 with F1 0.747.
* But voting does not give a significant gain: three cheap variants (47% of the tokens) 0.468 against 0.431, difference +0.037 [-0.025, +0.103]. Compression gains are not significant either (embedding-0.25: +0.033 [-0.023, +0.092]), and do not depend on prompt length (Spearman -0.07).
* Time: prompt processing is 55% of the wall time of the full runs. Per request it costs 0.6 s per 1,000 prompt tokens up to 8k and 0.9-1.0 s above (4 slots); with one slot 0.39 s per 1,000 (2,548 tokens/s). Four slots give 1.6x the aggregate prompt throughput, not 4x.

## Null results

* **Temporal structure** (`stream_structure.py`): none. Repeat gaps equal the shuffled stream (LmArena median 2,144 vs 2,144; Search 7,052 vs 7,062), burstiness -0.046 vs -0.048 shuffled, no drift. Class sizes are flat (LmArena median 20, max 24, top-100 classes cover 3.8% of requests). A hot set of 1,000 classes gives 30% hits on LmArena and 6.6% on Search. Recency, popularity, admission and eviction cannot be studied on these streams.
* **Pooled similarity threshold for the cold start**: no gain. In the exact simulation the pooled rule never activates on LmArena (49.9% hits with and without), because the twin classes keep the error above the target at any similarity. Tuned on the first half it serves +1.1 to +4.8 points with more wrong hits than the budget.
* **Ignoring "not reusable" verdicts at similarity >= 0.97** (as verifier noise): +0.8 points of hits (50.7%), corrected error 0.22% -> 0.28%. Twin classes are 9% of the traffic, so the ceiling is small.
* **Similarity floor 0.8 on vCache**: corrected error 0.22% -> 0.12% for 0.7 points of hits. Small but free.
* **Cost-aware caching**: no bias to exploit (finding 6).
* **Lexical checks on LmArena** (numbers equal, token overlap): no gain at any budget.
* **Margin on Search and on new classes**: no gain (finding 2).
* **Lost in the middle, prompt-length effect, voting over compressed variants**: not significant at n=150.

## Method ideas the data supports

1. **A corrected benchmark and a noise floor for error-bounded caches.** Merge identical-prompt classes (lists are ready), report the exact-match error first, and bound the error above that floor. Effect measured: recorded errors of static thresholds fall 6x to 30x (4.96% -> 0.81% at 0.95, 1.95% -> 0.06% at 0.99); the gap to vCache at 0.45% error goes from "unreachable" to 10 points and may close (audit). It fits the vote-cache line directly: a contradictory label at similarity 1.0 on a public benchmark does to vCache what a model that changes its mind does. Risk: a judged relabel of the remaining pairs is needed (my audit is 40 pairs per policy, one reader); the noise may be partly known (2611.40702).
2. **Consensus cache for workloads with comparable answers** (classification, multiple choice, numeric). Simulated: +9 to +17 points of hit rate over vCache at equal error above 0.8%, and +1.1 to +1.4 points of agreement with a stronger model on served requests (with label propagation: +20 points of hit rate at 3% error and +1.3 points for the whole system). Risk: one stream; 2-3x more stored entries; worse than a static threshold below 0.5% error; reviewers will call it nearest-neighbour classification unless the "cache is more accurate than its model" result carries the paper.
3. **Margin after probation.** Keep vCache's 4 checked requests per entry, then decide by s1 - s2. Simulated: +11 to +16 points of hit rate at equal error on LmArena. Risk: no gain on Search, blind to new classes (needs a similarity test beside it), one embedding model, one stream where it works. Weakest of the three.

Also cheap and safe: a number regex in front of the LLM gate (finding 5).

## What data would settle the open questions

* LLM-judged relabel of the high-similarity cross-class pairs: about 520 pairs on LmArena (static 0.95 residual) and a sample of 500 on Search. Needs the GPU, under an hour of yes/no calls. It turns the audit into a number.
* The margin and consensus simulations on a second embedding column (e5, text-embedding-3-small are in the parquet) and several vCache seeds.
* A stream with real arrival order and skewed popularity; the three streams here are shuffles with flat class sizes.
* Near misses that keep the numbers and change the question, to test the gate honestly.
* The kept chunk ids of the embedding compressor, to check evidence retention; and n >= 500 for any long-context claim.
* For the consensus rule on reasoning tasks: a stream where different requests share an answer space (classification with a thinking model), with gold labels.

## Files

Scripts: `stream_structure.py`, `twins.py`, `noise_floor.py`, `noise_impact.py`, `audit_residual.py`, `audit_merge.py`, `peek_errors.py`, `lm_signals.py`, `margin_canonical.py`, `margin_online.py` (upper bound only), `margin_votedata.py`, `coldstart.py`, `eval_steps.py`, `classif_noise.py`, `knnvote_report.py`, `gate_lexical.py`, `cost.py`, `longctx.py`, `longctx_views.py`, `lib.py`. Go: `schema/`, `dump/`, `knn/`, `sim/`, `margin/`, `knnvote/`. Each script's output is next to it as `*.out`; `margin.results.txt` and `knnvote.results.jsonl` hold the exact simulations.

Dumps here are 268 MB (`*.meta.jsonl` 172 MB, `*.knn.jsonl` 67 MB), untracked; `dump` rebuilds the first in a minute, `knn` the second in about 30 minutes on 20 cores.
