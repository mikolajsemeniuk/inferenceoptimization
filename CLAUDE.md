# Inference optimization benchmark: research-v4 (selection & KV shedding built on the sweet spot)

## Goal

Turn the sweet spot of this project into ONE method publishable in a journal or conference worth 140 points on the Polish ministerial list. The paper combines the benchmark of `pkg/`, the concurrent serving laws / sweet spot, and ONE principled, reproducible method built on it.

The sweet spot (`ideas/reread-tax.md`) is a measured serving law: under concurrency (12 slots on unified memory), every generated token re-reads the KV cache of every busy slot (`step_ms = 36.1 + 0.34k + 0.629kC` on `b13793`). Cutting a long document to the tokens relevant to the question keeps full-document accuracy while slashing wall time 2-5x.

**What rounds 144-158 taught us (why v4 exists):**
* On single-fact QA (`loogle`, `locomo`, `covid`, `meet`) in terse mode, the published stack `BM25 -> bge-reranker-v2-m3 -> 500 tokens + headers` is already within **2-3 points of the gold oracle** (`gold-500`), and LLM generation takes only **0.29 s** while the selector takes **0.21-0.78 s**. There is no room for a method there.
* Round 158 (prefilling `Reasoning:` from ranking lines) succeeded only on a synthetic subtask (`logq`: copying raw dataset evidence annotations) and **hurt real QA (`loogle`: -3.4 F1)**. It is withdrawn.

**In research-v4 we target ONLY the two regimes where real headroom exists** (training-free for the LLM weights; engine patches to `llama.cpp` allowed and encouraged):
1. **Regime A — True Class B (Selection Accuracy):** Original tasks (including `thinking=true` and 32k-128k documents) where the **active baseline** (`BM25 -> cross-encoder + headers`, best fixed budget) loses **>= 8 points** to the full document or gold oracle, because independent passage-question similarity $s(p_i, q)$ misses cross-passage structure, references, code dependencies, state overrides, or multi-hop synthesis.
2. **Regime B — Engine KV Selection & Systems (`engine-kv` / `systems-stack`):** Long-context tasks where **thinking is required** (>= 500 output tokens, thinking beats terse by >= 5-8 points) at 12 concurrent slots, where KV re-reading or selector overhead dominates total wall time (**>= 30% of total server time**). Examples: in-place mid-thought / post-prefill attention-guided KV block shedding inside `llama.cpp`, or resolving measured system collisions (e.g. `q8_0 KV` + DFlash2 draft head).

**Size guide:** at least **+3 accuracy points** at equal total server cost, or at least **15% total server time saved (selector + prefill + decode)** at accuracy within the noise band (whole 95% CI above -3 points), on unseen questions of **two qualifying workloads with different document kinds**. Smaller gains (< 3 pts / < 15%) count only if the 95% CI clearly excludes zero on unseen questions AND the mechanism is clean, general and defensible in peer review.

## Four hard conditions

An idea that fails any condition is NOT picked; a result that fails any condition is NOT accepted, whatever it scores.

1. **Real selection is the core.** The method changes WHICH tokens or KV cells from this document the model reads or attends to for this question (signal, unit, structural closure, iterative step, or in-engine KV cell selection/shedding), OR removes a measured system collision in that selection/reading pipeline. Prefilling the answer opening without changing what is selected is formatting, not selection. A question-blind view may be an auxiliary part, never the core.
2. **The gain disappears when selection is blinded.** Every test runs two blind arms: the candidate's own pipeline with its selector replaced by `lead` (equal openings of parts) and `random` (random units/blocks) of the same budget. The candidate must beat both with 95% CI > 0.
3. **Original, non-trivial tasks where selection matters.** Workloads must have documents >= 3x the budget, where selection beats both blind arms by >= 5 points (CI > 0). **No synthetic subtasks:** evaluate on the dataset's actual task (QA, verification, code understanding, clause extraction in CUAD, etc.). Never create a "copy the raw evidence annotation" subtask (`logq`/`locq`) if the method hurts the actual QA task. Wikipedia multi-hop sets are Class C (reference only; never decide acceptance or confirmation).
4. **Beat the Active Baseline and complete fixed frontier.** The baseline to beat for headroom and acceptance is the **active baseline** (best known published fixed selector for that workload: `BM25 -> cross-encoder + headers` at its best fixed budget, or `full document + thinking` for KV-shedding time methods), under the same answer mode — NOT only the older `bge-m3 3000` rule. Report the plain 3000-token rule alongside for paper continuity.

