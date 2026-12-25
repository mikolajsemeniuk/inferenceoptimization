# Mining the grid for a method (2026-12-23)

Scope: offline only, the 300 grid questions (100 each of HotpotQA, 2WikiMQA, MuSiQue), ten thinking arms and six
no-thinking arms in `output/explore/reread/`, probes in `output/explore/ladder/probe-seen/`. Cost model and standard
from `scratch/explore/route/` (server seconds per question at k busy slots, cold documents; gain = policy F1 minus
the upper convex hull of the fixed arms at equal cost; bootstrap over questions; configuration chosen on one half
and scored on the other). Budget arms are in the hull. Every script prints its own tables; outputs are saved as
`out_<script>.txt`.

## Short answer

No per-question choice of context size survives. One thing does look alive, and it is not a router:

**Race two context budgets on idle slots.** Start b3000 and b4500 for the same question as two streams, serve the
first to finish, cancel the other. With 1 question in service it costs 0.84x of b3000 alone (0.91x of b4500 alone,
the cheapest fixed arm) and scores 0.680 against 0.659 / 0.650. Gain over the hull +3.0 points [+0.8, +4.9] at 1
concurrent question, +2.5 [+0.5, +4.5] at 2, +2.0 [-0.4, +3.3] at 4 (where it already costs 1.19x). It stops
paying when the server is full. The F1 part is at the edge of the noise (about 3 points at n = 300); the cost part
rests on a sturdier fact (the shorter of two thinking runs is about 25% shorter than their mean). Everything here was
found and scored on the same 300 questions, so it needs the fresh questions before anyone believes it.

Everything else is dead or marginal. The reasons are structural, and they are the more useful result:

1. **Small contexts are not cheap.** Thinking gets longer as the context shrinks (709 tokens at b3000, 885 at
   b1000), so at 1 and 4 busy slots b1000 costs as much as or more than b3000 (35.9 s vs 30.9 s; 11.63 s vs
   11.62 s). Only at 12 slots is it cheaper (6.46 s vs 7.96 s, 19%). A router that sends questions to a smaller
   context has almost nothing to win below 12 slots, whatever its accuracy.
2. **The hull is flat above b3000.** No fixed arm beats 0.659, so any policy that runs two contexts must beat
   0.659 outright, and the gain is the same number at every k.
3. **The oracle headroom is mostly the maximum of noisy runs.** Four arms of equal quality (b3000, b4500, 50%,
   full: 0.642-0.659) give 0.706 for the best of two, 0.735 for the best of three, 0.753 for the best of four. The
   "smallest context no worse than full" oracle (0.703) and the "best arm" oracle (0.759) sit inside that range.
   173 questions are right in all four arms, 64 wrong in all four, 63 mixed.
4. **The server time is in a tail no context fixes.** On b3000 the 94 questions whose thinking runs past 700
   tokens take 67% / 61% / 53% of the server time (k = 1 / 4 / 12) and score 0.43; b4500 scores 0.44 and the full
   document 0.48 on the same questions. The other 206 score 0.76.

## Fixed arms (`s0_baseline.py`)

| arm | F1 | prompt | thinking | cost k=1 | k=4 | k=12 |
|---|---|---|---|---|---|---|
| 5% | 0.450 | 701 | 873 | 35.0 | 11.00 | 5.80 |
| b1000 | 0.530 | 1158 | 885 | 35.9 | 11.63 | 6.46 |
| 10% | 0.552 | 1342 | 871 | 35.6 | 11.65 | 6.60 |
| b2000 | 0.593 | 2227 | 792 | 33.3 | 11.65 | 7.27 |
| 25% | 0.612 | 3238 | 744 | 32.3 | 12.06 | 8.19 |
| b3000 | 0.659 | 3271 | 709 | 30.9 | 11.62 | 7.96 |
| b4500 | 0.650 | 4772 | 622 | 28.6 | 11.82 | 9.00 |
| 50% | 0.648 | 6352 | 663 | 31.6 | 13.84 | 11.10 |
| full | 0.642 | 12598 | 639 | 34.3 | 17.65 | 16.36 |

Hull: k=1 b4500, b3000; k=4 5%, b3000; k=12 5%, 10%, b3000. Noise floor: two arms of equal quality flip about 40
questions (13%) by 0.3 F1 or more, half each way (b4500 vs b3000: 21 / 23; full vs 50%: 18 / 19).

Two warnings about the standard:

