# Review after round 60 (window 27-60, baseline 1-26)

**First.** No lens has a FREE verdict (0 of 53 checks) and no smoke test lies clearly above zero. Rewording instructions will not help; the search space has to change, and that is the owner's decision.

**Note.** During this review (20:54-20:57) `CLAUDE.md`, `goal.md` and the agent files changed on disk (engine patches, `problem` lens, `scout`, follow-ups, limit 120; marked owner's decision, author not verified). The texts below fit the current files; all 60 rounds predate the change.

## 1. Numbers

| | rounds | TAKEN | NARROW | FREE | on GPU | smoke passed | full passed | GPU min |
|---|---|---|---|---|---|---|---|---|
| baseline | 26 | 9 | 14 | 0 | 11 | 1 | 0 | 1092 |
| window | 34 | 17 | 13 | 0 | 6 | 0 | 0 | 177 |
| main 27-39 | 13 | 10 | 3 | 0 | 2 | 0 | 0 | 81 |
| workload | 7 | 2 | 5 | 0 | 2 | 0 | 0 | 24 |
| analogy | 5 | 0 | 3 | 0 | 1 | 0 | 0 | 3 |
| anomaly | 3 | 2 | 1 | 0 | 0 | 0 | 0 | 0 |
| inversion | 3 | 1 | 0 | 0 | 0 | 0 | 0 | 0 |
| engine | 2 | 2 | 0 | 0 | 0 | 0 | 0 | 0 |
| result | 1 | 0 | 1 | 0 | 1 | 0 | 0 | 69 |

Endings, baseline: published 9, control 6, noise 5, headroom 2, worse 2, small 1, cost 1. Window: published 17, worse 6, headroom 4, control 3, incremental 3, small 1. GPU minutes per tested idea: 99, then 30; share on `control`, `headroom`, `worse`: 76%, then 95%. Signals: FREE 0; smoke tests clearly above zero 0 (round 8 passed at +4.1 [+0.2, +7.5], full run +0.1 [-4.3, +3.8]); `lo` above zero in 1 of 20 intervals (round 5, offline: +1.1 [+0.2, +1.9]); best window `lo` -2.6.

## 2. Findings

1. FREE is out of reach (0 of 53) but does not stop ideas: 24 NARROW ideas were tested, none held (control 8, worse 7, noise 5, other 4).
2. Ideators were published as often as the main session (7 of 16 checks against 9 of 23) but failed cheaply: 9 of 14 window failures ended offline; GPU minutes per round fell from 42 to 5.
3. Predictions of +8 to +15 points met 8 measured gains of at most +0.4; 9 of 14 window failures trusted a cheap stand-in for reading or thinking.
4. AR-LSAT (4 rounds, 93 GPU minutes): the top arm read 71.6%, 80.9%, then 90.4%; round 58 was judged on an incomplete line (+6.3 [+1.1, +12.2] became -1.8 [-8.8, +8.7]); the large gap gave no signal.

## 3. Part A

`/home/mikolajsemeniuk/Projects/inferenceoptimizationbench/.claude/agents/ideator.md`. Lenses and ideas per lens: no change; under 15 checks in every lens (workload 7, analogy 3, anomaly 3, engine 2, inversion 1, problem 0). Replace the block, from its heading to the line before `## What to return`, with:

```
## Patterns that killed earlier ideas

From rounds 1-60; the reviewer replaces this block. An idea that walks into one of these must say in its mechanism why it escapes.

* A signal that a question is hard does not say another configuration would fix it: every router, gate and cascade lost to the fixed configurations; a perfect gate is worth 2.6-4.4 points.
* 26 of 53 checked ideas were published, 7 of the last 17 over a year earlier (ReadAgent, DoubleDipper, jump-forward decoding). Drop an idea when you can name its published twin, or when only "clocked on this server" is ours (6 of the last 30 checks).
* The known technique in place of our element did as well in 9 of 31 failures. Predict the gap to the `Rival`: predictions of +8 to +15 points measured +0.4 at most.
* A cheap stand-in for reading or thinking is less accurate than it looks (9 of the last 14 failures): one-token verdicts accept 44% of wrong arrangements, chains written before reading score F1 0.227, half of the no-thinking translations into code fail.
* Shortening or rearranging what the model reads loses more than it saves: the answer is in 66-74% of contexts at 1200-1500 tokens, 81% at 3000, whatever the layout.
* A draft shown to the model anchors it; the model stops reading too early; an extra call by a smaller model costs what it saves.
* Thinking adds 2-4 points over terse answers on QuALITY, LongBench and short tasks. On AR-LSAT it adds 60, but thinking capped at 8192 and stopped at its first stated answer (88.7% at 26 s) ties the published rule-program pipeline (85.2% at 23 s).
```

## 4. Part B

`/home/mikolajsemeniuk/Projects/inferenceoptimizationbench/CLAUDE.md`, Rules of evidence. Old: `Per-question routers, ladders and cascades beat a two-point frontier and lose to the complete one.` New: the old sentence, then ` The line is complete when every fixed arm has finished on the questions of the test and the dearest arm is not cut short by its token limit; before that no gain over the line is computed, written or used for a verdict.` Number: finding 4 (35 of 116 top-arm runs cut; 108 of 115 done at the verdict).

`.claude/agents/prior-art.md`: none; 0 of 27 NARROW verdicts were later found published.

## 5. Direction

Change the search space: 53 checks gave no FREE verdict, 20 intervals one above zero (+1.1). The change now on disk is of that kind; rounds 1-60 cannot judge it (engine lens: 2 checks, both published; 1 follow-up).
