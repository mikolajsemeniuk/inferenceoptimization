# The sweet spot: brief of the search

State on 2026-12-29, kept current from round 130 on. This file is the state of the search for a selection method built on the sweet spot. The main session keeps it current; the `ideator` and `miner` subagents read it in full. Section 0 says what the search is from round 144 and holds the map of workloads; where it disagrees with a later section, section 0 is right. Sections 1-4 say where we stood after round 143, 5 why earlier attempts died, 6-7 what could be used, 8 which questions may be touched, 9 lists every earlier attempt.

Common setting of the numbers unless a line says otherwise: Qwen3-8B Q8_0, llama.cpp b12444 (the old reference), `--kv-unified`, 12 workers, LongBench HotpotQA + 2WikiMQA + MuSiQue (one question per document of 6-17 thousand tokens). "Grid" = 300 questions in `output/explore/reread/`, "fresh" = 300 others in `output/explore/held/`; both are tuning data now. Intervals are 95% bootstrap over questions; with 300 questions, differences under about 3 F1 points are noise.

## 0. What this search is, from round 144

Owner's decision, 2026-12-29 (evening), written by the owner's session. The method has to be built ON the rule: a better way to select, by relevance to the question, the part of a long document that the model reads. Rounds 130-143 went around the rule (recipe P of section 2 shows the beginning of every article, with the question ignored), and the owner rejected the result as the method. The rules are in `CLAUDE.md`, section "Built on the sweet spot: three conditions":

1. Selection by relevance is the core of every candidate. A view built without the question may be one part of a recipe, never its core and never the element of ours.
2. Every test has two blind arms: the candidate's pipeline with its selector replaced by `lead` (the beginning of every part of the document in equal shares) and by `random` (passages drawn at random), same number of tokens. The candidate must beat both.
3. A claim stands only on workloads where selection matters (class A or B of the map below), and in the end on two kinds of documents.

What this changes in this file:

* **The recipe (section 2) starts again from the plain rule**: passages of about 100 words ranked by bge-m3, 3000 tokens, under the best fixed answer mode of the workload. Recipe P is not the recipe. It stays as a fixed arm of the multi-hop line (`rcards-900-700`), and its one element of ours (a stop on "the answer string stands in the text" is safe only after a view that omits no article) stays as a fact and as a wall for stop rules on selected views.
* **Every multi-hop set is tuning data and class C**: LongBench grid and fresh, `a1`, `a2`, `b/a1`, `b/a2`, `sealed`. No acceptance and no confirmation is decided on them.
* **Rows below that rest on the beginnings of Wikipedia articles describe the dataset, not long documents** (section 6: the openings hold the answer as often as any selection; section 3: the `lead`, `flat`, `card` arms). They are the reason for the blind arms. Do not start an idea from them.
* **The first job is the map.** No ideator is started before the map holds four workloads besides the multi-hop questions.

### The map of workloads

One row per workload; F1 unless the row says otherwise; terse steps with the question before and after the text unless the row says otherwise. Class A: the rule beats both blind arms by 5 points or more and loses less than 5 to the full document. Class B: it beats both blind arms by 5 or more and loses 5 or more to the full document. Class C: a blind arm comes within 5 points of the rule.

| workload | document tokens | questions | full document | rule 3000 / 2000 / 1000 | BM25 3000 | `lead` 3000 / 1000 | `random` 3000 / 1000 | rule minus best blind arm, 3000 | full minus rule | class |
|---|---|---|---|---|---|---|---|---|---|---|
| multi-hop over Wikipedia, `a1` (terse steps, question once) | 6-17k | 300 | not run in this mode | 0.627 / 0.611 / - | - | 0.644 / 0.591 | not run on these sets; old run (b12444, direct answer, a quarter of the document, 150 questions): rule 0.464, random 0.308 | -1.7 [-5.6, +2.4] against `lead`; pooled with `a2` -2.6 [-5.5, +0.3] | about 0 with thinking on the old sets; not measured on b13793 | C |
| multi-hop over Wikipedia, `a2` (same mode) | 6-17k | 262 | not run in this mode | 0.627 / 0.619 / - | 0.631 | 0.663 / - | not run | -3.6 [-7.8, +0.7] | | C |
| **long articles: LooGLE shortdep** (`loogle`) | median 18k | 150 (16 documents) | 0.569 | 0.542 / - / 0.547 (500: 0.536) | - | 0.257 / - | 0.247 / - | +28.5 [+22.2, +34.8] | +2.7 | **A** |
| **conversations over many sessions: LoCoMo** (`locomo`) | 22k | 150 (3 conversations) | 0.448 | 0.422 / - / 0.434 (500: 0.374) | - | 0.210 / - | 0.151 / - | +21.2 [+15.4, +27.0] | +2.6 | **A** |
| **contracts: CUAD, copy the clause** (`cuad`) | 15k | 150 (27 contracts) | 0.651 | 0.641 / - / 0.571 (500: 0.500) | - | 0.345 / - | 0.361 / - | +28.0 [+22.6, +33.4] | +1.0 | **A** |
| **scientific papers: COVID-QA** (`covid`) | 11.5k | 150 (22 papers) | not run | 0.398 / - / 0.432 (500: 0.420) | - | 0.203 / - | 0.242 / - | +15.6 [+10.8, +20.7] | running | **A** (no sealed set possible: 452 questions in all) |
| **meetings: full QMSum, specific questions** (`meet`), judge score | 14k | 151 (22 meetings) | 0.562 | 0.530 / - / 0.495 | - | 0.409 / - | 0.409 / - | +12.1 [+8.1, +16.1] | +3.2 [+0.0, +6.3] | **A** |
| **government reports: GovReport-QS** (`gov`), F1 of sentences, judge pending | 13k | 150 (54 reports) | 0.326 | 0.314 / - / 0.316 | - | 0.294 / - | 0.268 / - | +2 | +1.2 | not decided |
| **assistant chats: LongMemEval cut to 20k** (`longmem`) | 20k | 150 | queued | 0.546 / - / - | - | 0.277 / - | 0.208 / - | +26.9 [+18.7, +35.0] | | **A** |
| **long-dependency questions: LooGLE longdep** (`ldep`: evidence is 2-7 pieces far apart; order, comparison, count, cause) | 26k | 170 (21 documents) | 0.393 | 0.361 / - / - | - | 0.284 / - | 0.258 / - | +7.7 [+2.2, +13.1] | +3.2 [-2.7, +9.3] | **A** |
| **quoting, articles** (`logq`: the questions of `loogle`, gold = the annotated evidence) | 18k | 150 | not run | 0.711 / - / - | - | 0.229 / - | 0.255 / - | +45 | | **A** |
| **quoting, conversations** (`locq`: LoCoMo, gold = the evidence turns) | 22k | 320 | not run | not run | - | not run | not run | the selected line alone 0.578 beats the 8B on 500-1500 tokens (0.51-0.53) | | not claimed |
| **quoting, papers** (`covq`: COVID-QA, gold = the sentence that holds the annotated answer; tune 257, acc1 112, no sealed) | 11.5k | see changelog 06:50 | | | | | | | | A expected |
| very long chats: the whole LongMemEval haystack (`longxl`) | 106k (does not fit a slot) | 100 tune, 170 + 170 acc | impossible | to run | | | | | | to measure; answer string in 500 / 1000 / 3000 tokens of bge-m3 0.53 / 0.73 / 0.87; embedding a cold document costs about 4 s |
| stories: full NarrativeQA (`narr`) | 31k | 150 | queued | queued | | queued | queued | | | to measure |
| assistant chats: LongMemEval, haystack cut to 20k (`longmem`) | 20k | 150 | | queued | | queued | queued | | | to measure |
| meeting transcripts: QMSum (145 questions, answers are summaries), logs, multi-hop `long30` | | | | | | | | | | optional |

How the rows were made (2026-12-29 21:25-22:30 UTC, b13793 with the draft head): question sets `datasets/sel/<workload>/{tune,acc1..,sealed}.jsonl` (`scratch/sel/build.py`), first pass on 150 tuning questions, no document in two splits; budgets are real tokens; rows in `output/explore/sel/map.jsonl`, label `workload:mode:arm:engine`; table by `scratch/sel/tab.py`. The full document stood in the prefix cache with the question after the text only. `random`, `lead` and the rule take 1.15-1.25 server seconds per question with cached vectors, plus 0.42 s to embed a cold document. The F1 of these workloads is low also for good answers (gold answers are sentences or lists), so compare arms, not levels.

**What the map says.** On four kinds of documents the rule holds and selection is what makes it hold: it beats both blind arms by 16-28 points and stays within 1-3 points of the full document. No workload of class B so far. So a method wins here on tokens and server time (the same accuracy from less), or on accuracy at a much smaller budget. The share of a question's gold evidence that stands in the selected text (offline, tuning questions; evidence is annotated in all four sets):

| selector | loogle 500 / 1000 / 3000 | locomo | cuad | covid |
|---|---|---|---|---|
| bge-m3 passages (the rule) | 0.79 / 0.87 / 0.95 | 0.70 / 0.80 / 0.91 | 0.49 / 0.61 / 0.83 | 0.75 / 0.84 / 0.93 |
| BM25 | 0.79 / 0.85 / 0.94 | 0.59 / 0.68 / 0.81 | 0.45 / 0.56 / 0.77 | 0.78 / 0.85 / 0.95 |
| rank fusion of both | 0.84 / 0.92 / 0.96 | 0.74 / 0.81 / 0.91 | 0.52 / 0.64 / 0.84 | 0.77 / 0.87 / 0.95 |
| published cross-encoder bge-reranker-v2-m3 over all passages | 0.89 / 0.93 / 0.96 | 0.86 / 0.89 / 0.96 | 0.60 / 0.71 / 0.86 | 0.87 / 0.92 / 0.96 |
| the same over the best 40 of BM25 only (no embedding) | 0.89 / 0.94 / 0.97 | 0.79 / 0.82 / 0.84 | 0.60 / 0.72 / 0.82 | 0.87 / 0.91 / 0.95 |
| `lead` / `random` at 3000 | 0.13 / 0.14 | 0.25 / 0.12 | 0.25 / 0.26 | 0.34 / 0.35 |

In the order of the cross-encoder the tokens needed for the whole evidence are extremely unequal (quartiles 25 / 50 / 75 / 90%): loogle 119 / 132 / 216 / 595; locomo 115 / 128 / 370 / 1709; covid 137 / 155 / 276 / 603; cuad 137 / 592 / 2947 / 8558. For most questions one passage is enough, and the rule sends 25.

**The answers, small budgets (F1, 150 questions).** Cross-encoder 500 / 1000: loogle 0.563 / 0.566, locomo 0.448 / 0.447, covid 0.438 / 0.414, cuad 0.560 / 0.597. So **for questions about one fact 500 tokens are enough** (even 500 of bge-m3 nearly are) and 3000 is six times too much; contracts lose 8.1 [3.9, 12.2] at 500 and 4.4 [0.9, 8.0] at 1000. `ce-500` reads and answers in about 0.29 s per question (locomo, clean clock pending), the rule in 1.15 s, both without the selector.

