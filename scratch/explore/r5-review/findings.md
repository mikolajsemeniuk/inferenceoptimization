# r5-review: everything the project has gathered, checked against itself

Date: 2026-12-25, 20:00-20:27 UTC. CPU only. No request was sent to any server; nothing outside this folder was edited.

## Bottom line

* **171 ideas are in the ledger; none is a new and confirmed method.** Four rows are "confirmed", and all four are measurements. 60 died in our data, 40 are published, 26 are inside the noise, 18 are "not a paper", 5 are already done by the engine, 18 were never tested.
* **The measurements hold up.** I recomputed the main ones from the raw rows and they reproduce: the step law, the 3000-token rule on fresh questions, the shared-cell step times, the KV-subset and notes results.
* **Several statements still written in `changelog.md`, `ideas/*.md`, `summary.txt` and the briefs are wrong or stale.** Section 3 lists 24 of them with the lines to fix. The most important: every GPU-second number from round 2 uses the old step law, whose context cost is about 1.85 times too high.
* **Three things I found in data nobody had read:**
  * the "one third of questions takes most of the thinking and scores badly" tail replicates on the fresh questions (F1 0.31 against 0.75);
  * "no reasoning shift at equal accuracy" does not replicate there (thinking is 113-137 tokens longer on a shorter context at equal F1);
  * "continue beats restart at the cap" has intervals that include zero once runs are grouped by problem.
* **Recommendation:** write the measurement paper. Finish the share-or-select run that is already on the GPU, read it per document, and add four cheap runs that turn modelled claims into clocked ones (section 6).

## How this review was made, and what is verified

| source | how it was read |
|---|---|
| `changelog.md` (1128 lines), `ideas/*.md`, `goal.md`, `summary.txt`, `research.md`, `milestones.md`, `README.md`, `BRIEF*.md` | read in full by me |
| `r4-mechanism`, `r4-forkprior`, `r4-realitycheck`, `r4-workloads`, `r3-closedbook`, `r3-gaps`, `r3-idle`, `r3-deadline`, `lit3` findings | read in full by me |
| `signals`, `trace`, `cross`, `cache`, `mine`, `ideas-control`, `ideas-systems`, `vet-configurator`, `vet-flips`, `vet-progressive`, `vet-stopping`, `sched` findings | read in full by two sub-agents that returned structured extractions (ideas, facts, signals, prior work, self-corrections, with line numbers); I read the extractions in full, not the reports |
| `articles/*.md` (50), `pkg/`, `cmd/bench/` | read in full by one sub-agent; I read its table |
| raw data under `output/explore/` | recomputed by me, scripts in this folder |

Marks used below: **[V]** = I recomputed it from the data files (script named); **[R]** = taken from a report or the changelog, not recomputed; **[model]** = the number comes from the step law or a simulator, not from a clock.

Scripts and their outputs in this folder: `verify_grid.py` (F1 and intervals of every LongBench arm), `verify_extra.py` (thinking-vs-no-thinking interaction, the tail, agreement signal), `verify_thinklen.out` (thinking length against context), `verify_step.py` (step-law refits, shared-cell rows), `verify_continue.py` (continue against restart), `cap_bracket.py` (bounds for a thinking cap), `build_ledger.py` + `ledger_rows.txt` (the ledger). `notes.md` is my working log.

## 1. Ledger of every idea tried

Cause classes are the six asked for, plus "open (untested)" for ideas that were proposed with some evidence and never run. Where a report and a later entry disagree, the later verdict is used. A row that bundles close variants of one idea (for example the eleven priority rules of the progressive cache) counts once; counted variant by variant the total is above 200. The changelog's "about 40" counts the main-session candidates only; the other rows come from the "killed" tables inside the agent reports.

"CL" = line of `changelog.md`. Report names are folders under `scratch/explore/`. Idea codes such as S11, T4, X5, C7, M20 are the numbering of the sub-agent extraction of that report (order of appearance), kept so that a row can be traced: the two extractions, with the line numbers of the original reports, are `extract_signals_trace_cross_cache_mine.md` and `extract_control_systems_vet_sched.md` in this folder.

