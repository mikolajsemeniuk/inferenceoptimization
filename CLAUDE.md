# Inference optimization benchmark: a selection method built on the sweet spot

## Goal

Turn the sweet spot of this project into ONE method that can be published in a journal or conference worth 140 points on the Polish ministerial list. The paper is the benchmark of `pkg/`, the sweet spot, and a method built on it.

The sweet spot is a measured rule about selection (`ideas/reread-tax.md`). A question about a document longer than about 3000 tokens does not need the document: it needs the roughly 3000 tokens of it that are most relevant to the question. In the measurement the document was cut into passages of about 100 words, bge-m3 scored every passage against the question, and the best ones were kept up to 3000 tokens. The thinking model kept the accuracy of the full document, and the wall time at 12 busy slots fell about 2.5x, because every generated token re-reads the prompt of every busy slot. A prompt shorter than the budget is given whole. As a rule it is a benchmark result with no method behind it.

The method is a better way to do what the rule does: to choose, for one question, the part of a long document that the model reads. It starts from the plain rule (passages ranked by bge-m3, chosen once before the answer, 3000 tokens for every question) and beats it on at least one axis without losing on the others:

* the same accuracy from fewer selected tokens, or in less server time;
* higher accuracy from the same number of tokens;
* the accuracy of the full document on a kind of document where the plain rule loses it.

It also has to beat the methods implemented in `pkg/` that do the same job.

Owner's decisions, 2026-12-29. In the morning: the open search for any new method is closed; 129 rounds and about 320 ideas found none, and the work stays with the sweet spot. In the evening: the work stays ON the rule, not around it (next section). Inside the three conditions of that section everything may be tried: compositions of three or four known techniques, patches to the engine (llama.cpp), odd ideas that no measured number forbids. Training and fine-tuning stay excluded.

The method is a composition of existing techniques plus an element of our own; our element may be what lets the gains of the known parts add up. A recipe that holds known parts only is a configuration: it improves the benchmark, and it becomes a method through one element that the prior-art check does not find in print in this form. The element of ours concerns the selection.

A win of 1-2% does not count: a reviewer will call it noise. A result counts when its 95% interval excludes zero on questions that were not used for tuning and the size is worth reporting. As a guide: at least 3 accuracy points at equal server cost, or at least 10-15% of time or cost at accuracy within the noise band.