**Where room is left (against the best fixed arm):**

| place | numbers | note |
|---|---|---|
| contracts at 500-1000 tokens | 0.560 / 0.597 against 0.641 for the rule at 3000 and 0.651 for the full contract | the clause is missing (evidence 0.60 / 0.71); in cross-encoder order a quarter of the questions needs more than 2947 tokens, half less than 592 |
| list questions in conversations (LoCoMo category 1 with evidence in several sessions; 13% of questions) | full document 0.52, `ce-500` 0.34, the rule 0.35 | the pieces stand in many sessions, one turn each. With single turns as the unit (score = half turn, half its passage) evidence at 500 / 1000 tokens 0.64 / 0.76 against 0.58 / 0.65 |
| "when" questions in conversations (20%) | evidence kept in 94%, F1 0.39 (`ce-500`), 0.24 (full) | the date line of the session is not selected; round 145 |
| meetings | rule 0.530, full 0.562 (judge), 1000 tokens 0.495 | evidence is a contiguous block of discussion; the rule keeps 52% of it at 3000 tokens, a score that takes the best of the passage and its windows 73%, yet the answers gain only +1.3 [-1.3, +4.1] (round 146) |
| server time at 500 tokens | reading about 0.2 s, writing 0.1 s; embedding a cold document 0.42-0.7 s; cross-encoder on 20-40 BM25 passages about 0.1-0.2 s (modelled) | the selector is now the larger half of the cost |

Offline dead ends (do not propose again): HyDE (a hypothetical passage as query) adds nothing over the cross-encoder except +3.6 on contracts; subtracting the mean vector of the document hurts; subtracting the mean question = cutting the template by hand (round 144); neighbours, windows, segment extraction and rank fusion of windows help only meetings and reports and cost the fact workloads 1-15 points, a maximum over standardised scales costs them nothing; a budget from the score gap before reading.

**The line after rounds 144-151 (2026-12-30 02:40 UTC).** Known parts now reach the full document on every workload: 500 cross-encoder tokens with "none" allowed 0.596 on articles; 500 tokens with the date line above every passage 0.501 on conversations (full 0.448); lines of about 40 words ranked with their clause heading in contracts 0.587 / 0.622 / 0.658 at 500 / 1000 / 1500 tokens and 0.50 / 0.71 / 0.84 s (full contract 0.651, rule 0.641 at 1.47 s). Clocked selector cost per question: BM25 0, cross-encoder on 20 passages 0.09-0.12 s, on their lines 0.14-0.17 s, embedding a cold document of 15-22k tokens 0.57-0.78 s.

**Ceiling of any selector** (gold passages first) over `ce-500`: contracts +15.1, long-dependency questions about +5 (terse) and +7.5 (thinking, against the rule), conversations +3.1, articles +2.5. Against the line above, contracts keep about 5-9 points at 500-1000 tokens; everywhere else a better selector alone is worth less than 5 points.

**Walls found in rounds 144-151.** (a) Evidence is not answers: 4-20 more points of evidence gave 1-2 points of answers in meetings, reports and long-dependency questions; only in contracts is the slope 0.35-0.4. (b) No signal before reading sets the amount per question: missing evidence stands deep in the ranking, so flagged questions gain less per token than the fixed budget gives. (c) Pointing (numbers of passages) without reasoning is imprecise. (d) A refusal ("none") is always right but catches a quarter of the empty views. (e) Every way to put an address (date, speaker, heading) into the choice ties with writing it in front of the passage, which is published. (f) A cleaner query (mean question, parts of the question) ties with cutting the template or with sub-queries.

**After rounds 152-155 (05:20 UTC).** New fixed arms: on assistant chats the pool of the user's own turns, both speakers only when the question asks what the assistant said (published: MemPalace), 0.617 at 500 tokens on 290 new questions (lines of both speakers 0.591, passages 0.555); on tasks whose answer is a QUOTED place (gold = annotated evidence, workloads `logq`, `locq`) the first line of the cross-encoder without any LLM: articles 0.70 at 0.21 s against 0.72-0.73 for the 8B at 0.55-0.84 s, conversations 0.578 against 0.51-0.53. Clocked cheap selector: BM25 (best part of the question) -> one cross-encoder pass over the lines of 30 passages with their heading, 0.21-0.26 s.
Dead: the margin of the selector decides whether the 8B is called, or how much it reads (acceptance: contracts +0.7 [+0.2, +1.4] over the equal-time mixture of fixed arms, articles -0.3 [-2.1, +1.4]; the published cut on the top score is better); time gaps or resolved dates written on the chosen pieces; the speaker named in the question as a filter on human dialogues and meetings. Tuning gains of +8.0, +1.6 and +1.9 shrank to +2.7, -0.3 and about +1.

**The best lead (rounds 156, 158; 06:50 UTC): the ranking opens the answer.** The order of the selector is normally forgotten once the lines stand in document order, and the reader spends about 50 tokens finding the place again. Written by the gateway as the opening of the answer it is worth +2.9 [+1.7, +4.1] on 1230 new questions of three kinds (articles, papers, conversations; F1 of the quote). Random pointers lose 5-12 points, so the ranking does the work. Limits: quoting tasks only; two fixed pointers hurt in contracts at 1500 tokens (-4.6), pointers gated by the score do not (-0.1). Not run: tasks with a short answer (loogle, covid, locomo as they are), 1000-1500 tokens with gating on articles, a thinking reader (pointer at the start of the thought), the sealed sets (logq 580, locq 612, cuad 651 untouched).

**Rival to beat on these workloads (published parts):** a cross-encoder with a small fixed budget (arms `ce-500`, `ce-1000`; `ce-250` running). An idea has to beat the best of them, not only the plain rule. A known weak spot of all selectors: CUAD (17% of the clauses missing at 3000 tokens; F1 near 0 when the clause is missing), and lists or counts in LoCoMo.

Offline check of a selector without any GPU: `rec(d, text)` in `scratch/sel/w.py` returns the share of the gold evidence that stands in a text; `scratch/sel/off1.py`, `off2.py`, `off3.py` show its use; vectors and cross-encoder scores of the tuning questions are cached under `scratch/sel/vec/` (functions `dense`, `bm25`, `ce`).

## 1. The rule

About 3000 tokens of selected passages are enough for a thinking model: the F1 of the full document is kept and the wall time at 12 workers falls 2.45-2.6x. The cause is the re-read tax: every generated token re-reads the prompt of every busy slot (`step_ms = 36.1 + 0.34 k + 0.629 k C` on b13793; k generating slots, C thousands of context tokens per slot).

Selection: the document is cut into passages of about 100 words, bge-m3 scores each against the question, the best ones are kept up to the budget (`pkg/promptcompress`, arm `embedding-b3000`).

| arm (thinking) | prompt tokens | F1 grid | F1 fresh | difference to full, fresh | wall s for 300 questions (grid / fresh) |
|---|---|---|---|---|---|
| full document | 12,600 | 0.642 | 0.596 | | 5556 / 5269 |
| 4500 tokens | 4770 | 0.650 | not run | | 2256 / - |
| 3000 tokens (the rule) | 3270 | 0.659 | 0.596 | -0.0 [-3.7, +3.6] | 2122 / 2154 |
| 2000 tokens | 2230 | 0.593 | 0.583 | -1.3 [-5.0, +2.2] | 1890 / 2037 |
| 1000 tokens | 1160 | 0.530 | not run | (grid: -11.2 [-16.0, -6.4]) | 1775 / - |
| half of the document | 6300 | 0.648 | 0.616 | +2.0 [-1.0, +4.9] | 3026 / 3189 |
| a quarter | 3200 | 0.612 | 0.587 | -0.9 [-5.0, +3.2] | 2193 / 2466 |
| a tenth | 1330 | 0.552 | 0.464 | -13.2 [-18.2, -8.0] | 1737 / 2021 |

What must be known before the rule is used as a baseline:

* Measured on the old engine and layout. An estimated 17-27% of the full-document time is the mixed-batch tax of `--kv-unified` on b12444; without it the rule gives about 1.85x. The rule has to be clocked again on b13793.
* At 4 workers the gain is 1.31x, at one worker 1.11x (48 questions, one small run).
* Do not use: "a token budget beats a ratio" (+4.7 on the grid, +0.9 on fresh questions); "4500 tokens at low load" (no sign in a clocked check); "slower on an idle server" (model output; the clock showed 1.07-1.11x faster); "oracle headroom 0.703" (the best of two equal arms already gives 0.706).
* Where the loss below 3000 tokens starts is not settled: 2000 tokens lose 4.9 on the grid and 1.3 on fresh questions.

## 2. The recipe

The recipe is what the method consists of today. A change joins it by step 7 of the loop.

| part | what it adds | published or ours | measured |
|---|---|---|---|
| **(from round 158, only on tasks that quote a place)** the ranking opens the answer: when the top line score is above 0, the gateway writes `Reasoning: The answer stands under "<heading>", at "<first 8 words>" ...` for every line within 1.5 of the best (at most 4) as a prefill, the model writes only the quote | +3.5 [+2.0, +5.0] on 798 new questions about articles over the same pipeline, +3.5 over the best fixed budget, 45 written tokens instead of 81, total time -17%; papers +4.1 [+0.4, +7.8] (112); conversations +1.0 [-0.9, +3.0] and below the bare line; contracts equal at 12% fewer tokens | NARROW: ours is the pointer built from the ranks without a model, given as the opening of the answer; the same pointer in the question is 2.2 [1.1, 3.4] points worse over three kinds | `r156.jsonl`, `scratch/sel/pre156.py`, not confirmed on sealed questions |
| passages of about 100 words, scored by bge-m3 against the question | the selection itself | published (dense retrieval) | every arm above |
| budget of about 3000 tokens | 2.45x wall at equal F1 against the full document | technique published; the number and its growth with busy slots are our measurement | grid and fresh |
| thinking on the selected context | +14 F1 over the direct answer | published | grid and fresh |

Until 2026-12-29 18:43 UTC the recipe was the rule (table above). Since then it is P below, with one element of ours (part 4); its gain over the rule is measured on `sealed`.

Recipe P (`rcards-900-700`, round 141), measured on 580 new questions (`b/a1`, `b/a2`) on 2026-12-29; no embedding model, no thinking:

| part | published or ours | what it adds on `b` |
|---|---|---|
| 1. from the question alone one line of 2-3 sub-questions, kept in the prompt before and after the text (`form`) | published (2211.03277, 2602.04853, MAGNET 2612.16618) | on 3000 bge-m3 tokens +1.5 [-0.6, +3.7] over the question on both sides here, +2.5 [+0.4, +4.6] on `a1`+`a2` |
| 2. card of 900 tokens: the opening of EVERY article, no article dropped; 3x the length for articles named in the question and their title-link neighbours | openings and links published (DetouR 2611.19967) | the longer openings add nothing when a fetch follows for every question (-0.5 [-2.8, +1.8], rounds 138, 139 failed); with the receipt about +1 |
| 3. terse steps over the card | published | |
| 4. receipt: when the answer string stands in the card (yes/no exempt, "not mentioned" = no receipt) it is served | the check is published (TASR 2606.13814); OURS: it is a safe stop only because the first view omits no article | 0.32x less time and +1.9 [+0.0, +3.9]; over a random stop +1.5 [+0.3, +2.8]; the same check on a view that drops articles -2.5 [-4.3, -0.6], interaction +4.4 [+2.0, +6.8] |
| 5. without a receipt (18%): 700 tokens by BM25 on question + sub-questions + steps, appended to the same prefix; terse steps again | published (ITER-RETGEN 2305.15294) | first answers there 0.286, second 0.365 |

Accepted on 2026-12-29 18:43 UTC and cut back to a configuration at 21:03 UTC (round 141; live clock on `b/a2` 0.685 at 0.630 s against 0.673 at 0.948 s for R). With the first view chosen by bge-m3 the receipt loses 2.5 points [-4.6, -0.5]; interaction +4.5 [+1.6, +7.4].

P: F1 0.686 at a modelled 0.643 s (replayed on the clocked rows of the always-fetch version R, 0.667 at 0.95 s). Against 3000 bge-m3 tokens with the sub-questions (`form-3000`, 0.675 at 1.26 s) +1.1 [-1.6, +3.8] at 0.51x; against one reading of the card of 1600 tokens (0.660 at 0.76 s) +2.6 [+0.2, +5.0]. The confirmation on `sealed` and its criteria: changelog, `## POTWIERDZENIE na sealed`.

**Confirmation on `sealed` (750 questions, clocked, 2026-12-29): NOT CONFIRMED, four of five criteria passed.** Recipe minus arm:

| arm | F1 / s | recipe - arm | time of the recipe |
|---|---|---|---|
| recipe P (`rcards-900-700`) | 0.674 / 0.609 | | |
| the rule, `think-3000` | 0.663 / 3.198 | +1.1 [-1.6, +3.9] | 0.19x |
| `form-3000` / `qboth-3000` | 0.657 / 1.261, 0.644 / 1.174 | +1.7 [-0.7, +4.3], +3.1 [+0.5, +5.8] | 0.48x, 0.52x |
| `flat-1600` (fastest fixed arm) | 0.635 / 0.637 | +3.9 [+1.7, +6.3] | 0.96x |
| `fcard-1600` (known parts, one reading) | 0.677 / 0.751 | -0.3 [-2.4, +1.7] | 0.81x |
| without the receipt (always fetch) | 0.677 / 0.931 | -0.2 [-1.9, +1.4] | 0.65x |
| random stop at the same rate (replay) | | +1.1 [-0.1, +2.3], FAILED | same |
| without receipt and fetch: one reading of the card (`fcard-900`, clocked after the plan) | 0.668 / 0.534 | +0.7 [-0.9, +2.3] | 1.14x |
| without the sub-questions | 0.657 / 0.496 | +1.7 [-0.2, +3.7] | 1.23x |
| without the links (equal openings) | 0.650 / 0.613 | +2.5 [+0.6, +4.3] | 0.99x |
| without the exhaustive view (receipt on bge-m3 passages, replay) | 0.608 | +6.6 [+3.9, +9.3] | about the same |

**The simplest strong arm is one reading: sub-questions + linked card (`fcard-900`, `fcard-1600`), known parts only.** Between these two at equal time P adds +0.4 [-1.2, +1.9]. P is a configuration, not a method: our element is real (interaction +4.4 [+2.1, +6.8]) but worth about one point (pooled with `b` over a random stop +1.3 [+0.4, +2.1]).

New wall, from the same rows: once the first view omits no article, a second reading adds almost nothing (questions with a receipt 0.752 -> 0.742, without 0.257 -> 0.337 on 1330 questions), so every stop rule looks safe and none can gain much. Room for a stop rule exists only where the second reading helps: MuSiQue, or documents whose answers are not in the openings (not measured).

Measured candidates that are not in the recipe:

* Terse steps instead of thinking ("write 2 or 3 very short steps, then the answer"): fresh 0.574 at 54 output tokens, -2.2 [-5.4, +0.9] against thinking, at 1.72 server seconds per question against about 7.2 (4.2x). Published (Chain of Draft). A fixed arm of the line.
* A published draft head (DFlash2, drafts of 7) on thinking over about 3300 tokens at 12 slots: on b13793 175.5 -> 112.6 s for 48 questions (1.55x) with `--kv-unified -b 2304 -ub 768`, thoughts cut at 512; with `-b 9216` 104.9 s. It is part of the server configuration of every arm since round 130.
* NVFP4 weights: 1.19x, 1.23x under the head (91.7 s, the fastest known stack); accuracy on selected context not measured. Q4_K_M under the head gives only 1.04x. Quantised KV under the head costs 19-24%.
* Q4_K_M weights: +23% speed on 3000 tokens and -3.7 points [-6.9, -0.7]; on the full document +14% and -0.1. The parts collide.
* Quantised KV on b13793: context coefficient 0.530 (q8_0) and 0.475 (q4_0) against 0.629; on 3000 tokens that is a few percent of a step. Accuracy with quantised KV on long documents was never measured.

## 3. The line of fixed arms

Server seconds per question = wall time / questions at 12 workers.

| workload | arm | score | server s per question |
|---|---|---|---|
| LongBench multi-hop, fresh | thinking, full document | 0.596 | 17.6 |
| | thinking, 3000 tokens | 0.596 | 7.2 |
| | thinking capped at 350 / 700, 3000 tokens | 0.573 / 0.587 | latency 1.45-1.78x lower than uncapped |
| | terse steps, 3000 / 2000 / 1500 / 1000 tokens | 0.589 / 0.536 / 0.529 / 0.497 | 1.72 / 1.19 / 0.91 / 0.68 (clocked, about 90% is reading) |
| | direct answer, full document (grid) | 0.502 | not clocked alone |
| | notes of 150 words written from the full document, then thinking on the notes | -1.4 [-4.9, +2.2] against full | slower than 3000 tokens when the document is cold |
| QuALITY, 6.2k tokens, 18 questions per cached document | direct / terse / one thought per 10 questions / thinking | 0.755 / 0.766 / 0.797 (0.747 on fresh documents) / 0.806 | 0.22 / 0.56 / 1.34 / 5.85 |
| | 1500 retrieved tokens instead of the cached document | 0.758 | slower and no better than the cached document |
| NarrativeQA + QMSum, many askers of one document | 3000 selected tokens against the full document | -3.1 [-5.8, -0.6] on NarrativeQA | both halve the time of own copies and tie |

**The line on the reference b13793 with the draft head** (300 new multi-hop questions `a1`, 100 per task, 12 workers, clocked, cached embeddings: add 0.42 s for every arm that embeds a cold document):

| arm | F1 | server s per question |
|---|---|---|
| thinking, half of the document | 0.684 | 5.73 |
| thinking, 3000 tokens (the rule) | 0.664 | 3.18 |
| terse, openings of all articles, 3000 tokens (question ignored, no embedding) | 0.644 | 1.27 |
| terse, 3000 / 2000 selected tokens | 0.627 / 0.611 | 1.28 / 0.89 |
| terse, openings of all articles, 2000 / 1000 tokens | 0.605 / 0.591 | 0.87 / 0.48 |
| terse, 1000 tokens + 1000 more chosen by the first steps (round 133) | 0.640 | 1.05 |

Second set (262 new questions `a2`, 100 / 100 / 62 per task, same server with `--cache-ram 0`), terse steps without thinking, F1 / server s per question:

| arm | F1 | s |
|---|---|---|
| **question and a form of its hops before AND after 3000 bge-m3 tokens (`form-3000`, round 137)** | 0.715 | 1.26 |
| question before and after 3000 bge-m3 tokens (`qboth-3000`, known) | 0.684 | 1.18 |
| linked card 900 + steps + 700 fetched (`cards-900-700`, round 139) | 0.680 | 0.82 |
| openings of all articles, 1600 / 2000 / 3000 tokens (`flat-1600`, `lead-N`) | 0.660 / 0.669 / 0.663 | 0.64 / 0.78 / 1.17 |
| model names the articles to open (`pick-900-700`) | 0.656 | 0.71 |
| two portions by bge-m3 / BM25 (`hops`, `bms`) | 0.643 / 0.647 | 0.87 / 0.83 |
| BM25 passages 3000 / bge-m3 3000 / 2000 | 0.631 / 0.627 / 0.619 | 1.14 / 1.18 / 0.80 |

Arms with bge-m3 pay another 0.42 s for a cold document; `flat`, `lead`, `card`, `bm` do not.

On `a1` with `--cache-ram 0`: `form-3000` 0.666 at 1.24 s, `qboth-3000` 0.647 at 1.18, thinking 0.657 at 3.13, `terse-3000` 0.627 at 1.15, form + openings 1600 tokens 0.641 at 0.77, form + linked card 1600 tokens 0.653 at 0.76. Pooled over `a1` + `a2`: form over terse +6.2 [+3.5, +8.9], form over the question on both sides +2.5 [+0.4, +4.6]. **So the terse arm with a written decomposition now reaches the thinking rule at 0.40x of its time: any idea has to beat THIS arm.**

Here thinking beats terse steps on 3000 tokens by 3.7 [0.8, 6.6], on 2WikiMQA by 6.4. With the head the thinking rule costs only 2.5x of the terse answer (4.2x without).

On the reference b13793 so far: the step law (above), cold reading of about 3300 tokens with terse answers 1.50-1.59 server seconds per question at 12 workers in every layout but `--kv-unified -ub 2048`, MMLU-Pro accuracy unchanged within noise. The LongBench line itself is not measured there yet.

## 4. Where the rule leaves room

A method needs a gap of about 8 points, or 20% of server time, between the arm it starts from and the arm it tries to match.

| place | gap | state |
|---|---|---|
| multi-hop, between terse steps on 3000 tokens and thinking on anything | 2.2 points on b12444, 3.7 [0.8, 6.6] on b13793 (`a1`) | little room; twelve attempts died here (rounds 130, 131 the last) |
| multi-hop, between 1000 and 3000 tokens | 13 points with thinking (0.530 -> 0.659), 9 points with terse steps (0.497 -> 0.589), for 2.5x of the reading | room BELOW the rule: the accuracy of 3000 tokens at the cost of 1000-1500 |
| multi-hop, missing answer passage | the passage with the answer is kept for 67 / 74 / 81 / 87.5% of questions at 1000 / 1500 / 2000 / 3000 tokens; F1 is 0.58-0.68 with it and 0.19-0.24 without | better selection at the same budget is worth up to about 5 points at 3000 tokens and 14 at 1000 |
| NarrativeQA | 3.1 points lost by the rule | small; the kind of document matters, not its length |
| QuALITY | 4.8 points lost by retrieval; thinking adds 4 over terse steps | small |
| contracts (CUAD), logs, documents of 30-100 thousand tokens, a chat whose history grows, SQL schemas (BIRD: thinking 20.7% against 10.8-14.4% on 29 questions only) | not measured | measure first |
| under a draft head | reading becomes 54% of the wall, so a shorter context is worth more and the rule may move | not measured |