| # | area | idea | verdict | cause class | decisive number or citation | where |
|---|---|---|---|---|---|---|
| 1 | cache | Graded cache gateway: near-miss entry as a hint plus a reduced thinking budget (still "the novelty" in goal.md) | killed | dead in data | hint from another question 60.1% vs 61.1% without (MMLU-Pro, no-think); given a hit from a different question -1.0 [-7.1, +4.5] | summary.txt §1; goal.md; r4-realitycheck row 25 |
| 2 | cache | Agree-or-think: no-think answer with the neighbour in the prompt, agreement serves | killed | published | DART 2606.23181, ThinkJev 2610.37732, JointThinking 2508.03363 | summary.txt §1 |
| 3 | cache | One error budget (delta) shared by cache, thinking and quantisation | killed | published | CERTA 2610.26937, CompCRC 2611.11114, PAC Reasoning 2510.09133, 2606.30852 | summary.txt §1 |
| 4 | cache | Vote cache: entry holds votes, serve the majority at P >= 1 - delta | weak | inside noise | votes add +1.0 [0.0, +2.0] / +0.7 at 2.2-2.6x GPU-s; "gate only" is as cheap and nearly as accurate; split-half +2.3 [-2.4, +7.8] / +3.6 [-3.2, +11.8]; negative result also in 2610.17544 | summary.txt Q9; ideas-control L96; r4-realitycheck row 23; r3-gaps killed |
| 5 | cache | Cost memory / negative cache for runaway questions (Q10) | killed | dead in data | artefact of the 8192 cap; knowing the cap will be hit is worth -0.5 / -0.1 pts; continuing beats a no-think retry | summary.txt Q10; CL25-31, CL196-201; signals S7 |
| 6 | cache | Votes from different phrasings beat votes from different seeds (Q5) | killed | inside noise | +1.1 / +0.5 pts (threshold was +2) | summary.txt Q5 |
| 7 | cache | Draft tokens from the cached neighbour (n-gram lookup) | killed | dead in data | 16.8% / 17.2% of thinking tokens predicted (threshold 20%); 8.3% with changed numbers; ngram-simple 1.01x on thinking | summary.txt side test; CL13 |
| 8 | cache | LLM gate "same problem, reworded?" as a needed component | weak | not a paper | number regex: 0 of 1,765 near misses accepted, removes 87-94% of gate calls; bge-m3 alone AUC 0.991; LLM-judge caches exist (Krites 2602.13165, Cortex) | cache C7; CL161 |
| 9 | cache | Structural-analogy / template cache | killed | dead in data | no-think 90.0% at 248 tokens vs thinking 92.1% at 2092 on GSM-Symbolic: no room | CL13 |
| 10 | cache | Pin-and-Focus | weak | inside noise | 2WikiMQA +0.08 [-0.02, +0.19] at n=50; HotpotQA -0.04 | CL14 |
| 11 | cache | Corrected vCache benchmark (merge identical-prompt classes) as a contribution | killed | published | 2611.40702 (blinded review of LmArena labels), gmm-semantic-cache repo; ours adds only the size: 872 of 9,781 exact repeats (8.9%) carry another class | cache C1; CL149-156, CL223 |
| 12 | cache | Margin s1 - s2 as the hit rule (with and without probation) | killed | dead in data | AUC 0.968 on LmArena but 0.667 on Search and 0.61 on GSM-Symbolic; without a safeguard no better than a static threshold (86.9% hits at 5.96% error vs 85.9% at 6.86%) | cache C2-C3 |
| 13 | cache | Consensus cache: majority of the K nearest stored answers (+ label propagation) | weak | not a paper | +8.7 to +16.9 pts of hits over vCache at error >= 0.8%, one stream; "nearest-neighbour voting, which is old" | cache C4-C5; CL158 |
| 14 | cache | Serve the single nearest neighbour at similarity >= 0.90 for answer quality | killed | dead in data | agrees with 70B 90.05% vs 90.87% for the model's own answer | cache C6 |
| 15 | cache | Pooled similarity threshold for vCache's cold start | killed | dead in data | never activates on LmArena (49.9% hits with and without) | cache C8 |
| 16 | cache | Ignore "not reusable" verdicts at similarity >= 0.97 | killed | dead in data | +0.8 pts hits, error 0.22% -> 0.28% | cache C9 |
| 17 | cache | Similarity floor 0.8 on vCache | weak | not a paper | error 0.22% -> 0.12% for 0.7 pts of hits | cache C10 |
| 18 | cache | Cost-aware caching (serve expensive questions first) | killed | dead in data | hit rate equals time saved (68.0% / 69.8%) | cache C11 |
| 19 | cache | Recency / popularity / admission / eviction policies; risk-aware eviction | killed | dead in data | vCache streams are shuffles: repeat gap 2,144 vs 2,144 shuffled | cache C12; CL163; r3-gaps killed |
| 20 | cache | Lexical checks (numbers, token overlap) on LmArena | killed | dead in data | "no gain at any budget" | cache C13 |
| 21 | cache | Cache as stopping evidence: cached answer compared with the first fresh answer, agreement ends thinking | weak | open (untested) | simulation only: MMLU-Pro verify at 500 +2.3 [+0.9, +3.8] at 0.85x GPU-s; with a correct gate the classic cache gives the same for zero tokens; closest LaCache 2608.01718; never run on GPU | ideas-control L30-58; CL342-349 |
| 22 | cache | Depth cache: reuse the neighbour's convergence depth as the budget | killed | dead in data | -2.8 [-4.5, -1.2] / -3.9 [-5.9, -1.9] pts | ideas-control L94 |
| 23 | cache | Cache admission by thought stability | killed | inside noise | 70.0-71.2% vs 70.4% at 1.2-3.3x GPU-s | ideas-control L96 |
| 24 | cache | Effort cache: reuse the effort decision from a near miss (same template) | weak | open (untested) | replay 92.4% at 677 tokens vs 92.7% at 2092 (-0.4 [-1.2, +0.4]); GSM-Symbolic synthetic templates only; never followed up | signals S11 |
| 25 | cache | Cost-profile cache: a rejected hit predicts thinking length, used by a scheduler | weak | inside noise | predictor AUC 0.83 [0.77, 0.89]; scheduler 0.76x mean latency vs FIFO only at load 0.95, equal at 0.5-0.7 (simulation) | ideas-systems C8; CL432 |
| 26 | cache | Progressive cache: answer without thinking now, deepen the entry in idle slots | killed | dead in data | -2.4 [-4.6, -0.5] pts vs cache + early exit; "think 500 tokens and answer" beats it with no machinery; parts published (Cambazoglu WWW 2010, Krites, ThinkJev, ConServe 2410.01228, Stint 2611.20106) | vet-progressive; CL383-407 |
| 27 | cache | Priority rule for idle deepening (11 rules: LIFO, popularity, disagreement, least-deepened ...) | killed | inside noise | none beats FIFO; best +1.0 [-0.2, +2.5]; oracle +6.1 | vet-progressive L106 |
| 28 | cache | Short thought (500 tokens) + background continuation ("progshort") | weak | inside noise | +1.7 [-0.8, +4.4] over plain "500 tokens"; loses to early exit on GSM-Symbolic | vet-progressive L84 |
| 29 | cache | Load shedding + background deepening ("hybrid"), allowance per repeat, background only on an empty server | killed | inside noise | +0.5 to +3.8 vs adapt, every interval includes 0; allowance never better than unlimited | vet-progressive L102, L108, L146 |
| 30 | cache | Idle-time votes (more thinking seeds per entry); continue to 16k in the background | killed | inside noise | -1.4 to +0.9 pts at 4-7x tokens; +0.0 to +0.2 | vet-progressive L109-110 |
| 31 | small + large | Scout-Think and Tail-Handoff (quantised scout, big model finishes the tail); small + large without training | killed | dead in data | scout not faster (250 / 275 s vs 294 s); fixes 0/4, 2/22, 1/49 errors; also Tandem 2604.23623, CARGO 2607.20481 | CL12; r3-gaps killed |
| 32 | thinking | Loop watchdog on thinking (n-gram repeats, gzip) | killed | dead in data | AUC 0.39-0.61; zlib catches 0 of 11 truncated thinking runs | CL20; cross X19; signals S25 |
| 33 | thinking | zlib guard for greedy no-think runaways | confirmed (operational) | not a paper | 14 of 15 caught, 0 false alarms in 385 | cross X18 |
| 34 | thinking | No-think probe router: 2-3 cheap answers agree -> serve, else think (incl. Q8/Q4 agreement, b0/b128 agreement, sampled-pair gate) | weak | published | self-consistency cascade; -1 to -4 pts on held-out problems; sampled gate 71.3% at 13.9 GPU-s vs always think 72.4% at 22.3; loses to the complete fixed frontier | CL21; signals S2; cross X7-X8; vet-flips L55; r4-realitycheck rows 6-13 |
| 35 | thinking | Adjudication: thinking chooses among cheap candidates (hint / shortlist) | killed | dead in data | 61.0 vs 59.8 and 67.7 vs 68.0 at more tokens; the earlier "gain" was the 8192 cap | CL170-184; signals S1 |
| 36 | thinking | Selector over 4 cheap answers (majority, shortest, runner-up logprob) | killed | dead in data | oracle 79.4% but best real selector 69.3%; runner-up holds gold in 22.4% | signals S3-S4 |
| 37 | thinking | Hard deadline, then fall back to the no-think answer (short tasks) | killed | dead in data | cap 2000: -3.8 [-7.9, +0.4]; MATH-500 N=8192 -3.5 at 1.32x; abort when no commit by 4000: -0.5 / -1.4 | signals S5; cross X6; trace T18 |
| 38 | thinking | Seed racing / "shortest run wins" (incl. first finisher through n_cmpl with a width rule) | killed | published | First Finish Search 2505.18149, short-m@k 2505.17813, SART 2505.13326; first of 2 +0.6 / +2.3 pts, mostly the avoided 8192 cap (+0.1 / +0.6 without); 0.91-0.94x server time at one question | CL73; signals S6; r3-idle candidate 2 |
| 39 | thinking | Thinking length / candidate count as confidence for the served answer | weak | dead in data | AUC 0.89 GSM-Symbolic but 0.64 MMLU-Pro; candidate count 0.715 | signals S8; trace T10 |
| 40 | thinking | Batch-noise flips of two T=0 runs as a free uncertainty signal or gate | killed | dead in data | AUC 0.623 vs 0.691 for a sampled pair (-0.068 [-0.102, -0.036]); gate -3.4 [-6.5, -0.4]; possible prior work Tan et al. NeurIPS 2026 workshop (abstract only) | vet-flips; CL290-300; signals S9; ideas-systems C10 |
| 41 | thinking | Use a T=0.7 sample, not a second greedy run, as the probe | confirmed (operational) | not a paper | greedy -2.8 [-5.6, -0.2] pts and +113 tokens on MMLU-Pro; second pairing gives +2.3 [-0.2, +4.9] | signals S10; cross X20 |
| 42 | thinking | Pre-request difficulty signals (prompt features, kNN over other problems, category) | killed | dead in data | AUC 0.43-0.59 | CL72; signals S12, S22 |
| 43 | thinking | Cheap race: first finisher of 3 no-think samples | weak | inside noise | MMLU-Pro +3.2 [1.4, 5.1] but test half +1.7; GSM +0.2 [-0.9, 1.4] | signals S13 |
| 44 | thinking | Majority of 3 no-think answers from 3 phrasings | weak | inside noise | GSM +2.6 [0.1, 5.5] (paraphrase cost not charged); MMLU-Pro +0.3 | signals S14 |
| 45 | thinking | Selective prediction by match count; buy 2 more seeds when few match | weak | dead in data | +1.4 pts for +33% tokens | signals S15 |
| 46 | thinking | Stop generation after the answer line / emit the answer directly | proposed | not a paper | 8-15% of tokens | signals S16; trace T23 |
| 47 | thinking | Order the queue by probe length (shortest job first) | proposed | not a paper | mean completion -18% / -26% in a token-time model | signals S17 |
| 48 | thinking | Rewrite the question; pick a cheap phrasing per question; race phrasings | killed | dead in data | all rewrite intervals include 0; a cheap phrasing exists (x0.89 tokens) but nothing predicts it | signals S18-S20; CL73 |
| 49 | thinking | Confirm-and-exit: cut thinking when its text reaches the probe's answer | killed | dead in data | 92.0% at 1245 tokens vs cascade 92.6% at 867 | signals S21 |
| 50 | thinking | Answer-token logprob / margin / entropy as gate or stop rule | killed | dead in data | AUC 0.52-0.53 on MMLU-Pro; stop at p >= .99 loses -4.5 [-7.2, -2.0] / -4.8 [-8.8, -0.8] | signals S23; vet-stopping L39; mine M18 |
| 51 | thinking | Predict "thinking hurts"; probe-length gate | killed | dead in data | AUC 0.44-0.61; gate saves 24% tokens, loses 2.9 pts | signals S24, S26 |
| 52 | thinking | Read out the most-committed candidate at the cap instead of a retry | weak | open (untested) | +2.7 [+1.4, +4.2] against the 8192-capped baseline only (54.7% vs 35.9% for a retry, n=117); matters only while a cap binds; never run live | trace T4; signals S27, S30 |
| 53 | thinking | "No committed answer by token t" as runaway predictor for scheduling and budgets | confirmed as predictor | open (untested) | AUC 0.795 [0.746, 0.837] at 2000, 0.884 at 4000; replicated on the 16k baseline; predicts length, not error; no policy tested except "abort", which loses | trace T1, T5; CL76 |
| 54 | thinking | Exit at the second commit to the same answer (no probes) | weak | published | answer-convergence family; saves 14% / 20% tokens at +0.0 / +0.4 on capped data, 74.5 -> 72.5 on the 16k baseline | trace T2; CL78 |
| 55 | thinking | Stop at the very first commit | killed | dead in data | -0.9 [-1.8, -0.2] / -3.1 [-5.8, -0.8] | trace T3 |
| 56 | thinking | Held-out trace controller (thresholds on half the problems) | weak | open (untested) | saves 18% / 31% at -0.5 / -0.7 pts in simulation on capped runs; regex extractor, never run live | trace T6 |
| 57 | thinking | Trace-certified voting and caching | weak | not a paper | keeps 95% of the majority-of-3 gain with 67% of tokens; ceiling +2.3 / +0.9 pts | trace T7 |
| 58 | thinking | State memory per question class (sibling was mixed -> no thinking) | weak | inside noise | 43.9% tokens saved at -1.3 [-3.5, +0.9] | trace T8 |
| 59 | thinking | "Thinking helps only in pure traces" | hypothesis | inside noise | +6.4 [-1.5, +14.5]; reversed on the 16k baseline | trace T9 |
| 60 | thinking | Doubt words, seed divergence point, tail length as predictors | killed | dead in data | AUC 0.45-0.72; 0.53-0.58 | trace T11, T12, T14; vet-flips L85 |
| 61 | thinking | Cut question restating; exit on a repeated number; abort at the first switch; purity-weighted votes; paid no-think second opinion | killed | dead in data | 7-9% of words; -22 to -53 pts; -1.9 [-9.4, +5.0]; -0.2 to +0.2; saves less than the free rule | trace T13, T15-T17, T19 |
| 62 | thinking | A rule that beats the model's own final choice among its candidates | killed | dead in data | final 55.4%, first candidate 45.8%, most-committed 51.9%; oracle 82.3% unreached | trace T21-T22; CL80 |
| 63 | thinking | Forced commit probe at 2000 / 4000 tokens; two-option forced choice on mixed traces | proposed | open (untested) | no data; targets the 55% -> 82% gap | trace T25-T26 |
| 64 | thinking | Stop a Q2_K model at its first commit | weak | open (untested) | 71% at 2593 thinking tokens vs 70% at 4797, n=100 | trace T24 |
| 65 | thinking | Thought window: keep only the last W thinking tokens (context shift) | killed | dead in data | MMLU-Pro long runs 67.5 -> 57.5 -> 42.5; speed +10-35%; eviction itself is published (R-KV 2505.24133, ThinKV 2510.01290) | CL186-194; cross X2 |
| 66 | thinking | Evict the trace to its last 150 words before the write-up | weak | inside noise | GPU time -4.6-9.1% at -0.5 to -2.1 pts | cross X3 |
| 67 | thinking | Register-forced cut (force a write-up opener after the budget) | candidate | open (untested) | counterfactual only: GSM8K b256 97.5% at 405 tokens vs 98.0% at 1718; MMLU-Pro loses 6.5-9.5; close to s1-style budget forcing | cross X5 |
| 68 | thinking | Votes or diversity across weight precisions as an error signal | killed | dead in data | vote loses 8.5-9 pts; unanimity covers 74% at 87.2% where thinking also scores 87.2% | cross X9, X11 |
| 69 | thinking | Search 164-317 policies on half the questions | killed | dead in data | the picked policy lost 12 / 17 pts on the other half | cross X10; CL95 |
| 70 | thinking | Leak-vs-restart mode as a difficulty signal | killed | dead in data | AUC 0.52-0.61 | cross X12 |
| 71 | thinking | Per-question minimal budget; tuning budgets between 128 and 2048 | killed | inside noise | b128 -> b512: 7 fixed, 8 broken | cross X16-X17 |
| 72 | thinking | The model's own budget estimate as router or budget (thinkingbudget estimate / route) | killed | dead in data | estimate 3-5x too low; AUC 0.57-0.73; gain over the fixed frontier -0.1 [-2.2, +1.3]; route switched thinking off in 0 / 8 / 29 of 200 | cross X21; r4-realitycheck rows 1-5 |
| 73 | thinking | Several short attempts instead of one long one; give the writer the first 150 words of a trace | killed | dead in data | thinking length Spearman 0.91-0.95 between runs; 77.0 vs 77.5 | cross X23-X24 |
| 74 | thinking | Early exit by forced-answer probes, stop when two agree | works, not new | published | Dynasor-CoT 2412.20993, 2606.30852; 1.9-2.1x fewer tokens but -0.8 [-2.3, +0.3] / -2.5 [-6.7, +1.7] against thinking to 16k | CL203-219, CL305; vet-stopping L13 |
| 75 | thinking | Draft first, then think over the draft (prefill "review") | killed | published | COPT 2605.20075, ThoughtMani 2504.13626, CoThink 2505.22017, JointThinking 2508.03363, DART; smoke test: the model closed thinking at 0 tokens; arms never run | CL54-60 |
| 76 | thinking | "Rebound" after a thinking limit (leak or restart) as a finding | killed | published | Thinking Inertia 2610.11765, ThinkDial 2508.18773 | CL61, CL92 |
| 77 | thinking | Probe schedule derived from the cost law | killed | dead in data | densest recorded schedule is cheapest at equal accuracy for probe lengths 5-400; depth factor cancels; also 2606.30852, RAPS 2612.12491 | vet-stopping (i); ideas-control L97 |
| 78 | thinking | Give-up point / three-way decision force-continue-restart / "continue to 12k then answer without thinking" | weak | inside noise | crossing at 10-14k never significant (5-14 problems); worth 1.05-1.11x GPU time; frame published (Re-FORC 2511.02130, 2604.10739, 2609.03436) | vet-stopping (ii); ideas-control L98 |
| 79 | thinking | Method ranking changes between tokens and GPU-seconds; depth-weighted accounting | killed | dead in data | 0 robust rank swaps in 136 + 66 pairs; accounting itself published (Kinetics 2506.05333, Tokenomics 2612.19087) | vet-stopping (iii); ideas-systems C9 |
| 80 | thinking | Depth premium: savings of tail-cutting methods grow with busy slots | survives as a number | not a paper | x1.91 tokens -> x2.43 GPU-s at 12 slots (law-based); a corollary of the law; 2606.30852 sees no effect on an H100 | vet-stopping L65; vet-configurator L184 |
| 81 | thinking | Joint sweet spot of probe schedule x cap x slots | weak | not a paper | open only as a configuration study; no interior optimum | vet-stopping (iv); vet-configurator |
| 82 | thinking | Probe as intervention: cap the probe's answer length / concise probe | candidate | open (untested) | by truncating recorded probes: MMLU-Pro cap <= 512 keeps accuracy at x1.2, cap 1024 gives x2.08 at -2.5; 16-token probes never exit on GSM; Dynasor already uses 20-token probes; the 1 h GPU run was never done | vet-stopping L72; ideas-control L17; ideas-systems L162; CL327, CL360 |
| 83 | thinking | No-think answer as "probe zero" | weak | inside noise | GSM held-out x1.36 [1.07, 1.55] fewer tokens; nothing on MMLU-Pro | vet-stopping L37 |
| 84 | thinking | Early exit with a hard cap (first probe f x cap D); agree-3; first-probe depth | killed | published | 2606.30852, RAPS, LASER; tuning on half does not transfer (GSM -0.3, MMLU-Pro +0.4 [-3.8, +2.5]) | ideas-control L78-87; vet-stopping L40, L71 |
| 85 | thinking | Joint stop rule: agreement or probe confidence or text commitment | killed | dead in data | -3.7 [-6.0, -1.7] / -4.2 [-7.1, -1.5] | ideas-control L93 |
| 86 | thinking | Probe trajectory as confidence for the served answer | killed | published | TRACE, MARS 2606.12935; AUC 0.53 / 0.71 | ideas-control L95 |
| 87 | thinking | Cross-request convergence (stop when sibling requests converge) | killed | published | Parallel-Probe 2602.03845, MARS; GSM +0.2, MMLU-Pro -1.9 [-4.3, +0.5] | ideas-control L99 |
| 88 | thinking | Small static thinking budget (250-1000 tokens) on short tasks | killed | dead in data | 250 tokens is worse than no thinking: 87.7 vs 90.5, 62.3 vs 64.4 | ideas-control L19; vet-progressive L58 |
| 89 | thinking | Marker brake: negative logit_bias on restart words after 300 tokens, strength by load | candidate | open (untested) | target is right (94 long runs hold 90% of such words; AUC 0.72-0.74 for a wrong answer) but no accuracy evidence; mostly published (NoWait 2506.08343, AlphaOne 2505.24863, CALM 2610.25908, 2606.00206); never run | r3-gaps candidate 2 |
| 90 | thinking | Load-dependent thinking budget or deadline (queue length sets the cap) | killed | published | LASER 2606.31580, CALM-MAS (APSys 2026), Weir 2612.28028, Hopp et al. 2007; and no gain vs the best static budget under Poisson arrivals (median latency ratio 0.99-1.22; simulation) | r3-deadline; ideas-systems C1; CL854-871 |
| 91 | thinking | In-flight truncation of running requests when a queue forms | killed | dead in data | 0 wins, 19 losses of 31 cells under Poisson; worse than switching at admission | r3-deadline candidate 3 |
| 92 | thinking | Early exit plus load deadline; three load levels; threshold derived from the step law | killed | dead in data | 1.33-1.44x the static pick; tuned thresholds scatter from 4 to 48 | r3-deadline L154-162 |
| 93 | thinking | Probes in idle slots, probe density by load | killed | published | Dynasor-CoT (parallel 20-token probes), SpecExit 2509.24248; gain 1-2% once probes are short | ideas-systems C2 |
| 94 | thinking | Deferred thinking: short answer under load, finish in idle slots | not tested | published | Sleep-time Compute 2504.13171, ConServe, Krites; the tested sibling (progressive cache) is dead | ideas-systems C3 |
| 95 | thinking | Optimal thought-compaction period W* from the law | killed | published | InftyThink 2503.06692, Delethink 2510.06557, Accordion 2602.03249; W* is below every chunk size that keeps accuracy | ideas-systems C5 |
| 96 | serving | The step cost law as a contribution | killed as novelty | published | roofline 2601.21351, LIMINAL 2507.14397, Aladdin 2405.06856, Tokenomics 2612.19087; kept as a measured law (section 2) | CL141; vet-configurator L41; lit3 |
| 97 | serving | KV-cache quantisation to speed up decoding | killed | engine already does it | without --kv-unified +8% (one weak run); with it on b12444 the context term is 2.4-2.6x larger; known regression fixed upstream in b12889 / b12902 | CL108-116, CL991-1023; r4-mechanism |
| 98 | serving | Contiguous-slot placement by the gateway | killed | engine already does it | --kv-unified removes the effect; Ollama #20398, Kronk #1050, dashline PR #4 | ideas/slots.md; CL227-250 |
| 99 | serving | Cost-model configurator (slots x precision x cap x early exit) | killed | not a paper | throughput rises with slots in 110 of 110 rows, p95 never worse in 497 of 497: no sweet spot; law, simulator and batch advisor are published (LIMINAL, SLIM 2607.29575, Vidur 2405.05465, AIConfigurator 2601.06288) | vet-configurator; CL362-381 |
| 100 | serving | "Correct answers per GPU-hour" to choose the cap | killed | dead in data | maximised by not thinking (6575 vs 437 per hour) | vet-configurator L172 |
| 101 | serving | Slot limit from a speed floor (>= 10 tok/s per stream) | weak | not a paper | one-line formula: about 45-56 slots without thinking, 12-21 with | vet-configurator L159-168 |
| 102 | serving | The 16-slot law breaks at 40 slots | survives as a pointer | open (untested) | 12 old runs, flags unknown: per-stream part 1.35 ms (law 0.87), context slope 0.67 (law 1.14); the 2 h GPU block was never run | vet-configurator L81-94 |
| 103 | serving | Configuration law: Q4 gain decays with batch context; useful slots k_half | weak | not a paper | 1.40 / 1.27 / 1.12 observed vs 1.39 / 1.28 / 1.12 predicted; "one line of algebra on a known law" | ideas-systems C6 |
| 104 | serving | Map of weight precision x load x early exit | weak | not a paper | Q4_K_M 1.33-1.61x cheaper per correct answer at 12 slots (n=100, load axis extrapolated); 2606.00206, 2606.02011, RAPS | ideas-control L60-76 |
| 105 | serving | More slots / least-attained-service scheduling for thinking traffic | killed | dead in data | LAS +75% mean latency in the later simulator; "more slots do not help" was itself corrected as too pessimistic | cross X13-X15; sched L139; CL377 |
| 106 | serving | Context-length-aware queue (shortest context first, with ageing, expected-cost ordering) | killed | published | Aladdin 2405.06856, CascadeInfer 2512.19179, Andes, Medha, PEACE; and in simulation 0% at load <= 0.5, -2% at 0.8, -10% at 0.9; 73% of the gain is plain shortest-job-first | sched; lit3 B; CL621-632 |
| 107 | serving | Slot segregation by context length; gateway concurrency cap | killed | dead in data | 0.0 to +1.9% (worse); cap 8: +161% | sched L130-143 |
| 108 | serving | Speculative decoding steered by load or context (as a method) | killed | published | TurboSpec / SmartSpec 2406.14066, Nightjar 2512.22420, MagicDec 2408.11049, Hybrid Spark 2611.05611; per-request speculation fields are compiled out in b12444; best length per load adds <= 0.08x | r3-idle; ideas-systems C4 |
| 109 | serving | "A long prompt cancels the gain of draft-model speculation under load" as a measurement | candidate | open (untested) | model from 8 one-slot runs: 0.6B drafter, 4 draft tokens, full document 1.88 / 1.34 / 1.07x at 1 / 4 / 12 slots; the 2 h GPU run was never done | r3-idle candidate 1 |
| 110 | serving | n-gram / prompt-lookup drafts as a method | killed | engine already does it | --spec-type ngram-* is built in; ideal lookup 1.59 tokens per step but the real ngram-simple gave 1.01x on thinking | r3-idle killed |
| 111 | serving | Draft by the same model on a compressed context, verify on the full one | killed | published | RAPID 2502.20330, MagicDec, TriForce; the server takes no external draft | r3-idle killed |
| 112 | serving | Votes or merged parallel runs on idle slots | killed | inside noise | +0.5 / +1.0 pts for 1.24-1.49x server time; RASC, CGES, MARS | r3-idle killed; mine M4 |
| 113 | serving | Map-reduce over chunks on idle slots | killed | published | METIS 2412.10543 switches by load | r3-idle killed |
| 114 | serving | Work ahead of time (notes or KV for likely documents) | killed | published | Sleep-time Compute, CacheGen, TurboRAG, RAGCache; slot restore already removes prefill | r3-idle killed |
| 115 | serving | Evict or park stale prompts of idle slots | killed | engine already does it | --cache-idle-slots (default on); measured 36.0 ms at one busy slot with 11 idle 7.7k contexts | r3-idle killed; r3-gaps killed |
| 116 | serving | Probe or fork a busy slot from an idle one | killed | published | Dynasor; a new slot must re-read the prefix | r3-idle killed |
| 117 | serving | Think on a small context, answer on the full one | killed | published | draft-then-check family; the full document adds no F1 over 3000 tokens | r3-idle killed |
| 118 | serving | Race or vote at near-zero cost through shared document cells | killed | inside noise | killed on a premise later refuted (children do share reads: 63 vs 125 ms); re-priced, a race of 2 still saves about 10% of time for +0.6 to +2.3 pts | r3-idle killed; r4-workloads killed; CL1035 |
| 119 | serving | Deterministic serving at the gateway | killed | published | flips come from batch shape inside the engine (CoRun 2608.14376, SamePath 2612.11575) | r3-gaps killed |
| 120 | serving | Gateway-side chunked prefill pacing | killed | published | Sarathi family, 2609.07883; compression removes most prefill | r3-gaps killed |
| 121 | serving | Route between Q4 and Q8 by context length; per-token precision switching | killed | dead in data | Q4 is never worse here, the gain only shrinks; Mixture-of-Quants 2612.23031 needs engine planes | r3-gaps killed |
| 122 | serving | Position-independent chunk cache on llama.cpp; reuse of chunks across documents | killed | published | CacheBlend 2405.16444, KVCOMM 2510.12872, PIC 2611.41720, MiniPIC 2606.13126; cache reuse only matches forward | r3-gaps killed; r4-workloads killed |
| 123 | serving | Energy sweet spot | killed | dead in data | decode power 35-43 W in all 45 rows; energy = time x 39 W within 6% | CL1006; r4-mechanism L88-99 |
| 124 | serving | "The context term is not byte traffic" / correction of published byte models | killed | dead in data | it is byte traffic: coefficients predicted from bytes moved (1.555 vs 1.586 measured for q8_0); the slowdown is the regression above | r4-mechanism; CL1013 |
| 125 | serving | Step law with a context coefficient predicted without fitting, three KV types | confirmed | confirmed | f16 0.611-0.619 vs 0.614 predicted; q8_0 1.586 vs 1.555; q4_0 1.447 vs 1.402; a paper section, not a novelty | r4-mechanism §2 |
| 126 | long context | Prompt re-read tax as a phenomenon, and its growth with busy slots | confirmed, not new | published | Aladdin, CoMem 2605.30842, SLIM, Tokenomics, Hydragen 2402.05099; measured here: full vs 25% prompt 1.18x / 1.58x / 2.12x at 1 / 4 / 12 slots | ideas/reread-tax.md; lit3 C; CL442-467, CL618 |
| 127 | long context | Token-level compression measured under concurrency (slower at 1 slot, faster at 12) | confirmed | confirmed | cutting to 10% is 0.88x at 1 slot (modelled from measured tokens and step law) and 1.92x at 12; only batch-1 studies found (2604.02985, 2609.17564) | CL502-526; lit3 C; r3-gaps §4 |
| 128 | long context | About 3000 retrieved tokens are enough for the thinking model | confirmed | confirmed | fresh 300 questions: -0.0 [-3.3, +3.5]; pooled 600: +0.9 [-1.8, +3.3]; wall time 2.45x shorter at 12 workers | CL804-820; verify_grid.out |
| 129 | long context | A token budget beats a ratio at equal prompt size | not replicated | inside noise | grid +4.7 [+1.2, +8.5]; fresh questions +0.9 [-2.6, +4.5] | CL575, CL818 |
| 130 | long context | Context budget that follows the load (4500 at low load, 3000 at high) | weak | not a paper | cheapest arm within 2 F1 points: b4500 at 1 slot (68% of resamples), b3000 at 12 (91%); cost is modelled | r4-realitycheck; CL576 |
| 131 | long context | A long prompt cancels the gain of weight quantisation | confirmed | confirmed | Q4_K_M over Q8_0 at 12 slots: +9% with a 14k prompt, +39% with a short one; one run per cell, speed only; implied by KV4-RL 2610.14448 and 2609.30854 | CL464; verify_step.out |
| 132 | long context | Compression chosen per question by the model's verdict (escalation ladder) | killed | dead in data | in sample +1.7 to +2.7; chosen on half, scored on half -1.3 to -2.5 | CL528-545 |
| 133 | long context | Ladder on an in-thinking signal (start at 10%, add document on a cue) | weak | inside noise | +2.0 [-0.3, +5.0]; escalates 52-84% of questions | CL537 |
| 134 | long context | No-think confidence, disagreement across ratios, retrieval scores as "needs more context" signals | killed | dead in data | AUC 0.55-0.67, 0.53-0.68, 0.41-0.51 | CL539 |
| 135 | long context | Answer-agreement cascade between budgets (3 variants) | killed | dead in data | -1.3 [-4.4, +0.5], held-out -2.6; nothing to escalate to (full document scores 0.393 where b3000 and b4500 differ) | mine M1-M3 |
| 136 | long context | Vote or medoid over 2-4 budgets; vote over compressed variants | killed | dead in data | 0.626-0.657 vs 0.659 best single arm; +0.037 [-0.025, +0.103] without thinking | mine M4; cache C15 |
| 137 | long context | First-finished of 2-4 budgets on a full server | killed | dead in data | +3.4 to +4.2 in sample at 2.0-5.2x cost; held-out +0.8 to +1.9 | mine M5-M6, M8 |
| 138 | long context | Race b3000 + b4500 on idle slots (plus hedge and third stream) | marginal | inside noise | +3.0 [+0.8, +4.9] over the hull at 1 question, held-out +2.3 (-0.6, +4.8); 1.19x cost at 4 questions; racing is published (First Finish Search) | mine M7, M9-M10; CL647 |
| 139 | long context | Router before the answer (question form, document size, retrieval scores) | killed | dead in data | the +6.2 at k=12 is task identity; trained on two tasks, applied to the third -3.5 to -0.6 | mine M11-M13 |
| 140 | long context | Cascade on thinking features of the small run | killed | inside noise | +1.7 [-0.9, +3.2]; held-out +0.2 / +0.3 / -0.7 | mine M14-M15 |
| 141 | long context | "Compression improves the answer" | killed | inside noise | 19-24 questions "improve" at every level; MuSiQue +8.2 [+1.1, +15.8] is one cell of twelve | mine M16; cache C16 |
| 142 | long context | Redo when the answer abstains; abstention repair from a small context | marginal | inside noise | +1.7, intervals include 0; held-out +0.3 / +0.7 / -0.2 | mine M17, M26 |
| 143 | long context | Thinking deadline on a 3000-token context with a no-think fallback | marginal | open (untested) | clean simulation +2.8 [-1.3, +4.9] at k=1 and -0.1 at k=12; proxy +5.2 [+1.8, +7.2]; r3-deadline lower bound -2.1 to -2.8 pts; no forced answers on LongBench were ever recorded | mine M19-M20; r3-deadline L150 |
| 144 | long context | Any router towards a smaller context; accept b1000 when it thinks <= 300 tokens; oracle context router | killed | dead in data | less context makes thinking longer: b1000 costs 35.9 s vs 30.9 s at 1 slot; oracle is flattered by noise | mine M21-M23 |
| 145 | long context | Thinking features as a confidence score for the served answer | by-product | open (untested) | out-of-fold AUC 0.74-0.81; no policy uses it | mine M24 |
| 146 | long context | Read once, think on notes (two plain requests) | works, not new | published | Closed-Book Thinking 2612.28085, LookAway 2611.24259 app. G; measured: F1 0.634 vs 0.642 (-0.8 [-4.4, +2.8]), thinking 320 vs 639 tokens | ideas/read-once.md; lit3 A; CL822-836 |
| 147 | long context | Notes written with thinking | works, costly | published | Closed-Book "tags inside thinking"; F1 0.659 but 40.4 / 14.8 / 9.2 s vs 29.6 / 11.9 / 7.9 for the full document | CL829; r3-closedbook killed |
| 148 | long context | Narrowed book: about 20 tokens of pointers, gateway copies the sentences | candidate | open (untested) | modelled 0.43x of the full document at 12 slots; risk: pointing without thinking (LookAway clips control -4 to -7); stage 1 (45 min) never run | r3-closedbook candidate 1 |
| 149 | long context | Closed-Book on a stock server through n_cache_reuse, with a load rule | candidate | open (untested) | not run as such; weakened by later data (question cells alone give F1 0.252; KV subset = text) | r3-closedbook candidate 2 |
| 150 | long context | Look-ups on the cached document for the second hop | weak | not a paper | cost argument only; Minions, ReadAgent, IRCoT, Pichay | r3-closedbook candidate 3 |
| 151 | long context | Open-book fallback when notes are insufficient; decide per question whether to close the book | killed | dead in data | questions that need the book hold 65% of thinking tokens: 9.6 s vs 7.4 s at 12 slots; needs the router that does not exist | r3-closedbook killed |
| 152 | long context | Drop the document at a fixed point of free thinking | killed | published | fixed-step withdrawal, tested in LookAway (-4.5 pts); in our traces 64-69% still add document facts after token 200 | r3-closedbook killed |
| 153 | long context | Evidence-chain notes; one-token passage ranking; narrowing to cited passages; closing the book on top of a 3000 budget | killed | not a paper | prompt variants or arithmetic losses (cited passages are 2.5-3.8k tokens = budget 3000) | r3-closedbook killed |
| 154 | long context | "Warm budget": keep the KV cells of the retrieved passages (n_cache_reuse) instead of resending text | killed | dead in data | KV minus text: -4.1 [-7.8, -0.5] / -1.7 / -0.7 at 3000 / 2000 / 1000; saves about 1.2 s per question; near Portal 2612.19499 | r3-gaps candidate 1; CL838-904 |
| 155 | long context | Evict mid-thinking to the passages the trace names | killed | published | Declarative Attention 2609.02737, Closed-Book, Portal; 1.36x at k=12 | r3-gaps killed |
| 156 | long context | Isolate thinking from the document because long context shortens reasoning | killed | dead in data | no shortening on the grid (622 / 663 / 639 tokens); on fresh questions shorter context even lengthens thinking at equal F1 | r3-gaps killed; verify_thinklen.out |
| 157 | long context | Early detection of runaway generations (gap named in 2611.04098) | closed | dead in data | already measured: length is predictable, error is not; continuing beats restarting | r3-gaps killed |
| 158 | shared documents | Slot forking: all askers of one document point at shared KV cells | works, not new | published | Hydragen 2402.05099, RelayAttention 2402.14808, PAT 2511.22333, Read Once Answer Many 2611.15130; llama.cpp PR #32358 merged 2026-12-17; measured 125 -> 66 -> 51 ms per step at 12 slots | r4-workloads; r4-forkprior; CL1025-1099 |
| 159 | shared documents | Primer request + n_cmpl on the unmodified b12444 server for different questions | killed | dead in data | child slots are cleared (prompt_clear): 125.4 ms and 79.7 s to first token, same as own copies | CL1037-1040 |
| 160 | shared documents | Crossover "share the full document" vs "retrieve 3000 tokens per asker" as a function of askers | running | open (untested) | not found in the literature; arithmetic gives k* = C_doc / C_sel = about 4; stage 1 partly on disk, stage 2 not started at the time of this review | r4-forkprior Q4; CL1103-1127 |
| 161 | multi-turn | Wall-clock exchange rate "re-read or remember" against Think or Remember 2611.10982 | candidate (measurement) | open (untested) | model only: Drop / Keep 0.97 / 0.90 / 0.80 at 1 / 4 / 12 slots vs 1.17 in the count model; needs a replay tool; never run | r4-workloads candidate 2 |
| 162 | multi-turn | Default idle-slot caching against pinned slots in agent loops | candidate (setting) | not a paper | from code: up to about 20% of wall time; an engine setting | r4-workloads candidate 3 |
| 163 | multi-turn | Keep the answer's cells when reasoning is dropped; hide a long tool result by KV shift | killed | published | saves 0.1-0.2 s per turn; visibility editing is Portal 2612.19499 | r4-workloads killed |
| 164 | multi-turn | Keep or drop reasoning, or compact history, by load | killed | published | Think or Remember 2611.10982, CoMem, Complexity Trap 2508.21433, Mark Now Sweep Later 2612.28038 | r4-workloads killed; r3-gaps killed |
| 165 | multi-turn | Park or evict a waiting conversation; slot affinity; admission with more conversations than slots | killed | published | InferCept 2402.01869, Continuum 2511.02230, ToolKV 2612.27994, PARK 2611.34584, Preble 2407.00023, 2612.11419, CARTA 2612.14381, Tandem 2612.14344 | r4-workloads killed |
| 166 | multi-turn | Strip reasoning_content at the gateway | killed | published | it is the Drop policy: -9 to -23 pts in 2611.10982 | r4-workloads killed |
| 167 | multi-turn | Idle cached conversations slow running ones | killed | engine already does it | not in the default rows path; the dense path clears idle slots | r4-workloads killed |
| 168 | shared documents | All questions in one prompt on one slot; notes written once per document for all questions | killed | published | 44.6 ms per token vs 11.4 with 12 copies, answers interfere (2611.15130 Table 9); MEMENTO 2612.10360 | r4-workloads killed |
| 169 | long outputs | Parallel sections of a long answer on free slots; thrash control | killed | published | Skeleton-of-Thought 2307.15337 (4.8x on an empty server, 1.0x on a full one); Stint 2611.20106 | r4-workloads killed |
| 170 | protocol | "Adaptive per-question policies do not beat the fixed frontier at equal server cost" as protocol and result | holds only narrowly | published | CRE-Router 2606.27457, 2608.23023, 2606.26836, RouterBench 2403.12031; holds for 8 re-allocating families against a complete frontier (-8 to +3, no interval above 0), fails for caches and two-endpoint cascades; cost is modelled | r4-realitycheck; CL946-969 |
| 171 | long context | Long-context position effects ("lost in the middle") | none seen | inside noise | F1 by answer position 0.475 / 0.376 / 0.477; Spearman -0.07 [-0.23, +0.11] | cache C14 |

