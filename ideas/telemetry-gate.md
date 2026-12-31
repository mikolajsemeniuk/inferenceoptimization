# Idea 7: telemetry gate (owner-ordered track)

Status: **offline lead, no GPU run yet**. Written 2026-12-31 by the session that found it; this file is the brief of the agent that tests it (tmux session `gate`, goal in `goal-gate.md`). Offline numbers and scripts: `changelog.md`, entry `## Pomiar: bramka dla dużych promptów, sygnały bez etykiet z telemetrii serwera`, and `scratch/gate/*.py`.

## One sentence

A gateway for long prompts does not know which context selector fits a customer's kind of document and has no labels to find out; the server already counts how many drafted tokens the model accepts, that share is higher when the view holds the evidence, so the gateway can pick the selector per document kind from this free number.

## What is known (offline, tuning rows, `stock-b13793`, Qwen3-8B Q8_0 + DFlash2, terse mode)

* Pooled acceptance (accepted / drafted tokens of all requests of an arm; row fields `acc`, `draft`) at equal budget: `cuad` 0.630 gold / 0.593 cross-encoder / 0.573 bge-m3 at 500 tokens, 0.582 rule against 0.492 random at 3000. In equal-budget pairs with a score gap >= 5 points the sign agrees in 80-90% (97% at >= 10).
* Picking the selector of one budget by it, 24 groups of real selectors from 9 workloads: +6.1 [+2.1, +10.5] over the default cross-encoder arm of +6.8 possible; regret to the labelled best arm 0.9 [0.3, 1.6]; about 100 requests per arm are enough (regret 1.6).
* Controls on the same rows: answer agreement between arms -7.9 behind; **longest answer only -2.1 [-4.3, -0.4] behind**; refusal rate points the right way in 32% of pairs only.
* Evidence in the view also gives 8-30% more tokens per decode step.
* It fails: across budgets (longer view, lower rate), on number tables (`kle`, 31 of 127 pairs clearly reversed), across answer formats, and per question (AUC 0.48-0.72; a duel of two views loses 1.4 points). Use it at arm level only, one budget, one prompt format.
* Thinking twin from `../compressbench/summary.txt` (checks 2-3): thinking length rises with lost information (2.38x), not with shortening (0.69x), and orders compressors like F1.
* Prior art, short lookup: **NARROW, thin** (line in `occupiedideas.md`). Acceptance as an uncertainty signal is taken (2612.35041, on Qwen3-8B; per answer it loses to answer likelihood, AUROC 0.69 against 0.85); label-free document utility from answer entropy is GroGU (2601.23129); bandits over RAG settings use labelled rewards (AutoRAG-HP 2406.19251). Left: ranking equal-budget selectors per document kind by pooled acceptance (or thinking length) as the reward of a bandit. HUAB-RAG (ICIC 2026) was not verified.

## What the agent must find out (three questions, in this order)

1. **Is pooled acceptance more than published answer confidence?** If the mean token log-probability or entropy of the answer ranks arms just as well, our element is gone and only a composition of published parts is left.
2. **Does a label-free gate beat every single fixed compressor of `pkg/promptcompress` on the long-prompt tasks of `pkg/dataset` (LongBench subsets of different task kinds)?** This is the win the owner asked for: a little better than noise, on a dataset of `pkg/dataset`, against the solutions of `pkg/`.
3. **Does it hold on unseen questions of original-task workloads with different document kinds (`datasets/sel/`)?**

Report by-products in passing, never as criteria: tokens per decode step by arm, where the signal reverses and why.

## Rules of this track