* At k=4 every thinking arm from 5% to b3000 costs 11.0-11.7 s, so the hull climbs 21 F1 points inside 0.6 s. A
  policy that lands at 11.1 s is compared with 0.45 and shows "+15". Those numbers are artefacts; I mark them.
* The no-thinking arms are fixed arms too (2-6 s, F1 0.42-0.51). With them in the hull ("strict", any script
  takes the word `strict`), a mix of no-thinking 10% and thinking b3000 beats every thinking arm below b3000 at
  k=12: thinking on a small context is a dominated regime. Above b3000 both hulls are identical.

## Verdicts

Gains in F1 points; interval = bootstrap 95% over questions for the best in-sample configuration; "held-out" =
configuration chosen on one half, scored on the other, mean (min, max) over the splits. Where a policy costs more
than b3000 the gain is the same at every k because the hull is flat there; costs are given as multiples of b3000.

| # | candidate | in-sample gain, k = 1 / 4 / 12 | held-out, k = 1 / 4 / 12 | verdict |
|---|---|---|---|---|
| 1 | agreement cascade, literal (b1000 + b2000, else larger) | -1.3 [-4.4, +0.5] at all k | -2.6 (-5.6, +0.2) | dead |
| 1 | agreement cascade, best of 252 (10% + b3000, else full; 2.2-2.5x cost) | +1.4 [-1.1, +2.9] at all k | -1.0 (-3.6, +1.2) | dead |
| 1b | thinking answer checked against a no-thinking answer, else larger | -0.3 [-4.0, +1.6] | -2.8 (-5.9, -0.5) | dead |
| 2 | majority / medoid vote over 2-4 budgets | below the best single arm (0.626-0.657 vs 0.659) | - | dead |
| 2 | first-finished of 3-4 budgets, server full, every stream at full price (4.0-5.2x cost) | +4.2 [+1.7, +5.8] at all k | +1.9 (-2.0, +4.9) | dead as a cost method |
| 2 | same with cancellation at the first finish (2.0-2.5x cost) | +3.4 [+0.7, +5.1] | +0.8 (-1.7, +4.1) | dead when the server is full |
| 2c | **race b3000 + b4500 on idle slots**, 1 / 2 / 4 concurrent questions, pre-specified pair | **+3.0 [+0.8, +4.9] / +2.5 [+0.5, +4.5] / +2.0 [-0.4, +3.3]** | family of 170: +2.3 (-0.6, +4.8) / +1.6 (-1.1, +4.6) / +1.4 (-3.8, +4.2) | marginal, the only one worth a GPU run |
| 3 | pre-run router (question form, document size, retrieval scores) | +0.0 [-2.8, +0.2] / artefact / +6.2 [+0.7, +9.0] | -1.4 / -0.8 / +3.9 (-3.1, +12.4) | dead: it is the task, not the question |
| 3 | same, strict hull | +0.3 / +0.1 / +1.5 [-0.7, +3.8] | -1.4 / -1.4 / +0.2 | dead |
| 3 | same, trained on two tasks, applied to the third | -3.1 / artefact / +1.4 [-2.8, +4.1] | -3.5 / -3.0 / -0.6 | dead |
| 4 | post-run cascade on thinking features of the small run | +1.7 [-0.9, +3.2] at all k (b3000 then full) | +0.2 / +0.3 / -0.7 | dead |
| 4 | same, small first rung (b1000 / 10% / 5% / b2000) | +0.1 [-2.9, +1.5] | -1.7 / -2.2 / -3.4 | dead |
| 5 | "compression improves the answer" | no policy; see below | - | noise, except possibly MuSiQue |
| own | redo when the final answer abstains (b3000, then 50%; 1.07-1.09x cost) | +1.7 [-1.2, +3.0] / [-0.8, +3.0] / [-0.2, +3.1] | +0.3 / +0.7 / -0.2 | marginal, safe add-on |
| own | no-thinking answer first, think only when its logprob is low (strict hull) | -0.4 / -1.6 / -1.8 | -3.8 / -4.4 / -4.9 | dead |
| own | thinking deadline, no-thinking fallback, same context (strict hull, clean) | +2.8 [-1.3, +4.9] / +0.9 / -0.1 | +0.6 / -1.0 / -2.3 | dead as simulated |
| own | thinking deadline on b3000 / b4500, fallback from a ratio arm (strict hull, PROXY) | +5.2 [+1.8, +7.2] / +4.7 [+1.2, +6.7] / +3.8 [+0.7, +6.4] | +3.7 / +3.0 / +2.0 | marginal, needs a measurement |

### 1. Agreement across context sizes (`s1_agreement.py`)