| cause class | rows |
|---|---|
| dead in data | 60 |
| published | 40 |
| inside noise | 26 |
| not a paper | 18 |
| open (untested) | 18 |
| engine already does it | 5 |
| confirmed | 4 |
| **total** | **171** |

| area | rows |
|---|---|
| thinking | 64 |
| long context | 33 |
| cache | 30 |
| serving | 30 |
| multi-turn | 7 |
| shared documents | 4 |
| small + large | 1 |
| long outputs | 1 |
| protocol | 1 |

## 2. Confirmed facts, with their strength

Setting unless a row says otherwise: Qwen3-8B Q8_0, llama.cpp b12444, 12 slots, `--kv-unified`, f16 KV, thinking on. "Grid" = the 300 LongBench questions (HotpotQA, 2WikiMQA, MuSiQue, 100 each) used for exploration; "fresh" = the 300 held-out questions (`output/explore/held/`). Intervals are 95% bootstrap over questions unless stated. Every LongBench arm is one run.

### 2.1 Serving speed (clock measurements)

| # | fact | evidence | repeated? | limits | check |
|---|---|---|---|---|---|
| 1 | Step law: `step_ms = 36.2 + 0.32 k + 0.619 k C` (k generating slots, C context in thousands of tokens) | 25 rows, slots 1 / 2 / 4 / 8 / 12 x 5 prompt sizes; mean error 1.1%, max 2.4%, in sample | yes: re-measured three days later, 15 rows, `36.1 + 0.37 k + 0.611 k C` | one run per cell; every slot holds the same context (mixed batches are an extrapolation); never measured above 12 slots; synthetic load (one truncated HotpotQA prompt, 350 generated tokens) | [V] `verify_step.out`, coefficients identical |
| 2 | The context coefficient is byte traffic: 147.5 KB per cached token at about 240 GB/s gives 0.614 | fits 0.611-0.619; with Q4_K_M weights the law is `23.2 + 0.34 k + 0.613 k C` (15 rows): the weight term falls, the context term does not | three independent fits | the 240 GB/s is taken from another paper (GAAC 2610.38210), not measured here; the code path was read, not instrumented | [V] fits; [R] code reading |
| 3 | Quantised KV with `--kv-unified` on b12444 makes the context term 2.4-2.6 times larger: q8_0 `36.2 + 0.33 k + 1.586 k C`, q4_0 `34.8 + 0.83 k + 1.447 k C`; 310 ms against 144 ms per step at 12 x 14k | 15 rows per type; predicted from bytes moved 1.555 and 1.402 | no | build-specific: a regression of b12059-b12888, fixed upstream on 2026-12-01; q4_0 fit has one point 14% off; the in-place kernel (no `--kv-unified`) and a fixed build were never measured | [V] fits |
| 4 | Without `--kv-unified` busy slots that are not neighbours are decoded in separate passes: 2x, 3.7x, 4.4x slower for 2 / 4 / 6 scattered requests; the flag removes it | `slots.jsonl`, two repeats, second server on a shared GPU (ratios only) | two repeats | known engine issue; absolute speeds not usable | [R] |
| 5 | The unified layout decodes a little faster (context coefficient 0.619 against 0.694) but reads cold prompts slower: 12 x 14k tokens reach the first token after 113 s against 74.5 s | decode: 10 non-unified rows at 4 and 12 slots; prefill: one row each | no | prefill difference is one pair of rows; the mechanism is a hypothesis of `r4-mechanism` | [V] rows in `reread-smoke2.jsonl` |
| 6 | Prompt re-read tax: tokens/s per stream with the full 14k prompt against 25% of it: 1.18x / 1.32x / 1.58x / 1.97x / 2.12x at 1 / 2 / 4 / 8 / 12 busy slots; server throughput at 12 slots 84 against 274 tokens/s | 25 rows | covered by fact 1 | as fact 1 | [V] |
| 7 | A long prompt removes most of the gain of weight quantisation under load: Q4_K_M over Q8_0 at 12 slots +9% with the full prompt and +39% with a short one; at 4 slots +19% and +52%; at 1 slot +44% and +48% | one row per cell | no | speed only; Q4_K_M with thinking on LongBench was never scored | [V] |
| 8 | Shared document cells, 12 slots, one 11.5k-token document: 125.0 / 125.5 ms per step with own copies; 63.3 / 63.5 / 66.0 / 66.2 ms with shared cells on the default attention path; 47.9 / 48.3 / 50.8 / 50.7 ms on the dense path; 44.4 ms for one slot alone. First token for the burst 82.5 s -> 4.4 s (+0.2 s per question) | `fork-smoke.jsonl`, `fork-patched.jsonl`: two server images, two rounds | yes, 3-4 repeats of each level | one document, one model, short generations; different questions on shared cells need the test image with one condition removed (or upstream after 2026-12-17); the dense path depends on a debug variable and doubles cold prefill time without sharing (145 s against 82 s) | [V] |
| 9 | The same under real thinking traffic (stage 1, questions of one document arrive together): 15.9-16.0 tokens/s per stream with 8-12 askers on the default path, 20.2 on the dense path (63 and 50 ms per step) | 118 questions on 12 documents with 8-12 askers | consistent with fact 8 | partial data, see section 4d | [V] `verify_more.out` |
| 10 | GPU power while decoding is 34-43 W in all 45 rows; energy per token = step time x 39 W within 6% | `kvprec-power.csv`, 1 Hz | no | one afternoon | [R] |
| 11 | Stage-A speed facts: prefix cache cuts time to first token from 5.34 s to 0.09 s on a 13.5k prompt (one slot); draft-model speculation 2.9x without thinking and 2.4x with thinking on GSM8K (one slot, n=40, greedy match only) | `output/prefixcache`, `output/specdecode` | no | one slot only; slot restore is 0.16 s on an idle server but 0.9 s under 12 workers (`kvsubset`) | [R] |