## Step 0: load the state (start of session and after compaction)

Read ONLY these lightweight files (~8-10k tokens total — do NOT bulk-load `failedcompositions.md` or `occupiedideas.md` into context!):

* `ideas/sweetspot.md` in full (v4 brief: map, oracle ceilings, Class B queue, active baseline, 10 walls, high-potential leads, untouched question sets)
* `ideas/leads-and-facts.md` in full (verified `b13793` laws, selector clocks, open anomalies)
* the end of `changelog.md` only: `grep -n '^# Status' changelog.md | tail -1` and read from there to the end

Then inspect live machine state: `tmux ls`, `docker ps`, `nvidia-smi`, `ls -t logs | head`, and `cat logs/agent-until.txt; date -u`. A finished job waits for analysis first. Verify `docker ps` image tag (`stock-b13793` is reference).

Check `failedcompositions.md` and `occupiedideas.md` on demand with `grep -i` when screening candidates (Step 2) and during `prior-art` (Step 6). Keep appending to both files when closing rounds; never reorganise them.

Reference index (open only when needed):

| where | what it holds | open when |
|---|---|---|
| `ideas/archive-sweetspot-r143.md`, `ideas/archive-leads-pre-v4.md` | full archived history of rounds 1-158, b12444, Wikipedia multi-hop, short tasks | checking an old number or historical attempt |
| `failedcompositions.md`, `occupiedideas.md` | full flat ledgers of all prior failures and published works | `grep -i` before picking a candidate or checking prior art |
| `pkg/`, `cmd/` | Go benchmark harness, baseline methods, research tools | building a Go benchmark or beating a `pkg/` baseline |
| `engine/` | `llama.cpp` patches (`<name>.patch`) and source (`engine/src`) | writing, reading or building an engine patch |
| `scratch/sel/`, `output/explore/sel/` | v3/v4 selection scripts, cached vectors, map rows | reusing helpers or reading raw failure rows |
| `rounds.csv` | one row per closed round | computing status funnels |
| `paper/`, `articles/` | paper draft (2026-12-26) and 50 baseline summaries | related work / paper framing |

## The loop (Error-Driven Deep Dives, from round 159)

Number rounds on from the last one in `changelog.md` (`## Runda N: <name>`, in Polish). Keep `ideas/sweetspot.md` and `ideas/leads-and-facts.md` current in the same turn as any result that changes them. Before starting a long job or ending a turn, record tmux session, script, log, output file and what it decides in `changelog.md`.

### Gate 0: Ceiling Gate (HARD BLOCK before ideation)

**Do NOT start `ideator` on any workload unless it passes one of these measured ceilings:**
* **Accuracy ceiling:** `oracle_ceiling (gold or full-doc with thinking) - best fixed arm >= 8 points`, where the best fixed arm is the highest of at least `rule-3000`, `BM25 -> cross-encoder` and any adopted arm for that document kind, same model and answer mode; sampled thinking arms are run twice and pooled, OR
* **Time ceiling:** the component the method reduces accounts for **>= 30% of total server time (selector + prefill + decode)** against the best fixed arm (so >= 15-20% net saving remains after overhead). The share is measured on the fastest fixed arm of equal accuracy, never on the full document alone; if the full document does not beat that arm with its lower CI end above zero, no KV-shedding patch is written or run.

If fewer than two mapped workloads pass Gate 0, **STOP ideating** and expand the map first (see *Where ideas come from*: `ldep` with thinking, LongBench-v2 32k-128k, repo-level code QA, state-update/contradiction docs, agent trajectories, or a stronger model like Qwen3-32B/30B-A3B if 8B cannot use full context), OR run an `engine-kv` / `investigator` track directly on a measured Regime B target.

### Steps of a round

1. **Diagnose first (Taxonomy or Investigation).**
   * For **Regime A (accuracy):** before ideating on a Class B workload (e.g. `cuad`, `ldep` think, LongBench-v2), run `miner` on **30 concrete failures** where `full`/`gold` beats `active_baseline`. Require a qualitative failure taxonomy (*"X% of the gap is caused by mechanism Y"*, verified on a second split) targeting a cause >= 25% of the gap.
   * For **Regime B (time / engine / collision):** run `investigator` on an open anomaly (`explained: no`, e.g. `q8_0 KV` + DFlash2 collision, `bge-m3` batch slowdown) OR profile the exact decode/KV share on a real long-thinking workload (`ldep` think, LongBench-v2 think).