## 5. Walls

Why the earlier attempts died, from the 115 entries of section 9 (54 tests that failed, 61 ideas found published). One entry can hit several walls. An idea must say which wall it could hit and why it does not.

1. The core is already published or already merged into an engine; only a measurement or a thin variant was left. Hit by 65 of 115 entries (one entry can hit several walls). Best number: Closed-Book Thinking (notes, then the document KV is hidden): untrained 86.9 against 86.9 at 0.24x modelled decode time.
2. A control without our element (random groups, the plain question as query, a plain window, ordinary chat, the task name) does as well or better. Hit by 18 of 115 entries (one entry can hit several walls). Best number: grouping questions by evidence position against random groups: +0.4 points [-1.9, +2.6], time ratio 0.99 [0.86, 1.16].
3. No cheap signal says which question lacks context or needs thinking; signals find questions the model cannot do, and the model stops or says "sufficient" too early. Hit by 12 of 115 entries (one entry can hit several walls). Best number: reading in instalments: 225 of 300 questions stop after the first portion, and in 24% it answers before the gold text was read (F1 0.23 there, 0.48 for terse 3000).
4. The extra read, call, slot save or longer thinking costs as much as the shorter context saves. Hit by 12 of 115 entries (one entry can hit several walls). Best number: 1.7B selector: 0.55 s, as much as 1000 extra tokens read by the 8B; steered 1000 tokens -1.7 [-5.6, +1.5].
5. Hiding or damaging the document, thinking on facts or drafts, or cutting the thinking loses the accuracy that thinking on the document gave. Hit by 11 of 115 entries (one entry can hit several walls). Best number: thinking on the terse facts of sibling questions without the document: -4.3 points [-6.7, -2.0].
6. The gain was rerun noise or was tuned on the questions it was scored on, and it shrank on fresh or held-out questions. Hit by 11 of 115 entries (one entry can hit several walls). Best number: token budget against ratio: +4.7 [+1.2, +8.5] on the first 300 questions, +0.9 [-2.6, +4.5] on fresh ones.
7. The cheap fixed arms (terse answer or thinking on about 3000 tokens, batch thinking) already sit next to the best arm, so nothing is left between them. Hit by 10 of 115 entries (one entry can hit several walls). Best number: terse on 3000 tokens 0.574 at about 1.7 s, thinking on 3000 tokens 0.596 at about 6.2 s, thinking on the full document also 0.596.
8. The missing second hop is not similar to the question, so the question, its top passages, a closed-book chain or a static block do not find it; only text the model writes after reading does. Hit by 4 of 115 entries (one entry can hit several walls). Best number: missing gold text found by question + the model's steps + answer in 71% of cases, by the question alone in 33%.
9. The need for more context or thinking belongs to the single question, not to the document or the load, so per-document and per-load rules have nothing to hold. Hit by 3 of 115 entries (one entry can hit several walls). Best number: spread of the per-document gap sd 0.033 against 0.045 after shuffling questions over documents (p = 0.95).

Two walls contradict each other in a useful way. Wall 3 says no signal tells which question lacks context. Round 76 found one that does: where the thought itself says that evidence is missing, more context adds +24.5 and +22.1 F1; elsewhere +1.8 and +0.5. It died on wall 7 (no room on that workload), not on the signal.

## 6. Observations

Patterns in our own rows. `used` says whether a round has started from the row. The `miner` subagent adds rows here.

| observation | numbers | rows | used |
|---|---|---|---|
| The thought says when evidence is missing ("doesn't mention", "not provided") | on about 1000 tokens the phrase occurs in 49% / 59% of thoughts (grid / fresh); there 3000 tokens add +24.5 [+17.6, +31.4] / +22.1 [+15.7, +28.9] F1, elsewhere +1.8 / +0.5. It comes late: only 0.28-0.35 of questions show it within 300 thinking tokens | `scratch/anom2/nm2.py` | round 76 (no room); never tried on a workload with room or as a trigger for anything but reading more |
| Selected passages often lack the title of their article | 34-48% of kept passages have no title line; with the answer passage kept, F1 is 0.67-0.68 with the title and 0.58-0.64 without | replay of `output/explore/loop2/full.jsonl` by an ideator; a correlation, never tested | no |
| A query made of question + the model's own terse steps + its answer finds the text the first selection missed | the next 700 tokens hold the missing gold text in 71% of the missing cases; with the question alone 33% (42 cases) | first-round outputs of the instalment test | round 8 let the model decide when to read more, and it stopped after the first portion in 225 of 300 questions; a second portion for EVERY question: rounds 133, 134, 139 |
| Where a second portion was read, it worked | 35 questions: 0.191 at 1000 tokens, 0.526 after the second portion, 0.536 at 3000 tokens | round 8, fresh questions | no |
| Less context makes the thought longer | fresh: +113 tokens [+46, +182] at half the document, +137 [+68, +211] at 3000 tokens, +380 at a tenth; on the grid the first two intervals include zero | paired per question | no |
| A third of the questions hold most of the thinking and are mostly wrong | questions that think more than 700 tokens on 3000 tokens: a third of all, 71% / 75% of thinking tokens, F1 0.431 / 0.305 against 0.764 / 0.748 for the rest; no context arm repairs them | grid and fresh | no |
| The thought finds its evidence early | on the full document the gold answer is first written at thinking token 149 (median); the passages named by token 300 are 94% of all the thought will name and hold the gold answer for 94.8% of questions | grid, heuristic detectors | two published neighbours (dropping the document mid-thought), see section 9 |
| Thinking beats terse steps on 3000 tokens only on one of the three tasks | 2WikiMQA 0.761 against 0.694; HotpotQA 0.631 against 0.646; MuSiQue 0.396 against 0.427 | fresh, 100 questions per task | no |
| The questions that need more than 1000 tokens are few, and plain reading-on finds less than half of them | 35 of 300 questions go from F1 0.05 to 0.94 between 1000 and 3000 tokens; the gold passage lies between the 1000th and the 3000th token of the ranking in 91% of them, but in the NEXT 700 tokens of the ranking only in 40% | `output/explore/loop3/scout126-*.jsonl`, grid, split by outcome, 35 cases | round 126 (a small scout; failed) |
| A few questions carry the gap between 1000 and 3000 tokens | in 45 of 300 questions the gold string appears only in the thought on 3000 tokens; they go from 0.05 to 0.74 and carry 10.4 of the 13 points | grid, split by outcome (an upper bound, not a trigger) | no |
| Low-bit weights hurt on the short context, not on the long one | Q4_K_M: -3.7 [-6.9, -0.7] on 3000 tokens, -0.1 on the full document | grid, one run | no |
| Short documents lose first when the budget falls | documents under about 10k tokens at 2000 selected tokens: -8.3 [-14.6, -2.8] on the grid, -3.2 [-8.5, +1.9] on fresh questions; the middle and long thirds lose less | `output/explore/reread`, `held`, owner's session 2026-12-29 | no; half of it did not repeat |
| **An answer whose string is not in the text just read is mostly wrong** | terse answer on 3000 tokens "unverified" (string absent from the read text, yes/no exempt, or "not mentioned"): 17% of 600 questions, F1 0.18 there against 0.68 elsewhere; thinking on half of the document adds +13.1 / +22.2 there (grid / fresh) and +2.0 / -1.5 elsewhere | grid + fresh, ideator `signal`, `scratch/ss/ideas/sig_lens/c.py`; chosen on these rows. Seen again on `a1`: 15.7% of questions, 0.331 against 0.682, half of the document lifts them to 0.506 | round 130 (failed: the repair costs 9 s per marked question) |
| The Q4_K_M loss on the short context sits in answers that are not in the read text | Q8_0 is better by +12.5 [+2.4, +23.1] on the 60 of 300 questions where the Q4 answer is not in the text, +1.5 [-1.3, +4.6] elsewhere | grid, one run, ideator `signal` | no |
| A model-written extract beats every selector without thinking | `llm-0.10` / `llm-0.03` (the model reads the whole document and writes the relevant part): F1 0.496 / 0.494 on 100-1000 tokens against 0.431 for the full document and 0.464 for a quarter chosen by bge-m3 | `output/promptcompress`, 150 questions, direct answer, one run | it is the published notes idea; it needs one full read |
| **On these question sets the openings of all articles hold the answer as often as any selection, with the question ignored** | answer string in the text at 1000 / 1500 / 2000 / 3000 tokens (269 grid / 261 fresh questions): equal shares of every article's opening 0.80 / 0.86 / 0.89 / 0.94 and 0.77 / 0.84 / 0.88 / 0.93; bge-m3 0.70 / 0.80 / 0.83 / 0.90 and 0.67 / 0.74 / 0.83 / 0.88. The first occurrence of the answer is at character 115 / 111 of its article (median). It is a property of questions written from Wikipedia openings, not of long documents | `scratch/ss/skim.py`, `skim2.py`, offline, 2026-12-29 | round 135; `lead-N` is a control arm of the line on multi-hop from now on |
| **The gain of thinking over terse steps on 3000 tokens sits in questions that name a family relation** | think-3000 minus terse-3000: +13.7 [5.6, 22.3] with the word, +1.6 [-1.4, 4.7] without (`a1`); +13.0 [6.9, 19.6] / +0.3 [-2.1, 2.9] (grid + fresh); 17-20% of questions, 63-90% of the gap; creator relations of the same form gain nothing; ABSENT at 2000 tokens (-1.2); mostly 2WikiMQA, so it may be a property of the data | `scratch/ss/ideas/miner1/p1.py`, `fin.py`, `kin2.py`; best of about 45 features, chosen on `a1`, scored unchanged on grid + fresh | round 140 |
| Where terse answers on 2000 and 3000 tokens agree (67-73% of questions) thinking adds nothing | think-3000 minus terse-3000: agree +2.0 [-1.3, 5.4] / +0.1 [-2.0, 2.4], differ +8.3 [2.6, 14.6] / +8.4 [2.5, 14.3] (`a1` / grid + fresh); fresh alone weak; terse on openings against terse on bge passages (`a1` only): agree -0.2, differ +11.3 [4.7, 18.0] on 34% | `scratch/ss/ideas/miner1/p2b.py` | no (two extra answers cost as much as the thinking saved; agreement cascades are published) |
| A decomposition written from the question alone repairs terse answers where thinking used to be needed | form-3000 minus terse-3000 in questions with a family relation / others: +20.5 [10.6, 31.5] / +6.0 [1.9, 10.1] (`a2`), +9.5 [1.6, 18.8] / +2.7 [-1.2, 6.6] (`a1`); against thinking on `a1` -6.0 [-15.0, +2.5] / +2.2 [-1.7, +6.2] | `scratch/ss/famform.py` | round 137 |
| A second portion chosen by the steps brings the answer string mainly where the first answer is not in the text read | presence, steps minus question: +17.4 [7.2, 29.0] there, +2.7 elsewhere (`a1`); +16.8 [9.5, 24.8] / +5.9 (grid + fresh, offline); 23-26% of questions; fresh alone +10.7 / +8.6; F1 on `a1` not significant | `scratch/ss/ideas/miner1/p3.py` | no |
| Openings and bge-m3 passages are read equally well; they differ in which answers they hold | `a1`, 3000 tokens: answer in both texts +1.2 [-2.4, 4.8]; in openings only +46.8 (19 questions), in bge only -21.2 (35); in either 96.3% against 84.7 / 90.0. Openings hold the answer MORE often than bge on grid / fresh (0.937 / 0.931 against 0.896 / 0.877) but LESS often on `a1` (0.864 against 0.918) | `scratch/ss/ideas/miner1/p2.py`; F1 part on one set | no |
| With the gold string in the read text, a third to a half of the "wrong" answers are scorer or gold mismatches | F1 < 0.5 in 32 / 30% (terse) and 27 / 25% (think) of such questions (`a1` / grid + fresh); by hand right or defensible: terse 41 of 86 and 17 of a random 60, think 39 of 74 and 18 of 45; "not mentioned" only 5-10% | `scratch/ss/ideas/miner1/p4.txt`; one judge, not blind, diagnosis only | no; the ceiling of F1 on these sets is well below 1 |
| **A flat bge-m3 score curve (rank 1 minus rank 10 < 0.086) marks questions with missing evidence** | missing at 1000 tokens, flat / steep: 49 / 15% (cuad+loogle), 40 / 6% (locomo+covid); at 3000 27 / 4% and 20 / 2%; `rule-3000` minus `rule-500` is larger on flat by +7.5 [0.4, 14.2] cuad, +7.8 [-1.1, 16.6] locomo (57-59% of questions, 70-99% of the gap); no relation to full minus rule | `scratch/sel/ideas/miner1/d5.py`, `d6.py`, `d14.py`; `output/explore/sel/map.jsonl`, 2026-12-29 | no |
| Extra selected tokens help only where they add a gold piece | `rule-3000` minus `rule-500`: +26.1 / +22.4 where evidence is added, +3.1 [-0.9, 7.0] / -2.4 [-7.9, 2.3] where both hold all of it (cuad / locomo); diagnosis | `scratch/sel/ideas/miner1/d11.py` | no |
| Full minus rule on locomo, loogle and covid is answer wording, not content | F1 +3.0 [0.4, 5.5], gold-word recall -0.4 [-3.2, 2.4]; the rule arm repeats the question in 35-54% of answers, full in 26-41%; prompt forms differ | `scratch/sel/ideas/miner1/d10.py`, `d14.py` | no |
| Missed gold stands within 2 passages of a top-3 passage more often than equally ranked passages | at 1000 tokens 23-38% against 8-17% on four workloads; with no gold kept only on locomo and covid; but smoothing the scores over neighbours gained nothing reliable | `scratch/sel/ideas/miner1/d3.py`, `d10.py`; offline | no |
| On LoCoMo "when" questions the date line of the kept passage is missing in 59-68% of cases | `rule-3000` F1 0.530 with it, 0.195 without, +33.5 [14.5, 51.6], 28 questions; one kind of document; `rec()` does not see it | `scratch/sel/ideas/miner1/d12.py` | round 145 |