* This track is ordered by the owner and replaces the round loop for this session: **no ideators, no miner, no new ideas, no Gate 0** (the claim is a gain averaged over document kinds, not a ceiling on one workload). LongBench subsets are allowed as test workloads by the owner's decision; the Wikipedia multi-hop subsets may be run but are reported apart (class C).
* Everything else in `CLAUDE.md` holds: Step 0, running things (tmux, the one GPU queue `sq` with its lock, bounded waiters, solo runs, image tag in every row, reference flags restored at the end), rules of evidence (criteria copied into `changelog.md` BEFORE a run and never reworded, 95% paired bootstrap, a criterion set fails as a set), split hygiene, repository rules, short Polish answers. Never edit `CLAUDE.md`, `goal.md`, `goal-gate.md`, this file's criteria, or the agent files. Never kill the tmux sessions `agent` and `gate` or the tmux server.
* **Sealed sets are not touched in this session, whatever the result.** Acceptance sets used here become tuning data: update `ideas/sweetspot.md` section 7.
* The time limit of this session is in `logs/gate-until.txt` (`logs/agent-until.txt` belongs to the earlier session; ignore it).
* Files: scripts `scratch/gate/`, rows `output/explore/gate/*.jsonl`, job scripts and logs `logs/gate-*`. Log every stage in `changelog.md` under `## Tor bramki: etap N` (Polish) with the prediction written before the run.
* The working tree holds uncommitted state edits of the session that wrote this brief (`changelog.md`, `ideas/`, `occupiedideas.md`); they belong to your first commit.

## Definitions (fixed now)

* **Arm:** one selector at one budget with one prompt and answer format. Arms of a group differ ONLY in the selector.
* **Rewards, each pooled over the requests of an arm:** A = accepted / drafted tokens (ours); L = mean token log-probability of the answer; E = mean token entropy over the top 20; N = mean answer length in tokens; R = share of refusals; C = share of answer 4-grams found in the view; G = agreement of the answer with the other arms' answers (token F1).
* **Gate (replay form):** all arms are run on all questions of a group. For each of 1000 resamples every arm draws its own 100 questions; the gate picks the arm with the best reward on its draw and is scored on the questions that the picked arm did not draw. With fewer than 150 questions draw 60% of them.
* **Best single fixed arm:** the one selector family with the highest average score over all groups of the stage, chosen WITH labels (this favours the rival).
* **Labelled-30 picker:** picks by the true score of 30 random labelled questions per arm (the practical rival).
* Intervals: bootstrap over questions inside each group, groups weighted equally.

## Stage 1: kill test (about 1 hour of GPU)

Re-run, on tuning questions, at least 6 groups from at least 5 workloads, each with at least 4 real selectors plus `lead` and `random` of the same budget, 150 questions, with log-probabilities recorded. Take groups where the selector matters and builders exist (`scratch/sel/w.py` `view()`, `coll.py`, `live161.py`, `clo3.py`): for example `maud` 1000, `oan` 1000, `con` 1000, `cuad` 500 or 1000, `fc` 250, `loogle` 500, `locomo` 500. No `kle` (known failure, report it apart on stored rows). First check on 20 requests that asking for log-probabilities changes neither the output nor the draft counters nor the time by more than 5%; if it does, run every arm twice (plain for A and time, with log-probabilities for L and E).

Criteria:
* **1a (the signal is real on a fresh run):** gate with A minus the average real arm >= +3 points, interval above zero.
* **1b (the element is ours):** gate with A minus gate with the better of L and E: whole interval above -1.0 point; AND gate with A minus gate with N: interval above zero.

Outcomes: 1a fails -> `GATE REJECTED`. 1a passes and 1b passes -> reward of the track is A ("own signal"). 1a passes and 1b fails -> the track goes on with the best of L / E / N as its reward ("published signal"): the gate is then a composition of published parts and every later report says so in its first line.

## Stage 2: smoke test on `pkg/dataset` (about 3 hours of GPU)

LongBench subsets through the loader of `pkg/dataset` (`longbench-<subset>`): `narrativeqa`, `qasper`, `multifieldqa_en`, `hotpotqa`, `musique`, `qmsum` (text QA) and `gov_report`, `lcc`, `repobench-p`, `trec` (other kinds); 150 questions each (a fixed random 150 of those that pass the loader; all of them where fewer pass); terse mode, reference server with DFlash2. One budget for all arms of a subset: 3000 tokens where the median document has at least 9000, otherwise one third of the median (write the budgets down before the run). Arms: `bm25`, `embedding`, `first` as in `pkg/promptcompress`, plus `tail`, `random`, BM25 -> reranker; full document for reference. Metric: the one of `pkg/metrics` for the task kind, otherwise LongBench's own.

