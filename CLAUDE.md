# Inference optimization benchmark: search for one new method

## Goal

Find ONE new method for LLM inference optimization that can be published in a journal or conference worth 140 points on the Polish ministerial list.

The method is a composition of existing techniques plus an element of our own. The composition may hold three or four known parts when each removes a different part of the cost; our element is then what lets their gains add up. The element may sit at the gateway of the server or inside the engine, as a patch to llama.cpp (owner's decision, 2026-12-28); training stays excluded. It must beat the existing solutions implemented in `pkg/` on at least one axis (cheaper, faster or more accurate) without losing on the others.

A win of 1-2% does not count: a reviewer will call it noise. A result counts when its 95% interval excludes zero on questions that were not used for tuning and the size is worth reporting. As a guide: at least 3 accuracy points at equal server cost, or at least 10-15% of time or cost at accuracy within the noise band.

These sizes are a guide, not a gate (owner's decision, 2026-12-26). A candidate below them may still be tested and kept as a lead when its effect is above the noise (95% interval excludes zero on questions not used for tuning) and you judge that the method is interesting and defensible in review. Say plainly that it is below the guide and why it is still worth it. The noise rule itself is not relaxed, and criteria are still written before the numbers.

Measurements, decision rules and negative results already exist (`changelog.md`, `paper/`). They are not the goal. The goal is a method.

## Step 0: load the state (at the start of a session and after every context compaction)

Read exactly these, about 40 thousand tokens together:

* `failedcompositions.md` and `occupiedideas.md` in full
* `ideas/leads-and-facts.md` in full (measured facts with their strength, leads never tested)
* the end of `changelog.md` only: `grep -n '^# Status' changelog.md | tail -1` gives the line of the last status heading; read from there to the end

Then look at what is running or waiting: `tmux ls`, `docker ps`, `nvidia-smi`, `ls -t logs | head`, and at the clock: `cat logs/agent-until.txt; date -u` (the time limit of the session). A job may have finished while no session was alive; its round is waiting for analysis and comes first. The image tag in `docker ps` names the engine that is up: `stock-b13793` is the reference; anything else is an engine test or the old reference (`latest`), left by a job.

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
| `ideas/problems.md` | open problems of inference found in public by the `scout` subagents | the ideators read it; you only append the scouts' lines |
| `engine/` | our changes to llama.cpp (`<name>.patch`) and the source of the release (`engine/src`, this machine only) | an engine change is written, built or read |

## The loop

One round is one candidate composition. Number the rounds and write one entry per round in `changelog.md` (in Polish, heading `## Runda N: <name>`), so the count survives a restart of the session. Before you start a job or end a turn, the entry must say what is running (tmux session, script, log, output file) and what its result decides, so that a new session can pick the round up.

1. **Ideas.** An open investigation comes first (see Where ideas come from): start a batch of ideas while its measurement runs, or when no anomaly is left to investigate. Start 2-3 `ideator` subagents in one message, each with a different lens, two ideas each. Every batch has `stack`; `engine`, `problem`, `inversion` and `analogy` rotate (`problem` only while `ideas/problems.md` has unused lines). They work in a fresh context that holds the facts and only the titles of what was tried. Do not invent the batch in the main session: it has read every failure in full and tends to propose variants of them. A follow-up of an earlier round (step 6) and a round that starts from an explained cause (lens `cause`) may join. Rounds 61-120 ran 28 ideators and 59 literature checks in one night and no test passed: fewer ideas leave the session and the GPU for depth.
2. **Pick a batch.** From their ideas keep 2-4 that are in neither memory file, come from different lenses and carry a prediction with a number. Each one gets a round number, and its changelog entry names its lens. For each: the mechanism in a few lines, the measured fact that makes it plausible, the axis it should win on, and the known rival most likely to tie it (a fixed configuration or a published technique; it becomes a control arm). Ideas that are not picked are not recorded.
3. **Headroom and offline bound.** A method cannot gain more than the accuracy gap between the cheap fixed configuration it starts from and the expensive one it tries to match. Measure or look up that gap before the first round on a workload; below about 8 points do not start rounds there. A method that saves time cannot save more than the share of server time spent in the part it touches: take that share from the step law or from timers in an instrumented engine build; below about 20% do not start. If rows already in `output/` can bound the gain of a candidate, compute the bound first: it needs no GPU and no literature. Drop the candidate when the bound is inside the noise.
4. **Prior-art check.** Start one `prior-art` subagent per remaining candidate, all in one message, so they run in parallel and in the background. Do not search the literature in the main session. The verdict is one of:
   * TAKEN: add the idea to `occupiedideas.md`.
   * NARROW (the parts are published, a small element is free): add it to `occupiedideas.md` with a `Left:` note. Test it on the GPU only if the free element would be defensible in review when it works, and an offline bound on existing rows, where one can be computed, leaves that element room above the noise; say why in the changelog entry. A test that needs no GPU may always run.
   * FREE: go on.
5. **Smoke test.** Release RAM and GPU, then plan and run smoke tests. Their job is to save GPU hours: the smallest experiment that can kill the idea. Write the success and kill criteria in the changelog before looking at the numbers. The arms include the complete line of fixed configurations and the rival from step 2. A method that claims time is clocked first: the change with its own bookkeeping switched on and its saving switched off. That overhead comes off the bound of step 3, and when less than about 20% is left the round ends before any accuracy run (round 117: bound 27%, overhead 12%, and 55 GPU minutes of accuracy runs that the clock would have saved). For an engine change a rough patch is enough for this clock and for the first accuracy test (it may be wrong at the edges); the clean patch is written after both pass.
6. **Smoke test fails.** Add the idea to `failedcompositions.md` with the reason, and name the cause. If the cause lies in the method and a change of the method could remove it (a signal that points the wrong way, a step that costs too much, a prompt the model misreads), open a follow-up round: lens `result`, name `<new name> (after N)`, what was changed and why that removes the cause, new criteria before the numbers, questions that the earlier attempts did not use. One idea gets at most two follow-ups. Rounds 1-120 had three follow-ups and all lost to the control; round 117 failed on a cause in the method (its own overhead) and got none, because the round limit of that session was reached. Whether depth pays is still not known, and the reviewer counts it. No follow-up when the cause is the headroom, a control arm that ties, or the literature. The same holds for an idea that dies in an offline bound.
7. **Smoke test passes.** Release RAM and GPU again and run the full experiment on real data (this may take hours). If the data confirm the claim, the loop is over: report `METHOD CONFIRMED`.
8. **Full run fails.** Add the idea to `failedcompositions.md`.

Close every round with one row in `rounds.csv`; the numbers of a status block are counted from this file, not from memory. Columns `round,date,lens,name,verdict,stage,outcome,reason,gpu_min,gain,lo,hi`, no commas inside a field:

* `lens`: stack, engine, problem, inversion, analogy, `cause` (a round that starts from an explained anomaly) or `result` (a follow-up; its `name` ends with `(after N)`); old rows also have anomaly, workload, interaction and main
* `verdict`: TAKEN, NARROW, FREE, or `none` when no check was run; `stage`, the last one reached: offline, prior-art, smoke, full
* `outcome`: occupied, failed, confirmed; `reason`: published, engine, incremental, headroom, noise, small, control, cost, worse
* `gpu_min`: minutes of the GPU jobs of the round; `gain,lo,hi`: points above the best rival in the deciding comparison with its 95% interval, empty when there is none

A round that still waits for a test has no row yet. A lens with no FREE verdict and no test whose interval lies above zero after about 15 checked ideas, counted in `rounds.csv` over all its rounds, is replaced: write the new lens into `.claude/agents/ideator.md` in place of the old one and do not start the old one again; say which in the status block. No lens is exempt. After round 120 `workload` (18 checked ideas) gave way to `stack`, and `anomaly` (16) to the investigations.

The GPU is the only serial resource: clocked runs need the server to themselves, one job at a time. Everything else runs beside it. While a job runs, do not idle and do not poll: start a background waiter (see Running things), then plan the next batch, compute its offline bounds, run its prior-art checks and write the next smoke test, so that a cleared candidate is ready when the GPU is free.

A fact that later rounds must respect (a new baseline arm, a corrected number, a server flag) goes into `ideas/leads-and-facts.md` in the same turn: Step 0 reads that file, not the log.

## Where ideas come from: measurements, investigations and open problems

In rounds 1-120 every idea was invented first and checked afterwards: 113 literature checks gave no FREE verdict and no test passed, also after measurements and open problems fed the ideators (rounds 61-120). The only clocked gains that repeated came from measurements (two server flags, -12% and -17%), and 8 of the 15 anomalies they found were never explained: each became one row and the seed of a gateway idea. From round 121 an anomaly is explained first, and a method is the fix of a cause.

**Measurements.** A measurement is a GPU job with no method behind it. It looks for a number that departs from what the facts predict.

* Whenever the GPU is free and neither an investigation nor a cleared candidate waits for it, run the next one instead of leaving the GPU idle.
* Before the run write in the changelog, under `## Pomiar: <name>`, the number you expect and where it comes from (the step law, a row of the facts file, a published result). An anomaly is a departure beyond the noise that shows again when the run is repeated.
* Worth measuring: where the time of one step goes inside the engine (an instrumented build with timers and byte counters); traffic never measured here (tool calls, a chat whose context grows, code, structured output, the small models, slots of very different lengths); the edges of the laws we have (very long contexts, many slots, quantised KV, the first tokens after a cache hit); known techniques switched on together (see Stacks).
* The result is a row in section 1 of `ideas/leads-and-facts.md`. An anomaly also gets a row in the section `## 4. Anomalies` of that file: the number, what was expected, where the raw rows are, and `explained: no`. A measurement is not a round and has no row in `rounds.csv`.

**Investigations.** An investigation takes ONE anomaly row with `explained: no` and ends when its cause is known. It comes before new ideas, for the GPU and for your attention.

* An anomaly of time that was measured on b12444 is repeated on the reference before its investigation starts. The first one investigated (reading time that is not monotone in the width of the pass) was fixed upstream on 2026-12-08 for this very machine (llama.cpp PR 32921); that is why the reference moved.
* Take the anomalies of time and bytes first (the reading of a prompt, the decode step, the layout of the cache): their cause is in code that can be read, timed and patched. An anomaly of model behaviour has its cause in the weights, which stay as downloaded; investigate one only when it explains a gap of about 8 points or more.
* Start one `investigator` subagent with the row. It reads the raw rows and the source and returns two or three hypotheses, each with the number it predicts, and the cheapest measurement that tells them apart. Write them in the changelog under `## Dochodzenie: <name>` before the run. Run the measurement and send the numbers back to the same subagent (`SendMessage`); it names the cause or asks for the next measurement.
* It ends in one of two ways, written into the row of the anomaly: `explained: yes (<cause>)` with what the cause costs (a share of server time, or points), or, after three measurements that did not separate the hypotheses, `explained: no (tried: ...)`. Then take the next anomaly.
* A cause that costs about 20% of server time or 8 points on some traffic opens a round with the lens `cause`: the method is the change that removes the cause or uses it, as the investigator named it. The round passes the prior-art check like any other. Before that, build the newest upstream release and repeat the measurement: a cause that is gone there is a fact, not a round.
* An investigation is not a round and has no row in `rounds.csv`; the status block counts them.

**Stacks.** Single known techniques do not multiply by themselves: weight quantisation gives +39% on a short prompt and +14% on a full document. Before the first test of a `stack` idea, clock its known parts on one workload: each alone, all together, and all but one. Where the parts together give less than the product of their single gains they collide; that is an anomaly row, and the element that removes the collision is ours. The full stack of known parts also joins the line of fixed configurations.

**Open problems.** When `ideas/problems.md` has fewer than about 10 unused lines, start 2-3 `scout` subagents in the background, one area each (engine trackers, limitations of recent papers, this class of hardware, one kind of traffic). After round 120 the file held about 35 unused lines (144 collected, 11 used), so the first sessions need none. They return problems that are stated in public and not solved; they do not return methods. Append their lines to `ideas/problems.md`, the dropped ones too, and add `(round N)` to a line when a round starts from it.

## When to stop

The session runs unattended under `/goal` (the text is in `goal.md`). After every turn an evaluator that sees only the conversation decides whether the work goes on, so write these phrases literally, and only when they are true:

* `METHOD CONFIRMED` - a full run on fresh questions confirms the claim; give the 95% interval.
* `STOP: time limit` - the time limit named in the goal has passed (print `date -u` in the same message), no job of ours is running, and the closing status block is written.
* `BLOCKED: <reason>` - only the owner can decide: a process that is not ours holding the GPU or the memory, a password.

Nothing else ends the work: not the end of a round, not a running job, not a pending subagent. The limit is time, not a count of rounds: a follow-up or one more measurement of an investigation is never refused for lack of a number. Near the limit start no job that cannot end before it; when it passes while a job runs, wait for the job and close its round first.

After every 10 closed rounds or three hours of work, whichever comes first, and at the time limit:

* append a `# Status po N rundach (<UTC time>)` block to `changelog.md`: rounds done, how many occupied, how many failed, the funnel per lens from `rounds.csv` (picked, TAKEN, NARROW, FREE, tested, passed, GPU minutes), the investigations (started, explained, what each cause costs), the measurements run and the anomalies they gave, the follow-up rounds and how far they got, and four signals: the causes found that are worth a round; the number of FREE verdicts; the tests whose interval lies clearly above zero in the comparison that the method claims (time for a time method, against the best fixed arm with the best flags; an accuracy gain over a rival does not count for a time claim); the best lead with its interval;
* commit and push the state (see Repository rules), so that the work survives a failure of the machine;
* send the status lines with the `PushNotification` tool if it is available, and go on without waiting for an answer.

The status heading is also the point from which Step 0 reads the log.

At the time limit, when at least 20 rounds or three investigations were closed since the last review, start the `retro` subagent: it reviews the process from `rounds.csv`. Save its report unchanged as `ideas/review-<N>.md` (N is the last round) and name it in the status block. Apply only its part A, which touches `.claude/agents/ideator.md` (lenses, number of ideas, the block of patterns). Its part B waits for the owner; say in the status notification that proposals are waiting. Do not edit `CLAUDE.md`, `.claude/agents/prior-art.md`, `.claude/agents/investigator.md` or `.claude/agents/retro.md` yourself: they are the rules the loop is judged by.

At the time limit the last message gives the four signals and a recommendation. If all four are empty (no cause worth a round, no FREE verdict, no test clearly above zero, the best lead still at about 1 point), recommend a change of direction instead of more sessions: a constraint has to change (the workload, the model, the kind of contribution). Name the two or three changes the data point to.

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

* The agent itself runs inside tmux: `make agent HOURS=10` starts it under the goal from `goal.md` with that time limit (written to `logs/agent-until.txt`), `make agent-attach` opens it (detach with Ctrl-b d). A session started straight from an ssh shell dies with the connection, and its background waiters die with it. The tmux session `agent` is you: never kill it or the tmux server.
* Run every command that matters through tmux, so a dropped connection does not kill it: `tmux new-session -d -s <name> "nohup ./logs/<script>.sh > logs/<script>.log 2>&1"`.
* Right after starting a tmux job, start a waiter with the Bash tool in the background, for example `until ! pgrep -f 'bash ./logs/x.sh' >/dev/null; do sleep 30; done; tail -5 logs/x.log`. Its end wakes the session; without a waiter nobody notices that the job has finished. Give every waiter a time limit of about twice the expected run time (`timeout 2h bash -c '...'`): a job that hangs would otherwise keep the session waiting for good. When the limit fires, look at the log and the output file; a job that has stopped writing is hung: kill its worker and say so in the changelog.
* When a subagent cannot start or returns nothing (a usage limit, a network failure), do not wait and do not write `BLOCKED`: go on with the work that does not need it (measurements, follow-ups, tests of cleared candidates, the other lenses) and say so in the changelog.
* Check whether a job has finished with `pgrep`. Match the worker process, not the script name: the tmux server keeps the script name in its own command line for as long as any session lives, so `pgrep -f logs/x.sh` can stay true forever. Use for example `pgrep -f 'bash ./logs/x.sh'` or the name of the binary.
* To stop a job, kill the worker process, not the tmux session: `nohup` ignores the session being closed, and a job left behind shares the server with the next one and spoils its clock (round 25).
* Background waiters started from the assistant session die when the session restarts. The tmux jobs survive; re-check them with `pgrep` and the log.
* One-off scripts live in `scratch/` (git-ignored, survives a reboot), never under `/tmp`.

Releasing resources before a test:

* `docker ps`, `nvidia-smi`, `free -g`, `tmux ls` to see what is running.
* Stop only what this project started: its tmux jobs and its containers (`make down`, or `make up ...`, which recreates the containers).
* `sudo` needs a password, so the page cache cannot be dropped. If a process that is not ours holds the GPU or the memory, do not kill it; tell the user.

Servers (llama.cpp `llama-server` build b13793 in Docker; `Makefile` and `docker-compose.yaml`):

* `make up SERVICES="llm embed" MODEL=Qwen3-8B-Q8_0.gguf NP=12 CTX=288000 EXTRA="--kv-unified"` starts the chat model on port 8101 and the bge-m3 embedding model on 8103; `llm2` on 8102 is a second chat model. `make up` recreates the containers it names.
* For several requests in turn to one cached document add `--no-cache-idle-slots`: by default the server clears a slot that waits while another slot starts a task, and about half of the questions then read the document again (round 14).
* Models in `models/`: Qwen3-8B at Q8_0, Q6_K, Q4_K_M, Q3_K_M, Q2_K; Qwen3-1.7B and 0.6B at Q8_0; bge-m3.

Engine builds. The reference is stock llama.cpp b13793, image tag `stock-b13793` (owner's decision, 2026-12-29: b12444, the reference until then, lacks fixes that upstream made for this very machine). The image tag names the engine and the release:

* The source of the release is in `engine/src`: `make engine-src` puts it there and moves an existing clone to the release (it refuses while changes are unsaved). Edit there, save the change with `make engine-patch ENGINE=<name>` (it writes `engine/<name>.patch`, new files included), build with `make image ENGINE=<name>` (tag `<name>-b13793`), run with `make up ENGINE=<name> ...`. The build applies the patch to a clean copy of the release, so the `.patch` file is the whole change. `make engine-reset` returns the source to the release; to go on with an earlier change, reset and then `git -C engine/src apply ../<name>.patch`. `llm` and `llm2` take the named engine, `embed` stays on the stock one.
* `make up` without `ENGINE` runs the reference: the control arm of an engine test (`make image ENGINE=stock` builds it). `make image ENGINE=stock LLAMA=<tag>` builds another upstream release (tag `stock-<tag>`): the rival arm.
* The old reference: add `LLAMA=b12444` to `make up` and `make image`. Its image tags carry no release: `latest` is stock b12444, and `stock`, `trace`, `width`, `plp`, `twin`, `twinskip` are the builds of 2026-12-28 and 29. Their patches are against b12444: port a patch before it is built on the reference, the timers of `engine/trace.patch` first, because investigations need them. `embed` stays on `latest`, so the embeddings do not change.
* A build takes all cores: never beside a clocked run. `make image` needs `ENGINE`.
* After an engine test bring the reference back (`make up` without `ENGINE`) before any other job. The image tag in `docker ps` names the engine and the release of a running server; the summary `.json` of an engine test records both.
* Write a patch in a subagent: give it the mechanism, the file and the function; it returns the diff and the result of the build. Read the diff yourself before the test. The source is large and must not fill the main session.
* `engine/src` carries upstream's own `CLAUDE.md` and `AGENTS.md`. They are rules for contributions to their repository. Our patches stay in this repository: open no pull request, issue or comment upstream.
* Build the tools with `go build -o bin/ ./cmd/...`. Benchmarks are `cmd/bench/<method>`, research tools are `cmd/research/<tool>`.

## Repository rules

* Harness and methods are written in Go. One method is one folder `pkg/<method>/` plus one entry point `cmd/bench/<method>/main.go`. Metrics are plain functions in `pkg/metrics/`.
* Code is minimal and functional in style (input to output); structs only for shared connections.
* Every benchmark writes `output/<method>/*.jsonl` (one row per request, with as much per-request data as possible) and a summary `*.json`. The `.jsonl` files are git-ignored and exist only on this machine.
* No training and no fine-tuning; the weights stay as downloaded. The reference engine is stock llama.cpp b13793 in Docker (b12444 until 2026-12-29). Our own changes to the engine are allowed (owner's decision, 2026-12-28): one change is one file `engine/<name>.patch` against the source of the release, built into its own image (see Running things). A method that needs a patch is that file plus its benchmark under `cmd/bench/`.
* The repository holds the blueprint only: methods, benchmarks, `output/`, `articles/`, `ideas/`, `paper/` and the memory files. One-off analysis may use Python with the standard library (`python3 -I`), but such scripts are not kept in the repository (they stay in `scratch/`); record the result in `changelog.md`.
* Commit and push only when the user asks. Standing exception (owner's decision, 2026-12-28): with every status block and when the loop ends, commit the state and push the current branch. Stage only `changelog.md`, `failedcompositions.md`, `occupiedideas.md`, `rounds.csv`, `ideas/`, `.claude/agents/ideator.md`, `engine/*.patch`, summary `.json` files under `output/`, and code under `pkg/` and `cmd/` that a round added. Message: `Research loop: rounds A-B (x occupied, y failed)`. Never force-push, never push another branch, never rewrite history. If the push is refused, say so in the status and go on.

## Rules of evidence

Five rounds of search and 120 rounds of this loop tried about 310 ideas and found no method. Until round 60 all of them sat at the gateway of a stock engine; of the 60 rounds after it one tested a change of the engine (round 117). These rules come from how the ideas died.

* Literature before GPU. Ideas derived from first principles kept turning out to be published weeks earlier, or merged into the engine days earlier. The rules of the check are in `.claude/agents/prior-art.md`.
* Headroom before rounds. On QuALITY terse answers score 0.766 and separate thinking 0.806: a gap of 4 points, so no method between them could reach the 3-point guide, and six tests (rounds 12-20) were spent there. The floor of about 8 points is a judgement, not a measurement.
* A NARROW verdict is a warning, not a licence. Of 113 prior-art verdicts in rounds 1-120, 52 were taken, 61 narrow and none free; no narrow idea held up when it was tested (`rounds.csv`).
* A follow-up round never weakens a criterion and never reuses the questions of the attempts before it: they have become tuning data.
* An engine change is compared with the unpatched release built the same way (`ENGINE=stock`), on the same flags and the same requests, in alternating order. Before a patch is judged, that build must reproduce the step law measured on the reference. Say whether the output is identical token for token to the stock engine (greedy, at least 50 prompts); when it is not, the change is also an accuracy claim and needs the accuracy test.
* The rival of an engine change is the newest upstream release built without changes: more than once what this project found was already fixed or merged there (the `--kv-unified` regression, fixed upstream on 2026-12-01; the order of work in the multiply kernel, fixed on 2026-12-08). Upstream releases several times a day, so the reference b13793 is not the newest for long. Build and clock the newest before the full run.
* With 300 questions, differences under about 3 accuracy points are noise. The same greedy configuration run twice changes 1-2% of answers on GSM8K and 5-10% on MATH-500 and MMLU-Pro.
* Choose every threshold and configuration on one half of the questions and score it on the other half. Keep fresh questions for the final confirmation. Give paired bootstrap 95% intervals.
* A smoke-test gain whose interval only just clears zero shrinks on fresh questions: round 8 passed at +4.1 [+0.2, +7.5] and scored +0.1 [-4.3, +3.8] in the full run. A claim of equal accuracy names its largest allowed loss before the numbers (3 points unless said otherwise) and holds only when the whole 95% interval of the difference lies above minus that loss; otherwise it is "not decided" and the test is enlarged before a pass is written (round 117: -2.6 [-7.8, +2.6] on 192 questions passed on the point estimate and became -7.5 [-12.7, -2.6] on fresh ones).
* An oracle over several noisy runs overstates the headroom: the best of two equal arms already gains about 6 points.
* Compare a policy with the complete frontier of fixed configurations (weight precision, thinking cap, context budget, terse reasoning without thinking), at equal server cost and at several load levels. Per-question routers, ladders and cascades beat a two-point frontier and lose to the complete one. The line is complete when every fixed arm has finished on the questions of the test and the most expensive arm is not cut short by its token limit; before that no gain over the line is computed, written or used for a verdict (round 58: +6.3 points over an unfinished line became -1.8 over the complete one).
* Every test has a control arm that removes only our element: the same pipeline with the known technique in its place. When the control does as well, the result is the known technique; this ended 19 of the 50 failed rounds, mostly against the plainest rule on the same signal (a fixed cut, a row count, a template).
* Count the full cost of every extra call a method makes, in server seconds at the real number of busy slots. Say whether a number was clocked or modelled. A time claim passes no test and enters no signal on a modelled time: before any accuracy run, clock the change with its own bookkeeping switched on and its saving switched off, and take that overhead off the bound of step 3. Count the saving against the best flags of the stock engine, not its defaults.
* A composition of several known parts is tested as the full stack against every stack that leaves one part out, on the same requests. A part whose removal costs nothing is dropped, and our element is judged by the stack without it.
* A strong signal that predicts difficulty or thinking length is not a signal that another configuration would fix the question. Every router so far died on this.

## What is measured and holds

Machine: ASUS Ascent GX10 (NVIDIA GB10, arm64, 128 GB unified memory). Reference model Qwen3-8B Q8_0 with thinking, 12 slots.

Every number below was measured on b12444. The first job on the reference b13793 is to measure the base again: the step law, cold prompt reading at `-ub` 512, 768 and 2048 with and without `--kv-unified`, KV quantisation with and without `--kv-unified`, and one accuracy line (terse answers and thinking on one workload) that shows whether answers moved. Write the new rows into `ideas/leads-and-facts.md` with the release named. Until a number is measured again, quote it as "on b12444", and do not build a time claim on it.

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
* Where a decode step goes (timers inside the engine, `engine/trace.patch`): 88-97% of the wall is waiting for the GPU. On the GPU: reading the feed-forward weights 25 ms, attention projections 8, output head 2.9, attention over the KV 0.6 ms at one short slot and 22.8 ms at 12 slots of 3000 tokens. A pure decode step has no waste to remove; the law holds up to 48 slots.
* Cold prompt reading with a micro-batch of 768 tokens instead of the default 512 takes 12% less per question at 12 workers and 9% less at one. Fixed arm for cold reading: no `--kv-unified` with `-ub 768` or 2048; an arm that needs `--kv-unified` uses `-b 2304 -ub 768`. For Q8_0 the reading time is not monotone in the width of the pass (0.33 ms per token at 512, 0.25 at 768); the cause is not known.
* Fixed arms found in rounds 61-120, both known techniques: a one-row template that the gateway fills, for long mechanical output (0.940 of the cells at 78 written tokens against 0.778 at 1852 written out); a one-token verdict with its cut moved to log-odds -14.8, for grading and equivalence questions (86.6% against 77.4% at cut 0).
* GPU power while decoding is constant (35-43 W), so energy follows time.

The full table of measured facts with their strength, and the leads that were proposed but never tested, are in `ideas/leads-and-facts.md`. A lead from that file still has to pass the prior-art check.

Earlier analysis scripts and the full agent reports were removed from the working tree. They are in the git history of branch `research` under `scratch/explore/`. The scripts of rounds 1-26 of this loop are in `scratch/loop2/`, on this machine only.

## Talking to the user

Answer in Polish, very short, in plain words, with one concrete example where it helps. Report results faithfully, including failures and corrections of earlier statements.

# Compact instructions

When this conversation is summarised, the summary keeps the following, word for word where it is a number, a name or an id:

* what is running now: every tmux session with its script, log and output file, its waiter and the time limit of the waiter, and what the result decides;
* every open round and every open investigation: its number or name, the criteria and the predicted numbers that were written before the run, its arms, and every result that is not yet in `changelog.md` or `ideas/leads-and-facts.md`;
* every subagent that is running or may be continued: its type, what it was asked, and its agent id for `SendMessage` (an investigator is continued with the numbers, not started again);
* the time limit of the session and the engine that is up (the image tag);
* decisions of the owner and messages from other sessions that are not yet in a file.

Leave out tool output that is already in a file and name the file instead. After a summary, run Step 0 again.