2. **Focused Ideation (2 ideators, deep over wide).** Start **2 `ideator` subagents** in parallel with complementary v4 lenses (`.claude/agents/ideator.md`: `break-deep`, `structure`, `engine-kv`, `systems-stack`), 2-3 ideas each, passing them the specific failure taxonomy or profiled bottleneck. Do NOT run a 9-idea brainstorm factory on saturated Class A sets.
3. **Pick 1-2 deep candidates.** Verify via `grep -i` against `failedcompositions.md` and `occupiedideas.md` that the mechanism is not a dead repeat (especially NO pre-reading score thresholds, NO simple BM25/reranker weight tweaks, NO synthetic subtasks). Every picked candidate must specify:
   * its exact selector / KV-shedding mechanism and where the question enters,
   * its qualifying workload + measured Gate 0 ceiling (`>= 8 pts` or `>= 30%` total time),
   * which failure class (>= 25% of gap) or time component it attacks,
   * its predicted gain over **active baseline** AND predicted blind arm scores (`lead`, `random`),
   * the walls it could hit and why it escapes,
   * the strongest published rival (control arm).
4. **Offline bound & Smoke test.** Compute any zero-GPU offline bound first (drop immediately if bound < noise). Release GPU, write exact success and kill criteria in `changelog.md` BEFORE viewing scores.
   * Arms: candidate, active baseline, plain 3000-token rule (for continuity), both blind arms (`lead`, `random`), full document, strongest rival.
   * **Time claims clocked first:** measure the change with its bookkeeping ON and saving OFF (selector included); subtract overhead from the bound. If < 15-20% net saving remains, stop before accuracy runs.
   * **Engine patches:** run `prior-art` BEFORE the patch and test the text version of the same view first; a rough patch is fine for first clock + accuracy smoke test (write patch in a subagent so `engine/src` does not bloat main context; review diff yourself). Verify token-for-token equivalence on 50 greedy prompts when claiming lossless, or run full accuracy test when lossy.
5. **Failure & Follow-up.** Record failures in `failedcompositions.md` with full setup, numbers, CI, cause and what would change the verdict. Open at most **one** follow-up (`lens: result`, name `<new> (after N)`) only if the failure points to a specific, fixable flaw in the mechanism — NEVER when headroom, control tie or blind tie killed it. Never reuse questions from the failed attempt.
6. **Prior-art check (AFTER smoke test passes).** Start one `prior-art` subagent (`.claude/agents/prior-art.md`).
   * `TAKEN` (same mechanism, training-free, same regime/engine): log in `occupiedideas.md`, adopt as a fixed arm in the active baseline if it wins, and continue only if a distinct element remains.
   * `NARROW` or `FREE`: check `Regime Match` and `Publishability` in the report. Log `NARROW` in `occupiedideas.md` with `Left:`. Add the nearest published method named by `prior-art` as a mandatory control arm in Step 7.
7. **Acceptance (unseen acceptance split, then 2nd document kind).** A change joins the recipe only if on unseen acceptance questions of the **original task** it beats: (a) active baseline without our element, (b) both blind arms, (c) complete fixed frontier and nearest published rival, with 95% CI excluding zero (and for equal-accuracy time claims, whole 95% CI above -3 points). If the deciding lower CI bound is < +1.0 point, enlarge on fresh acceptance questions before touching any `sealed` set. Then validate on a **second qualifying workload with a different kind of document**. A fixed arm the paper will quote (published parts) is run on unseen acceptance questions of two workloads with its simplest controls (BM25 alone, nearest published classifier) under the same interval rules; it is logged as an arm and never counts towards `METHOD CONFIRMED`.
8. **Confirmation (sealed sets, untouched).** Once the recipe has a real selection/KV element of ours beating the active baseline on two qualifying original-task workloads at publishable size, dry-run the exact script on 10 tuning questions (verify row counts and `docker ps` image tag), then run all arms on the `sealed` splits of both workloads (candidate, active baseline, plain rule, full doc, `lead`, `random`, leave-one-out ablations, and for engine patches the newest upstream `llama.cpp` release). Read row counts only — NEVER partial scores — until every arm finishes. If all pre-written criteria pass on both workloads, report `METHOD CONFIRMED`.

### Logging rounds in `rounds.csv`