### 2.2 Long documents with a thinking model

| # | fact | evidence | on fresh questions? | limits | check |
|---|---|---|---|---|---|
| 12 | About 3000 retrieved tokens keep the F1 of the full document (12.5k tokens) | grid +1.7 [-1.9, +5.4]; fresh -0.0 [-3.3, +3.5]; pooled 600 questions +0.9 [-1.8, +3.3] | yes | one model, three multi-hop tasks with one question per document, bge-m3 retrieval, thinking cap 4096; the full-document F1 itself differs by 4.6 points between the two question samples (0.642 and 0.596) | [V] `verify_grid.out` |
| 13 | Wall time at 12 workers with cold documents: 5269 s for the full document against 2154 s for the 3000 budget (2.45x) on the fresh questions; 5556 s against 2122 s on the grid | clock, one run per arm | yes | cold documents under the unified layout, where reading prompts is about half of the full arm's time and slower than in the other layout (fact 5); the decode-only gain 1.05x / 1.39x / 1.88x at 1 / 4 / 12 slots is [model] | [R] wall; per-request latencies [V] |
| 14 | Strong shortening loses: 10% of the document -9.0 [-13.9, -4.2] on the grid and -13.2 [-18.0, -8.1] on fresh questions; a 2000-token budget -4.9 / -1.3, pooled -3.1 [-6.1, -0.2] | 300 + 300 | yes | | [V] |
| 15 | Less context means longer thinking: +233 tokens [+135, +337] at 10% on the grid, +380 [+276, +488] on fresh questions. On fresh questions also at equal F1: +113 [+46, +182] at 50%, +137 [+68, +211] at the 3000 budget (grid: +24 [-41, +92] and +70 [-4, +150]) | paired per question | yes | | [V] `verify_more.out` |
| 16 | Reversal with load: cutting to 10% is 0.88x (slower) at one busy slot and 1.92x faster at 12; a 1000-token budget costs 34.3 s against 27.1 s for 4500 tokens at one slot and 4.9 s against 7.4 s at 12 | measured thinking lengths x step law | not computed | **[model]**: never clocked end to end at 1 or 4 workers | [R] |
| 17 | The tail: on the 3000 budget the questions that think more than 700 tokens are a third of all, hold 71% (grid) and 75% (fresh) of the thinking tokens, and score F1 0.431 (grid, n=94) and 0.305 (fresh, n=103); the rest score 0.764 and 0.748. No context arm repairs them (full document 0.48 on the same grid questions) | 300 + 300 | yes (new in this review) | share of server time (53-67%) is [model] | [V] `verify_extra.out` |
| 18 | Agreement of two context arms separates right from wrong, and the full document does not help where they disagree: 3000 budget and 25% agree on 199 grid questions (F1 0.769) and disagree on 101 (0.443; full document 0.393); fresh: 194 at 0.737, 106 at 0.338 (full 0.376) | exact string match of answers | yes (new in this review) | needs a second full run per question | [V] |
| 19 | Choosing the context per question fails: verdict of the model AUC 0.59-0.65, no-thinking confidence 0.55-0.67, retrieval scores 0.41-0.51; every ladder, cascade, vote and router is at or below the fixed arms when chosen on one half of the questions and scored on the other | grid, split-half | partly: on fresh HotpotQA the probe rule gives -2.6 [-7.5, +2.0] (n=100) | split-half inside the questions the ideas were designed on; fresh check exists for one task only | [R]; fresh part [V] |
| 20 | "Oracle" headroom is mostly the maximum of noisy runs: four equally good arms (0.642-0.659) give 0.706 / 0.735 / 0.753 for the best of 2 / 3 / 4 | grid | no | | [R] |
| 21 | Notes written without thinking, then thinking on the notes, two plain requests: F1 0.634 against 0.642 (-0.8 [-4.4, +2.8]); thinking 320 tokens against 639. Notes written with thinking: 0.659, but costlier than the full document | grid, one run | **no** | interval also covers the -4 reported by the authors of the method; server seconds per question (18.6 / 5.8 / 3.0 at 1 / 4 / 12 slots) are [model]; measured cold wall time at 12 workers is worse than the 3000 budget (3203 s against 2122 s) | [V] F1 |
| 22 | Keeping the KV cells of retrieved passages instead of resending them as text gives no accuracy: -4.1 [-7.8, -0.5] / -1.7 / -0.7 at 3000 / 2000 / 1000 tokens; question cells alone score 0.252 | grid, one run | no | 17-23 of 300 requests re-read more than 100 tokens | [V] |
| 23 | Thinking gains +14.0 F1 [+9.2, +19.0] on the full document; the gain is +31.1 on 2WikiMQA, +10.9 on MuSiQue and +0.0 [-7.1, +6.8] on HotpotQA. Thinking is hurt more than no-thinking by shortening to 10% (difference of losses -7.2 [-12.6, -1.9]) and 5% (-11.0), not at 25% or 50% | grid | no no-thinking arms on fresh questions; the one partial file gives +6.6 [-2.1, +15.4] for HotpotQA | per-task statements rest on 100 questions | [V] |
| 24 | Trace anatomy: the gold answer is first written at thinking token 149 (median; 345 at the 90th percentile); a trace uses 4 document sentences (median); the passages it will ever name are 94% named by token 300 and contain the gold answer for 94.8% [92.2, 97.4] of questions against 84.3% for BM25 with the same tokens | grid, full-document arm | no | heuristic detectors, partly circular | [R] |

