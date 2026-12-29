# Review after round 100 (window 61-100, baseline 1-26)

**First.** No lens has a FREE verdict (0 of 59 closed rounds since 60; 0 of 112 in all) and no closed test lies above zero (0 of 9 intervals). Open round 117 beats its rival and its control, but its time saving is modelled, not clocked. Rewording instructions will not help; if that clock fails, the search space must change again, which is the owner's decision.

## 1. Numbers

"61-120" and the lens rows cover every closed row after round 60 (101-116 and 118-120 are used; 120 closed during this review; 117 is open).

| | rounds | TAKEN | NARROW | FREE | on GPU | smoke passed | full passed | GPU min |
|---|---|---|---|---|---|---|---|---|
| baseline 1-26 | 26 | 9 | 14 | 0 | 11 | 1 | 0 | 1092 |
| 61-100 | 40 | 19 | 21 | 0 | 6 | 0 | 0 | 110 |
| 61-120 | 59 | 26 | 33 | 0 | 11 | 0 | 0 | 152 |
| anomaly | 13 | 4 | 9 | 0 | 2 | 0 | 0 | 30 |
| workload | 11 | 4 | 7 | 0 | 2 | 0 | 0 | 19 |
| problem | 10 | 4 | 6 | 0 | 2 | 0 | 0 | 9 |
| engine | 9 | 7 | 2 | 0 | 1 | 0 | 0 | 5 |
| inversion | 6 | 2 | 4 | 0 | 1 | 0 | 0 | 15 |
| analogy | 5 | 3 | 2 | 0 | 2 | 0 | 0 | 69 |
| interaction | 3 | 2 | 1 | 0 | 0 | 0 | 0 | 0 |
| result | 2 | 0 | 2 | 0 | 1 | 0 | 0 | 5 |

Endings 61-120: published 23, incremental 12, control 10, engine 4, worse 4, small 3, headroom 3; baseline: published 9, control 6, noise 5, other 6. GPU minutes per tested idea: 99, now 14, all on `control` (87) and `worse` (65) endings. Best `lo` -4.4 (round 84). Follow-ups: 2 (116 after 88, 120 after 119), both `control`, neither further than its parent. Measurements: 8, giving 3 of the 15 anomaly rows and two flags (-17%, -12%). Problems: 144 collected, 47 kept, 10 used.

Signals: FREE 0; closed tests above zero 0; best lead 117 (open): +10.4 [+1.5, +19.1] over its rival, -2.6 [-7.8, +2.6] against full reading.

## 2. Findings

1. The new sources moved no verdict: TAKEN 26 of 59 against 26 of 53; anomaly, problem and engine together 0 FREE of 32 and 0 of 11 tests passed, the other lenses 0 of 27 and 0 of 8.
2. NARROW never holds: 19 of 33 were tested and 10 lost to the control, mostly the plainest rule on the same signal.
3. Agent runs, not the GPU (2.6 minutes per round), are the waste: 41 of 59 rounds ended in the literature, and 3 of the last 8 ideators returned nothing.
4. Round 117 passed its accuracy criterion on the point estimate (-2.6, limit 3, interval to -7.8, 192 questions): equal accuracy is easier to pass in a smaller test (1 row).

Review 60: both parts were applied; the verdict mix did not change.

## 3. Part A, ideation (`.claude/agents/ideator.md` only)

Lenses: no change (under 15 checked ideas each in the window; `workload` stays, `interaction`, 3 checked, is not added). Ideas per lens: "two if it does not say" instead of "four or five" (about 29 runs gave 58 rounds). Replace the block, up to the line before `## What to return`, with:

```
## Patterns that killed earlier ideas

From rounds 1-120; the reviewer replaces this block. An idea that walks into one of these must say in its mechanism why it escapes.

* None of 112 checked ideas was free; 11 of the last 26 taken ones had a twin over a year old; 7 of 9 engine ideas were taken.
* If the known pipeline works without `Ours`, the idea is narrow and fails (19 tested since round 61, none held). The control won 10, mostly the plainest rule on the same signal (a fixed cut, a row count, a template): name it as `Rival`.
* Round 117, the one test that beat rival and control (not clocked yet), stands on an engine timer and collapses without our element (0.474 against 0.854).
* Count time against the best flags: `-ub 768` already cuts cold reading by 12-17%.
* Cheap stand-ins for thinking fail: without it the model does not filter a list (0.70 against 0.87); a one-token judge rejects 20% of the model's own answers.
* A signal that a question is hard does not say another configuration would fix it; thinking adds 2-4 points over terse answers; 9 of 11 measured gaps to the rival were negative.
```

## 4. Part B, rules (waits for the owner)

`CLAUDE.md`:

1. Old: `scored +0.1 [-4.3, +3.8] in the full run.` New: the same, then ` A claim of equal accuracy names its largest allowed loss before the numbers (3 points unless said otherwise) and holds only when the whole 95% interval of the difference lies above minus that loss; otherwise it is "not decided" and the test is enlarged before a pass is written.` Number: finding 4.
2. Old: `A lens with no FREE and no defensible NARROW verdict after about 15 checked ideas is replaced by a new lens; say which in the status block.` New: `A lens with no FREE verdict and no test whose interval lies above zero after about 15 checked ideas, counted in rounds.csv over all its rounds, is replaced: write the new lens into .claude/agents/ideator.md in place of the old one and do not start the old one again; say which in the status block.` Number: `workload` was replaced at 17 checked ideas (the status says 21) by `interaction`, defined only in the log, then started again for round 119; `anomaly` has the same record (16 checked, none above zero), so the owner must say whether the three fixed lenses are exempt.

`.claude/agents/prior-art.md`: none; the log shows no NARROW verdict (0 of 33) later found published.

## 5. Direction

Change the search space unless round 117 passes its clock; finish that round before any new batch, because 59 closed rounds in the widened space left every signal where it was.

Files: `/home/mikolajsemeniuk/Projects/inferenceoptimizationbench/rounds.csv`, `/home/mikolajsemeniuk/Projects/inferenceoptimizationbench/.claude/agents/ideator.md`, `/home/mikolajsemeniuk/Projects/inferenceoptimizationbench/CLAUDE.md`.
