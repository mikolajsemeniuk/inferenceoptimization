# Inference optimization benchmark: search for one new method

## Goal

Find ONE new method for LLM inference optimization that can be published in a journal or conference worth 140 points on the Polish ministerial list.

The method is a composition of existing techniques plus an element of our own. It must beat the existing solutions implemented in `pkg/` on at least one axis (cheaper, faster or more accurate) without losing on the others.

A win of 1-2% does not count: a reviewer will call it noise. A result counts when its 95% interval excludes zero on questions that were not used for tuning and the size is worth reporting. As a guide: at least 3 accuracy points at equal server cost, or at least 10-15% of time or cost at accuracy within the noise band.

These sizes are a guide, not a gate (owner's decision, 2026-12-26). A candidate below them may still be tested and kept as a lead when its effect is above the noise (95% interval excludes zero on questions not used for tuning) and you judge that the method is interesting and defensible in review. Say plainly that it is below the guide and why it is still worth it. The noise rule itself is not relaxed, and criteria are still written before the numbers.

Measurements, decision rules and negative results already exist (`changelog.md`, `paper/`). They are not the goal. The goal is a method.

## Step 0: load the state (at the start of a session and after every context compaction)

Read exactly these, about 40 thousand tokens together:

* `failedcompositions.md` and `occupiedideas.md` in full
* `ideas/leads-and-facts.md` in full (measured facts with their strength, leads never tested)
* the end of `changelog.md` only: `grep -n '^# Status' changelog.md | tail -1` gives the line of the last status heading; read from there to the end

Then look at what is running or waiting: `tmux ls`, `docker ps`, `nvidia-smi`, `ls -t logs | head`. A job may have finished while no session was alive; its round is waiting for analysis and comes first.

Read nothing else in advance. Reading the whole project costs about 340 thousand tokens, forces a context compaction before the first round, and the memory files then have to be read a second time (measured on 2026-12-26). Everything else is reference; open the part a task needs with `grep` or a line range:

| where | what it holds | open it when |
|---|---|---|
| `pkg/llm`, `pkg/bench`, `pkg/dataset`, `pkg/metrics` | the harness: server client, runner, tasks, scoring | before writing a benchmark |
| other `pkg/<method>/`, `cmd/` | the implemented baseline methods and the research tools | a candidate builds on one of them or must beat it |
| `articles/` | summaries of the 50 baseline papers behind `pkg/` | writing related work; it is not a prior-art check |
| `paper/` | findings and aggregated tables as of 2026-12-26; its ledger repeats the two memory files | a number is missing from `ideas/leads-and-facts.md` |
| `changelog.md` before the last status | research log in Polish, newest entries at the bottom; later entries correct earlier ones | the history of one idea: `grep -n` its name |
| `scratch/` | one-off scripts of earlier rounds (this machine only) | a helper can be reused or a run repeated |
| `rounds.csv` | one row per closed round: lens, verdict, stage, reason, GPU minutes, gain | counting the numbers of a status block |

## The loop

One round is one candidate composition. Number the rounds and write one entry per round in `changelog.md` (in Polish, heading `## Runda N: <name>`), so the count survives a restart of the session. Before you start a job or end a turn, the entry must say what is running (tmux session, script, log, output file) and what its result decides, so that a new session can pick the round up.

1. **Ideas.** Start 4-5 `ideator` subagents in one message, each with a different lens (anomaly, analogy, inversion, workload, engine). They work in a fresh context that holds the facts and only the titles of what was tried. Do not invent the batch in the main session: it has read every failure in full and tends to propose variants of them. A candidate that comes straight out of the result of an earlier round may join.
2. **Pick a batch.** From their ideas keep 3-5 that are in neither memory file, come from different lenses and carry a prediction with a number. Each one gets a round number, and its changelog entry names its lens. For each: the mechanism in a few lines, the measured fact that makes it plausible, the axis it should win on, and the known rival most likely to tie it (a fixed configuration or a published technique; it becomes a control arm). Ideas that are not picked are not recorded.
3. **Headroom and offline bound.** A method cannot gain more than the accuracy gap between the cheap fixed configuration it starts from and the expensive one it tries to match. Measure or look up that gap before the first round on a workload; below about 8 points do not start rounds there. If rows already in `output/` can bound the gain of a candidate, compute the bound first: it needs no GPU and no literature. Drop the candidate when the bound is inside the noise.
4. **Prior-art check.** Start one `prior-art` subagent per remaining candidate, all in one message, so they run in parallel and in the background. Do not search the literature in the main session. The verdict is one of:
   * TAKEN: add the idea to `occupiedideas.md`.
   * NARROW (the parts are published, a small element is free): add it to `occupiedideas.md` with a `Left:` note. Test it on the GPU only if the free element would be defensible in review when it works, and an offline bound on existing rows, where one can be computed, leaves that element room above the noise; say why in the changelog entry. A test that needs no GPU may always run.
   * FREE: go on.
5. **Smoke test.** Release RAM and GPU, then plan and run smoke tests. Their job is to save GPU hours: the smallest experiment that can kill the idea. Write the success and kill criteria in the changelog before looking at the numbers. The arms include the complete line of fixed configurations and the rival from step 2.
6. **Smoke test fails.** Add the idea to `failedcompositions.md` with the reason.
7. **Smoke test passes.** Release RAM and GPU again and run the full experiment on real data (this may take hours). If the data confirm the claim, the loop is over: report `METHOD CONFIRMED`.
8. **Full run fails.** Add the idea to `failedcompositions.md`.

Close every round with one row in `rounds.csv`; the numbers of a status block are counted from this file, not from memory. Columns `round,date,lens,name,verdict,stage,outcome,reason,gpu_min,gain,lo,hi`, no commas inside a field:

* `lens`: anomaly, analogy, inversion, workload, engine, `result` (the idea came out of an earlier round) or `main`
* `verdict`: TAKEN, NARROW, FREE, or `none` when no check was run; `stage`, the last one reached: offline, prior-art, smoke, full
* `outcome`: occupied, failed, confirmed; `reason`: published, engine, incremental, headroom, noise, small, control, cost, worse
* `gpu_min`: minutes of the GPU jobs of the round; `gain,lo,hi`: points above the best rival in the deciding comparison with its 95% interval, empty when there is none

A round that still waits for a test has no row yet. A lens with no FREE and no defensible NARROW verdict after about 15 checked ideas is replaced by a new lens; say which in the status block.

The GPU is the only serial resource: clocked runs need the server to themselves, one job at a time. Everything else runs beside it. While a job runs, do not idle and do not poll: start a background waiter (see Running things), then plan the next batch, compute its offline bounds, run its prior-art checks and write the next smoke test, so that a cleared candidate is ready when the GPU is free.

A fact that later rounds must respect (a new baseline arm, a corrected number, a server flag) goes into `ideas/leads-and-facts.md` in the same turn: Step 0 reads that file, not the log.

## When to stop

The session runs unattended under `/goal` (the text is in `goal.md`). After every turn an evaluator that sees only the conversation decides whether the work goes on, so write these phrases literally, and only when they are true:

* `METHOD CONFIRMED` - a full run on fresh questions confirms the claim; give the 95% interval.
* `STOP: round N` - the round limit named in the goal is reached and the entry of round N is written.
* `BLOCKED: <reason>` - only the owner can decide: an engine change, a process that is not ours holding the GPU or the memory, a password.

Nothing else ends the work: not the end of a round, not a running job, not a pending subagent. After every 20 rounds:

* append a `# Status po N rundach` block to `changelog.md`: rounds done, how many occupied, how many failed, the funnel per lens from `rounds.csv` (picked, TAKEN, NARROW, FREE, tested, passed, GPU minutes), and three signals: the number of FREE verdicts, the smoke tests whose interval lies clearly above zero, the best lead with its interval;
* commit and push the state (see Repository rules), so that the work survives a failure of the machine;
* send the status lines with the `PushNotification` tool if it is available, and go on without waiting for an answer.

The status heading is also the point from which Step 0 reads the log.

Every 100 rounds, and at the round limit, start the `retro` subagent: it reviews the process from `rounds.csv`. Save its report unchanged as `ideas/review-<N>.md` (N is the last round) and name it in the status block. Apply only its part A, which touches `.claude/agents/ideator.md` (lenses, number of ideas, the block of patterns). Its part B waits for the owner; say in the status notification that proposals are waiting. Do not edit `CLAUDE.md`, `.claude/agents/prior-art.md` or `.claude/agents/retro.md` yourself: they are the rules the loop is judged by.

At the round limit the last message gives the three signals and a recommendation. If all three are empty (no FREE verdict, no smoke test clearly above zero, the best lead still at about 1 point), recommend a change of direction instead of more rounds: another composition in the same space will not help, a constraint has to change (the workload, the model, the rule about the engine). Name the two or three changes the data point to.

## The two memory files

Both are flat lists with exactly this shape. Append; do not reorganise.

`occupiedideas.md`: ideas somebody already described.

```markdown
# Occupied Ideas
* [Idea Name - short description what was described in article](link to article)
```

`failedcompositions.md`: ideas that were free but whose numbers did not hold up in a smoke test or a full run.

```markdown
# Failed compositions
* Idea Name - describe why idea failed and give maximum context to easily understand for another model
```

A failed entry must let a model with no memory of the work understand it: the mechanism, the setup (model, flags, dataset, number of questions, workers), the decisive numbers with intervals, the cause of the failure, and what would have to change for a different verdict.

## Running things

The user works over ssh and sessions drop.

* The agent itself runs inside tmux: `make agent` starts it under the goal from `goal.md`, `make agent-attach` opens it (detach with Ctrl-b d). A session started straight from an ssh shell dies with the connection, and its background waiters die with it. The tmux session `agent` is you: never kill it or the tmux server.
* Run every command that matters through tmux, so a dropped connection does not kill it: `tmux new-session -d -s <name> "nohup ./logs/<script>.sh > logs/<script>.log 2>&1"`.
* Right after starting a tmux job, start a waiter with the Bash tool in the background, for example `until ! pgrep -f 'bash ./logs/x.sh' >/dev/null; do sleep 30; done; tail -5 logs/x.log`. Its end wakes the session; without a waiter nobody notices that the job has finished.
* Check whether a job has finished with `pgrep`. Match the worker process, not the script name: the tmux server keeps the script name in its own command line for as long as any session lives, so `pgrep -f logs/x.sh` can stay true forever. Use for example `pgrep -f 'bash ./logs/x.sh'` or the name of the binary.
* To stop a job, kill the worker process, not the tmux session: `nohup` ignores the session being closed, and a job left behind shares the server with the next one and spoils its clock (round 25).
* Background waiters started from the assistant session die when the session restarts. The tmux jobs survive; re-check them with `pgrep` and the log.
* One-off scripts live in `scratch/` (git-ignored, survives a reboot), never under `/tmp`.

Releasing resources before a test:

* `docker ps`, `nvidia-smi`, `free -g`, `tmux ls` to see what is running.
* Stop only what this project started: its tmux jobs and its containers (`make down`, or `make up ...`, which recreates the containers).
* `sudo` needs a password, so the page cache cannot be dropped. If a process that is not ours holds the GPU or the memory, do not kill it; tell the user.

Servers (llama.cpp `llama-server` build b12444 in Docker; `Makefile` and `docker-compose.yaml`):

* `make up SERVICES="llm embed" MODEL=Qwen3-8B-Q8_0.gguf NP=12 CTX=288000 EXTRA="--kv-unified"` starts the chat model on port 8101 and the bge-m3 embedding model on 8103; `llm2` on 8102 is a second chat model. `make up` recreates the containers it names.
* For several requests in turn to one cached document add `--no-cache-idle-slots`: by default the server clears a slot that waits while another slot starts a task, and about half of the questions then read the document again (round 14).
* Models in `models/`: Qwen3-8B at Q8_0, Q6_K, Q4_K_M, Q3_K_M, Q2_K; Qwen3-1.7B and 0.6B at Q8_0; bge-m3.
* Build the tools with `go build -o bin/ ./cmd/...`. Benchmarks are `cmd/bench/<method>`, research tools are `cmd/research/<tool>`.

## Repository rules

* Harness and methods are written in Go. One method is one folder `pkg/<method>/` plus one entry point `cmd/bench/<method>/main.go`. Metrics are plain functions in `pkg/metrics/`.
* Code is minimal and functional in style (input to output); structs only for shared connections.
* Every benchmark writes `output/<method>/*.jsonl` (one row per request, with as much per-request data as possible) and a summary `*.json`. The `.jsonl` files are git-ignored and exist only on this machine.
* No training and no fine-tuning. The engine is stock llama.cpp in Docker. A change to the engine or a newer engine build is the user's decision; ask before relying on one.
* The repository holds the blueprint only: methods, benchmarks, `output/`, `articles/`, `ideas/`, `paper/` and the memory files. One-off analysis may use Python with the standard library (`python3 -I`), but such scripts are not kept in the repository (they stay in `scratch/`); record the result in `changelog.md`.
* Commit and push only when the user asks. Standing exception (owner's decision, 2026-12-28): with every status block (every 20 rounds) and when the loop ends, commit the state and push the current branch. Stage only `changelog.md`, `failedcompositions.md`, `occupiedideas.md`, `rounds.csv`, `ideas/`, `.claude/agents/ideator.md`, summary `.json` files under `output/`, and code under `pkg/` and `cmd/` that a round added. Message: `Research loop: rounds A-B (x occupied, y failed)`. Never force-push, never push another branch, never rewrite history. If the push is refused, say so in the status and go on.

## Rules of evidence

Five rounds of search and 26 rounds of this loop tried about 200 ideas and found no method. These rules come from how they died.

* Literature before GPU. Ideas derived from first principles kept turning out to be published weeks earlier, or merged into the engine days earlier. The rules of the check are in `.claude/agents/prior-art.md`.
* Headroom before rounds. On QuALITY terse answers score 0.766 and separate thinking 0.806: a gap of 4 points, so no method between them could reach the 3-point guide, and six tests (rounds 12-20) were spent there. The floor of about 8 points is a judgement, not a measurement.
* A NARROW verdict is a warning, not a licence. Of 23 prior-art verdicts in rounds 1-26, 9 were taken, 14 narrow and none free; none of the 14 narrow ideas held up when it was tested (`rounds.csv`).
* With 300 questions, differences under about 3 accuracy points are noise. The same greedy configuration run twice changes 1-2% of answers on GSM8K and 5-10% on MATH-500 and MMLU-Pro.
* Choose every threshold and configuration on one half of the questions and score it on the other half. Keep fresh questions for the final confirmation. Give paired bootstrap 95% intervals.
* A smoke-test gain whose interval only just clears zero shrinks on fresh questions: round 8 passed at +4.1 [+0.2, +7.5] and scored +0.1 [-4.3, +3.8] in the full run.
* An oracle over several noisy runs overstates the headroom: the best of two equal arms already gains about 6 points.
* Compare a policy with the complete frontier of fixed configurations (weight precision, thinking cap, context budget, terse reasoning without thinking), at equal server cost and at several load levels. Per-question routers, ladders and cascades beat a two-point frontier and lose to the complete one.
* Every test has a control arm that removes only our element: the same pipeline with the known technique in its place. When the control does as well, the result is the known technique; this ended rounds 6, 16, 19 and 25.
* Count the full cost of every extra call a method makes, in server seconds at the real number of busy slots. Say whether a number was clocked or modelled.
* A strong signal that predicts difficulty or thinking length is not a signal that another configuration would fix the question. Every router so far died on this.

## What is measured and holds

Machine: ASUS Ascent GX10 (NVIDIA GB10, arm64, 128 GB unified memory). Reference model Qwen3-8B Q8_0 with thinking, 12 slots.

* Step law with `--kv-unified` and f16 KV: `step_ms = 36.1 + 0.37*k + 0.611*k*C`, k generating slots, C mean context in thousands of tokens; measured twice three days apart. The context term is byte traffic at about 240 GB/s. Every generated token re-reads the prompt of every busy slot; a prefix cache removes only the first read.
* Cold prompt reading of the whole server: about 2700 tokens/s at 1-2 busy slots, 2200 at 4, 1750 at 8, 1500 at 12.
* KV quantisation on build b12444: with `--kv-unified` the context term is 2.4-2.6x larger (an engine regression fixed upstream on 2026-12-01); without `--kv-unified` it is smaller (0.684 for f16, 0.472 for q8_0, 0.384 for q4_0). Accuracy with q4_0 KV and thinking on long documents is not measured.
* Long documents (LongBench HotpotQA, 2WikiMQA, MuSiQue; 300 grid and 300 fresh questions): about 3000 retrieved tokens match the full document for the thinking model (fresh questions 0.596 against 0.596) at 2.5x less wall time with 12 workers. Below about 2000 tokens accuracy falls. Thinking adds 14 points over the direct answer without thinking. On NarrativeQA the 3000-token rule loses about 3 points.
* A thinking cap of 350, 500 or 700 tokens on the 3000-token context costs about 3 points at any of the three values and cuts latency 1.45-1.78x.
* Terse reasoning without thinking ("write 2 or 3 very short steps, then the answer") on the 3000-token context matches those caps: fresh questions 0.574 at 54 output tokens against 0.573 for the 350-token cap (312 tokens) and 0.596 for thinking without a cap (781 tokens; difference -2.2 [-5.4, +0.9]); +11.4 points over the direct answer. With terse answers about 90% of the server time is reading the prompt: clocked 0.68 / 0.91 / 1.19 / 1.72 server seconds per question at 1000 / 1500 / 2000 / 3000 retrieved tokens, F1 0.497 / 0.529 / 0.536 / 0.589.
* Notes written by the model, then thinking on the notes: within 1.4 points of the full document on fresh questions, thinking half as long; slower than the 3000-token budget when the document is cold.
* Q4_K_M weights: no loss on the full document, about 2-4 points on the 3000-token context; a long prompt cancels most of the speed gain of weight quantisation (+14% on the full document, +23% on 3000 tokens, +39% on a short prompt).
* Several askers of one document: shared KV cells cut the decode step at 12 slots from 125 ms to 66 ms (51 ms with `LLAMA_KV_ROWS_DISABLE=1`); on stock b12444 only for identical prompts (`n_cmpl`). Sharing and per-question retrieval of 3000 tokens both halve the wall time and tie with each other.
* Many questions about one cached document (QuALITY, about 6.2k tokens and 18 questions per document, 12 documents at once, clocked): direct answer 0.755 at 0.22 s per question, terse 0.766 at 0.56 s, separate thinking 0.806 at 5.85 s. One thinking pass over groups of up to 10 questions takes 0.25x of the time of separate thinking and loses about 2.5 points on fresh documents. Retrieval per question is slower and no better than the whole cached document. Thinking is worth only 4 points over terse answers here, so gates and grouping can gain 1-2 points at most.
* GPU power while decoding is constant (35-43 W), so energy follows time.

The full table of measured facts with their strength, and the leads that were proposed but never tested, are in `ideas/leads-and-facts.md`. A lead from that file still has to pass the prior-art check.

Earlier analysis scripts and the full agent reports were removed from the working tree. They are in the git history of branch `research` under `scratch/explore/`. The scripts of rounds 1-26 of this loop are in `scratch/loop2/`, on this machine only.

## Talking to the user

Answer in Polish, very short, in plain words, with one concrete example where it helps. Report results faithfully, including failures and corrections of earlier statements.