Criteria (as written in `changelog.md` on 2026-12-31, not to be reworded):
1. gate minus the best single fixed arm, averaged over the subsets: >= +2 points, interval above zero;
2. regret to the labelled best arm of each subset: <= 2 points on average;
3. gate above the answer-length picker with the interval above zero, and no more than 0.5 point below the log-probability picker;
4. the gate never picks `random` on a subset where selection beats `random` by >= 5 points.

Scope rule, fixed now: if the set fails on all ten subsets but criteria 2-4 pass on the six text-QA subsets alone, the track goes on with the scope "text QA" and says so in every report; the win on `pkg/dataset` is then NOT claimed. Any other failure -> `GATE REJECTED`.

Optional, only if stage 2 passed and at least 3 hours remain after stage 4 is planned: the thinking twin on three text-QA subsets (thinking on, arms `bm25`, `embedding`, reranker, `random` at one budget), reward = mean thinking tokens, lower is better. Report whether it ranks the arms; note that irrelevant context can shorten thinking (Reasoning Shift, 2604.01161). It decides nothing.

## Stage 3: full prior-art check

After stage 2 passes start one `prior-art` subagent with the measured numbers; it must open HUAB-RAG. `TAKEN` for the gate as a whole -> log it, `GATE REJECTED: published`. Add every control arm it names to stage 4.

## Stage 4: acceptance on unseen questions of original tasks (about 2-3 hours of GPU)

At least 5 workloads of at least 4 document kinds, unused acceptance splits only: `maud` acc2 (258), `oan` acc1 (310), `con3` acc1 (620), `loogle` acc2 (309), `locomo` acc2 (156), `evi` acc2 (217), `nda` acc1 (390), `mhr` acc1 (301). Per workload one budget (1000 tokens unless the map says the workload needs another; write it down first) and all its known real selectors at that budget: the cross-encoder arm, the plain bge-m3 rule, BM25 alone, the workload's own published arm (`hh`, `hyl`, `np`, profile `bs`, ...), plus `lead` and `random`. Dry-run the exact script on 10 tuning questions first. Read row counts only until every arm has finished.

Criteria (a set):
* **A1:** gate minus the best single fixed arm, averaged over the workloads: >= +2.0 points, interval above zero. If the lower end is under +1.0, enlarge on further unused acceptance questions before any claim.
* **A2:** regret to the labelled best arm of each workload <= 2.0 points on average.
* **A3:** gate above the pickers N and G with intervals above zero; gate no more than 1.0 point below the labelled-30 picker (whole interval above -3); under "own signal" also gate with A not below gate with L / E as in 1b.
* **A4 (blind):** the gate never picks `lead` or `random` where selection beats them by >= 5 points, and the gate beats the same gate fed a random reward with the interval above zero.
* **A5 (size):** on at least two workloads of different document kinds, gate minus the default cross-encoder arm >= +3 points with the interval above zero.

## Stage 5: the method in Go (only after stage 4 passed)

`pkg/telemetrygate/` and `cmd/bench/telemetrygate/main.go` in the style of the other packages (online form: explore every arm on its own 100 requests, then serve the picked arm; exploration counted in the score), run on the stage 2 subsets next to the `pkg/promptcompress` arms, summary `.json` under `output/telemetrygate/`. If time is short, skip this stage and say so.

## How the session ends

Write one of these exact phrases, only when literally true, and stop. Before any of them: no GPU or tmux job of ours runs, the reference server is back (`make up ENGINE=stock LLAMA=b13793 ...` with the reference flags), `changelog.md` has a closing `# Status` block for this track, `rounds.csv` has ONE row for it (round 169, lens `systems-stack`, name `telemetry gate`), a rejection is in `failedcompositions.md` with full numbers and what would change the verdict, and the staged state files are committed and pushed.

* `GATE ACCEPTED` - every stage 4 criterion passed. Give the table (gate, every fixed arm, every control picker, per workload and averaged, with intervals), say "own signal" or "published signal", say whether stage 2 passed on all subsets or on text QA only, and list what the owner must decide (sealed confirmation, paper framing). Do not go further.
* `GATE REJECTED: stage N, criterion X` - with the numbers. Do not repair, do not reword, do not open another idea.
* `STOP: time limit` - `date -u` printed in the same message is past `logs/gate-until.txt`; say which stage was reached and what the next command would be.
* `BLOCKED: <reason>` - only for something the owner alone can resolve.
