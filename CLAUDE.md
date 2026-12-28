# Inference optimization benchmark: search for one new method

## Goal

Find ONE new method for LLM inference optimization that can be published in a journal or conference worth 140 points on the Polish ministerial list.

The method is a composition of existing techniques plus an element of our own. It must beat the existing solutions implemented in `pkg/` on at least one axis (cheaper, faster or more accurate) without losing on the others.

A win of 1-2% does not count: a reviewer will call it noise. A result counts when its 95% interval excludes zero on questions that were not used for tuning and the size is worth reporting. As a guide: at least 3 accuracy points at equal server cost, or at least 10-15% of time or cost at accuracy within the noise band.

These sizes are a guide, not a gate (owner's decision, 2026-12-26). A candidate below them may still be tested and kept as a lead when its effect is above the noise (95% interval excludes zero on questions not used for tuning) and you judge that the method is interesting and defensible in review. Say plainly that it is below the guide and why it is still worth it. The noise rule itself is not relaxed, and criteria are still written before the numbers.

Measurements, decision rules and negative results already exist (`changelog.md`, `paper/`). They are not the goal. The goal is a method.

## Step 0: read the project (once, before the first round)

Read all of these in full before planning anything:

* every file in `articles/` (summaries of the baseline papers)
* every file in `pkg/` (the implemented methods and the shared harness)
* every file in `ideas/`
* every file in `paper/` (findings, aggregated tables, ledger of tried ideas)
* `changelog.md` (research log in Polish, newest entries at the bottom; later entries correct earlier ones)

## The loop

One round is one candidate composition. Number the rounds and write one entry per round in `changelog.md`, so the count survives a restart of the session.

1. **Plan.** Read `failedcompositions.md` and `occupiedideas.md`. Propose a composition that is in neither file and that the measured data suggest can work. Say which measured fact makes it plausible and on which axis it should win.
2. **Prior-art check.** Start a subagent that tries to show the idea is already published or already built into an engine. If it is taken, add it to `occupiedideas.md` and go back to step 1.
3. **Smoke test.** If the idea is free, release RAM and GPU, then plan and run smoke tests. Their job is to save GPU hours: the smallest experiment that can kill the idea. Write the success and kill criteria before looking at the numbers.
4. **Smoke test fails.** Add the idea to `failedcompositions.md` with the reason, go back to step 1.
5. **Smoke test passes.** Release RAM and GPU again and run the full experiment on real data (this may take hours). If the data confirm the claim, stop the loop and report to the user that a new method is found.
6. **Full run fails.** Add the idea to `failedcompositions.md`, go back to step 1.

Repeat until a method is found.

After every 20 rounds, stop and give the user a very short status (rounds done, how many occupied, how many failed, the best lead), ask whether to continue with the next iteration, and wait for the answer.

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

* Run every command that matters through tmux, so a dropped connection does not kill it: `tmux new-session -d -s <name> "nohup ./logs/<script>.sh > logs/<script>.log 2>&1"`.
* Check whether a job has finished with `pgrep`. Match the worker process, not the script name: the tmux server keeps the script name in its own command line for as long as any session lives, so `pgrep -f logs/x.sh` can stay true forever. Use for example `pgrep -f 'bash ./logs/x.sh'` or the name of the binary.
* Background waiters started from the assistant session die when the session restarts. The tmux jobs survive; re-check them with `pgrep` and the log.

Releasing resources before a test:

* `docker ps`, `nvidia-smi`, `free -g`, `tmux ls` to see what is running.
* Stop only what this project started: its tmux jobs and its containers (`make down`, or `make up ...`, which recreates the containers).
* `sudo` needs a password, so the page cache cannot be dropped. If a process that is not ours holds the GPU or the memory, do not kill it; tell the user.

Servers (llama.cpp `llama-server` build b12444 in Docker; `Makefile` and `docker-compose.yaml`):

* `make up SERVICES="llm embed" MODEL=Qwen3-8B-Q8_0.gguf NP=12 CTX=288000 EXTRA="--kv-unified"` starts the chat model on port 8101 and the bge-m3 embedding model on 8103; `llm2` on 8102 is a second chat model. `make up` recreates the containers it names.
* Models in `models/`: Qwen3-8B at Q8_0, Q6_K, Q4_K_M, Q3_K_M, Q2_K; Qwen3-1.7B and 0.6B at Q8_0; bge-m3.
* Build the tools with `go build -o bin/ ./cmd/...`. Benchmarks are `cmd/bench/<method>`, research tools are `cmd/research/<tool>`.

## Repository rules

* Harness and methods are written in Go. One method is one folder `pkg/<method>/` plus one entry point `cmd/bench/<method>/main.go`. Metrics are plain functions in `pkg/metrics/`.
* Code is minimal and functional in style (input to output); structs only for shared connections.
* Every benchmark writes `output/<method>/*.jsonl` (one row per request, with as much per-request data as possible) and a summary `*.json`. The `.jsonl` files are git-ignored and exist only on this machine.
* No training and no fine-tuning. The engine is stock llama.cpp in Docker. A change to the engine or a newer engine build is the user's decision; ask before relying on one.
* The repository holds the blueprint only: methods, benchmarks, `output/`, `articles/`, `ideas/`, `paper/` and the memory files. One-off analysis may use Python with the standard library (`python3 -I`), but such scripts are not kept in the repository; record the result in `changelog.md`.
* Commit and push only when the user asks.

## Rules of evidence

Five rounds of search tried about 170 ideas and found no method. These rules come from how they died.

* Literature before GPU. Ideas derived from first principles kept turning out to be published weeks earlier, or merged into the engine days earlier. The prior-art subagent uses generic technical queries only (never the user's, the machine's or the project's name), verifies that every arXiv id it cites exists, and marks each source as read, abstract only or snippet.
* With 300 questions, differences under about 3 accuracy points are noise. The same greedy configuration run twice changes 1-2% of answers on GSM8K and 5-10% on MATH-500 and MMLU-Pro.
* Choose every threshold and configuration on one half of the questions and score it on the other half. Keep fresh questions for the final confirmation. Give paired bootstrap 95% intervals.
* An oracle over several noisy runs overstates the headroom: the best of two equal arms already gains about 6 points.
* Compare a policy with the complete frontier of fixed configurations (weight precision, thinking cap, context budget), at equal server cost and at several load levels. Per-question routers, ladders and cascades beat a two-point frontier and lose to the complete one.
* Count the full cost of every extra call a method makes, in server seconds at the real number of busy slots. Say whether a number was clocked or modelled.
* A strong signal that predicts difficulty or thinking length is not a signal that another configuration would fix the question. Every router so far died on this.

## What is measured and holds

Machine: ASUS Ascent GX10 (NVIDIA GB10, arm64, 128 GB unified memory). Reference model Qwen3-8B Q8_0 with thinking, 12 slots.

* Step law with `--kv-unified` and f16 KV: `step_ms = 36.1 + 0.37*k + 0.611*k*C`, k generating slots, C mean context in thousands of tokens; measured twice three days apart. The context term is byte traffic at about 240 GB/s. Every generated token re-reads the prompt of every busy slot; a prefix cache removes only the first read.
* Cold prompt reading of the whole server: about 2700 tokens/s at 1-2 busy slots, 2200 at 4, 1750 at 8, 1500 at 12.
* KV quantisation on build b12444: with `--kv-unified` the context term is 2.4-2.6x larger (an engine regression fixed upstream on 2026-12-01); without `--kv-unified` it is smaller (0.684 for f16, 0.472 for q8_0, 0.384 for q4_0). Accuracy with q4_0 KV and thinking on long documents is not measured.
* Long documents (LongBench HotpotQA, 2WikiMQA, MuSiQue; 300 grid and 300 fresh questions): about 3000 retrieved tokens match the full document for the thinking model (fresh questions 0.596 against 0.596) at 2.5x less wall time with 12 workers. Below about 2000 tokens accuracy falls. Thinking adds 14 points over no thinking. On NarrativeQA the 3000-token rule loses about 3 points.
* A thinking cap of 350, 500 or 700 tokens on the 3000-token context costs about 3 points at any of the three values and cuts latency 1.45-1.78x.
* Notes written by the model, then thinking on the notes: within 1.4 points of the full document on fresh questions, thinking half as long; slower than the 3000-token budget when the document is cold.
* Q4_K_M weights: no loss on the full document, about 2-4 points on the 3000-token context; a long prompt cancels most of the speed gain of weight quantisation (+14% on the full document, +23% on 3000 tokens, +39% on a short prompt).
* Several askers of one document: shared KV cells cut the decode step at 12 slots from 125 ms to 66 ms (51 ms with `LLAMA_KV_ROWS_DISABLE=1`); on stock b12444 only for identical prompts (`n_cmpl`). Sharing and per-question retrieval of 3000 tokens both halve the wall time and tie with each other.
* GPU power while decoding is constant (35-43 W), so energy follows time.

The full table of measured facts with their strength, and the leads that were proposed but never tested, are in `ideas/leads-and-facts.md`. A lead from that file still has to pass the prior-art check.

Earlier analysis scripts and the full agent reports were removed from the working tree. They are in the git history of branch `research` under `scratch/explore/`.

## Talking to the user

Answer in Polish, very short, in plain words, with one concrete example where it helps. Report results faithfully, including failures and corrections of earlier statements.
