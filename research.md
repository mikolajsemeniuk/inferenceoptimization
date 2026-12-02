# Research plan: which data tells us what to build

Written 2026-12-02, branch `research`. Follows `ideas/vote-cache.md`.

## Where we are

Working hypothesis: a reasoning model changes its answer between runs, every error-bounded semantic cache assumes it does not, so a cache entry should be a record (phrasings, votes, cost) instead of one answer.

The hypothesis rests on small probes (30 questions, 36 problems, one task each). We do not yet know which part of it is a real gap. This file lists the questions, the data that answers each, and what each possible answer means for the design. No method code before the data.

## Questions

Each question has a threshold. Thresholds are our judgement, fixed now so that the result cannot move them.

### Q1. How often does the model change its mind, and on which questions?

* Data: D1.
* Measure: share of seed pairs with a different answer, per task, thinking on and off; share of questions where all 5 runs agree; the same split by correct / wrong mode.
* Probe so far: 27.0% of pairs (MMLU-Pro, 30 questions, thinking on).

| result | meaning |
|---|---|
| >= 10% of pairs on at least two tasks | the gap is real, continue |
| only on MMLU-Pro | may be a multiple-choice artefact (guessing between options); the claim narrows to that kind of task |
| < 5% everywhere | no gap, drop the idea |

### Q2. Does voting repair it, and with how many votes?

* Data: D1.
* Measure: accuracy against gold of 1 run vs majority of 3 and of 5; number of votes needed until the mode is stable; accuracy of the mode on questions where the runs disagree.
* Probe so far: 67.5% -> 77.5% (30 questions).

| result | meaning |
|---|---|
| majority of 3 gains >= 3 points on a task | votes are worth storing |
| gain < 1 point, but disagreement is high | the mode is as wrong as a single run: the value is in *not counting disagreement as a cache error*, not in accuracy |
| disagreeing questions have a mode that is right < 50% of the time | unstable questions should not be served from the cache at all (an "unstable" label instead of a vote) |

### Q3. Can cheap votes replace expensive ones?

* Data: D1 (no-thinking runs at temperature 0.7 next to the thinking runs).
* Measure: does the no-thinking mode equal the thinking mode; accuracy of a mixed tally (1 thinking + 3 no-thinking) vs 3 thinking runs; cost of both.
* Why: a thinking vote costs 1700-4900 tokens, a no-thinking vote 100-600. If cheap votes carry the signal, votes can be bought on idle slots instead of waiting for control calls.

| result | meaning |
|---|---|
| mixed tally within 1 point of 3 thinking runs | votes are nearly free, the "where do votes come from" risk is gone |
| cheap votes agree with each other but not with the thinking mode | votes must be weighted by the mode that produced them |

### Q4. Is instability predictable before spending votes?

* Data: D1 with answer-token logprobs.
* Measure: AUC for "this question will have disagreeing runs" from signals of one run: thinking tokens, truncation, logprob of the answer token, entropy over the top 5, agreement of the no-thinking answer with the thinking answer.
* Known: recorded cost predicts a runaway (AUC 0.87-0.96); doubt words in the trace do not (0.43-0.69).

| result | meaning |
|---|---|
| some signal reaches AUC >= 0.8 | a new entry knows from its first run how many votes it needs; votes are spent only where needed |
| all signals < 0.7 | the number of votes cannot be planned, a fixed rule (stop when two agree) is the best available |

The same data answers the kill test of idea B (one error budget for cache and thinking): AUC for "no-thinking is wrong and thinking is right".

### Q5. Are votes from different phrasings better than votes from different seeds?

* Data: D2.
* Measure: accuracy of a majority of 3 from (a) one phrasing, three seeds, (b) three phrasings, one seed each; correlation of errors within a phrasing vs across phrasings.

| result | meaning |
|---|---|
| (b) beats (a) by >= 2 points | an entry should pool votes across phrasings; the cache gets this diversity for free from traffic, self-consistency does not. Strongest novelty claim |
| no difference | phrasings are pooled only to collect votes faster |
| (b) worse than (a) | the paraphrases change the problem: fix the generator, then repeat |

### Q6. Can noise be told from a different question?

* Data: D2 (paraphrases and changed-number variants of the same problem, several seeds each).
* Measure: for a pair of phrasings, a test of "the two answer distributions are the same"; how many votes per phrasing are needed to separate a paraphrase from a changed number at a 5% error; the same when the model is unstable on the problem.
* Why: this is the split rule (one entry or two) and the missing piece of a noise-aware guarantee.

| result | meaning |
|---|---|
| separable with <= 3 votes per phrasing | the split rule works on traffic, build the guarantee on it |
| needs >= 5 votes | works only for popular questions; the gate (Q7) must carry the rest |
| not separable on unstable problems | unstable entries are excluded from serving |

### Q7. Does the gate hold at scale?

* Data: D2, thinking off (cheap).
* Measure: accept rate of "same problem, only reworded? yes / no" on paraphrases, changed numbers and unrelated questions, per task; latency.
* Probe so far: 34/36 paraphrases accepted, 0/36 changed numbers, 0.76 s (GSM8K only).

| result | meaning |
|---|---|
| changed numbers accepted <= 2%, paraphrases >= 90% on all tasks | the gate replaces similarity as the hit signal; the error budget is needed only for model noise |
| fails on MATH-500 or MMLU-Pro | the gate is task dependent, the statistical split (Q6) is required, not optional |

### Q8. How many votes does real traffic give per entry?