These sizes are a guide, not a gate (owner's decision, 2026-12-26). A candidate below them may still be tested and kept as a lead when its effect is above the noise (95% interval excludes zero on questions not used for tuning) and you judge that the method is interesting and defensible in review. Say plainly that it is below the guide and why it is still worth it. The noise rule itself is not relaxed, and criteria are still written before the numbers.

Measurements, decision rules and negative results already exist (`changelog.md`, `paper/`). They are not the goal. The goal is a method.

## Built on the sweet spot: three conditions

Rounds 130-143 ended in a recipe that goes around the rule. The model reads the beginning of every article of the document (900 tokens, chosen without the question), answers in a few short steps, and stops when its answer stands in what it read. On 750 sealed questions it matched the rule at a fifth of the time (F1 0.674 at 0.61 s per question against 0.663 at 3.20 s). The owner rejected it as the method:

* every part of it is published, and the one element of ours (the stop is safe only when the first view omits no article) is worth about 1 point;
* nothing in it selects by relevance;
* it works because of the dataset: in questions written from Wikipedia the answer stands near the beginning of its article. With the same number of tokens the beginnings of all articles do as well as the bge-m3 passages there (at 3000 tokens +1.7 points [-2.4, +5.6] and +3.6 [-0.7, +7.8] on two sets of new questions), so these questions do not measure selection.

A candidate is built on the sweet spot when all three conditions hold. An idea that fails one is not picked; a result that fails one is not a signal, whatever it scores.

1. **Selection by relevance is the core.** What the model reads is chosen from this document for this question. The candidate changes how the choice is made (the signal of relevance, the unit that is chosen, the amount, the number of steps, who chooses, where in the gateway or the engine it happens) or what the server does with the chosen part. A view built without the question (the beginning of every part, fixed positions, a summary written in advance) may be one part of a recipe. It is never the core and never the element of ours.
2. **The gain disappears when the selection is blinded.** Every test has two blind arms: the candidate's own pipeline with its selector replaced by a view of the same number of tokens that ignores the question. `lead` takes the beginning of every part of the document in equal shares; `random` takes passages drawn at random. The candidate must beat both with the interval above zero. A gain that survives blinding comes from something else (the form of the prompt, the answer mode, the dataset): it is recorded as a fixed arm, not as a step towards the method.
3. **The claim stands on workloads where selection matters.** A workload carries the claim only when its documents are at least three times longer than the budget and the plain rule beats both blind arms there by about 5 points or more, with the interval above zero. The map (see Where ideas come from) says which workloads qualify. The multi-hop questions over Wikipedia articles (LongBench and the sets under `datasets/sweetspot/`) do not qualify: they stay as a workload for comparison with the old numbers, and no acceptance and no confirmation is decided on them. The confirmed claim needs two qualifying workloads with different kinds of documents.

The answer mode is not selection. Thinking, terse steps, the question repeated after the text and a decomposition written into the prompt are known techniques and fixed arms. The candidate and the plain rule are always compared under the same answer mode, the best fixed one on that workload.

## Step 0: load the state (at the start of a session and after every context compaction)

Read exactly these, about 40 thousand tokens together:

* `failedcompositions.md` and `occupiedideas.md` in full
* `ideas/sweetspot.md` in full (the brief of this search: the three conditions, the map of workloads, the rule and its numbers, the recipe, the line of fixed arms, the walls earlier attempts hit, observations, levers never tested, the question sets)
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
| `ideas/reread-tax.md`, `ideas/read-once.md` | the first write-ups of the sweet spot and of the notes idea (2026-12-23 to 25); the brief corrects them | the history of the rule |
| `scratch/ss/`, `output/explore/ss/` | the scripts and rows of rounds 130-143 (arms of `live.py`, new multi-hop sets, the sealed run) | an arm or a helper can be reused for the map |
| `ideas/problems.md` | open problems of inference found in public by the `scout` subagents of the old search | not used in this search |
| `engine/` | our changes to llama.cpp (`<name>.patch`) and the source of the release (`engine/src`, this machine only) | an engine change is written, built or read |

## The loop

The map comes before the first round (see Where ideas come from). No ideator is started and no round is opened before the brief holds the map: at least four workloads besides the multi-hop questions, each with its numbers and its class.

One round is one candidate change of the recipe: a new part, another way to do a part, or a composition. The recipe starts again from the plain rule under the best fixed answer mode; the recipe of round 141 is a fixed arm of the multi-hop line. Number the rounds on from the last one (the first is 144) and write one entry per round in `changelog.md` (in Polish, heading `## Runda N: <name>`), so the count survives a restart of the session. Before you start a job or end a turn, the entry must say what is running (tmux session, script, log, output file) and what its result decides, so that a new session can pick the round up.

`ideas/sweetspot.md` is the state of the search. Keep it current in the same turn as the result that changes it: the map (every workload with its numbers and its class), the recipe (its parts, what each adds, published or ours), the line of fixed arms on every workload, the walls, the observations, the levers, the question sets. The ideators read it instead of the log.

1. **Ideas.** Start 3 `ideator` subagents in one message, each with a different lens (`.claude/agents/ideator.md`), three ideas each; `break` is in every batch, because a workload where the plain rule loses to the full document is where a better selection has room. Start one `miner` subagent beside them when the brief holds no observation with `used: no`. They work in a fresh context that holds the brief and the facts. Do not invent the batch in the main session: it has read every failure in full and tends to propose variants of them. A follow-up of an earlier round (step 5) and a round that starts from an explained cause (lens `cause`) may join.
2. **Pick a batch.** Keep 3-5 ideas that are in neither memory file and carry a prediction with a number against the current recipe. Every idea names three things, and one that cannot is not picked: its selector (what chooses the tokens, from which signal, and where the question enters); the qualifying workload it will be tested on, with the gap from the map; and what its two blind arms will score. Do not drop an idea for being odd, and do not drop it because it is probably published: at this step only a failed condition or a wall is a reason. Every idea names the walls of the brief it could hit and why it does not; one that walks into a wall with no answer is not picked. Each one gets a round number, and its entry names its lens, the mechanism in a few lines, the measured fact that makes it plausible, the axis it should win on, and the rival most likely to tie it (a fixed arm or a published technique; it becomes a control arm). Ideas that are not picked are not recorded.
3. **Headroom and offline bound.** A change cannot gain more than the gap between the arm it starts from and the arm it tries to match on that workload. Take the gap from the map in the brief; below about 8 points do not start there. A change that saves time cannot save more than the share of server time spent in the part it touches: take that share from the step law or from timers in an instrumented engine build; below about 20% do not start. If rows already in `output/` can bound the gain, compute the bound first: it needs no GPU. Drop the candidate when the bound is inside the noise.
4. **Smoke test.** Release RAM and GPU, then plan and run the smallest experiment that can kill the idea. Write the success and kill criteria in the changelog before looking at the numbers. The arms are: the candidate; the plain rule and the current recipe under the same answer mode; the two blind arms of the candidate; the full document; the complete line of fixed arms; the rival from step 2. The questions are acceptance questions of a qualifying workload (see Question sets). A method that claims time is clocked first: the change with its own bookkeeping switched on and its saving switched off, the cost of its selector included. That overhead comes off the bound of step 3, and when less than about 20% is left the round ends before any accuracy run (round 117: bound 27%, overhead 12%, and 55 GPU minutes of accuracy runs that the clock would have saved). For an engine change a rough patch is enough for this clock and for the first accuracy test (it may be wrong at the edges); the clean patch is written after both pass.
5. **Smoke test fails.** Add the idea to `failedcompositions.md` with the reason, and name the cause. If the cause lies in the method and a change of the method could remove it (a signal that points the wrong way, a step that costs too much, a prompt the model misreads), open a follow-up round: lens `result`, name `<new name> (after N)`, what was changed and why that removes the cause, new criteria before the numbers, questions that the earlier attempts did not use. One idea gets at most two follow-ups. No follow-up when the cause is the headroom, a control arm that ties or a blind arm that ties. The same holds for an idea that dies in an offline bound. A failure that shows a new wall, or sharpens an old one, goes into the brief.
6. **Smoke test passes: prior-art check.** Start one `prior-art` subagent for the change. In this search the literature comes after the first test: 41 of the 59 rounds before round 130 ended in the literature with no number of ours. The verdict says what the change is, not whether it lives:
   * TAKEN: a published technique that works here. Add it to `occupiedideas.md`. It joins the line of fixed arms, and the recipe when it wins there, with its source named in the recipe table. The round goes on only with what is ours on top of it.
   * NARROW or FREE: a candidate element of ours. A NARROW one also goes to `occupiedideas.md` with a `Left:` note.
   The nearest published technique that the check names becomes an arm of the next test.
7. **Acceptance.** A change joins the recipe when, on questions of a qualifying workload that decided nothing before, the recipe with it beats the recipe without it, its two blind arms and the complete line, by the interval rules below. Then run the same arms on a second qualifying workload with another kind of documents; a change that holds on one kind only stays in the recipe with that limit written beside it. Update the recipe table in the brief. A change that only ties the recipe without it is recorded as failed (`control`); one that only ties a blind arm is recorded as failed (`blind`). When the deciding lower end is under 1 point, enlarge the test on new acceptance questions before any sealed set is used: such a lower end shrank below zero 3 times of 3 (rounds 8, 117, 141).
8. **Confirmation.** When the recipe holds at least one element of ours that concerns the selection, and its total gain over the plain rule reaches the guide of the Goal on two qualifying workloads, release RAM and GPU and run it on the sealed questions of both (this may take hours): the recipe, the plain rule, the full document, the two blind arms, the complete line, and the recipe with each part left out. If the data confirm the claim, the loop is over: report `METHOD CONFIRMED`. If not, cut the recipe back to the parts that held and add the failure to `failedcompositions.md`.

Close every round with one row in `rounds.csv`; the numbers of a status block are counted from this file, not from memory. Columns `round,date,lens,name,verdict,stage,outcome,reason,gpu_min,gain,lo,hi`, no commas inside a field:

* `lens`: wild, break, stack, signal, engine, inversion, `cause` (a round that starts from an explained anomaly) or `result` (a follow-up; its `name` ends with `(after N)`); rows before round 130 also have problem, analogy, anomaly, workload, interaction and main
* `verdict`: TAKEN, NARROW, FREE, or `none` when no check was run; `stage`, the last one reached: offline, smoke, prior-art, accept, full
* `outcome`: failed, occupied (published, and it gives no arm), `arm` (a published technique that joined the line), `accepted` (joined the recipe), confirmed; `reason`: published, engine, incremental, headroom, noise, small, control, `blind` (a blind arm did as well), cost, worse
* `gpu_min`: minutes of the GPU jobs of the round; `gain,lo,hi`: points above the best rival in the deciding comparison with its 95% interval, empty when there is none

A round that still waits for a test has no row yet. A lens with no accepted change and no test whose interval lies above zero after about 15 tested ideas, counted in `rounds.csv` from round 144, is replaced: write the new lens into `.claude/agents/ideator.md` in place of the old one and do not start the old one again; say which in the status block. No lens is exempt.

The GPU is the only serial resource: clocked runs need the server to themselves, one job at a time. Everything else runs beside it. While a job runs, do not idle and do not poll: start a background waiter (see Running things), then plan the next batch, compute its offline bounds and write the next smoke test, so that a candidate is ready when the GPU is free.

A fact that later rounds must respect (a new baseline arm, a corrected number, a server flag) goes into `ideas/leads-and-facts.md` in the same turn: Step 0 reads that file, not the log.

## Question sets

Every workload of the search has three kinds of questions; the brief lists the files.

* Tuning questions may be read and used freely. The questions of the map are tuning data. So is every multi-hop set used until 2026-12-29: the 600 LongBench questions of the old search (`output/explore/reread`, `output/explore/held`) and, under `datasets/sweetspot/`, `a1`, `a2`, `b/a1`, `b/a2` and `sealed.jsonl`, which was run and read on that day.
* Acceptance questions decide one smoke test or one acceptance. After that they are tuning data: a later decision needs new ones.
* Sealed questions, at least 600 for every workload of the claim, are drawn once, before the first round on that workload, and no arm runs on them before the confirmation.

New questions come from the source datasets under `datasets/`, or from the public source of a dataset when the sample on the machine is too small (a LongBench task has 150-200 questions); write down how the documents were assembled.

Before the first run on a new workload, look for a shortcut. Read 20 of its questions with their documents and gold answers. Then compute offline how often the answer string stands in the `lead` and `random` views of 1000 and 3000 tokens and in the bge-m3 passages of the same size. A dataset whose answers sit in a fixed place is solved without selection, and the map must show that before a round is spent there. In the multi-hop sets the answer first appears at character 115 of its article (median), and nobody looked for 129 rounds.

A script that will run on sealed questions is first run with the same command line on 10 tuning questions; print the number of questions per arm and the image of the server and compare both with the plan. Until every arm of a sealed run has ended, read row counts, never scores: on 2026-12-29 a script cut the sealed set to 300 questions, and the results of those 300 were read in the middle of the confirmation.

## Where ideas come from: the map, observations, investigations

In rounds 1-129 every idea was invented first and checked afterwards, and none held. In rounds 130-143 the ideas came from a brief that knew one dataset, and they ended on a shortcut of that dataset. About 130 ideas around the sweet spot are on record now; why each died is in the brief (sections 5 and 9). Ideas of this search start from three things that are written into `ideas/sweetspot.md`.

**The map.** It says on which kinds of documents the rule holds, where it loses, and where selection matters at all. The rule was measured on one kind of work (multi-hop questions over Wikipedia articles, documents of 6-17 thousand tokens). The map was asked for before round 130 and was put off for the whole session. It is the first job now, and the loop does not start without it.

For every workload measure accuracy on the reference b13793 (the documents may sit in the prefix cache; these passes are not a clock):

* first pass, 150 questions, terse steps with the question before and after the text: the full document; the plain rule at 3000, 2000 and 1000 tokens; BM25 passages at 3000 tokens; `lead` and `random` at 3000 and 1000 tokens;
* second pass, 300 questions, only where the first pass gives class A or B: thinking on the full document, on the plain rule at 3000 tokens and on `lead` at 3000 tokens;
* then the clock at 12 workers for the full document and the plain rule, under both answer modes.

Workloads that are on the machine or one download away: stories (LongBench NarrativeQA, median 17 thousand words), meeting transcripts (QMSum, 10 thousand words), conversations over many sessions (LoCoMo), contracts (CUAD), logs (Loghub), government reports (GovReport, a summary task: use it only with questions that have a short answer), and the multi-hop documents of about 36 thousand tokens (`datasets/sweetspot/long30`). A document shorter than three budgets is left out; that removes most of Qasper (median 3400 words), MultiFieldQA (5000 words) and QuALITY (about 6 thousand tokens), which may be mapped for their long documents only. A document longer than one slot holds is run with fewer slots; say so in its row. Plan the first pass so that four workloads end within about three hours of GPU time.

Every workload gets a row in the brief with these numbers and one class:

* **A, the rule holds:** the plain rule beats both blind arms by 5 points or more and loses less than 5 points to the full document. A method can win here on tokens and time: the same accuracy from less.
* **B, the rule is not enough:** the plain rule beats both blind arms by 5 points or more and loses 5 points or more to the full document. A method can win here on accuracy at the cost of the rule. Look here first: a better selection has room.
* **C, selection does not matter:** a blind arm comes within 5 points of the plain rule. Nothing is claimed here. The multi-hop questions over Wikipedia are in this class.

Workloads of class A and B are the qualifying workloads. If the map finds none, that is the finding. Write it in a status block: the sweet spot then says that a small part of the document is enough, not that the relevant part is. Then go on with the two workloads where the plain rule beats the blind arms by the most.

Later, whenever the GPU is free and no candidate waits, extend the map: another kind of document, documents of 30-100 thousand tokens, a chat whose history grows, the rule under the published draft head and without it.

Before each run write in the changelog, under `## Pomiar: <name>`, the number you expect and where it comes from (the step law, a row of the facts file, a published result). The result is a row in section 1 of `ideas/leads-and-facts.md` and in the map of the brief. A number that departs from the expectation beyond the noise, and shows again when the run is repeated, is an anomaly: it gets a row in section `## 4. Anomalies` of the facts file with `explained: no`. A measurement is not a round and has no row in `rounds.csv`.

**Observations.** The `miner` subagent reads the stored rows of two arms side by side and returns what separates the questions one arm wins from those it loses, each pattern checked on a second set of questions. An observation is a row in the brief (section Observations) with its numbers on both sets and `used: no`; mark it `used: round N` when a round starts from it. An observation is not a method, and one seen on a single kind of documents opens no round until an offline count on a second kind repeats it (6 of the 12 rounds from 130 stood on one observation about Wikipedia articles). The first pairs for the miner come from the map: the plain rule against the full document on a workload of class B (what is missing from the selected text in the questions the rule loses), and the plain rule against a blind arm (what the selection finds that position does not). Give it new rows whenever a measurement or a test produced a pair of arms nobody compared question by question.

**Investigations.** An investigation takes ONE anomaly row with `explained: no` and ends when its cause is known. Investigate an anomaly when it concerns the reading or the re-reading of context; the others wait.

* An anomaly of time that was measured on b12444 is repeated on the reference before its investigation starts. The first one investigated (reading time that is not monotone in the width of the pass) was fixed upstream on 2026-12-08 for this very machine (llama.cpp PR 32921); that is why the reference moved.
* Take the anomalies of time and bytes first (the reading of a prompt, the decode step, the layout of the cache): their cause is in code that can be read, timed and patched. An anomaly of model behaviour has its cause in the weights, which stay as downloaded; investigate one only when it explains a gap of about 8 points or more.
* Start one `investigator` subagent with the row. It reads the raw rows and the source and returns two or three hypotheses, each with the number it predicts, and the cheapest measurement that tells them apart. Write them in the changelog under `## Dochodzenie: <name>` before the run. Run the measurement and send the numbers back to the same subagent (`SendMessage`); it names the cause or asks for the next measurement.
* It ends in one of two ways, written into the row of the anomaly: `explained: yes (<cause>)` with what the cause costs (a share of server time, or points), or, after three measurements that did not separate the hypotheses, `explained: no (tried: ...)`. Then take the next anomaly.
* A cause that costs about 20% of server time or 8 points on some traffic opens a round with the lens `cause`: the method is the change that removes the cause or uses it, as the investigator named it. The round has to meet the three conditions and passes the prior-art check like any other. Before that, build the newest upstream release and repeat the measurement: a cause that is gone there is a fact, not a round.
* An investigation is not a round and has no row in `rounds.csv`; the status block counts them.

**Stacks.** Single known techniques do not multiply by themselves: weight quantisation gives +39% on a short prompt and +14% on a full document. Before the first test of a `stack` idea, clock its known parts on one workload: each alone, all together, and all but one. Where the parts together give less than the product of their single gains they collide; that is an anomaly row, and the element that removes the collision is ours. The full stack of known parts also joins the line of fixed configurations.

**Open problems.** `scout` subagents are not started in this search: `ideas/problems.md` holds about 35 unused lines, and the direction is given.

## When to stop

The session runs unattended under `/goal` (the text is in `goal.md`). After every turn an evaluator that sees only the conversation decides whether the work goes on, so write these phrases literally, and only when they are true:

* `METHOD CONFIRMED` - the recipe, with at least one element of ours that concerns the selection, beats the plain rule, its two blind arms and the complete line on the sealed questions of two qualifying workloads; give the 95% interval for each workload, the rows of the blind arms, and the table with each part left out.
* `STOP: time limit` - the time limit named in the goal has passed (print `date -u` in the same message), no job of ours is running, and the closing status block is written.
* `BLOCKED: <reason>` - only the owner can decide: a process that is not ours holding the GPU or the memory, a password.

Nothing else ends the work: not the end of a round, not a running job, not a pending subagent. The limit is time, not a count of rounds: a follow-up or one more measurement of an investigation is never refused for lack of a number. Near the limit start no job that cannot end before it; when it passes while a job runs, wait for the job and close its round first.

After every 10 closed rounds or three hours of work, whichever comes first, and at the time limit:

* append a `# Status po N rundach (<UTC time>)` block to `changelog.md`: rounds done, how many occupied, how many failed, the funnel per lens from `rounds.csv` (picked, TAKEN, NARROW, FREE, tested, passed, GPU minutes), the map (the workloads measured, the class of each, where the rule leaves room), the recipe as it stands (parts, published or ours, total gain over the plain rule on each qualifying workload), the observations found and used, the investigations, the follow-up rounds and how far they got, and four signals: the changes accepted into the recipe; the tests on a qualifying workload whose interval lies clearly above zero in the comparison that the change claims, with both blind arms beaten (time for a time claim, against the best fixed arm with the best flags; an accuracy gain over a rival does not count for a time claim); the elements of ours (a FREE verdict, or a NARROW one with an element that would stand in review); the best lead with its interval;
* commit and push the state (see Repository rules), so that the work survives a failure of the machine;
* send the status lines with the `PushNotification` tool if it is available, and go on without waiting for an answer.

The status heading is also the point from which Step 0 reads the log.

At the time limit, when at least 20 rounds or three investigations were closed since the last review, start the `retro` subagent: it reviews the process from `rounds.csv`. Save its report unchanged as `ideas/review-<N>.md` (N is the last round) and name it in the status block. Apply only its part A, which touches `.claude/agents/ideator.md` (lenses, number of ideas, the block of patterns). Its part B waits for the owner; say in the status notification that proposals are waiting. Do not edit `CLAUDE.md`, `.claude/agents/prior-art.md`, `.claude/agents/investigator.md`, `.claude/agents/miner.md` or `.claude/agents/retro.md` yourself: they are the rules the loop is judged by.

At the time limit the last message gives the four signals and a recommendation. If all four are empty (nothing accepted, no test clearly above zero, no element of ours, the best lead still at about 1 point), say so plainly and recommend what the data point to: the paper as benchmark and sweet spot without a method, the sweet spot stated again as the map shows it, or the one constraint whose change would open room (the workload, the model, training). A recipe of published parts that beats the rule is worth reporting even without an element of ours: say what it gains and that it is a configuration.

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
* `make` takes `ENGINE` and `LLAMA` from its command line only and ignores them in the environment. A direct `docker compose` call still reads `ENGINE_TAG` and `LLAMA` from the environment: set both in the call, and let every test write the image of the running server into its rows. On 2026-12-29 a stale `LLAMA=b12444` in the environment of the tmux server sent an hour of tests to the old engine.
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

Five rounds of search and 143 rounds of the loop tried about 335 ideas and found no method. Until round 60 all of them sat at the gateway of a stock engine; of the rounds after it one tested a change of the engine (round 117). These rules come from how the ideas died; none of them is relaxed in the search on the sweet spot.

* Literature before GPU. Ideas derived from first principles kept turning out to be published weeks earlier, or merged into the engine days earlier. The rules of the check are in `.claude/agents/prior-art.md`.
* Headroom before rounds. On QuALITY terse answers score 0.766 and separate thinking 0.806: a gap of 4 points, so no method between them could reach the 3-point guide, and six tests (rounds 12-20) were spent there. The floor of about 8 points is a judgement, not a measurement.
* The numbers of the sweet spot (2.5x, equal F1 at 3000 tokens) were measured on b12444 with `--kv-unified`; an estimated 17-27% of the full-document time there is the mixed-batch tax of that layout. No gain over the rule is claimed before the rule is measured again on the reference.
* A NARROW verdict is a warning, not a licence. Of 113 prior-art verdicts in rounds 1-120, 52 were taken, 61 narrow and none free; no narrow idea held up when it was tested (`rounds.csv`).
* A follow-up round never weakens a criterion and never reuses the questions of the attempts before it: they have become tuning data.
* An engine change is compared with the unpatched release built the same way (`ENGINE=stock`), on the same flags and the same requests, in alternating order. Before a patch is judged, that build must reproduce the step law measured on the reference. Say whether the output is identical token for token to the stock engine (greedy, at least 50 prompts); when it is not, the change is also an accuracy claim and needs the accuracy test.
* The rival of an engine change is the newest upstream release built without changes: more than once what this project found was already fixed or merged there (the `--kv-unified` regression, fixed upstream on 2026-12-01; the order of work in the multiply kernel, fixed on 2026-12-08). Upstream releases several times a day, so the reference b13793 is not the newest for long. Build and clock the newest before the full run.
* With 300 questions, differences under about 3 accuracy points are noise. The same greedy configuration run twice changes 1-2% of answers on GSM8K and 5-10% on MATH-500 and MMLU-Pro.
* Choose every threshold and configuration on one half of the questions and score it on the other half. Keep fresh questions for the final confirmation. Give paired bootstrap 95% intervals.
* A smoke-test gain whose interval only just clears zero shrinks on fresh questions: round 8 passed at +4.1 [+0.2, +7.5] and scored +0.1 [-4.3, +3.8] in the full run. A claim of equal accuracy names its largest allowed loss before the numbers (3 points unless said otherwise) and holds only when the whole 95% interval of the difference lies above minus that loss; otherwise it is "not decided" and the test is enlarged before a pass is written (round 117: -2.6 [-7.8, +2.6] on 192 questions passed on the point estimate and became -7.5 [-12.7, -2.6] on fresh ones).
* An oracle over several noisy runs overstates the headroom: the best of two equal arms already gains about 6 points.
* Compare a policy with the complete frontier of fixed configurations (weight precision, thinking cap, context budget, terse reasoning without thinking), at equal server cost and at several load levels. Per-question routers, ladders and cascades beat a two-point frontier and lose to the complete one. The line is complete when every fixed arm has finished on the questions of the test and the most expensive arm is not cut short by its token limit; before that no gain over the line is computed, written or used for a verdict (round 58: +6.3 points over an unfinished line became -1.8 over the complete one).
* Every test of a selection has the two blind arms: the same pipeline with the selector replaced by `lead` and by `random` of the same number of tokens. On the multi-hop questions the beginnings of all articles at 3000 tokens scored 0.644 against 0.627 for the bge-m3 passages (`a1`, terse steps), and for 129 rounds nobody had run that arm. A workload where a blind arm comes within 5 points of the plain rule decides nothing.
* A criterion written before the run is not reworded after it, and a confirmation whose criteria were written as a set fails as a set (round 141: four of five criteria passed on the sealed questions; the stop rule beat a random stop by +1.1 [-0.1, +2.3] where the interval had to lie above zero).
* Every test has a control arm that removes only our element: the same pipeline with the known technique in its place. When the control does as well, the result is the known technique; this ended 19 of the 50 failed rounds, mostly against the plainest rule on the same signal (a fixed cut, a row count, a template).
* Count the full cost of every extra call a method makes, in server seconds at the real number of busy slots. Say whether a number was clocked or modelled. A time claim passes no test and enters no signal on a modelled time: before any accuracy run, clock the change with its own bookkeeping switched on and its saving switched off, and take that overhead off the bound of step 3. Count the saving against the best flags of the stock engine, not its defaults.
* A composition of several known parts is tested as the full stack against every stack that leaves one part out, on the same requests. A part whose removal costs nothing is dropped, and our element is judged by the stack without it.
* A strong signal that predicts difficulty or thinking length is not a signal that another configuration would fix the question. Every router so far died on this.

## What is measured and holds

Machine: ASUS Ascent GX10 (NVIDIA GB10, arm64, 128 GB unified memory). Reference model Qwen3-8B Q8_0 with thinking, 12 slots.

Unless a line names b13793, a number below was measured on b12444: quote it as "on b12444" and do not build a time claim on it. The base on the reference b13793 was measured on 2026-12-29 (step law `36.1 + 0.34*k + 0.629*k*C`, cold reading, KV quantisation; rows in `ideas/leads-and-facts.md`). The gains of `-ub 768` are gone there.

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

Measured on b13793 with the published draft head on 2026-12-29, on new multi-hop questions over Wikipedia (class C of the map: selection does not matter there). Server seconds per question at 12 workers; 750 questions that were sealed until that day:

* Thinking on 3000 bge-m3 tokens (the plain rule): 0.663 at 3.20 s. Terse steps with a decomposition of the question written before and after the same tokens (`form-3000`, a published technique): 0.657 at 1.26 s, difference -0.6 [-3.0, +1.7]. Thinking is not needed on these questions.
* The beginning of every article in 1600 tokens with the same decomposition and one terse answer (`fcard-1600`): 0.677 at 0.75 s. The recipe of round 141 (900 tokens of beginnings, a stop when the answer string stands in them, otherwise 700 more tokens by BM25): 0.674 at 0.61 s.
* A stop on "the answer string stands in the text that was read" is safe after a view that omits no article (+0.1 [-1.5, +1.7] against always reading on) and loses after bge-m3 passages (-4.3 [-6.2, -2.5]): the string stands in the selected text also when the article with the second hop is missing. This is the one element of ours from rounds 130-143, and a wall for every stop rule on a selected view.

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