### 2.3 Thinking control on short tasks (GSM-Symbolic, MMLU-Pro, GSM8K, MATH-500)

| # | fact | evidence | limits | check |
|---|---|---|---|---|
| 25 | Early exit by forced-answer probes ("two agree") halves the tokens (1.9-2.1x) and loses -0.8 [-2.3, +0.3] and -2.5 [-6.7, +1.7] points against thinking to 16k | simulation on recorded probes, 600 + 480 runs, one seed | probes are 207-492-token second attempts, not read-outs; GPU seconds use the old law | [R] |
| 26 | A little thinking is worse than none: forced answer after 250 thinking tokens 87.7% against 90.5% (GSM-Symbolic) and 62.3% against 64.4% (MMLU-Pro) | recorded probes, one seed | two tasks | [R] |
| 27 | At the 8192 cap, continuing beats a no-thinking retry in direction: GSM-Symbolic 40.6% against 31.2% (greedy), MMLU-Pro 38.3% against 24.7% | 64 runs from 15 problems; 180 runs from 22 problems | **weak**: grouped by problem the differences are +9.4 [-3.6, +28.6] and +13.6 [-3.2, +32.8]; an earlier report had +19.5 [+2.4, +37.5] at 159 rows | [V] `verify_continue.out` |
| 28 | Thinking length belongs to the question: correlation 0.88-0.95 across seeds, 0.68-0.88 across paraphrases; the question explains 67-87% of the variance | 5400 + 4794 runs, baseline runs | runs capped at 8192 | [R] |
| 29 | "No committed answer by token 2000" predicts a run longer than 8192 tokens: 35.8% against 1.8%, AUC 0.80-0.88; it predicts length, not error | votedata and the 16k baseline | regex extractor, English only | [R] |
| 30 | Rerun noise of one greedy configuration: 1-2% of answers change on GSM8K, 8-12% on MATH-500 and MMLU-Pro; at n=200 that is a band of +-1.5 / +-3.7 / +-3.5 points; 27 of 34 no-thinking and 32 of 39 thinking comparisons in the repo are inside it | three replicated runs | published for Qwen3 elsewhere | [R] |
| 31 | Two identical T=0 requests give different answers in 14.8% [11.0, 18.8] of MMLU-Pro variants; accuracy 71.0% when equal, 26.4% when different (22.9% for one serving order) | 474 variants, mixed load | useless as a gate (worse than a sampled pair) | [R] |
| 32 | Q4_K_M weights with thinking match Q8_0 on the same 100 MMLU-Pro questions (80.0 against 80.0, [-3.0, +3.0]); Q2_K loses 10.0 [-18.0, -2.0] and thinks 1445 tokens longer | n=100 | small n | [R] |