* Data: D3 (no GPU).
* Measure: on the vCache streams (LmArena, SearchQueries, classification), group requests that are true paraphrases; distribution of group size; share of requests that fall into groups of size >= 3 and >= 5; how fast a group fills up.

| result | meaning |
|---|---|
| >= 30% of requests are in groups of >= 3 | per-entry statistics are feasible on real traffic |
| most groups have 1-2 members | per-entry statistics starve; noise must be estimated for the whole cache (per task or per cost band) and votes bought on idle slots (depends on Q3) |

### Q9. Does an error-bounded cache really break under this noise?

* Data: D2 replayed as a stream through `semanticcache.Simulate` (no GPU after D2).
* Measure: vCache hit rate, entries, error against gold and against the mode, with responses drawn from the real per-question answer distributions instead of a synthetic 20% flip.
* Probe so far: hit rate 25.2% -> 12.1%, entries 5 061 -> 9 331 (synthetic noise).
* Baselines on the same stream: static threshold, vCache, vCache with a majority of 3 on every miss.

| result | meaning |
|---|---|
| vCache loses >= 30% of its hits or exceeds its delta against gold | the headline motivation holds |
| vCache with voting on every miss recovers everything at equal model calls | the contribution shrinks to the split rule and the cost memory |
| vCache is barely affected | real noise is concentrated on few questions; the motivation is weak even if Q1 passes |

### Q10. Does cost memory generalise?

* Data: D1, D2.
* Measure: AUC of "an earlier run was long or truncated" for the next run, across seeds (D1) and across phrasings (D2); accuracy and tokens of the fallback (thinking off, short budget) on questions marked as runaways.

| result | meaning |
|---|---|
| AUC >= 0.85 across phrasings and the fallback is at least as accurate | negative cache for runaways is a part of the system |
| holds across seeds only | works for exact repeats only, a footnote |

### Side test: drafts from the cached neighbour (idea C)

* Data: existing outputs, no GPU: `output/baseline` (original) vs `output/cachehint/plain/nohint-*` (paraphrase).
* Measure: share of the paraphrase's output tokens that an n-gram lookup in the original's output would predict, thinking and answer separately.
* >= 20% on thinking tokens -> keep as the lossless path for rejected hits; below -> drop.

## Data sets

### D1. Seeds (about 1 GPU day)

* 200 questions x 3 tasks (GSM8K, MATH-500, MMLU-Pro), the same question ids as `output/baseline`.
* Per question: 5 thinking runs (seeds 1-5, default sampling), 5 no-thinking runs at temperature 0.7, 1 no-thinking run at temperature 0.
* About 3000 thinking runs, about 10 M tokens, about 19 hours at 150 tokens/s.
* Answers Q1-Q4, Q10 (seeds).

### D2. Variants (about 2 GPU days)

* 100 problems per task.
* Variants per problem: original, 3 paraphrases, 2 with one number changed (GSM8K from GSM-Symbolic, which ships gold answers; MATH-500 and MMLU-Pro: paraphrases only, unless a variant set with gold answers is found).
* Per variant: 5 thinking runs, 3 no-thinking runs at temperature 0.7, 1 at temperature 0.
* Gate checks for every pair (variant, original) inside a problem and for sampled pairs across problems.
* Answers Q5-Q7, Q9, Q10 (phrasings).
* Paraphrases must be validated: the reference answer may not change. Check a sample by hand before the run.

### D3. Traffic structure (no GPU)

* The vCache streams already in `datasets/vCache`, with the labels they ship.
* Answers Q8.

### Later, not now

* Second model family, on the smallest set that reproduces the main result.
* Free-form answers (need an answer-equivalence judge).

## What every record must contain

One line per model call, so that any policy can be simulated offline without rerunning the model:

* problem id, variant id, variant kind (original / paraphrase / changed number), seed, thinking on / off, temperature
* extracted answer, gold answer, score
* reasoning tokens, completion tokens, finish reason, latency
* logprob of the answer token and the top 5 alternatives
* full content and reasoning text
* embedding of the prompt (bge-m3) and similarity to the original

## Order

1. Side test of idea C and D3: no GPU, same day.
2. D1. Stop here if Q1 fails.
3. D2 for GSM8K first (it is the only task with changed-number variants), then the other two.
4. Simulation for Q9.
5. Decide the design from the table below.

## From answers to design

| what the data shows | what we build |
|---|---|
| Q1, Q2, Q5, Q6 pass | entry = group of phrasings with a tally; split rule; error bound against the mode that is aware of model noise. Full system, strongest paper |
| Q1, Q9 pass, Q5 and Q6 fail | noise-aware hit decision with a cache-wide noise estimate; votes only for accuracy |
| Q1 passes, Q2 fails, Q4 passes | cache that detects unstable questions and refuses to serve them; no voting |
| only Q7 and Q10 pass | gate + cost memory as an engineering paper with the benchmark |
| Q1 fails | drop; revisit idea B with the logprob data from D1 |

Whatever the outcome, D1 + D2 are a public data set that does not exist yet: a repetitive stream for reasoning models with several seeds per request and gold answers.

## Open points

* MATH-500 and MMLU-Pro have no ready set of near-miss variants with gold answers. Without one, Q6 is answered on GSM8K only.
* Default no-thinking runs use temperature 0, so they cannot disagree. All no-thinking votes need temperature > 0; the value 0.7 is taken from `output/cascade` and is otherwise arbitrary.
* 2603.23971 reports up to 9.7x variation of thinking tokens between runs, we saw 3.46x. D1 settles it for our setup.
* Prior-art search must be repeated after D1, focused on whatever survives.
