# Review after round 164 (window 159-164, baseline 144-158)

## 1. Numbers

| | rounds | TAKEN/NARROW/FREE/none | on GPU | past smoke | accepted | arms | GPU min |
|---|---|---|---|---|---|---|---|
| 144-158 | 15 | 1/4/0/10 | 12 | 4 | 1 (withdrawn) | 1 | 320 |
| 159-164 | 6 | 1/3/0/2 | 5 | 2 (160, 161) | 0 | 3 | 345 |
| break-deep 161 | 1 | NARROW | 1 | 1 | 0 | 1 | 160 |
| structure 163 | 1 | none | 1 | 0 | 0 | 0 | 30 |
| engine-kv 164 | 1 | NARROW | 1 | 0 | 0 | 0 | 75 |
| old lenses 159, 160, 162 | 3 | 1/1/0/1 | 2 | 1 | 0 | 2 | 80 |

- **Endings:** control 4 (280 of 345 GPU min), published 1, small 1.
- **Depth:** 1 taxonomy, 1 investigation (open), 1 engine patch, 0 ideators started since 10:48. Rounds 163 and 164 have no ideator entry.
- **Map:** `evi`, `kle`, `dfq` and `ldep` with thinking were added. None passes Gate 0.
- **Signals:**
  - Accepted: 0. Elements of ours: 0.
  - Above zero, tuning questions only: `bs-1000` on `cuad` +3.2 [+0.4, +6.0] over `w-1000`, 21% faster.
  - Best lead: the same arm, made of published parts.

## 2. Findings

1. **Gate 0 was not cleanly met by either round opened under v4.**
   - 163 used the 12.6-point gap to `cp-500`, while its own entry gives +0.7 over the profile.
   - 164 passed on 76% KV share "provided the full document is clearly more accurate". `cp-3000` finished at 17:31 (6.85 s, gap +3.4 [-1.0, +7.9]), and the shedding run still started at 17:44.
   - `rounds.csv` logs 75 min for 164. The queue shows about 92, of which 48 came after the verdict.
2. **Closing 161 as a method is right.** Criterion (b) was extended before the control numbers. TF-IDF regression then tied it on evidence at 1000 tokens (+0.0 on `cuad`, +0.3 on `evi`), and no acceptance questions were spent. Limit: the tie is offline evidence; `at` and `tc` never answered or were clocked live.
3. **"21-34% on two document kinds" is not established by our own rule.** I recomputed the intervals from `live161.jsonl`:
   - `cuad` holds: -34% time against `w-1500`, +1.7 [-1.2, +4.5].
   - `evi` fails the -3 bound on the label: -1.3 [-4.3, +1.7] against `w-1000`, -1.7 [-4.6, +1.3] against `w-1500`.
   - On `evi`, BM25 alone is cheaper still (0.441 against 0.545 s): label +2.0 [-1.3, +5.3] for `bs`, quote +3.5 [+0.2, +6.8].
   - On `kle`, `bs-500` loses to `rule-3000` by 8.7 [3.7, 13.7].
   - Correct "equal or better accuracy" in `sweetspot.md` §4 and "ta sama trafność" in the status block.
4. **LongBench-v2 is unmapped, and its failure is not in the changelog.** At 16:28 `full` returned 131 errors in 5 s, and `cp-3000`/`rand-3000` died in the reranker call (`logs/sq.log`). Code, state-update and agent workloads were not started. "No Regime B" therefore rests on one workload and one model.
5. **The brief is stale:**
   - `kle` full is still "running" (measured: 0.560 at 6.2 s; the changelog says "4 s").
   - `kle` is called reader-limited by the gold row, which the changelog retracts.
   - `ldep` +7.5 still says "Map immediately".

**What the data support for the paper (tuning questions only):**
- On every workload with a measured ceiling, some published fixed arm comes within 8 points of it.
- The best arm changes with the document kind: history profile on contracts, `bge-m3` 3000 on charity reports, tables kept with headers on 10-Ks.
- On `ldep`, the full document, withdrawal, shedding and 3000 selected tokens all score 0.419-0.426.
- They do not prove that the search space is exhausted.

## 3. Part A (`ideator.md`)

No lens is dropped (one tested idea each).
- In `break-deep`, replace the examples "`cuad`, `ldep` think, LongBench-v2, repo code" with "LongBench-v2, repo code, state-update documents, once mapped".
- In `engine-kv`, delete the mid-thought shedding example.