### 2.4 Caches, protocol, simulations

| # | fact | evidence | limits | check |
|---|---|---|---|---|
| 33 | vCache benchmark labels: 872 of 9,781 exact repeats on LmArena (8.9%) carry a different class; the error of a static 0.99 threshold falls from 1.95% to 0.06% after merging identical prompts | whole stream, exact replay | lower bound on label noise; the phenomenon is published | [R] |
| 34 | vCache against static thresholds: +3.3 [+2.8, +3.7] (LmArena), +3.0 [+2.6, +3.4] (Classification), +0.1 (Search) error points at equal hit rate | split-half over the stream | computed on the shipped labels (fact 33); after merging, vCache still leads at matched error (62.2% hits against 51.8%), but a manual audit of 40 pairs by one reader points the other way | [R] |
| 35 | Against a complete frontier of fixed configurations no re-allocating policy has a gain above zero: 8 families, -8 to +3 points; cascades do beat a two-endpoint frontier (+1.5 [+0.1, +2.9], +4.5 [+2.3, +7.0]) | n = 200 per task, 300 for LongBench | server cost is [model], extrapolated for Q3 and 1.7B; only training-free routers; on LongBench the frontier has no thinking-budget or quantisation arm | [R] |
| 36 | Load-dependent thinking deadline against the best static budget: latency ratio 0.99-1.22 under Poisson arrivals; p95 -13% to -24% under bursts | 0.8 million simulated runs | **simulation only**; LongBench accuracy after a cut is a lower bound | [R] |
| 37 | Queue ordering by context length is shortest-job-first: 0% at load <= 0.5, -10% at 0.9; cutting documents to 3000 tokens gives -25% to -66% mean latency at the same arrival rate | 225,000 simulated runs | **simulation only**; replay of recorded runs is -12% to 0% off | [R] |

**Facts that rest on one run:** 3, 5 (prefill part), 7, 10, 21, 22, and every single LongBench arm. **Facts that rest on a model instead of a clock:** 16, the decode-only gains in 13, the server seconds in 21, 35, 36, 37, and every GPU-second figure of the round-2 reports (which also use the superseded law, section 3 item 5).

## 3. Corrections and contradictions

"Fix" names the lines that still carry the old statement. CL = line of `changelog.md`.

| # | statement still on file | current truth | fix |
|---|---|---|---|
| 1 | "The context term is not byte traffic"; "published byte-traffic models predict the opposite direction, so this corrects them" (CL924-925, CL1004-1005, `BRIEF4.md` line 15) | It is byte traffic. Coefficients for three KV types follow from the bytes the kernel path moves at about 240 GB/s. The models are right in form; their input must be bytes moved, not bytes stored. | Mark CL924-925 and CL1004-1005 as superseded by CL1013-1021. |
| 2 | "KV quantisation does not speed up decoding (+8%)"; map entry "M (no speed-up in llama.cpp)" (CL115, CL265, CL682, `BRIEF.md` dead list); then "it SLOWS DOWN" as a finding (CL1002) | It depends on the kernel path. Without `--kv-unified`: about equal, from one run that also contained other slots' prefill. With `--kv-unified` on b12444: context term 2.4-2.6 times larger, a known regression fixed on 2026-12-01. On this machine class a kernel that reads compressed cells in place does gain (GAAC, 1.19-1.27x). Never measured here: the in-place kernel and a fixed build. | CL115, CL265, CL682: replace by the sentence above. |
| 3 | "`n_cmpl` children re-read the shared cells every step, no Hydragen effect" (CL760, CL802; `r3-idle` lines 27 and 165; `r4-workloads` line 25) | Refuted by measurement: 63 ms against 125 ms at 12 slots on the default path, 48 ms on the dense path. Two kills that used the premise ("race at near-zero cost through shared cells", "Read Once for different questions on a stock server") need the note; re-priced, the race still gains under 10%. | Add a pointer at CL760 and CL802 to CL1035. |
| 4 | "A token budget beats a ratio; the loss follows the absolute number of tokens" (CL547-557, CL575, CL692-693; `ideas/reread-tax.md` one-sentence summary and findings 1-2; `BRIEF3.md` line 15) | Not replicated: +4.7 [+1.2, +8.5] on the grid where it was spotted, +0.9 [-2.6, +4.5] on fresh questions. "2000 tokens already lose" is also weaker (-1.3 on fresh). What holds is "about 3000 tokens are enough". | CL692-693: drop "budget instead of percentages" from "confirmed and free". `ideas/reread-tax.md`: rewrite findings 1-2 and the stale "Open" section. |
| 5 | Two step laws. Old: `35.8 + 0.87 per stream + 1.14 per 1000 context tokens` (CL85, CL256, `BRIEF.md`). New: `36.2 + 0.32 k + 0.619 k C` (CL503, CL909, CL997) | The old law was fitted on per-request averages that include other slots' prefill, on servers without `--kv-unified`. Clean values: 0.61-0.62 unified, 0.69 not unified. **All six round-2 reports (`ideas-control`, `ideas-systems`, `vet-configurator`, `vet-flips`, `vet-progressive`, `vet-stopping`) price GPU seconds with the old law**: context cost about 1.85 times too high, per-stream cost 2.7 times. Their accuracy verdicts stand; their GPU-second factors do not. Stale consequences: "a token at position 16,000 costs 5.5x" (new law: 3.9x at 12 slots, 1.3x at one), "52% of MATH-500 time is re-reading own traces", "prompt re-read is 72-78% of GPU time at 12 slots" (new law: 70% at 12 slots, 45% at 4, 18% at one), the depth-premium factors. "The law does not extrapolate to 40 slots" (CL369) is about the old law: the 40-slot context slope was 0.67, which matches the clean non-unified 0.69; the per-stream part at 40 slots (1.35 ms) is unexplained and the new law is untested above 12 slots. | Add one note at CL85 and CL256; do not quote round-2 GPU-second numbers in a paper without recomputing. |
| 6 | "The effect grows with busy slots" presented as ours (CL429, CL582; still implied at CL911 and CL1109-1110 and in the one-sentence summary of `ideas/reread-tax.md`) | Corrected at CL618: the mechanism, its growth with batch size and the formula are published (Aladdin, CoMem, Tokenomics, Hydragen). Ours: compression measured under concurrency, the budget against load with accuracy on the other axis, the quantisation interaction. | CL911: reword. |
| 7 | "Early exit keeps accuracy" (CL217, CL255, `BRIEF.md` building-block table) | True only against the 8192-capped baseline. Against thinking to 16k: -0.8 [-2.3, +0.3] and -2.5 [-6.7, +1.7] (CL305). | CL255, `BRIEF.md`. |
| 8 | "A multiple-choice probe costs about 5 tokens" | Recorded probes are 207-492 tokens; 10-15% hit their 1024 limit (CL307). A short probe was never run. | none (already corrected) |
| 9 | "Truncated = wrong", cost memory, retry without thinking (`summary.txt` A1, Q9 reading, Q10 "PASS", conclusion 4b; `research.md` "Known") | Artefact of the 8192 cap in `cmd/research/votedata` (CL25-31). In the 16k baseline runs longer than 8k are right in 18 of 22 and 8 of 13 cases. | `summary.txt`: add a header note; Q10 is not a pass. |
| 10 | "Continue instead of restart: 40.6% vs 27.1%; MMLU-Pro 30.4% vs 23.8% (56 of 227)" (CL198-201, CL260, `BRIEF.md`) | The MMLU-Pro file has 180 rows: 38.3% against 24.7%. Grouped by problem (15 and 22 problems) both intervals include zero in my recomputation; `vet-stopping` had +19.5 [+2.4, +37.5] at 159 rows. Direction yes, strength weak. | CL198-201, CL260. |
| 11 | "Q4_K_M with thinking 80% vs Q8 74.5%" (`summary.txt` A2) | Different n. Same 100 questions: 80.0 against 80.0 (CL93). | `summary.txt` A2. |
| 12 | "vCache dominates static thresholds" (`summary.txt` A11, conclusion 1) against "largely label noise" (CL154) against "+3.3 [+2.8, +3.7]" (CL956) | All three are partly right. On shipped labels static thresholds are charged with label noise (97% of the errors of static 0.99). After merging identical prompts vCache still leads at matched error. The +3.3 of `r4-realitycheck` was computed on shipped labels. A 40-pair manual audit by one reader suggests static 0.95 may be level with vCache. Unresolved. | CL956: add "on shipped labels". |
| 13 | "The oracle shows large headroom (F1 0.703)" (CL535-536; `ideas/reread-tax.md` "Tried on top") | Maximum of noisy runs: best of two equal arms already gives 0.706 (CL653). | `ideas/reread-tax.md`. |
| 14 | "`--kv-unified` is not slower in any layout" (CL247, `ideas/slots.md`) | True for decoding. Cold prefill of 12 long prompts is 1.5 times slower (113 s against 74.5 s, one row each). Every LongBench wall time in the project was taken under the unified layout. | CL247. |
| 15 | "No reasoning shift at equal accuracy: thinking 622 / 663 / 639 tokens for 4.8k / 6.4k / 12.6k prompts" (CL797; `r3-gaps` section 4 item 5) | Holds on the grid only. On fresh questions thinking is 113 [+46, +182] and 137 [+68, +211] tokens longer at 50% and at the 3000 budget, at equal F1. Do not list it as a free measurement. | CL797. |
| 16 | "One-pass reading is enough on HotpotQA" (`r3-closedbook` line 130) | Grid only: thinking gain +0.0 [-7.1, +6.8]. On the fresh HotpotQA questions the one file that exists gives +6.6 [-2.1, +15.4]. | none (do not reuse) |
| 17 | "A thinking model is hurt more by compression than without thinking" as a general finding (CL496; `ideas/reread-tax.md` finding 5) | Holds at 10% and 5% on the grid (difference -7.2 [-12.6, -1.9] and -11.0); not at 25% or 50%; no no-thinking arms exist for fresh questions. | reword |
| 18 | Three different accuracy statements for the cost model: "6.4%" (CL86), "-12% to 0%" (BRIEF3), "recorded runs are 27% slower per step than the law" (`r4-realitycheck`) | Different laws and data: old law in sample on 40 mixed runs (7.2% held out); new law replaying 12-worker LongBench runs; new law against stage-A runs made without `--kv-unified`. The new law is validated at 1.1% only on dedicated decode windows with equal contexts. | state the scope with each number |
| 19 | "22 ideas" (CL915), "about 20 policies" (CL928), "about 40 ideas" (CL1107, `BRIEF5.md`) | 171 rows in the ledger of section 1. | CL1107. |
| 20 | Slot restore "0.16 s" used in cost estimates (CL784, `r3-idle`, `r3-closedbook`) | 0.16 s on an idle one-slot server; 0.9 s to restore and 2.4 s to save under 12 workers (CL899). | none |
| 21 | Accuracy when two T=0 answers differ: "23%" (CL70, CL262, `BRIEF.md`) | 22.9% for one serving order, 26.4% averaged over both (`vet-flips`). | minor |
| 22 | MMLU-Pro "full thinking" appears as 70.4, 70.6, 72.1, 72.4, 73.3, 73.8 and 74.5 across reports | Different caps and treatments of cut runs (scored 0, forced answer, no-thinking fallback, continued to 16k) and different question sets. A number without its cap is not comparable. | always state the cap |
| 23 | `goal.md` presents the graded cache gateway as "The novelty"; `milestones.md` M7 the same; `research.md` points to `ideas/vote-cache.md`, which no longer exists; `README.md` lists CacheBlend, C2C and early exit under "Optimizations" although they are cite-only | The gateway died in the data (hint from another question 60.1% against 61.1%). The "must compare against" list in `goal.md` (vCache, LaCache, MemBoost, When to Reason, Hybrid Verified Decoding) is met for vCache only; `r3-gaps` line 60 calls LaCache "already a baseline in our notes", and no code exists. | `goal.md`, `milestones.md`, `README.md` |
| 24 | Chain-of-Draft arm: 76.5 / 39.2 / 50.0 (`summary.txt` A9) | 18-38 points below the plain no-thinking row of the same table, which suggests an answer-extraction problem rather than a property of the method. Not checked by me. | check before reporting |