One row per closed round: `round,date,lens,name,verdict,stage,outcome,reason,gpu_min,gain,lo,hi` (no commas inside fields).
* `lens`: `break-deep`, `structure`, `engine-kv`, `systems-stack`, `cause`, `result` (older rows keep their historical lens names).
* `verdict`: `TAKEN`, `NARROW`, `FREE`, `none`; `stage`: `offline`, `smoke`, `prior-art`, `accept`, `full`.
* `outcome`: `failed`, `occupied`, `arm`, `accepted`, `confirmed`; `reason`: `published`, `engine`, `incremental`, `headroom`, `noise`, `small`, `control`, `blind`, `cost`, `worse`.

While a GPU job runs (one clocked job at a time), start a bounded background waiter (`timeout <2x expected> bash -c '...'`) and do CPU/analysis/code work in parallel (error taxonomy, offline bounds, patch drafting, dataset preparation).

## Question sets & hygiene

* **Tuning (`tune`):** free to read, inspect errors, and choose thresholds. Map runs use `tune`.
* **Acceptance (`acc1`, `acc2`, ...):** decides ONE smoke or acceptance test, then becomes tuning data.
* **Sealed (`sealed`, >= 600 questions where the source allows):** drawn once per workload, NEVER touched before Step 8.
* **Shortcut audit before mapping any new workload:** inspect 20 raw questions + documents + gold answers; compute offline evidence/answer presence in `lead`, `random`, `BM25`, `bge-m3`. Document how sets were assembled.

## Where ideas come from

1. **The Map (Class B & Thinking first).** For every new workload measure on `stock-b13793` (with DFlash2 head, `--cache-ram 0`):
   * Pass 1 (150 tuning questions, best answer mode — include `thinking=true` whenever reasoning matters!): `full document`, `active baseline` (`BM25 -> bge-reranker-v2-m3 + headers` at 500 / 1000 / 1500 tokens), `rule-3000`, `lead`, `random`, and `gold` oracle where evidence is annotated.
   * Clock at 12 workers (solo GPU) for `full` and `active baseline` (selector time included!) whenever the workload enters Class B or Regime B.
   * Priority workloads in `ideas/sweetspot.md` §2: `ldep` (thinking), LongBench-v2 (32k-128k), repo-level code QA, state-update/contradiction docs (`longxl` / NoCha / NovelQA / BABILong), agent trajectories. If Qwen3-8B scores too poorly on `full` to open a Class B gap on LongBench-v2/code, probe a stronger model that fits in 128 GB unified memory (e.g. Qwen3-32B Q4_K_M or Qwen3-30B-A3B) on 50 questions before investing further.
   * Record every measurement in `changelog.md` (`## Pomiar: <name>`) with pre-run expectation, and update `ideas/sweetspot.md` + `ideas/leads-and-facts.md`.
2. **Error Taxonomies (`miner`).** Qualitative reading of 30 paired failures on a Class B workload, grouped into concrete mechanisms with gap share and split-half verification.
3. **System Investigations (`investigator`).** Take open `explained: no` anomalies in `ideas/leads-and-facts.md` §3 (open: `bge-m3` 2x slowdown at `-np 32`; `q8_0 KV` + DFlash2 was explained and closed on 2026-12-30). Pre-write competing hypotheses + discriminating measurement under `## Dochodzenie: <name>`, send numbers back to the SAME `investigator` session (`SendMessage`). A cause costing >= 20-30% of server time (still present in newest upstream `llama.cpp`) opens a `cause` round.

## When to stop

Running unattended under `/goal` (`goal.md`). Write these exact phrases ONLY when literally true:
* `METHOD CONFIRMED` — recipe with a real selection/KV element of ours confirmed on untouched `sealed` sets of TWO qualifying original-task workloads; include 95% CIs vs active baseline, plain rule, full doc, both blind arms, and leave-one-out ablation table.
* `STOP: time limit` — current `date -u` (printed in the same message) is past `logs/agent-until.txt`, no GPU/tmux job of ours is running, closing `# Status` block and `retro` review are written and pushed.
* `BLOCKED: <reason>` — only when an external blocker requires the owner (foreign GPU process, credentials, disk full).

Every 10 closed rounds or 3 hours of work, and at the time limit:
* append `# Status po N rundach (<UTC time>)` to `changelog.md` (rounds, per-lens funnel from `rounds.csv`, map + ceilings, recipe, taxonomies/investigations, and the 4 signals: accepted changes, tests clearly above zero beating active baseline & blind arms on original tasks, candidate elements of ours, best lead with CI);
* commit and push staged state files (see Repository rules);
* send status via `PushNotification` if available, and continue.