Replacement block:

```
## Patterns that killed earlier ideas (rounds 1-164)

An idea walking into any of these is rejected unless its mechanism explicitly bypasses it:

* **Ceiling against a weak arm (r163):** state the gap to the BEST fixed arm, which differs by documents: history profile (`cuad`), `bge-m3` 3000 (`kle`), tables with headers (`dfq`), cross-encoder elsewhere.
* **Closed for accuracy:** `loogle`, `locomo`, `covid`, `meet`, `evi`, `cuad`, `kle`, `dfq`, `ldep` with thinking.
* **One-run ceilings (r164):** the same sampled thinking arm moved 2.9 points between runs; +7.5 and +9.9 fell to +0.5 against the right arm.
* **KV shedding mid-thought (r164):** chosen blocks tie withdrawing the document (-0.2 [-3.8, +3.4]) and are slower than 3000 tokens as text (8.76 against 6.85 s).
* **A new scoring formula on a published signal (r160-162):** TF-IDF regression fed the same quotes ties it. The signal must be new, not the formula.
* **Trusting the model's own earlier answer (r163):** right in 41% of pairs, and 36% of wrong ones also find an anchor.
* **Evidence recall is not answer score (r146, r150, `kle`):** the reader fails on more than half of the gold rows; removing table columns by year cost 4.2 points on `dfq`.
* **Score thresholds and routers before reading (r152-153)** lose to fixed budgets.
* **Answer prefill and synthetic subtasks (r156-159)** are formatting. Banned.
* **Small tuning gains shrink on unseen questions (r8, r117, r141, r153-154).**
```

## 4. Part B (owner)

`CLAUDE.md`:

1. Old: `` `oracle_ceiling (gold or full-doc with thinking) - active_baseline >= 8 points`, OR ``
   New: `` `oracle_ceiling (gold or full-doc with thinking) - best fixed arm >= 8 points`, where the best fixed arm is the highest of at least `rule-3000`, BM25 -> cross-encoder and any adopted arm for that document kind, same model and answer mode; sampled thinking arms are run twice and pooled, OR ``
   (163, 164, `kle`, `ldep`)
2. Old: `(so >= 15-20% net saving remains after overhead).`
   New: `(so >= 15-20% net saving remains after overhead). The share is measured on the fastest fixed arm of equal accuracy, never on the full document alone; if the full document does not beat that arm with its lower CI end above zero, no KV-shedding patch is written or run.`
   (164)
3. Old: `* **Engine patches:** rough patch is fine`
   New: `* **Engine patches:** run prior-art BEFORE the patch and test the text version of the same view first; a rough patch is fine`
   (164: LookAway's withdrawal was already in `occupiedideas.md`)
4. Old: `Then validate on a **second qualifying workload with a different kind of document**.`
   New: the same, then ` A fixed arm the paper will quote (published parts) is run on unseen acceptance questions of two workloads with its simplest controls (BM25 alone, nearest published classifier) under the same interval rules; it is logged as an arm and never counts towards METHOD CONFIRMED.`
   (3 of 6 rounds became arms, 0 checked on unseen questions)
5. Old: `One-off Python scripts stay in`
   New: `A job with a traceback or over 5% error rows is logged in changelog.md in the same turn and its workload stays "unmapped". One-off Python scripts stay in`
   (LongBench-v2)

`goal.md`, `prior-art.md`, `miner.md`, `investigator.md`: none. Prior-art's named controls are what correctly closed 161.

## 5. Direction

**Go on with Part A/B**, for one bounded step: repair and map LongBench-v2 plus one code or state-update workload against the best fixed arm, finish the `q8_0` test, and check the `cuad`/`evi` arm on acceptance questions. If nothing then passes Gate 0, pivot to the empirical/systems benchmark paper.

Files: /home/mikolajsemeniuk/Projects/inferenceoptimizationbench/rounds.csv, /home/mikolajsemeniuk/Projects/inferenceoptimizationbench/changelog.md, /home/mikolajsemeniuk/Projects/inferenceoptimizationbench/ideas/sweetspot.md, /home/mikolajsemeniuk/Projects/inferenceoptimizationbench/logs/sq.log, /home/mikolajsemeniuk/Projects/inferenceoptimizationbench/output/explore/sel/live161.jsonl
