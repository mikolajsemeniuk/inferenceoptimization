# Review after round 143 (window 130-143, baseline 1-129)

## 1. Numbers

| | rounds | TAKEN/NARROW/FREE | on GPU | past first test | accepted | GPU min |
|---|---|---|---|---|---|---|
| 1-129 | 128 | 56/65/0 | 34 | 2 | 0 | 1583 |
| 130-143 | 12 | 1/4/0 | 10 | 7 | 1 | 285 |
| wild | 5 | 0/1/0 | 4 | 2 | 0, 1 arm | 90 |
| signal | 3 | 0/1/0 | 2 | 2 | 1 | 64 |
| stack | 2 | 0/1/0 | 2 | 1 | 0 | 100 |
| inversion | 1 | 0/1/0 | 1 | 1 | 0 | 20 |
| result | 1 | 1/0/0 | 1 | 1 | 0, 1 arm | 11 |

`break` and `engine`: no round; 136 and 140 never ran. Endings: control 8, noise 2, arm 1, accepted 1 (baseline: published 53, control 20, incremental 16, worse 12, headroom 10). GPU minutes per idea on the GPU: 29 (baseline 47); 82% went to `control` endings (75%). `lo` above zero: 1 of 12 (1 of 30), best +0.2 in both. The confirmation (about 3 h) has no row. Follow-ups: 1, became an arm (baseline 3, all control). Stack: 2, both control; neither entry shows parts clocked first.

Investigations: none since round 130 (4 in 121-129, endings not recounted); one `cause` round ever, TAKEN. Measurements: 2 run, 1 anomaly, unexplained; the map of other workloads never ran (no `map2.jsonl`): 1 workload mapped. Rounds from a problem: 0.

Signals: accepted 1 (141; confirmation passed 4 of 5 criteria); above zero: clocked time 0.19x of the rule at F1 +1.1 [-1.6, +3.9], interaction +4.4 [+2.1, +6.8]; ours: 1 NARROW; best lead: the recipe as a configuration, 19% faster than `fcard-1600` of known parts at equal F1 (-0.3 [-2.4, +1.8]).

## 2. Findings

1. Test-first works as a filter: 12 of 12 rounds ended on a number of ours (46 of 128 before), with 5 literature checks instead of 121.
2. The control wall did not move: 8 of 12 endings; all 6 refinements of a working part (134, 137, 138, 139, 142, 143) had `lo` at or below zero. All 11 failures sit on walls 2, 4, 6, 7, which the entries cite: the brief is read, the escapes are wrong.
3. A lower end that barely clears zero shrank again, 3 of 3 (rounds 8, 117, 141): +1.5 [+0.3, +2.8] on 580 questions, +1.1 [-0.1, +2.3] on sealed.
4. 6 of 12 rounds and the whole recipe stand on one observation the brief itself calls a property of Wikipedia questions; 0 of 4 planned workloads were mapped, so `break` never started.
5. Two harness slips: a script default cut sealed to 300 of 750, seen only by reading scores of 6 arms; 64 minutes ran on the old engine.

## 3. Part A (not applied: the owner's session holds `ideator.md`)

No lens has 15 tested ideas (most: 5): not enough data, no lens change; three ideas each. Block:

```
## Patterns that killed earlier ideas

From rounds 1-143; the reviewer replaces this block.

* 0 of 126 checks were FREE. Since round 130 the control tied 8 of 12 tests (openings alone, whole passages, equal lengths, the plain receipt): predict the gap to it.
* Refining a part that works adds nothing: 6 of 6 (134, 137-139, 142, 143).
* A stop rule is worth what the second reading adds: about 1 point once no article is omitted.
* A gain from where one dataset keeps its answers (Wikipedia openings) is no method: name a second source and its offline count.
* A route picked among several shrinks: +2.6 became +1.0 (142).
* String present is not readable: +5 points of presence, +0.5 F1 (132).
* Repairs must be cheap: 9 s per flagged question tied the line (130).
* A time model without the method's own work is no prediction (117).
```

## 4. Part B (`CLAUDE.md` as loaded 20:39 UTC; the owner is rewriting it)

1. Old: `and later whenever the GPU is free and no candidate waits:` New: `and later whenever the GPU is free and no candidate waits; no acceptance run starts while fewer than two other workloads have their line in the brief:` (finding 4).
2. Old: `An observation is not a method.` New: the same, then ` One seen on a single source of documents opens no round until an offline count on a second source repeats it.` (6 of 12 rounds).
3. Old: ``is recorded as failed (`control`).`` New: the same, then ` When a deciding lower end is under 1 point, enlarge on new acceptance questions before the sealed set is used.` (3 of 3).
4. Old: `(this may take hours)` New: `(this may take hours; first print the questions per arm and the server image and compare with the plan; until every arm ends read row counts, never scores)` (finding 5).

`prior-art.md`: none (5 checks, none contradicted). `investigator.md`: none (no investigation).

## 5. Direction

Go on with the changes above inside the owner's new strategy: the window failed less on ideation than on running 12 rounds and spending the sealed set on one Wikipedia workload whose layout produced the result.

Files: `/home/mikolajsemeniuk/Projects/inferenceoptimizationbench/rounds.csv`, `/home/mikolajsemeniuk/Projects/inferenceoptimizationbench/changelog.md`, `/home/mikolajsemeniuk/Projects/inferenceoptimizationbench/ideas/sweetspot.md`, `/home/mikolajsemeniuk/Projects/inferenceoptimizationbench/CLAUDE.md`.