### Looked at, nothing found

* The best selector by document length: bge-m3 beats or ties BM25 in every third of the lengths (short / middle / long: +6.5 / +1.3 / +8.6 at a quarter of the document without thinking; +3.6 / +4.6 / +0.2 with thinking). A router by length has nothing to choose.
* The best budget by document length: 3000 tokens against the full document is -0.4 / +3.6 / +2.1 on the grid and +1.5 / +1.8 / -3.5 on fresh questions for the short / middle / long third. The sign changes between the sets.
* Position of the answer in the document: no effect at this sample size (section 9, "Lost in the middle").

## 7. Levers never tested

From the entries themselves (their "Open", "Left:" and "a different verdict needs" notes), and from the owner's session. None is checked against the literature.

* A second portion for every question, with the first terse answer as the query, append-only so that the prefix cache reads each token once (see section 6). Expected from the rows above: the F1 of 3000 tokens at about 1700 tokens read.
* The title of the article put on every selected passage, and in the text that is embedded.
* The reading budget as a function of the weight precision (section 6: Q4_K_M loses only on the short context).
* The rule under a draft head, under quantised KV and on b13793: does 3000 stay the right number when reading is half of the wall?
* Documents much longer than 17 thousand tokens, and kinds of documents the rule never saw.
* Token-level prompt compression evaluated under concurrency (slower or faster at 1 busy slot against 12) with accuracy on the other axis (ideas/reread-tax.md, "Still not found").
* Best context budget as a function of busy slots, with accuracy measured, not modelled (ideas/reread-tax.md, "Still not found" and Open).
* End-to-end cost below 12 busy slots for all arms; only 48 questions were clocked at 1 and 4 workers (ideas/reread-tax.md, Open; failed: budget follows the load).
* Any second model, second machine or second task family for the 3000-token rule (ideas/reread-tax.md, Open).
* Where the loss below 3000 tokens starts: 2000 tokens gave -4.9 on the grid and -1.3 on fresh questions (ideas/reread-tax.md, finding 2).
* The 10% arm at one busy slot, clocked (failed: compression slower on an idle server).
* Wall-clock notes-then-think on a live batched server with an online rule keyed on busy slots; notes were measured at 12 workers, the rule was not (ideas/read-once.md, "Left unclaimed").
* A workload where thinking beats terse answers by 8 points or more AND evidence is missing from the cheap context: multi-hop search over a corpus, agents (failed: gap interrupt, r76).
* A corpus where the first retrieval misses the evidence much more often (failed: second look at the thinking limit).
* A stop decision for step-by-step reading that does not come from the model's own word (failed: reading in instalments; the retriever version was borderline in an offline test).
* A selector several times cheaper than a 1.7B model reading 3000 tokens (failed: small model reads widely, r21).
* A sentence scorer that knows the bridge entity (failed: fovea and periphery, r48).
* A check of relations, not of names, between answer and document (failed: checksum choice r57; verify, do not read r56).
* A signal from inside the decode step, for example attention mass on the document in early layers, for hiding the document per token (failed: blind steps, r68).
* Reading budget per document on a corpus with documents of very different kinds (failed: pilot questions, r46); mode per document with hundreds of questions per document (failed: probe, then commit, r12).
* Batch thinking as checker on about 3200 more questions; 75 dev and 110 train QuALITY documents are unused (failed: r20).
* Joint thinking on doubtful questions where quick answers disagree far more often (failed: r14).
* Grouping by gold evidence position as an oracle (failed: r19).
* Refreshing answers after an edit when one answer is expensive, a separate thinking pass of ~6 s (failed: r23).
* Joining a running pass under a load where groups fill up (failed: r25).
* Copying FFN outputs while reading, with row selection without the distance pass and a rule that protects values (failed: twin tokens, r117).
* Factorial of context x speculation x busy slots; the effect reverses with a drafter of bounded KV (occupied: cut the context, then speculate).
* n-gram drafting of quotes and mapping them back to source passages (occupied: quotes as pointers; drafting of quotes was only replayed offline).
* Terse steps of earlier questions stored as they are, with a context budget that shrinks as questions accumulate (occupied: notes that grow from questions).
* Bound min(questions x budget, document length) for append-only reading, against both baselines (occupied: lazy reading; cost model only, no accuracy).
* Forced final answer on the full document after thinking on a small context (occupied: r15; called too thin on its own).
* Accuracy against the number of appended patches on natural documents, and a rebase rule that includes decode cost (occupied: log-structured prompt, r22).
* Cached document plus repeated relevant passages, clocked against thinking for many questions per document (occupied: focus by repetition, r29).
* Conditioned 0.6B reranking plus a smaller reading budget in clocked server time (occupied: r33).
* Fully model-free passage index with an 8B model in clocked server time (occupied: index-first reading, r42).
* Passage labels in hop order against terse steps, clocked (occupied: bridge pointer, r54).
* Exact entity match as the switch between a 1200 and a 3000 token budget (occupied: dead reckoning, r55; the offline bound tested the queries and entity priority).
* Unprompted missing-evidence statement as an untrained trigger for starting from a smaller context (occupied: gap interrupt, r76; bound offline only).
* Coarse activations while reading, multi-slot server time on retrieval QA (occupied: r43); retriever rank that sets the precision of whole passages during prefill (occupied: r129).
* Passage-level reading depth with an absolute threshold, clocked with many slots (occupied: r73); untrained FFN-only skipping on retrieved passages (occupied: r75, "Not tested").
* Accuracy against the layer cut on text RAG for stored lower layers (occupied: r127).
* Stale copy kept next to the re-read passages in a stitched cache (occupied: r124, called too thin).
* Holding the attention output with a confidence trigger (occupied: r112, called too thin).
* Return to Q8 weights for the final answer only (occupied: r31, called too thin).
* Several short answers on shared cells against thinking, clocked under load on retrieved documents (occupied: width instead of depth; forked terse plurality, r44).
* Full or pruned cached prefix chosen per request by expected output length; must beat a cached pruned prefix (occupied: cache-or-shed, r53, "Not tested").
* Question placed inside the open thought on a shared trunk, clocked with and without sharing (occupied: r109).
* Per-region recapture estimate that allocates extraction passes, with region-anchored prefill (occupied: r81).
* One call over the joint union of fields with an online coverage budget (occupied: same questions over many documents, r24).
* Native script for top-ranked passages and romanised for the rest (occupied: r35); translation triggered by retrieval count (occupied: r34); per-script text/image switch (occupied: r37); all in clocked server time.
* Several items per cached corpus block with grammar-bound ids and counting in code (occupied: r52, called too thin).

## 8. Question sets