Mechanism: two budgets give the same final answer, so accept it; otherwise run a third.

Agreement does separate right from wrong (b3000 and b4500 agree on 87%: F1 0.700 when they agree, 0.310 when
they differ; b1000 and b2000 agree on 75%: 0.650 vs 0.419). It fails as a cascade for two reasons. First, the
arithmetic: the best possible selector between b1000 and b2000 scores 0.639, below b3000 alone, which is also
cheaper than running both. Second, there is nothing better to escalate to: on the 38 questions where b3000 and
b4500 differ, the full document scores 0.393. Disagreement marks questions the model cannot do, not questions
that lack context.

### 2. Voting and selection among parallel budgets (`s2_vote.py`, `s4_cap_race.py`, `s9_idle.py`, `s9b_race_checks.py`)

Majority and medoid votes never beat the best member. The one selection rule that works is "the first stream to
finish", and it has a real mechanism:

* Across ten pairs of arms the first finisher scores 1.6 to 5.8 points above the second finisher (eight of the
  ten intervals exclude zero; b3000 + b4500: +5.0 [+2.0, +8.0]). When two arms differ on a question by 0.3 F1 or more and one
  run is at least twice as long as the other, the shorter one is right in 79% of cases (98 of 124, six pairs
  pooled).
* It is not the 4096-token limit (the artefact behind "shortest run wins" in the earlier GSM / MMLU data): without
  the 3 capped questions b3000 0.665, b4500 0.655, first to finish 0.684.
* Thinking length is less tied to the question across contexts (correlation of log length 0.57-0.72) than it was
  across seeds in the earlier study (0.88-0.90, other tasks), so the minimum of two is 25% below their mean
  (509 output tokens against 722 and 635).

What decides the verdict is how a second stream is charged:

* Server full (k fixed, the extra stream displaces someone else's request): the race costs 1.44x / 1.52x / 1.66x
  of b3000 at k = 1 / 4 / 12 for +2.1 [-0.0, +4.3] F1. Not a cost method.
* Idle slots (c questions in service, the race raises busy slots to 2c, every stream pays its prefill and its
  share of the step at 2c): the fixed 36 ms of each step is shared, each stream adds only its context term.

| race b3000 + b4500 | 1 question | 2 questions | 4 questions |
|---|---|---|---|
| server seconds per question | 26.1 | 17.6 | 13.8 |
| b3000 alone / b4500 alone | 30.9 / 28.6 | 17.9 / 17.1 | 11.6 / 11.8 |
| cost ratio to b3000 [95%] | 0.84 [0.78, 0.91] | 0.98 [0.92, 1.05] | 1.19 [1.11, 1.25] |
| F1 against b3000 [95%] | +2.1 [-0.0, +4.3] | +2.1 [+0.1, +4.3] | +2.0 [-0.1, +4.0] |
| F1 against b4500 [95%] | +3.0 [+0.9, +5.3] | +3.0 [+1.1, +5.2] | +2.8 [+0.6, +5.1] |

Latency with 1 question in service: mean 26.1 s (b3000 30.9, b4500 28.6), p90 50.3 s (72.5, 64.0), p95 70.9 s
(97.3, 78.6). A third stream (50%) lifts F1 to 0.693 and brings the cost to 0.93x at 1 question, 1.22x at 2.
Starting the second stream only after 300-450 tokens ("hedge") costs 0.89-0.90x / 0.95-0.97x / 1.03-1.10x for
+1.1 to +1.8 F1: a smaller version of the same thing. With the context term of the step law doubled the race
still costs less than either arm at 1 question (29.0 s vs 32.7 and 30.7) and more at 2 (20.4 vs 19.7 and 19.3).

Why this is only "marginal": the F1 gain is 2-3 points, the saving against the cheapest fixed arm is 9%, the idea
was formed after looking at these 300 questions, the step law is extrapolated to slots holding different contexts,
and the data cannot separate "two different contexts" from "any two runs" (two seeds on one context would be the
control; seed racing was judged dead earlier, but in token accounting and on tasks where long runs are the
productive ones).

### 3. What distinguishes questions that a tiny context serves (`s10_describe.py`, `s6_router.py`, `s7_task.py`)

b1000 against b3000: both right 156, both wrong 80, only b3000 right 53, only b1000 right 11.

| group | n | F1 b1000 | F1 b3000 | loss [95%] |
|---|---|---|---|---|
| "A or B" choice questions | 36 | 0.851 | 0.876 | -2.5 [-11.1, +6.1] |
| yes / no questions | 16 | 0.875 | 0.818 | +5.7 [-0.5, +12.5] |
| "when" questions | 26 | 0.483 | 0.768 | -28.5 [-46.8, -10.1] |
| gold answer is a number or date | 47 | 0.395 | 0.681 | -28.6 [-42.7, -15.8] |
| two relation words in the question | 68 | 0.409 | 0.647 | -23.9 [-36.0, -12.7] |
| thinking at b1000 at most 300 tokens | 112 | 0.762 | 0.766 | -0.4 [-3.8, +3.3] |
| thinking at b1000 above 1500 tokens | 64 | 0.210 | 0.546 | -33.6 [-46.7, -20.8] |
| document under 8k / 8-15k / over 15k | 76 / 79 / 145 | | | -13.7 / -14.4 / -11.7 |

Comparison and yes / no questions (17% of the set) need only the two named entities, which retrieval finds. Dates,
numbers and two-hop relation chains need the bridge passage. Document length does not matter for a token budget.

Learned router, logistic regression on 22 pre-run features, out-of-fold AUC for "the small arm is good enough":
b1000 0.62, 10% 0.76, 5% 0.69; b3000 vs b4500 or full 0.47-0.52 (nothing). The 10% router's +6.2 at k=12 is not a
per-question method: a static rule that only knows the task reaches the same +6.2 [+1.2, +9.1] in sample (+1.3
held-out); trained on two tasks and applied to the third the AUC falls to 0.60 and the gain to +1.4 in sample,
-0.6 held-out; under the strict hull it is +1.5 / +0.2. Its second ingredient is document length, which only
matters because a ratio arm keeps a share (the known "absolute tokens" rule). At k=1 and k=4 it cannot win at all,
because the small arm is not cheaper there.

Upper bound (`s11_bounds.py`): a perfect oracle that picks, per question, the cheapest of b1000 / b2000 / b3000
whose answer is no worse than b3000's would cost 0.76x / 0.74x / 0.71x of b3000 (k = 1 / 4 / 12). That is the
ceiling for any context router at no loss, and it is flattered by noise. Routers with AUC 0.6-0.75 are nowhere
near it.

### 4. The thinking on a small context as evidence (`s6_router.py`)

Combined features (length, "missing" phrases, hedges, "wait", "but", re-checks, passages cited, number of distinct
"the answer is" statements, abstention, answer length) predict that the run's own answer is right with
out-of-fold AUC 0.81 (b1000), 0.77 (b2000), 0.74 (b3000), 0.81 (full); thinking length alone gives 0.75 / 0.71 /
0.69 / 0.74. So combining adds 0.05-0.07 over length. As a cascade it is worth nothing: knowing a small-context
answer is probably wrong only helps if the larger context then gets it right, and you have paid for both runs
(best small-first-rung cascade: 1.3-1.8x the cost of b3000 for F1 0.660). The useful by-product is a confidence
score for the served answer, not a routing signal.

Short-thinking rule that looks tempting and is not: when b1000 finishes within 300 tokens (37% of questions) its
answer is as good as b3000's (0.762 vs 0.766). Those are exactly the questions that are cheap on any context, so
accepting them saves less than the b1000 attempt costs on the other 63%.

### 5. Why compression sometimes improves the answer (`s5_why.py`)

It is run-to-run noise for all practical purposes.

* The number of questions "improved over the full document" is the same at every compression level: 19 (50%),
  22 (b4500), 24 (b3000), 21 (25%), 22 (b2000), 23 (10%), 21 (b1000). Only the number harmed grows (18 to 61).
  A constant count that ignores the treatment is a noise floor (about 7% of questions flip upward whatever you do).
* "Prefers the smaller context" measured on disjoint pairs of arms correlates at r = -0.06 to +0.22 among arms
  of 3000 tokens and more (one of six intervals excludes zero). About 5 questions improve in both pairs where
  chance predicts 1.5: a real component of perhaps 1-2% of questions at most.
* The full document is wrong while b3000 and b4500 are both right on 11 questions, and right while both are wrong
  on 13. In the 11 the full-document run thinks longer (982 vs 570 tokens) and lands on a near-miss entity, which
  is what distraction would look like; in the 13 the mirror holds (b3000 985 vs full 696). The wrong run is the
  long one, whichever side it is on.
* By task, b3000 against full: MuSiQue +8.2 [+1.1, +15.8], HotpotQA -0.9, 2WikiMQA -2.1. One cell of twelve with
  an interval off zero; it is the task with the longest documents (16.4k tokens) and the lowest full-document F1
  (0.503). By document length: longest third +2.9 [-4.0, +9.8].

No method follows. The honest reading of "b3000 0.659 vs full 0.642" stays "no loss", not "gain".

### Own candidates

* **Abstention in the final answer** (`s3_abstain.py`): when the answer itself says the passages do not contain
  the information, it scores 0.00-0.03 in every arm (15 questions at b3000, 35 at b1000, 62 at 5%). Redoing only
  those cannot lose F1. At b3000 it buys +0.5 (b4500) / +1.7 (50%) / +1.0 (full) points for 7-17% more server
  time; intervals against b3000 alone are above zero by construction, against the hull they include zero. From a
  small context it does not rescue enough: b1000 then b3000 reaches 0.592, because most small-context errors are
  confident wrong entities, not abstentions.
* **Skip thinking when the direct answer is confident** (`s8_gate.py`): the logprob of the no-thinking answer
  predicts that answer's correctness (AUC 0.68-0.74) but not whether thinking would improve it (0.54-0.64). Dead.
* **Thinking deadline** (`s4_cap_race.py`): stop at L tokens and give the no-thinking answer. Clean simulation
  (same context in both modes: 25%, 50%, full) does not beat the strict hull. On b3000 with L = 600 the proxy
  gives F1 0.633 at 0.59x / 0.66x / 0.75x of b3000's cost, i.e. it trades 2.6 points for 25-41% of the time; the
  fallback answer is borrowed from the 25% no-thinking arm, so this is a lower bound on what a forced answer
  after 600 tokens of thinking on b3000 would score. Unknown until measured; a known family in any case (budget
  forcing, early exit).

## What deserves a GPU run, in order

1. **Free first: replicate "first finisher is better" on the fresh questions.** Part B already produces full,
   b3000, 25% and 50% on 300 new questions. Run `python3 -I s9b_race_checks.py held` once they are finished (today only
   the full arm is there): predicted
   first-minus-second +3.6 to +5.4 points for the pairs b3000 + 50%, b3000 + full, 25% + b3000, and minimum / mean
   thinking tokens about 0.74. If the first finisher is not better there, stop. Adding b4500 on the fresh
   questions (about 40 minutes at 12 workers) gives the exact pair.
2. **Race on idle slots, measured.** b3000 and b4500 as two streams with cancellation against each alone, at 1
   and 2 concurrent questions (4 to confirm the crossover), 100-150 questions for timing: about 2.5-4 hours at 1
   question. Control: the same race with two runs of b3000 (different seed or shuffled passage order), to learn
   whether different contexts matter or any two runs do. Predicted: 0.84x server time and p90 latency -30% at 1
   question, break-even at 2, F1 not lower.
3. **Forced answer at a thinking deadline on b3000**, L = 300 / 600 / 1000, replaying the recorded thinking
   prefix (short answers only, minutes at 12 workers). Decides whether the deadline keeps 0.65 or drops to the
   0.633 of the proxy.
4. Nothing else. Do not spend GPU on agreement cascades, votes, routers or ladders over context size.

## Caveats

* One model, one machine, 300 questions, 100 per task; per-task cells move by 5-8 points on their own.
* All cost numbers come from the step law (fitted at equal contexts in every slot, 1-12 slots), not from runs at
  those loads; answers and thinking lengths come from runs at 12 workers.
* Split-half guards against picking a configuration, not against the families having been designed after looking
  at the same questions. The race was designed that way.
* Novelty was not searched. Hedged requests and answer-consistency cascades are known; racing different context
  budgets of one question on idle slots was not checked against the literature.

## Scripts

| script | content |
|---|---|
| `lib.py` | loading, cost, hull, gain, bootstrap, split-half, `report` |
| `s0_baseline.py` | fixed arms, hull membership, noise floor, oracles |
| `s1_agreement.py` | candidate 1 |
| `s2_vote.py` | candidate 2 at full price: votes, selection rules, race with cancellation |
| `s3_abstain.py` | abstention in the final answer and its cascade |
| `s4_cap_race.py` | thinking deadline, hedge, restart (fixed k) |
| `s5_why.py` | candidate 5 |
| `s6_router.py` | candidates 3 and 4, cross-validated logistic routers |
| `s7_task.py` | is the pre-run router task identity (slow, about 4 minutes) |
| `s8_gate.py` | think only when the direct answer is unsure |
| `s9_idle.py`, `s9b_race_checks.py` | race and hedge with idle slots; consistency checks |
| `s10_describe.py` | which questions a tiny context serves |
| `s11_bounds.py` | oracle cost bound, where the time goes, abstention repair |
