# Closing review after round 120 (all 120 rounds closed)

**First.** No lens has a FREE verdict (0 of 113 checks) and no test lies above zero: round 117, the one lead of review 100, failed its clock (-12.6%, criterion 25%) and lost 7.5 points [2.6, 12.7] on fresh questions. All three signals are empty. Rewording instructions will not help; the search space has to change, which is the owner's decision.

## 1. Numbers that changed

| | rounds | TAKEN | NARROW | FREE | on GPU | passed | GPU min |
|---|---|---|---|---|---|---|---|
| 61-120 | 60 | 26 | 34 | 0 | 12 | 0 | 252 |
| inversion | 7 | 2 | 5 | 0 | 2 | 0 | 115 |
| all 1-120 | 120 | 52 | 61 | 0 | 29 | 0 | 1521 |

Other lens rows are as in review 100. GPU minutes per tested idea since round 61: 21; round 117 took 100 of the 252. The 50 failures of all rounds: control 19, worse 12, headroom 7, small 6, noise 5, cost 1. Intervals above zero: 1 of 29 (round 5, +1.1 [+0.2, +1.9], offline). BIRD: cheap arms 10.8-14.4% on 500 questions, thinking 20.7% on 29, so its headroom is not decided.

## 2. Findings

1. Both first tests ever passed died on the next questions (2 of 2): round 8, +4.1 [+0.2, +7.5] then +0.1; round 117, -2.6 [-7.8, +2.6] then -7.5.
2. Three gaps in `CLAUDE.md` let 117 pass its first test:
   * No rule says how "equal accuracy" is judged; every interval rule guards a gain. The kill line "loses 3 points or more" was read on the point estimate, and on 192 questions that passes a true loss of 5 points about one time in four.
   * Step 5 asks of a first engine test only that "the effect exists". The rough patch computed everything and then substituted, so it showed accuracy while the claim, time, stayed modelled: -31% modelled, -12.6% clocked, because choosing the rows costs +12.0% by itself.
   * The second signal does not name the comparison: the status counted an accuracy gain over the rival (+10.4 [+1.5, +19.1]) for a time method.
3. Headroom alone is not the lever: 10 rounds on AR-LSAT, where thinking adds 60 points, gave no pass (worse 4, control 3, small 3).

## 3. Part A, ideation (`.claude/agents/ideator.md` only)

Lenses and ideas per lens: no change. Replace the block, up to the line before `## What to return`, with:

```
## Patterns that killed earlier ideas

From rounds 1-120; the reviewer replaces this block. An idea that walks into one of these must say in its mechanism why it escapes.

* None of 113 checked ideas was free; 11 of the last 26 taken ones had a twin over a year old; 7 of 9 engine ideas were taken.
* If the known pipeline works without `Ours`, the idea is narrow and fails (20 tested since round 61, none held). The control won 10, mostly the plainest rule on the same signal (a fixed cut, a row count, a template): name it as `Rival`.
* A time model without the method's own work is not a prediction: round 117 (feed-forward rows copied from similar earlier tokens) modelled -31% and clocked -12.6%; choosing the rows cost +12% by itself.
* Approximate reuse blurs what near-identical inputs differ in: the same round lost 7.5 points on fresh logs after 192 questions had shown -2.6.
* Count time against the best flags: `-ub 768` already cuts cold reading by 12-17%.
* Cheap stand-ins for thinking fail: without it the model does not filter a list (0.70 against 0.87); a one-token judge rejects 20% of the model's own answers.
* A signal that a question is hard does not say another configuration would fix it; thinking adds 2-4 points over terse answers; 9 of 11 measured gaps to the rival were negative.
```

## 4. Part B, rules (waits for the owner)

`CLAUDE.md`:

1. Waiting since review 100, now on 2 rows (finding 1). Old: `scored +0.1 [-4.3, +3.8] in the full run.` New: the same, then ` A claim of equal accuracy names its largest allowed loss before the numbers (3 points unless said otherwise) and holds only when the whole 95% interval of the difference lies above minus that loss; otherwise it is "not decided" and the test is enlarged before a pass is written.`
2. New. Old: `Say whether a number was clocked or modelled.` New: the same, then ` A time claim passes no test and enters no signal on a modelled time: before any accuracy run, clock the change with its own bookkeeping switched on and its saving switched off, and take that overhead off the bound of step 3.` Number: round 117's bound of 27% less the overhead of 12.0% is 15%, under the 20% floor; 55 of its 100 GPU minutes were accuracy runs.
3. The lens rule proposed in review 100 still waits, unchanged.

`.claude/agents/prior-art.md`: none.

## 5. Direction

Change the search space; start no more rounds in this one. What the data point to, strongest first:

1. **Kind of contribution.** The loop produces measured findings, not methods. The only clocked gains that repeated are flags found by measurements (cold reading -17% and -12%), more than the best method (-12.6% at a loss of 7.5 points), and 8 of 15 anomaly rows are still unexplained.
2. **Workload.** Start rounds only where the complete line of fixed arms is measured first and is steep: finish the thinking arm of BIRD and measure agent traffic, which has no rows here. Finding 3 says this is necessary, not sufficient.
3. **Model.** The data are silent: all 120 rounds ran on Qwen3-8B, where cheap fixed arms lie within 0-4 points of expensive ones on QuALITY, LongBench and grading. Measure that line on one other model before choosing.

Files: `/home/mikolajsemeniuk/Projects/inferenceoptimizationbench/rounds.csv`, `/home/mikolajsemeniuk/Projects/inferenceoptimizationbench/.claude/agents/ideator.md`, `/home/mikolajsemeniuk/Projects/inferenceoptimizationbench/CLAUDE.md`.