Two predictions that failed and are worth remembering when reading agent reports: `r3-closedbook` expected the two-request notes to lose 3.5-4.8 points (measured -0.8 [-4.4, +2.8], and half the thinking), and `r4-mechanism` expected no gain from shared cells on the default path (measured 2x). In both cases the measurement, not the reasoning from papers or code, was right.

## 4. Unexploited material

### 4a. Strong signals that no tested candidate has used (or used only in one way)

| signal | strength | how it was used | what is left |
|---|---|---|---|
| Thinking longer than 700 tokens on a 3000-token context -> wrong answer | F1 0.43 against 0.76 (grid), 0.31 against 0.75 (fresh); AUC 0.70 / 0.80; these runs hold 71-75% of thinking tokens | escalation to more context (dead: nothing better to escalate to); a simulated deadline whose fallback was a no-thinking answer from another arm | **a real cap with a forced answer was never recorded on LongBench** (see 4b, pair 1) |
| Two context arms agree -> right | 0.74-0.77 against 0.34-0.44, replicated on fresh questions | agreement cascade (dead) | abstention only; costs a second run; not an efficiency method |
| "No committed answer by token t" -> long run | AUC 0.80 / 0.85 / 0.88 at 2000 / 3000 / 4000 tokens, replicated on the 16k baseline | "abort" rule (loses 0.5-1.4 points) | scheduling or budgets; it predicts length, not error, and queue reordering only pays at load >= 0.9 |
| History of the question, a paraphrase or a near miss -> thinking length | Spearman 0.84 / 0.74 / 0.65; AUC 0.83-0.87 | simulated scheduler (0.76x latency only at load 0.95), effort cache replay (GSM-Symbolic templates only) | nothing new: same limit as above |
| No-think answer differs from a 128-token-budget answer -> thinking helps | AUC 0.93-0.95 (MATH-500), 0.91 (GSM8K), 0.78 (MMLU-Pro) | "agree, else think": MATH-500 +2.5 [+0.5, +5.0] with no saving; cascades do not beat the complete frontier | used |
| Thinking features of a run -> own answer right | out-of-fold AUC 0.74-0.81 (LongBench); one-run logistic 0.79-0.81 (MMLU-Pro) | post-run cascade (dead) | confidence score only |
| Margin between first and second neighbour -> cache entry reusable | AUC 0.968 on LmArena | margin rule (no better than a threshold without a safeguard) | does not transfer (0.667 Search, 0.61 GSM-Symbolic); the combination "similarity for new classes + margin" was not tested |
| Passages named in the first 300 thinking tokens contain the gold answer | 89.2% by token 300; 94.8% in the end against 84.3% for BM25 at equal tokens (+10.4 [+6.3, +14.6]) | none (the two ideas built on it were killed on cost and prior work, not run) | pointer notes (`r3-closedbook` candidate 1), never run |
| Probe answer length drives both the saving and the loss of early exit | cap <= 512 tokens keeps accuracy at 1.2x; 1024 gives 2.08x at -2.5 points (by truncating recorded probes) | none live | the 1-hour run with a short forced-prefix probe was never done |
| Previous-request latency of a class -> cost (public stream) | Spearman 0.71, AUC 0.83 | none | streams are shuffled, no time structure to exploit |

The pattern across all rows: **every strong signal predicts difficulty or length ("the model will fail or think long whatever we give it"); none predicts that a different configuration would fix the question.** That is why every escalation, ladder and router died. A difficulty signal supports only three actions: stop early, abstain, or reorder the queue. Reordering pays only near saturation. Abstaining is not an efficiency method. Stopping early (a cap) is the one action never measured on long documents.

### 4b. Pairs of confirmed facts that imply a rule nobody tested

**Pair 1: the tail (fact 17) + the answer is written early (fact 24) -> a fixed thinking cap of 500-700 tokens on the 3000-token context.**

* Offline bracket on the grid (`cap_bracket.out`). Lower bound: a capped question gets the recorded no-thinking answer of a context of the same size. Upper bound: it keeps its score if a gold string is already written before the cap.

| cap | questions cut | thinking tokens | F1 change, lower bound | upper bound |
|---|---|---|---|---|
| 500 | 111 of 300 | 0.50x | -4.4 [-8.2, -0.8] | -0.0 |
| 700 | 94 of 300 | 0.60x | -2.9 [-6.3, +0.3] | +0.1 |
| 1000 | 69 of 300 | 0.72x | -3.3 [-6.2, -0.7] | -0.4 |

* A thinking budget is a known technique, so this is not a novelty. Its value: LongBench has no thinking-budget arm at all, so the "complete fixed frontier" of `r4-realitycheck` is incomplete exactly where the load matters; and `r3-deadline` already called a static cap "the largest practical effect in this study".

**Pair 2: 3000 tokens are enough (fact 12) + a long prompt eats the gain of weight quantisation and a short one returns it (fact 7) + Q4_K_M with thinking matches Q8_0 on short tasks (fact 32) -> "cut the context first, then quantise".**

* Speed side is measured: at 12 slots Q4_K_M on 25% of the prompt decodes 2.60x faster than Q8_0 on the full prompt (18.1 against 7.0 tokens/s); separately 2.12x and 1.09x.
* Accuracy of Q4_K_M + 3000 tokens + thinking on LongBench was never measured. One arm, about 30 minutes.

**Pair 3: shared cells (fact 8) + notes halve the thinking and need a context of 200 tokens (fact 21) -> a "notes" arm in the many-askers experiment.**

* The model table in `r4-workloads` already ranks the arms per question at 12 slots: notes 3.0 s, shared document on the dense path 3.6 s, 3000 tokens of text 6.7 s, shared document on the default path 8.4 s. Nobody put notes into the share-or-select comparison that is running.
* Sharing removes the repeated reading and most of the document's cost per step, but on the default path about half of that cost remains (66 ms against 44 ms), and every thinking token of every asker still pays it. Notes take the document out of the thinking phase altogether. Both parts are published (Closed-Book Thinking; notes once per document in MEMENTO 2612.10360), so the novelty chance is low.

**Pair 4: unified layout decodes 11% faster per context token but reads cold prompts 1.5x slower (fact 5) -> for bursts of cold long documents at full occupancy the other layout may be faster end to end.**

* Arithmetic from two rows: the prefill penalty is 38.6 s for 12 x 14k tokens; the decode saving is 12.8 ms per step; break-even is about 3000 generated tokens per stream. LongBench questions generate about 700.
* Consequence if it holds: the full-document arm would be about 13% faster and the measured "2.45x wall time" gain of the 3000 budget would shrink to about 2.1x. An engine setting, not a paper; but it sits under a headline number. `r4-mechanism` proposed the test (its E4, 20 minutes); it was not run.

### 4c. Methods summarised in `articles/` that the benchmark does not cover

Counts (sub-agent, all 50 read): 9 implemented, 18 cited only, 23 unused. Of the 9, one is a faithful port (vCache), four are reduced (static threshold for GPTCache, truncation only for Matryoshka, engine draft model with greedy matching for the two speculative-decoding papers), four are stand-ins that differ materially (AutoMix, FrugalGPT, TALE, When to Reason).

Holes a reviewer can point at, all feasible without training or engine changes:

| hole | why it matters | cheapest representative |
|---|---|---|
| LaCache and MemBoost | both on the project's own "must compare against" list in `goal.md`; no code | a policy in the `votecache` simulator on recorded runs (LaCache: compare a short no-think prefix with the cached answer); MemBoost: 1.7B controller with top-3 retrieval and escalation |
| When to Reason stand-in is degenerate | the `route` arm switched thinking off in 0 / 8 / 29 of 200 questions; it reads as "always on" | a per-category static rule on MMLU-Pro chosen on half the questions, no new model calls |
| No pre-generation model router (RouteLLM class) | "your routers are weak" is the main objection to the fixed-frontier result | kNN router on bge-m3 embeddings with the labels already in `output/cascade/` |
| EAGLE-3 | the pinned engine has `--spec-type draft-eagle3`, and pretrained Qwen3-8B drafts are listed in its docs; standard strong baseline | one more entry in the speculation benchmark (needs a one-off conversion; not verified) |
| Cross-request drafting (REST, SuffixDecoding) | "cache neighbour as draft: FAIL" rests on `ngram-simple` and an offline estimate | engine `ngram-mod` (pool shared across slots) and `ngram-cache` with lookup files |
| Speculative decoding acceptance rule | only greedy matching was run, not the rejection-sampling rule of the two papers | one flag |
| Token-level prompt compression (LLMLingua, LLMLingua-2) | the category is represented by chunk selection only; the package comment suggests more | needs prompt logprobs or a classifier runtime: state the constraint, or precompute once offline |
| Compression x prefix cache (Cache-Aware Prompt Compression) | planned in `milestones.md`, never run in `cmd/bench` | four arms with time to first token in place of dollars |

Absences that are defensible under "training-free, stock engine": early exit and layer skipping, trained drafters (Medusa, SpecInfer, lookahead), attention-score KV eviction (H2O, Scissorhands), KVQuant, CacheGen, CacheBlend, Prompt Cache, KVCOMM, Cache-to-Cache, PagedAttention, GPTQ / AWQ, trained routers, TokenSkip, bandit cache theory. Cache eviction is defensible too: the public streams are shuffles.

### 4d. Data on disk that no analysis had read