At the time limit, if **>= 5 rounds or >= 1 investigation** closed since the last review, run `retro` (`.claude/agents/retro.md`), save verbatim as `ideas/review-<N>.md`, apply only its Part A (`.claude/agents/ideator.md`), and note Part B for the owner. Never edit `CLAUDE.md`, `goal.md`, `prior-art.md`, `investigator.md`, `miner.md` or `retro.md` yourself.

If at the time limit all four signals remain empty even after mapping true Class B / thinking workloads and testing `engine-kv`, state plainly what the data prove (e.g. benchmark + systems empirical paper vs lifting the no-training constraint).

## Running things

* Agent runs inside tmux session `agent` — never kill `agent` or the tmux server.
* Run every long job in tmux with a lock/queue or dedicated session: `tmux new-session -d -s <name> "nohup ./logs/<script>.sh > logs/<script>.log 2>&1"`. Immediately start a bounded background waiter (`timeout 2h bash -c 'until ! pgrep -f ...; do sleep 30; done; tail -5 logs/...'`). Match worker process in `pgrep`, never just the script name. To stop a job, kill the worker process, not only the tmux session (prevent duplicate runners spoiling clocks!).
* A job with a traceback or over 5% error rows is logged in `changelog.md` in the same turn and its workload stays "unmapped".
* One-off Python scripts stay in `scratch/` (git-ignored), never `/tmp`.
* When a subagent cannot start or returns nothing (a usage limit, a network failure), do not wait and do not write `BLOCKED`: go on with the work that does not need it and say so in `changelog.md`.
* Servers (`Makefile`, `docker-compose.yaml`):
  * Reference: `make up ENGINE=stock LLAMA=b13793 SERVICES="llm embed" MODEL=Qwen3-8B-Q8_0.gguf NP=12 CTX=288000 EXTRA="--kv-unified -b 2304 -ub 768 --no-cache-idle-slots -md /models/Qwen3-8B-DFlash2-Q8_0.gguf --spec-type draft-dflash2 --spec-draft-n-max 7 --cache-ram 0"` (ports: `llm` :8101, `llm2` :8102, `embed` :8103). These are the exact flags of every map number of 2026-12-30 (draft head included); `docker inspect inferenceoptimizationbench-llm-1 --format '{{join .Config.Cmd " "}}'` shows what is up. `make up` recreates the containers it names; `embed` always stays on the image `latest`.
  * Reranker (`bge-reranker-v2-m3-Q8_0.gguf`): `make up SERVICES=rerank` starts it on port 8104 (`/v1/rerank`), always on the stock reference engine. Named alone it leaves the other containers as they are.
  * GPU jobs of a session go through ONE queue with a lock: `tmux new-session -d -s sq "nohup ./logs/sq.sh > logs/sq.log 2>&1"` runs the lines of `logs/sq.txt` one after another and refuses to start twice (on 2026-12-29 three copies of a queue shared the server for an hour and every time of that hour was lost).
  * Always pass `ENGINE` and `LLAMA` explicitly on `make` command line and log the running Docker image tag in every `.jsonl` row.
* Engine patches (`engine/<name>.patch` against `b13793`): `make engine-src`, edit in `engine/src` (via a coding subagent), `make engine-patch ENGINE=<name>`, `make image ENGINE=<name>`, `make up ENGINE=<name> ...`. Never build an image beside a clocked run. Always restore reference (`make up ENGINE=stock LLAMA=b13793 ...`) afterwards. Never open PRs/issues upstream.
* Release resources before clocked runs: check `docker ps`, `nvidia-smi`, `tmux ls`; stop only our own jobs/containers.

## Repository rules

* Harness and finalised methods in Go (`pkg/<method>/` + `cmd/bench/<method>/main.go`, functional style); one-off research/analysis scripts in `scratch/` (`python3 -I`, stdlib).
* Benchmarks write `output/<method>/*.jsonl` (git-ignored) and summary `*.json`.
* No fine-tuning of LLM weights. Engine patches (`engine/<name>.patch`) are encouraged.
* Commit & push ONLY with status blocks and at session end (or when user explicitly asks). Stage only `changelog.md`, `failedcompositions.md`, `occupiedideas.md`, `rounds.csv`, `ideas/`, `.claude/agents/ideator.md`, `engine/*.patch`, summary `.json` under `output/`, and added Go code under `pkg/`/`cmd/`. Never force-push or rewrite history.