| set | questions | state |
|---|---|---|
| LongBench multi-hop grid | 300, `output/explore/reread/` | tuning |
| LongBench multi-hop fresh | 300, `output/explore/held/` | tuning (used by the full run of round 8 and by later replays) |
| QuALITY dev 40 + train 40 documents | 1403 | tuning; 75 dev and 110 train documents are unused |
| multi-hop acceptance `a1` | 300 (100 per task), `datasets/sweetspot/a1.jsonl` | decides rounds 130-134, then tuning |
| multi-hop acceptance `a2` | 262 (MuSiQue 62) | decides rounds 135-139, then tuning; `a3` and later hold HotpotQA and 2Wiki only |
| multi-hop acceptance `b/a1`, `b/a2` | 300 (100 per task) + 280 (MuSiQue 80), `datasets/sweetspot/b/` (built with `-skip 1700`); `b/a3`-`a5` hold 400 HotpotQA and 2Wiki questions | `a1`, `a2` decided rounds 138-143, tuning now; `a3`-`a5` unused; question texts shared with no other set |
| LongBench-E questions that are not in LongBench (`lbe` in `scratch/ss/lib.py`) | 290 HotpotQA + 294 2Wiki, original documents (369 above 6000 tokens) | unused |
| multi-hop on long documents `long30/a1`, `a2` | 300 + 272, about 26,000 words each | a sample of `a1` is used by the map; `a2` unused |
| **the map's workloads** `datasets/sel/`: `loogle` tune 303, acc1-3 301 / 309 / 205, sealed 603; `locomo` tune 391, acc1-2 320 / 156, sealed 615; `cuad` tune 313, acc1-3 304 / 306 / 261, sealed 651; `covid` tune 300, acc1 152; `narr` tune 300, acc1-11 300 each, sealed 660; `longmem` tune 150, acc1 290 | | documents never shared between splits; `tune` is free to read; acceptance and sealed sets untouched |
| multi-hop SEALED | 750 (250 per task), `datasets/sweetspot/sealed.jsonl` | used by the confirmation of 2026-12-29 18:48-21:03 UTC; tuning data from now on, a new confirmation needs new questions |

The sweetspot sets are built by `cmd/tools/buildsets` the way LongBench built its own: full Wikipedia articles (snapshot 2023-11-01) of the supporting and distractor titles of the source question, random order, at most 12,000 words; `long30` is topped up with the articles of similar questions. Questions of LongBench and LongBench-E are left out.

## 9. Every earlier attempt in this neighbourhood

One row per entry of `failedcompositions.md` (54) and `occupiedideas.md` (61); an idea that is in both files has two rows. (rN) is the round of the search loop. Numbers are copied from the entries.

Rounds 130-134 (b13793 with the draft head, 300 new questions; entries in `failedcompositions.md`): unverified answer buys thinking (over the line -0.1 [-2.7, +2.6]); amnesty for long thoughts (+0.4 [-1.1, +1.9]); fading print (+0.5 [-2.6, +3.7] over whole passages); steps choose single sentences (+1.2 [-1.8, +4.3] over whole passages chosen by the same steps). What survives is the query written AFTER reading: a second portion for every question beats the same portion chosen by the question by +3.9 [+0.7, +7.3] (round 133, known in spirit: ITER-RETGEN).

Added after the table was made: Scout with the longer context (r126). A 0.6B / 1.7B model that has read 3000 tokens follows the thought of the 8B on 1000 tokens and points to the passage to append. It found the right passage in 31% [17, 49] / 29% [14, 46] of the 35 questions that need it and raised an alarm on 58% / 64% of the other 265; the next 700 tokens by embedding hold the passage in 40%. Cause: no cheap signal (wall 3); a bigger scout was not better. Published neighbour: AsymSpec (2608.26004).