| data | what it holds | what I found |
|---|---|---|
| `output/explore/trajectory/mmlupro/continue.jsonl` | 180 continued runs; the changelog quotes the first 56 | 38.3% against 24.7% for a greedy no-thinking answer; grouped by problem +13.6 [-3.2, +32.8] (`verify_continue.out`) |
| `output/explore/ladder/probe-held/` | no-thinking probes at five ratios on fresh questions: HotpotQA complete (100), 2WikiMQA 27 questions, MuSiQue none; the run was interrupted and never read | fresh HotpotQA: no-thinking F1 0.518 / 0.545 / 0.583 / 0.587 / 0.551 at 5% / 10% / 25% / 50% / full; thinking gain on the full document +6.6 [-2.1, +15.4]; the probe-agreement rule -2.6 [-7.5, +2.0] against thinking on 3000 tokens |
| `output/explore/held/` | six thinking arms on fresh questions | only F1 totals had been reported; the tail, the agreement signal and the thinking-length shift replicate or fail there as listed in sections 2 and 3. Missing on fresh questions: all no-thinking arms, notes, KV subset, budgets 4500 and 1000 |
| `output/explore/fork/` (stage 1, read at 20:25 UTC while `separate` was still running on QMSum) | questions of one document sent as a burst; NarrativeQA 85 questions on 9 documents, QMSum 182 on 32 | see below |
| `output/explore/trajectory/gsmsym/prefill.jsonl`, `output/explore/scale.jsonl` | 4 KB smoke file; four "deep" rows | the planned "prefill" arms, the second probe seed and the 1-48 slot scaling step were never run, so there is still no clean speed measurement above 12 slots |
| `output/embedquant/` (485 MB) | embedding quantisation sweep | not used by any round; fixed configuration, no finding expected |

Stage 1 of the shared-document test, as far as it is on disk (`verify_more.out`):

| comparison | score | burst wall time |
|---|---|---|
| shared cells, default path, against own copies (NarrativeQA only, 9 documents) | +1.5 points [-1.7, +5.0] | 0.53x [0.36, 0.74] |
| shared cells, dense path, against own copies (same) | +3.0 [+0.7, +5.9] | 0.38x [0.21, 0.63] |
| dense against default path (41 documents) | +0.2 [-0.6, +1.0] | 0.89x [0.70, 1.17]; 1.02x for documents with 4-7 askers, 0.71x with 8-12 |

Intervals are bootstrap over documents. Three things to know before reading the final numbers of this experiment:

* The wall time of a burst is the time of its longest thinker. The same questions produced 983 completion tokens on one path and 739 on the other at 12 askers. Wall-time ratios therefore carry the randomness of thinking length; compare per-stream speed as well.
* The dense path adds nothing at 4-7 askers, which is where most QMSum documents are (median 6).
* Scores are about 0.24 on both tasks, so "within 3 points" is a loose bound here (12% of the score).

## 5. What a paper could honestly claim today

### New as far as the reports show

"Not found" always means "not found by the agents with their stated search limits" (arXiv keyword search, rate-limited Semantic Scholar, many papers at abstract level).

| claim | evidence | closest prior work named | what must be said next to it |
|---|---|---|---|
| Prompt compression evaluated under concurrency on a slot engine with a thinking model: the per-token gain of cutting the prompt grows from 1.18x at one busy slot to 2.12x at twelve, and because less context lengthens thinking, strong cuts are slower on an idle server (0.88x) and faster on a full one (1.92x) | facts 6, 15, 16 | 2604.02985 and Tri-Metric Router 2609.17564 (both at batch 1), CoMem 2605.30842 (same crossover for summarisation), Aladdin 2405.06856 | the mechanism and its growth with batch size are published; the reversal is computed from two measured quantities and was never clocked at 1 or 4 workers |
| An empirical context rule: about 3000 retrieved tokens match the full document for a thinking 8B model, confirmed on fresh questions; below it accuracy falls and thinking grows | facts 12, 14, 15 | top-k retrieval; Reasoning Shift 2604.01161 (context length against reasoning length on synthetic contexts) | one model, three multi-hop tasks, one retriever; "budget beats ratio" is not part of the claim |
| The cheapest fixed configuration within 2 F1 points moves with load (4500 tokens at one slot, 3000 at twelve), and the cost order of fixed context arms almost reverses between token cost and server seconds at 12 slots (rank correlation -0.82) | fact 35, `r4-realitycheck` | CascadeServe 2406.14424, CRE-Router 2606.27457 (one against two GPUs) | cost is modelled; the boundary is blurred (68% and 91% of resamples) |
| A long prompt removes the gain of weight quantisation under load, and cutting the prompt returns it | fact 7 | KV4-RL 2610.14448 and 2609.30854 imply it | one run per cell, speed only |
| A step law for a slot engine on a unified-memory machine whose context coefficient is predicted without fitting for three KV types, and the rule "count bytes moved by the kernel path, not bytes stored" | facts 1-3, 10 | LIMINAL 2507.14397, SLIM 2607.29575, Tokenomics 2612.19087 (the form); GAAC 2610.38210 (bandwidth); a public DGX Spark benchmark of quantised KV | a validation and a correction of the input of published models, not a new model; one run per cell; not tested above 12 slots or with mixed contexts |
| Two levels of prefix sharing on llama.cpp: shared cells listed per sequence halve the step (125 -> 63-66 ms), a dense mask reads them once (48-51 ms against 44 ms for one slot) | facts 8, 9 | PAT 2511.22333 shows the same two levels on an A100 with its own kernel; llama.cpp PR #30970, PR #32358 | b12444 predates the upstream change of 2026-12-17; different questions needed a one-condition server change; one model; the dense path uses a debug variable |
| Negative results with selection on one half and scoring on the other: per-question context selection (five signal families), KV subset against text, notes against budget, and "a load-dependent deadline gives 0% under steady arrivals once the baseline is the best static budget" | facts 19, 21, 22, 36 | LASER 2606.31580 reports 17-38% against fixed thresholds; LookAway 2611.24259 for two-request notes | the deadline result is simulation only; split-half is inside the exploration questions except where section 2 says "fresh" |
| The tail of long-document thinking: a third of the questions hold about three quarters of the thinking tokens and score less than half as well, on two independent question sets | fact 17 | 2611.04098 (runaway generations dominate cost) | one model |

### Replication or extension

* The step-law form and the batch dependence of context cost (Aladdin, CoMem, Tokenomics, LIMINAL).
* Early exit by forced-answer probes and its accuracy cost against a 16k baseline (Dynasor-CoT 2412.20993, 2606.30852).
* Rerun noise bands on Qwen3 and "most comparisons sit inside them" (2612.01085, 2611.29663; 2611.15671 on the same hardware class).
* Oracle inflation and the fixed-frontier protocol under server-time cost (2606.26836, 2608.23023, CRE-Router 2606.27457, RouterBench). Ours: one shared-batch machine, the frontier swept over busy slots, thinking-budget and context-budget families.
* Label noise in the vCache benchmark (2611.40702); ours adds the size of its effect on static thresholds.
* Zero-shot notes on a stock server as the first clock for the "hide the document" family (Closed-Book Thinking 2612.28085).
* Quantised KV slower than f16 in llama.cpp builds b12059-b12888 (public issue reports).
* Shared prefixes read once (Hydragen 2402.05099, RelayAttention 2402.14808, PAT, Read Once Answer Many 2611.15130).

### Do not claim

* "A token budget beats a ratio" (not replicated).
* "The context term is not byte traffic", "KV quantisation does not buy speed on this class of machine" (contradicted by our own fits and by GAAC).
* "Adaptive policies do not beat fixed configurations" without the restriction to re-allocating policies and a complete frontier (false for caches and for cascades against two endpoints; all routers tested are training-free).
* "The effect grows with busy slots" as ours.
* Slot forking as a method, or "on a stock server" for different questions on b12444.
* "Early exit keeps accuracy"; "truncated runs are wrong"; cost memory.
* "vCache dominates static thresholds" as a clean result.
* "No reasoning shift on real documents"; "thinking does not help on HotpotQA"; "continuing beats restarting" as significant.
* Any server-seconds number below 12 workers as "measured"; any GPU-second factor from the round-2 reports (old law).
* The 2.45x wall-time gain without its setting (cold documents, unified layout, 12 workers).
* Oracle headroom of any kind.

## 6. Recommendations for round 5

Honest frame first: over 171 ideas the base rate of "new and confirmed method" is zero, and the 18 untested rows are untested mostly because they were judged weak or taken. What the evidence supports is a measurement paper with a measured rule. The three items below are ordered by what they add to that paper per GPU hour.

**1. Finish "share or select", read it per document, and add the notes arm.**

* Why: it is the one item the prior-art agent did not find published, the experiment is already on the GPU, and stage 1 so far passes its own rule on NarrativeQA (0.53x and 0.38x wall time, scores not worse).
* What to change in the reading: bootstrap over documents (41 clusters), report per-stream speed and stream-seconds next to burst wall time, split by number of askers (4-7 against 8-12), and state the score scale.
* What to add: a `notes` arm on the same documents (section 4b, pair 3). The existing model says it is the cheapest arm; if it is, the rule has three regions (few askers: select; many askers: share; warm document: notes), which is harder to dismiss as arithmetic. About 40 minutes.
* Cheapest test: the two queued arms plus the notes arm; no new tool beyond one arm in `cmd/research/fork`.
* Probability: a measurable crossover at equal score 60%; a reviewer accepts the rule as the paper's own element about 15-20% (the crossover is `C_doc / C_selected`, a one-line consequence of the published traffic model, and the build predates upstream prefix sharing); as a solid measured section about 50%.

**2. Write the measurement paper, and first turn its modelled claims into clocked ones (about 3 GPU hours).**

| run | closes | time |
|---|---|---|
| Thinking cap 350 / 500 / 700 with a forced answer on the 3000-token context, grid and fresh questions | the missing thinking-budget arm on LongBench; the largest untested static effect (bracket in 4b) | about 40 min |
| Q4_K_M + 3000 tokens + thinking, 300 grid questions | accuracy side of "cut first, then quantise" | about 30 min |
| Full document, 3000 and 1000 budgets at 1 and 4 workers on 40-60 questions | the reversal with load, so far a model | about 1.5 h |
| No-thinking arms (full, 25%, 10%) on the fresh questions | "thinking is hurt more by shortening" and the per-question negative on fresh questions | about 15 min |

* Probability that each confirms what the model says: cap 700 within 3 points at 1.5x or more less server time 55%; Q4 within 3 points 70%; reversal direction 80% (size within 15% of the model 50%); interaction on fresh questions 60%.
* Probability that the resulting paper is defensible as "a measured rule, a corrected input to published models, and negative results with a held-out protocol": about 60%. As a new method: under 10%.

**3. Replicate the notes result on fresh questions and by the clock.**

* Why: it is the largest effect in the project that rests on one run and a model. Warm-document cost 18.6 / 5.8 / 3.0 s against 29.3 / 10.1 / 6.4 s for the 3000 budget would be a 1.6x / 1.7x / 2.1x gain at 1 / 4 / 12 busy slots; it is the only arm that gains at one slot. The agent who knew the literature best predicted it would fail, and it did not.
* Cheapest test: `self-w150` on the 300 fresh questions at 12 workers (about 55 minutes), then 60 questions with documents already in the prefix cache at 1 and 4 workers (about 40 minutes).
* Probability: F1 within 3 points of the full document on fresh questions 55%; measured warm cost within 20% of the model 50%; accepted as new 10% (it extends Closed-Book Thinking; the honest framing is "first clock on an unmodified engine, with the load at which it pays").

Not recommended: any further per-question router, ladder, cascade, vote or queue rule on single-shot questions. Section 4a explains why they fail, and the fresh-question checks in this review point the same way.
