# Review after round 168 (window 165-168, baseline 144-158)

## 1. Numbers

| | rounds | TAKEN/NARROW/FREE/none | on GPU | past smoke | accepted | GPU min |
|---|---|---|---|---|---|---|
| 144-158 | 15 | 1/4/0/10 | 12 | 4 | 1 (withdrawn) | 320 |
| 165-168 | 4 | 0/2/0/2 | 4 | 2 | 0 | 389 |
| break-deep 165, 166 | 2 | 0/1/0/1 | 2 | 1 | 0 | 51 |
| structure 167, 168 | 2 | 0/1/0/1 | 2 | 1 | 0 | 338 |

- **Endings:** worse 2, control 1, small 1.
- **Depth:** 1 taxonomy (`oan`), 1 investigation closed, 0 engine patches. No taxonomy is logged for `maud` or `con`.
- **Signals:**
  - Accepted: 0. Elements of ours: 0.
  - Above zero on unseen questions: the closure over the reranker (`fc` +38.3, `bl` +20.5), made of published parts.
  - Best lead: `np-1000` on `maud`, +3.0 [-1.5, +7.5] over `hh-1000`.

## 2. Findings

1. **Round 168 did not pass on tuning.** `con` missed its written criterion (+4.7 [-0.5, +9.7]), and QUEST and the blind arms were never run there. Acceptance opened anyway and spent two unseen sets.
2. **Yes, ask for the slope, but it would not have stopped 168.**
   - I recomputed it: one point of evidence buys 0.25-0.29 points of answers (0.17-0.30 within a question).
   - The unseen evidence gains (+16.5 `maud`, +18.5 `con`) therefore predict about +4.6 on each. Both observed intervals contain that.
   - With 401 and 334 questions, the chance of passing both was about 20%. Seeing +5 needs 700-1000 questions; +3 needs 1900-2800.
   - So the gain is "not shown", not "refuted".
3. **Gate 0:** only 168 met it cleanly, on one workload.
   - 165 opened on +7.3 [-0.7, +15.3].
   - 166 and 167 used +10.7 on `oan`, which fell to +6.7 once `hyl-3000` was run. This is the weak-arm error of 163 again.
4. **Late rival and cache:** the late rival cost under an hour (165 ran 23:45-00:30). The cache error cost 8 GPU minutes to repair, but left a reversed conclusion standing for 7 hours.
5. **Clocks are not quotable.**
   - Two or more answer arms overlapped for 145 of 469 busy minutes. ITER-RETGEN on `fc` took 6.33 s against 0.81.
   - `lib.run` builds views before its clock starts, so `s_per_q` leaves out the selector for every non-`live` arm. That covers the closure's "0.15 s", all `cp` arms and `np-1000`.
6. **`rob` is mislabelled.** Gold evidence lifts the 8B from 0.262 to 0.476 (103 questions), but the reranker already gives 0.427. `lme2` had no gold arm, so "too hard" is unproven there.

**The 5-minute test:** 60 questions, four arms: no document, random 1000, marked evidence alone, `cp-1000`. Drop the workload if (gold - blind) / (1 - blind) < 0.25, or gold - `cp-1000` < 5 points.
- Resampling our rows, it drops `rb` 100%, `smb` 99%, `nda` 84%, `rob` 60%. It wrongly drops `maud` 8%, `oan` 0%.
- The thresholds were chosen on these same rows.
- On `smb` the gold arm ran last, 45 minutes in.

## 3. Part A (`.claude/agents/ideator.md`)

No lens dropped.

1. `systems-stack`. Old: ``resolving the `q8_0 KV` + DFlash2 (+19-24% slowdown) collision, eliminating the `bge-m3` batching slowdown or overlapping/amortising`` New: `overlapping/amortising`
2. `break-deep`. Old: `e.g. LongBench-v2, repo code, state-update documents, once mapped` New: ``today `maud`, with `con` at the edge``
3. **Prediction**. Old: `(with selector cost included)` New: `(with selector cost included), computed as evidence added x 0.25, and the unseen questions needed to show it`
4. Replace the patterns block:

```
## Patterns that killed earlier ideas (rounds 1-168)

An idea walking into any of these is rejected unless its mechanism explicitly bypasses it:

* **Ceiling against a weak arm (r163, r166-167):** `oan` +10.7 fell to +6.7 once BM25 + bge-m3 per option was run. State the gap to the BEST fixed arm.
* **Closed for accuracy:** `loogle`, `locomo`, `covid`, `meet`, `evi`, `cuad`, `kle`, `dfq`, `ldep`, `oan`, `fc`, `mhr`, `nhq`, `nda`, `pm`; no use for the 8B: `rb`, `smb`, `rob`, `lme2`.
* **Gain too small to show (r168):** one point of evidence buys about 0.25 points of answers; +5 needs 700-1000 unseen questions.
* **Published rule does the work (r160-162, r165):** TF-IDF regression and TAM + CMC tied or beat ours. Name the nearest published rule first.
* **Trusting the 8B's own verdicts (r163, r166):** it names an answer in passages without evidence (0.31 against 0.56).
* **Hiding old evidence (r167):** 0.473 against 0.567 with it kept.
* **Filler:** 500-800 tokens around the evidence cost 5-11 points (`oan`, `maud`, `kle`).
* **KV shedding mid-thought (r164)** ties withdrawing the document; sampled thinking arms move 2.9 points between runs.
* **Score routers before reading, answer prefill, synthetic subtasks (r152-159).** Banned.
* **Small tuning gains shrink on unseen questions (r8, r117, r141, r153-154, r168).**
```

## 4. Part B (owner, `CLAUDE.md`)

1. Before `* Pass 1 (150 tuning questions` insert: `* Pass 0 (60 tuning questions, solo): no document, random-1000, marked evidence alone, cp-1000. Drop the workload if (gold - best blind) / (1 - best blind) < 0.25 or gold - cp-1000 < 5 points. Without marked evidence, compare views that hold the answer with views that do not.`
2. Old: ``* its predicted gain over **active baseline** AND predicted blind arm scores (`lead`, `random`),`` New: the same, then ` the gain computed as evidence added x measured slope, with n = (2.8 x sd / gain)^2 unseen questions; do not open the round if either workload has fewer,`
3. Old: `full document, strongest rival.` New: `full document, strongest rival (named by one short prior-art lookup BEFORE the smoke test, without a verdict).`
4. Old: `A change joins the recipe only if` New: `Acceptance opens only when every written tuning criterion passed on both workloads, all arms measured. A change joins the recipe only if`
5. Old: `* GPU jobs of a session go through ONE queue with a lock:` New: `* Every script calling ports 8101-8104, selector calls included, holds that one lock; times from overlapping runs are never quoted, and a quoted time includes the selector. GPU jobs of a session go through ONE queue with a lock:`
6. Old: `One-off Python scripts stay in` New: `Every cache key contains a hash of the code that cut the units. One-off Python scripts stay in`

Other rule files: none.

**The main loop can fix now in `sweetspot.md`:** the closure's 0.15 s, the `rob` reason, `cuad` still "QUALIFIES" and "top priority", `bge-m3` still "Open anomaly".

## 5. Direction

**Pivot search space:** write the empirical/systems benchmark paper.
- **Supported:** a published fixed arm comes within about 8 points of the ceiling on nearly every workload with a measured ceiling, and the best arm changes with the document kind. The slope and filler costs are measured. The q8_0 and encoder-batch causes are proven.
- **Exception:** `maud`, where marked text scores 0.683 against 0.516 on 401 unseen questions.
- **Limit:** this holds for training-free selection with this 8B. LongBench-v2 is partly mapped and code QA was not tested.
- **First job:** re-clock every quoted arm alone, selector included.
- If the owner still wants a method, `maud` with a lightweight trained selector is the one place with room.