| name | what it did | result | cause of death | would need |
|---|---|---|---|---|
| Pin-and-Focus | pin the question-relevant passages, drop the rest of the document | 2WikiMQA +0.08 F1 [-0.02, +0.19], HotpotQA -0.04 (n = 50 per task, no thinking) | noise: compression never improves the answer | - |
| Token budget beats ratio | fixed number of kept tokens instead of a fraction of the document | first 300 questions +4.7 F1 points [+1.2, +8.5]; fresh questions +0.9 [-2.6, +4.5]; what holds: 3000 tokens -0.0 [-3.3, +3.5] against the full document | noise: spotted on the questions it was scored on | - |
| Compression improves the answer | claim that a shortened document gives better answers than the full one | improved questions constant at every level (19-24), harmed grow (18 to 61); +0.033 [-0.023, +0.092] without thinking; MuSiQue +8.2 [+1.1, +15.8] is one cell of twelve | noise: two equal arms flip about 40 of 300 | - |
| Compression slower on an idle server | claim of a reversal: short context loses time at one busy slot | modelled 0.88x at one slot and 1.92x at 12 (10% arm); clocked 3000 budget 1.11x faster at one worker, 1.31x at four; 1000 budget 1.07x and 1.39x | noise: model output, clock shows no slowdown | larger clocked sample; the 10% arm itself was not clocked |
| Lost in the middle | look for an effect of the answer position in the long document | F1 by position 0.475 / 0.376 / 0.477 (n = 71 / 38 / 22), Spearman -0.07 [-0.23, +0.11] | noise: not visible at this sample size | - |
| Thinking cap on 3000 tokens | cut thinking at 350-700 tokens on the 3000-token context and force the answer | cap 700 -3.5 points [-5.5, -1.6], cap 500 -3.8 [-5.7, -1.9], cap 350 -3.1 [-5.3, -1.0] at 294 tokens; 1.45-1.78x lower latency; fresh questions alone -0.8 to -2.3 | worse accuracy: a known point on the fixed frontier | - |
| Isolate thinking from the document | keep the document away because a long context was said to shorten reasoning | 622 / 663 / 639 thinking tokens for 4.8k / 6.4k / 12.6k prompts; fresh questions: shorter context +113 tokens [+46, +182] at half the document, +137 [+68, +211] at 3000 tokens | costs as much: premise false, shortening lengthens thinking | - |
| Fovea and periphery (r48) | best ~800 tokens whole, every further passage as its one closest sentence | gold string present: fovea 72.0% (0.0 [-3.3, +3.3] against whole 1500 tokens); whole passages 80.7% at 3000; plain best sentences 74.3% at 1500 (+2.3 [-1.3, +6.3]) | control ties: closest sentence repeats the question | a sentence scorer that knows the bridge entity |
| Demonstrations from own thinking | own short thinking traces as few-shot examples for terse answers on 3000 tokens | examples 0.635 against zero-shot terse 0.624: +1.1 [-1.7, +4.2]; zero-shot terse lies +10.0 [+6.1, +14.1] above the old frontier | control ties: gain is the one-sentence terse instruction | - |
| Late-chunked embeddings | embed the whole text once, pool per passage, to shrink the budget | published: Late Chunking (2409.04701) | published | - |
| Prompt re-read tax | every generated token re-reads the prompt of every busy slot | published: Aladdin (2405.06856) | published | - |
| Same questions, many documents (r24) | evidence from the first documents becomes the queries for the next | published: QUEST (2507.06515) | published | - |
| Pivot reading (r34) | translate retrieved passages once to compact English to cut tokens | published: LLM Proxy Babylon (github.com/tverney/llm-proxy-babylon) | published | only the retrieval-count trigger and clocked server time; incremental. |
| Romanised reading (r35) | convert the script of passages as free prompt compression | published: Nag et al., Findings of EMNLP 2024 (2403.05434) | published | native script for top-ranked passages and romanised for the rest, with clocked server time - too thin. |
| Passages as images (r37) | render passages in token-taxed scripts as images for a vision model | published: The Pixel Tax (2612.35654) | published | only a per-script switch in clocked server seconds - too thin. |
| Second look at the thinking limit | at the thinking cap, use the cut trace as query, fetch passages, answer | gold in first 3000 tokens 68.2%; plus 1500 by question 73.8%, by question + trace 78.5%; bound about +3.6 points on capped questions, +1.7 on all, about +2.6 needed | no headroom: only 18 of 107 miss the gold | a corpus where the first retrieval misses the evidence much more often |
| Reading in instalments | 1000 tokens, terse step as next query, append 700, until it answers | smoke +4.1 [+0.2, +7.5]; full run +0.1 [-4.3, +3.8] above the terse line; step query minus question query +1.1 [-2.3, +4.4]; -4.7 [-9.6, +0.0] against terse 3000 at 0.62x the time | model cannot decide: 225 of 300 stop after portion one | a stop decision that does not come from the model's own word |
| Stop at the retrieval fixed point | stop when question + steps + answer retrieve only passages already read | best AUC 0.710 with 57% caught (criteria 0.70 and 60%); roughly +2.4 points for about 0.25 s, reading more buys about +1.8 for the same time | small: borderline after picking from seven variants | - |
| Second hop inside the retriever | embed question + top passage as new queries, no language model | gold recall at 1500 tokens, grid / fresh: question 0.803 / 0.739, best two-hop 0.810 / 0.762; question at 3000 tokens 0.903 / 0.874 | control ties: glued passage pulls topic, not entity | the model's own steps in the query (71% of missing gold against 33%) |
| Dead reckoning (r55) | closed-book chain of 2-3 steps gives the retrieval queries; read about 1200 tokens | gold present at 1200 tokens: question 66.3%, HyDE 68.3%, steps + entity priority 67.3% (-13.3 [-17.7, -9.3] against 3000) | worse accuracy: closed-book chain names wrong entities (F1 0.227) | documents the model already knows, where reading is not needed |
| Verify, do not read (r56) | serve the closed-book answer when its entities co-occur in the document | strict rule passes 1 of 300; looser: 40% pass at -32.2 points [-41.5, -22.9], 11% at -23.9 [-40.5, -8.2], 6% at -14.8 [-37.4, +5.8] | worse accuracy: wrong plausible names also occur | a check of the relation itself, which needs a model that reads |
| Gap interrupt (r76) | thought says evidence is missing; append 700 tokens inside the open thought | where the phrase occurs, 3000 instead of about 1000 tokens add +24.5 [+17.6, +31.4] and +22.1 [+15.7, +28.9] F1; but terse on 3000 is 0.574 at about 1.7 s, thinking 0.596 at about 6.2 s | no headroom: lies between arms 2 points apart | thinking 8 points above terse AND evidence missing from the cheap context |
| Look-ups on the cached document | reasoner without the document asks a reader that holds it | published: Minions (2502.15964) | published | - |
| Hop edges from traffic (r17) | store passage edges from answered questions for later second hops | published: LivingRAG (2608.25960) | published | directed edges taken from the reader's steps, but our count on MuSiQue dev gold decompositions caps it: after 1000 questions in random order only 6% have all their passage pairs seen before and 32% at least one (300 questions: 2% and 20%); passage reuse on HotpotQA and 2WikiMQA is 3% (ROZA). |
| Index-first reading (r42) | model-free passage index; the model names at most 3 to open | published: ReadAgent (2402.09727) | published | only clocked server time of a fully model-free index with an 8B model, a measurement. |
| Dead reckoning (r55) | closed-book chain, one query per step, entity match sets the budget | published: Rethinking with Retrieval (2301.00303) | published | only the entity match as the switch of the reading budget, incremental. |
| Verify, do not read (r56) | closed-book answer served when step entities co-occur in one sentence | published: PAIRS (2508.04057) | published | model-free co-occurrence in the supplied document as the only gate; Qwen3-8B without context has EM 0.28 / 0.27 / 0.07 on these LongBench sets (2506.21614), so 25% coverage without loss is doubtful and looks like memorisation. |
| Gap interrupt (r76) | missing-evidence sentence triggers retrieval inside the open thought | published: ReaLM-Retrieve (2604.26649) | published | only the unprompted missing-evidence statement as an untrained trigger for starting from a smaller context. |
| Quote, then answer | copy needed sentences word for word without thinking, then answer | quote 0.542 against direct 0.508: +3.4 [-0.3, +7.2]; above the frontier +2.2 [-1.4, +5.8]; cap 350 0.620, no cap 0.659 | worse accuracy: quoting does not reason; 41% inexact | - |
| Closing the book, five variants | open-book fallback, cited passages, passage ranking, notes on 3000 tokens, per-question closing | notes plus fallback 9.6 s against 7.4 s for the full document at 12 slots; closing on 3000 tokens saves 1.2 s of decoding and costs 1.0 s | costs as much: last new fact at 76% of trace | the document asked about 2-3 times, otherwise 3000 tokens win when cold |
| Thinking on sibling facts (r18) | terse facts of all ~18 questions form a sheet; think without the document | siblings' facts 0.759 at 3.93 s, terse 0.766 at 0.56 s, thinking on the document 0.806 at 5.85 s; -4.3 points [-6.7, -2.0] against the line | worse accuracy: facts keep only what terse used | - |
| Read once, think on notes | short notes from the document, then the document is dropped | published: Closed-Book Thinking (2612.28085); ours, zero-shot with two requests: F1 -0.8 and -1.4 points against the full document | published | - |
| Evidence-chain notes | prompt variants that write notes along the hops | published: Chain-of-Note (2311.09210) | published | - |
| Notes once per document | one set of notes serves all questions of a document | published: MEMENTO (2612.10360) | published | - |
| Notes ahead of time, deferred thinking | precompute notes and KV in idle time, or finish thinking later | published: Sleep-time Compute (2504.13171) | published | - |
| Quotes as pointers | copied quotes pick the passages; the model then thinks on them only | published: ParSer (2609.06702) | published | only n-gram drafting of the quotes and mapping them back to source passages. |
| Notes that grow from questions | reasoning of earlier questions becomes retrievable facts for later ones | published: Thought-Retriever (2604.12231) | published | taking the terse steps as they are (no extra generation) and shrinking the context budget with the number of questions. |
| Think small, answer on full (r15) | terse steps select ~1500 tokens to think on; final letter on full document | published: Closed-Book Thinking (2612.28085) | published | only the forced final answer on the full document, too thin on its own. |
| Draft first / think small, answer full | think over a draft, or think on small context and answer on full | published: ThoughtMani (2504.13626); ours: the model closed the thinking block at 0 tokens and copied the draft | published | - |
| Bridge pointer step (r54) | 1-3 passage labels in hop order, then the short answer | published: DoubleDipper (2406.13632) | published | only a clocked comparison of ids with terse steps, a measurement. |
| Small model reads widely (r21) | 1.7B reads 3000 tokens; its steps choose 1000-1500 tokens for the 8B | steered 1000 tokens 0.588 at 1.26 s: -1.7 [-5.6, +1.5]; 1500 tokens 0.612 at 1.51 s: +0.5 [-3.3, +3.3]; gold inside 1000 tokens 73% against 63% | costs as much: 0.55 s equals 1000 extra tokens | a selector several times cheaper than a 1.7B model reading 3000 tokens |
| Second hop in a small reranker (r33) | 0.6B reranker conditioned on chosen passages shrinks what the reader gets | published: SAG2 (2610.22588) | published | only clocked server time of conditioned 0.6B reranking plus a smaller reading budget, a measurement. |
| Warm budget | read once, then keep only the KV cells of the retrieved passages | KV subset minus the same text -4.1 points [-7.8, -0.5] at 3000 tokens, -1.7 at 2000, -0.7 at 1000; saves 1.2 s, costs 2.4 s to save and 0.9 s to restore | worse accuracy: and slot save costs more | - |
| Blind steps (r68) | skip the document per token unless the text looks like copying | same top token without the document 0.797 [0.758, 0.836]; changed positions missed 0.611 [0.544, 0.687] (copied 2-gram), 0.435 [0.368, 0.505] (union); criterion <= 0.20 | model cannot decide: text does not announce document tokens | a signal inside the step, which needs the document's keys read anyway |
| Held-reading drafter (r113) | 0.6B drafter reads the document once per 4 cycles, holds attention output | agreement 0.744 with the full document, 0.696 with a 1024-token window; cycle ratio 1.107 [1.087, 1.129]; modelled 2.01x against 2.0x for the plain window | control ties: plain 1024 window costs the same | - |
| Twin tokens (r117) | repeated trigrams copy an earlier FFN output while a prompt is read | reading time -12.6% [-13.4, -11.8] (criterion 25%); fresh questions lose 7.5 points [2.6, 12.7], pooled -5.0 [-8.7, -1.5]; careful setting -4.7% time | small: row choice costs +12.0%; copies blur values | selection without the distance pass AND a rule that protects values |
| Context term is not byte traffic | explain why KV quantisation gave no speed-up on long contexts | coefficients with --kv-unified 1.586 and 1.447 against 0.611; without it 0.684 / 0.472 / 0.384 (f16 / q8_0 / q4_0); step 156.5 -> 122.8 -> 107.1 ms | published: byte traffic after all; known engine regression | - |
| KV quantisation for decode speed | fewer KV bytes read per step make decoding faster | published: GAAC (2610.38210) | published | - |
| Drop the document at a fixed point | withdraw the source after K reasoning tokens | published: LookAway (2611.24259); there: -4.5 points for free reasoning at the note step; K=256 loses 3-5 points | published | - |
| Evict to the passages the model names | the model declares the region it needs; the rest is masked | published: Declarative Attention (2609.02737) | published | - |
| Blind steps (r68) | hide the cached document per token during thinking, text triggers | published: Declarative Attention (2609.02737) | published | a text-only trigger (copy state, sentence start) inside thinking; rivals are random or periodic wide steps and 3000-token retrieval. |
| Draft on compressed context | same model drafts on a short context, verifies on the full one | published: RAPID (2502.20330) | published | - |
| Position-independent chunk cache | reuse KV of document chunks across documents | published: CacheBlend (2405.16444) | published | - |
| Q8 reads, Q4 thinks (r31) | high-precision weights read the prompt, low-precision weights generate | published: PMPD (2410.13461) | published | only the return to Q8 for the final answer, too thin. |
| Coarse-activation reading (r43) | 4-bit activations while the prompt is read, finer ones while generating | published: Disaggregated Quantization (2609.26333) | published | only clocked multi-slot server time on retrieval QA, a measurement. |
| Rank-graded reading (r129) | top passages read in Q8_0, low-ranked tail in 4-bit | published: Cocktail (2503.23294) | published | a training-free retriever rank that sets weight and activation precision of whole passages during prefill; incremental. |
| Demand-paged reading depth (r73) | passages stop at a middle layer; attention triggers the upper layers | published: LazyLLM (2407.14057) | published | only the passage as the unit, an absolute threshold and a clocked multi-slot test; too thin. |
| Attention-only reading (r75) | passage tokens skip the MLP in upper layers, KV kept | published: SlimPrefill (2612.10178) | published | the untrained FFN-only arm on retrieved passages, an ablation. Not tested. |
| Lower layers from the shelf (r127) | stored lower layers per passage, only upper layers recomputed jointly | published: Kamera (2606.23581) | published | only the accuracy-against-cut curve on text RAG. |
| Held reading (r112) | hold the attention output of old cells between decode steps | published: MAC-Attention (2604.00235) | published | the confidence trigger instead of query matching, too thin. |
| Held-reading drafter (r113) | small drafter holds the attention output of the document cells | published: RIFT (2610.31098) | published | holding the attention output instead of selected cells inside a separate drafter; must beat selected cells at equal bytes. |
| Twin tokens (r117) | copy the FFN output of an earlier similar token in the prompt | published: RadixMLP (2601.15013) | published | training-free approximate copying inside one text prompt with a trigram twin lookup. |
| Wide stitched reading + bridge (r124) | many passages from stored KV, top 2 re-read before the question | published: 2611.06397 | published | keeping the stale copy next to the re-read one, too thin. |
| Escalation ladder on own verdict | model says if passages suffice; only insufficient ones get more document | verdict AUC 0.59-0.65; ladders +1.7 to +2.7 points in sample, -1.3 to -2.5 held out; in-thinking cue (AUC 0.73 / 0.66) +2.0 [-0.3, +5.0]; fresh HotpotQA -2.6 [-7.5, +2.0] | model cannot decide: signals find hard questions, not missing context | - |
| Agreement cascade between budgets | budgets agree: serve; differ: escalate; also votes and redo on abstention | cascade -1.3 [-4.4, +0.5] (held out -2.6); votes 0.626-0.657 against 0.659 for the best single arm; full document 0.393 on disagreeing questions | no headroom: nothing better to escalate to | - |
| Race of context budgets | run 3000 and 4500 budgets on idle slots, serve the first finisher | +3.0 [+0.8, +4.9] over the fixed frontier with one question in service, held out +2.3 (-0.6, +4.8); cost 1.44-1.66x on a full server | small: only at low load; racing is published | - |
| Router before the answer | question form, document size, retrieval scores pick the budget | +6.2 points equals a rule that knows only the task name (+6.2 [+1.2, +9.1]); on an unseen task -3.5 to -0.6; post-run cascade +0.2 / +0.3 / -0.7 held out | control ties: the gain is task identity | - |
| Answer logprob as gate (document part) | think only when the no-thinking answer has a low logprob | LongBench: logprob predicts its own correctness (AUC 0.68-0.74), not whether thinking improves it (0.54-0.64); think only when low: -3.8 to -4.9 points held out | model cannot decide: confidently wrong | - |
| Confirm-and-stop on documents | answer first, then think; stop when the thought states that answer | best rule: grid +0.6 [-0.7, +1.8], fresh +1.1 [+0.2, +1.9] at F1 0.581 and 307 tokens (criterion 3 points); looser rules lose 2-6 points | small: trace names the cheap wrong answer too | - |
| Oracle headroom as a target | perfect per-question choice among context arms or budgets | four equal LongBench arms (F1 0.642-0.659) give 0.706 / 0.735 / 0.753 for the best of 2 / 3 / 4 | noise: the oracle is the maximum of noise | - |
| Adaptive never beats fixed (claim) | 25 per-question policies against the hull of fixed configurations | 8 families, context policies included: -8 to +3 points, no interval above zero; cascades beat only a two-endpoint frontier (+1.5 [+0.1, +2.9]) | published: protocol known; claim false in general | - |
| Checksum choice among terse chains (r57) | score several terse chains against document sentences, serve the best | checksum pick 0.555 against 0.589 (-3.4 [-7.4, +0.6]); medoid -0.4 [-3.5, +2.7]; answer in document + medoid +0.7 [-2.6, +4.3]; oracle 0.696 | model cannot decide: wrong chains use real sentences too | a check of relations, which needs a model |
| Votes and races on shared cells | extra seeds of one question at near-zero reading cost | majority of 3 seeds +0.5 / +1.0 points for 1.24-1.49x server time (short tasks); with shared cells the race saves 5-9% | small: seeds are wrong together | - |
| Width instead of depth | k short no-thinking answers on shared prompt cells plus a vote | published: Kinetics (2506.05333) | published | only the same comparison clocked under load on retrieved documents. |
| Forked terse plurality (r44) | 4 terse chains over one read of the passages, medoid | published: CARET (2610.04837) | published | only a clocked comparison with thinking on retrieved documents, a measurement. |
| Share or select | share the full document KV among askers, or 3000 tokens per asker | own copies 0.238, 2105 s / 3018 s; shared 0.242, 1112 / 1260; select 0.227, 1074 / 1382; sharing against selecting F1 +1.5 [+0.4, +2.6], time 1.04x / 0.91x | control ties: rule published, upstream merged sharing | - |
| Shared union of passages | one shared context with the passages retrieved for all askers | F1 0.237 / 0.241, 952 s / 1352 s against sharing 1112 / 1260 and selecting 1074 / 1382 | control ties: union is 60-85% of the document | - |
| Primer request plus n_cmpl | share a document between different questions on the stock server | identical prompts share (63 ms per step against 125 ms); after a primer 11 child slots read again (125.4 ms, 79.7 s) | costs as much: server clears child prompts | an engine change (done upstream since) |
| n-gram drafts to read shared cells once | drafts of different lengths should force one read of shared cells | +22% (12 sequences) and +31% (4) tokens per second, but the step stays at 67 ms instead of 48-51 ms | control ties: ordinary speculation gain | - |
| Probe, then commit per document (r12) | first 3 questions in both modes choose the mode for the rest | 0.779 at 2.63 s, -0.3 points [-1.9, +1.3] even with true labels; thinking - terse only +4.0 [+1.2, +6.8] | model cannot decide: 3 questions say nothing about document | much larger between-document difference, or hundreds of questions per document |
| Joint thinking on doubtful questions (r14) | questions where direct and terse disagree share one thinking pass | 0.780 at 1.37 s, +0.5 points [-1.6, +1.9] above the line; separate thinking for the gated +0.3 [-1.9, +1.5] | no headroom: gate marks only 13% of questions | quick answers that disagree far more often, or several thousand questions |
| Review of the answer sheet (r16) | one thinking pass corrects the terse draft answers of all questions | whole sheet 0.752 at 1.73 s, -4.5 [-7.4, -2.0]; groups of 10 0.758; same groups without drafts 0.797 at 1.34 s | worse accuracy: drafts anchor the model | a reviewer without draft letters, which is known batch thinking |
| Batch thinking as checker (r20) | terse and batch answers agree: serve; differ: separate thinking | 0.788 at 3.61 s against 0.790 at 5.95 s: -0.1 [-1.4, +1.1] at 0.61x [0.57, 0.64]; above the line +0.7 points [-0.2, +1.7] | small: equal-cost mix of fixed arms is strong | about 3200 more questions (interval about +-0.6 points) |
| Group by evidence position (r19) | questions with nearby evidence share one thinking pass | sorted 0.791 at 1.39 s, random 0.787 at 1.41 s: +0.4 points [-1.9, +2.6], time ratio 0.99 [0.86, 1.16] | control ties: saving comes from grouping itself | not expected at this group size; gold-evidence oracle not run |
| Refresh answers after an edit (r23) | one judge call lists the cached answers a document edit may change | terse judge recall 94.7 [89.1, 100.0] at 43.6% [37.6, 50.5] recomputed; thinking judge 91.2 [83.9, 97.8] at 8.1% but 13.5 s, recomputing ALL costs 6.3 s | costs as much: terse recompute is cheaper | expensive answers (~6 s each), or a non-thinking judge that spots paraphrases |
| Join a running thinking pass (r25) | a waiting question is appended when the pass wants to stop thinking | accuracy 0.758 against 0.807 (-4.9 [-9.4, -0.5]), latency 0.84x [0.63, 1.16]; plain chat 0.784 at 0.51x [0.38, 0.70] latency | worse accuracy: ordinary chat better on every axis | a load where groups fill, a model robust to late questions |
| Thinking pass as warm-up (r26) | question 1 with its thinking stays cached as trunk for later questions | 78.0 at 2.48 s; -3.1 [-6.0, -0.1] against separate thinking; -1.2 [-3.5, +1.2] against grouping at 1.85x the time; no-trunk control +0.7 [-2.3, +3.9] | control ties: short format shortens thinking, not knowledge | not expected |
| Pilot questions per document (r46) | self-made questions at ingest choose a reading budget per document | per-document gap sd 0.033 against 0.045 after shuffling (p = 0.95); -1.0 points against the full document, +0.4 against 3000 for all | no headroom: need belongs to question, not document | a corpus with documents of very different kinds |
| Co-access shards (r50) | static ~6000-token cached blocks packed by past co-retrieval; one per question | one block 9.3% against 34.2% for top-3000: -24.8 [-27.7, -22.0]; best possible block 10.9% / 12.2% | worse accuracy: hops are recombined by new questions | heavily skewed traffic, but there plain prefix or semantic cache wins |
| Side rows (r114) | fork at each sentence end, one token labels that sentence | side 0.296 macro-F1, numbered list 0.776: -48.0 [-53.0, -43.4] | worse accuracy: "last sentence" misread; numbered list wins | - |
| Slot forking on a shared document | many askers read the shared document cells once per step | published: Read Once, Answer Many (2611.15130) | published | - |
| Primer or keep-alive donor | keep the shared prefix alive after a slot is released | published: llama.cpp PR #30970 | published | - |
| Document-affinity admission | admit next the request whose document is already in service | published: DLPM, locality-aware fair scheduling (2501.14312) | published | - |
| All questions in one prompt | answer several questions of a document inside one slot | published: Intra-Prompt Parallel Decoding (2609.05707); ours: 4x slower than 12 separate copies | published | - |
| Share-or-select threshold | number of questions decides: cached full document or private selection | published: Cache-Aware Prompt Compression (2607.15516); ours: a tie | published | - |
| Shared union of passages | merge the contexts retrieved by a cluster of queries | published: SubGCache (2505.10951) | published | - |
| Lazy reading across questions | one append-only cached context per document grows by missing passages | published: ContextPilot (2511.03475); ours, cost model only: up to 32% cheaper at 4 questions, 0-2% at 1 and 18 | published | the bound min(questions x budget, document length) against both baselines, which follows directly from the mechanism. Our simulation on 40 QuALITY documents (cost model, no accuracy): up to 32% cheaper than the better of "whole document once" and "retrieve per question" at 4 questions, 0-2% at 1 and 18. |
| Log-structured prompt (r22) | leave the edited document cached, append patches, rebase by cost | published: Models Take Notes at Prefill (2606.17107) | published | a curve of accuracy against the number of patches on natural documents and a rebase rule that includes the decode cost, a measurement rather than a method. |
| Focus by repetition (r29) | cached full document plus relevant passages repeated before the question | published: ReContext (2607.02509) | published | a clocked comparison with thinking for many questions per cached document, a measurement rather than a method. |
| Speculative replay (r38) | old answers as drafts to refresh all answers after an edit | published: LiveDraft (2612.40183) | published | only the application to a question-answer pool after a text edit, with rejected drafts as change report; incremental. |
| Materialised scan (r52) | corpus blocks kept as KV states, every question runs on each | published: Stretto (2602.04430) | published | several items per block with grammar-bound ids and count/group-by in code; too thin. |
| Co-access shards (r50) | corpus packed by co-retrieval into cached blocks, one per query | published: LongRAG (2406.15319) | published | co-retrieval counts as the packing criterion for exact-prefix blocks, incremental unless it clearly beats semantic packing on unseen queries. |
| Cache-or-shed prefix (r53, tool prefix) | short calls on full cached prefix, long generations on a pruned one | published: Contexture (2611.26980) | published | the per-request choice by expected output length, which reduces to the thinking flag; must beat a cached pruned prefix. Not tested. |
| Region forks with recapture (r81) | forks of one cached document per region; overlap estimates missed items | published: extraction-recall (github.com/steps-re/extraction-recall) | published | the per-region estimate that allocates passes, and the region-anchored prefill. |
| Setup trunk x shared cells (r109) | question-free thought about the context, sibling questions fork from it | published: Scaling Proactive Compute (2612.00191) | published | the question inside the open thought and a clocked trunk x sharing interaction, a measurement. |
| Side rows (r114) | one temporary sequence per sentence end labels all sentences | published: Parallel Decision Probes (2612.24258) | published | the untrained branch point as the address of the sentence; tested in round 114, much worse than a plain numbered list. |
| Context budget follows the load | about 4500 tokens on an idle server, 3000 on a full one | 4500 cheapest at one busy slot in 68% of resamples, 3000 at 12 slots in 91%, tie at 8; clocked 3000 is 1.11x and 1.31x faster than full at 1 and 4 workers | small: blurred boundary, modelled cost | - |
| Segregate or reorder long contexts | slot classes by context length, caps, time slices, shortest context first | segregation 0.0 to +1.9% (worse); shortest-context-first 0% at load <= 0.5, -10% at 0.9; cutting to 3000 tokens alone -25% / -33% / -50% / -66% at load 0.7 / 0.8 / 0.9 / 0.95 | control ties: cutting to 3000 beats every ordering | - |
| Load-dependent thinking budget | the busier the server, the shorter the thinking | published: LASER (2606.31580) | published | - |
| Context-length-aware queueing | group or order requests by prompt length | published: CascadeInfer (2512.19179) | published | - |
| Context amount from live load | map-reduce or number of chunks chosen from free GPU memory | published: METIS (2412.10543) | published | - |
| Load saved state or recompute | restore or re-read a document, decided by load | published: Cake (2410.03065) | published | - |
| Cut the context, then quantise weights | Q4_K_M weights plus the 3000-token budget | Q4 on 3000 tokens 0.622: -3.7 [-6.9, -0.7] against Q8 on 3000, -2.0 [-5.4, +1.6] against Q8 full; 1723 s against 2122 s (1.23x) and 5556 s (3.2x together) | worse accuracy: savings stack, so does the loss | - |
| Route Q4 / Q8 by context length | choose weight precision by the length of the prompt | Q4_K_M is never slower: +39% (short prompt) to +9% (14k prompt) at 12 slots | no headroom: degenerate, nothing to route | - |
| Cut the context, then speculate | 3000-token budget plus draft length chosen together from the step law | published: TurboSpec / SmartSpec (2406.14066) | published | only a measured factorial of context x speculation x busy slots, and the effect reverses with a drafter of bounded KV. |