## Rules of evidence

* **Ceiling gate before ideation; smoke test before prior-art.** Do not waste GPU hours where oracle headroom < 8 points or touched time share < 30%. Check literature (`prior-art`) right after a smoke test passes.
* **No synthetic subtasks.** Methods must win on original tasks (QA, verification, code, contract extraction) and must not degrade real QA.
* **Blind arms (`lead`, `random`) and control arm (without our element) in every test.**
* **Complete fixed frontier, including selector cost.** Every time claim counts selector + prefill + decode in clocked server seconds at 12 workers against best stock flags (`--cache-ram 0`, DFlash2 head where applicable). Never accept a modelled time gain without clocking overhead first.
* **Strict intervals & split hygiene.** Tune thresholds on `tune`, score on unseen `acc`, confirm once on untouched `sealed`. Always give 95% paired bootstrap CIs. Equal-accuracy claims require the **entire** 95% CI above `-3` points (else enlarge, never pass on point estimate). Lower CI bounds < +1.0 point must be enlarged on fresh `acc` questions before touching `sealed`. Never weaken or reword pre-written criteria; a criterion set fails as a set.
* **Engine patch hygiene.** Compare against `ENGINE=stock` built the same way in alternating order (ABBA), reproducing the reference step law first. Before final confirmation, also benchmark against the newest upstream `llama.cpp` release (`make image ENGINE=stock LLAMA=<newest>`).
* **Do not trust noisy oracles or difficulty signals.** Best-of-2 equal arms inflates oracle by ~6 points; signals that predict hardness do not predict that another arm fixes the question.

## Key verified numbers (`stock-b13793`, details in `ideas/leads-and-facts.md`)

* Decode step law (f16 KV, `--kv-unified`): `step_ms = 36.1 + 0.34k + 0.629kC` (~240 GB/s DRAM bandwidth; 147.5 KB/token). `q8_0`/`q4_0` KV lower context slope to 0.530/0.475 (0.460/0.370 without `--kv-unified`), but with the DFlash2 draft head `q8_0 KV` is 16-24% slower (cause proven 2026-12-30: before the MMA attention kernel the whole live KV is copied to f16; known upstream, draft PR #31802). With the draft head stay on f16 KV.
* Cold prompt reading (12 workers, 3.3k tokens): ~1.50-1.59 s/question; prefill is 87% weight compute (~0.28 ms/token).
* DFlash2 draft head (7 drafted, 12 workers, 3.3k thinking): 1.55x faster (175.5 -> 112.6 s); with NVFP4 weights 1.91x (91.7 s; long-doc accuracy unmeasured).
* Selector clocks (12 concurrent): `bge-m3` cold 0.42-0.78 s (4 s at 106k); `BM25 -> bge-reranker-v2-m3` 0.09-0.26 s.
* On single-fact QA (`loogle`, `locomo`, `covid`, `longmem`, `meet`), `ce-500 + headers` already matches/beats full doc (oracle headroom 2.5-3.1 pts). Headroom over the best fixed arm as of 2026-12-30 (none passes Gate 0): `evi` 0, `kle` +3.7 [-1.0, +8.7], `dfq` +5.5, `cuad` +6.0 [+2.1, +9.5] over the question-history arm (it was +15.1 over `ce-500`), `ldep` with thinking on 30B-A3B +0.5 [-4.5, +5.7] (the earlier +7.5 was one run against a weak arm). LongBench-v2 is only partly mapped; code, state-update and agent-trajectory workloads are unmapped.
* In full-document thinking traces, gold evidence is located by token 149 (median) and 94.8% by token 300 — leaving most of a long thought paying full KV re-read tax.

## Talking to the user

Answer in Polish, very short, in plain words, with one concrete example where it helps. Report results faithfully, including failures and corrections.

# Compact instructions

When summarising this conversation, keep verbatim (numbers, names, ids):
* running jobs: tmux session, script, log, output file, waiter + timeout, what it decides;
* open rounds, map passes & investigations: numbers/names, pre-written criteria & predictions, arms, unlogged results;
* active/resumable subagents: type, task, `session_id` (especially `investigator` for follow-up);
* session time limit (`logs/agent-until.txt`) and running Docker image tags (`docker ps`);
* owner decisions not yet in a file.

Omit tool output already saved in files. After compaction, run Step 0 again.
