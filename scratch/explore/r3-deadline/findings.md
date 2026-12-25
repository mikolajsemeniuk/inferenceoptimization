# Thinking deadline that depends on server load: findings (r3-deadline)

Written 2026-12-25. CPU simulation and literature only; no request was sent to any server.

## Verdict

**Dead as a new method.** Two independent reasons:

1. **Published.** Reasoning depth as a load-dependent serving knob is in print three times (LASER, CALM-MAS, Weir) and the queue-length cut-off applied during service is a 2007 operations-research theorem (Hopp, Iravani, Yuen). The one open piece, cutting requests that are already running when a queue forms, loses to switching mode at admission in our data.
2. **Small in our data.** Under steady (Poisson) arrivals a load-dependent rule does not beat the best static policy at equal held-out accuracy at any load (median latency ratio 0.99–1.11). The reason is simple: the best static policy (early exit, or a fixed deadline) already removes the queue, so there is no waiting left to save. A gain appears only when the load itself moves (bursts, or one configuration for a day with different loads). That is "pick a tighter cap when overloaded", which is exactly what LASER and CALM-MAS claim.

My probability that a load-dependent thinking deadline is both new and confirmed: **about 5%**.

## 1. Prior work

"Read" = PDF text opened and the passage checked. Papers marked (agent) were read by a literature sub-agent; for the three that decide the verdict I re-checked the quoted passages myself.

| Work | Status | What it does | What it leaves |
|---|---|---|---|
| **LASER**: Load-Aware Serving with Early-Exit for Reasoning LLMs at the Edge (2606.31580, Jun 2026) | read | Exit threshold = tanh of smoothed active-request count, re-read at every check; hard reasoning budget set at admission as `B_base * f(prompt length) * min(1, L_target / L)`. Reports 17–38% lower mean latency at 1 point accuracy cost. | Evaluation is a single-server FIFO replay of per-sample times, no batching. Baselines are two fixed confidence thresholds, never the best fixed budget at equal accuracy. Mappings are hand-tuned. |
| **CALM-MAS**: Congestion-Aware Serving of Agentic LLM Applications (APSys 2026, DOI 10.1145/3838177.3841735) | read (agent, passages re-checked) | Real vLLM, Qwen3.5-35B. On congestion (TTFT / inter-token time) cuts the reasoning budget of newly admitted requests x0.1, then turns reasoning off. P99 1.18x better than static at −6.1 points. | "Do not affect in-flight requests"; changing running requests is named future work. No queueing model, no equal-accuracy comparison. |
| **Weir**: Elastic Serving of Test-Time Search under Quality-Aware SLOs (2612.28028, 17 Dec 2026) | read (agent, passages re-checked) | Gateway in front of unmodified vLLM; search budget follows load "throughout the search, not only at admission". +1.7 points over the best fixed budget in hindsight (interval 0.0–3.3). | Test-time search (beam, MCTS, best-of-N), not one thinking chain; "a running unit is never stopped". |
| **Hopp, Iravani, Yuen**: Operations Systems with Discretionary Task Completion (Management Science, 2007) | read (agent, theorem re-checked) | Theorem 3: the optimal policy keeps a job while jobs in system n <= R(t) and releases it otherwise, R non-increasing in time spent. This is "deadline as a function of queue length", proven. | Single server, no batching, no LLM. |
| Queueing-Aware Optimization of Reasoning Tokens (2601.10274) and Joint Routing and Reasoning-Budget Optimization (2612.25546) | read in part / read (agent) | M/G/1 FIFO, Qwen3-8B. Optimal static budget per task type given the arrival rate. | "No instantaneous queue state is used"; batching is declared out of scope. |
| Dynasor / Certaindex (2412.20993) | read in part | Answer-consistency early exit plus gang scheduling in SGLang. | Thresholds are static; load does not enter the stopping rule. |
| Latency-Aware Adaptive Best-of-N (2611.07453), INFRAMIND (2606.11440), beLLMan (2510.15330), The Shadow Price of Intelligence (2608.23986), DATS (author PDF) | read (agent) | Load- or latency-dependent sampling count, reasoning style, output length; fluid theory of quality tiers; mid-flight truncation of optional action tokens. | None truncates running thinking by queue length. Shadow Price warns that throttling with user retries can keep the queue from draining. |
| Are Large Reasoning Models Interruptible? (2510.11713) | read (agent) | Forced answers mid-thought work "almost like anytime" but leak reasoning into answers up to 10x longer. | Matches our probes: forced answers are 207–492 tokens on average. |

Position against the families the other agents found:

* First Finish Search / short-m@k / SART pick among parallel runs of one question; a load-dependent deadline changes one run. No overlap, but no help either.
* NoWait / AlphaOne / restart-word suppression shorten thinking for every request, load-blind. They are static policies in my comparison (same class as a fixed deadline or early exit), and the result below says a good static policy is what matters.
* LASER and CALM-MAS are the direct prior art. The only things neither has: a real multi-slot engine with in-flight cuts, a rule derived from a measured step law, and an equal-accuracy comparison with the best static budget.

**Exact answer to the question asked.** A load-dependent reasoning budget and exit threshold are published (LASER in simulation, CALM-MAS on a real engine, admission only). A deadline keyed on instantaneous queue length exists as theory (Hopp) and as LASER's active-request count. Not published: in-flight truncation of single-chain thinking on a continuous-batching engine, a closed-form rule from a per-step cost law, and the equal-accuracy test. I ran that test offline; it is negative.

## 2. What was simulated

* **Latency**: `dsim.py`, the server model of `sched/sim.py` (step law, interleaved prefill, 12 slots, FCFS) with one change: a request can be stopped while it runs, and the rule can read the number of requests in the system. With no deadline it reproduces `sched/sim.py` exactly (`test_dsim.py`).
* **Accuracy**: recorded answers (`data.py`).
  * `reason` = GSM-Symbolic (600 runs, 100 problems) + MMLU-Pro (480 runs, 120 problems): the real forced answers at 250 / 500 / 1000 / 2000 / 4000 thinking tokens, their real length, the greedy no-thinking answer. "No deadline" means the recorded cap of 8192 thinking tokens.
  * `long3k` and `longfull` = LongBench, 300 questions, 25% context (3.2k tokens) and full document (12.6k): **no forced answers exist, so a cut request gets the no-thinking answer of the same context. This is a lower bound on accuracy.**
* **Policies**
  * S, static: fixed deadline (0 = no thinking … none), early exit "two consecutive probes agree" with every probe token charged (optionally capped), and every random mixture of two of these in 10% steps.
  * L1, load-dependent at admission: mode A below n requests in system, mode B from n; A and B are any two static policies, n in {4, 8, 12, 13, 16, 24, 48}.
  * L2, load-dependent while running: the deadline is re-read at every checkpoint, two or three levels by requests in system; also early exit plus such a deadline.
  * Hindsight oracle (cheapest stopping point with the best recorded answer).
* **Load**: rho = arrival rate / saturation throughput of the server without a deadline (0.078, 0.153, 0.064 req/s). rho 0.5–4.0 (reason) or 0.5–3.0 (LongBench). Poisson, and bursts (rate x2.5 for about 300 s, x0.4 for about 750 s, same mean).
* **Protocol**: 8 seeds, 3000–4000 requests each, the same arrivals and questions for every policy. Problems are split in two halves; per family the cheapest policy with accuracy >= (no deadline − target) is chosen on one half and scored on the other, both directions pooled. Intervals are 95% bootstrap over seeds (latency) and problems (accuracy).
* **Control for the queue argument**: each load-dependent policy is also compared with the same cuts made at random times with the same frequency, which has the same expected accuracy by construction.

About 0.8 million simulated runs. Scripts: `run.py sweep`, `run.py select`, `report.py`, `waitshare.py`, `subsets.py`. Full tables: `results/tables-reason.md`, `results/tables-long3k.md`, `results/tables-longfull.md`.

## 3. Results

### 3.1 A static policy already removes the queue

Reasoning pool, Poisson, both halves, score / mean latency (s):

| policy | rho 0.5 | rho 0.95 | rho 1.5 | rho 2.0 | rho 3.0 |
|---|---|---|---|---|---|
| no deadline | 0.835 / 122 | 0.835 / 360 | 0.835 / 6727 | overloaded | overloaded |
| fixed 2000 | 0.824 / 70 | 0.824 / 75 | 0.824 / 92 | 0.824 / 1255 | overloaded |
| early exit (probes charged) | 0.828 / 54 | 0.828 / 57 | 0.828 / 64 | 0.828 / 160 | overloaded |
| no thinking | 0.795 / 17 | 0.795 / 17 | 0.795 / 17 | 0.795 / 17 | 0.795 / 18 |
| hindsight oracle (overstated) | 0.903 / 18 | 0.903 / 18 | 0.903 / 19 | 0.903 / 19 | 0.903 / 20 |

* For the cheapest static policy within 1 point of no deadline, waiting is 0% of latency up to rho 1.1, 1% at 1.5, 12% at 2.0 (`waitshare.py`). With no deadline it is 59% already at rho 0.95.
* The whole range from full thinking to no thinking is 4.0 points here, about the size of the noise. Every "equal accuracy" comparison on this pool lives inside ±2 points.
* LongBench (lower bound): fixed 500 gives 0.586 vs 0.614 (3k) and 0.619 vs 0.640 (full) at 26 s vs 213 s and 57 s vs 239 s mean latency at rho 0.95.
* The oracle headroom is in which request needs thinking, not in when to cut. Per-request selection was killed in earlier rounds, and this oracle takes the best of up to 7 noisy outcomes.

### 3.2 Load-dependent against the best static policy, held out

Cells where the static pick is not in runaway overload (static latency < 600 s). Ratio = load-dependent / static latency; below 1 is better. "Win" = ratio <= 0.85, interval below 1, accuracy interval not entirely below 0; "lose" is the mirror.

| workload | arrivals | family | mean latency: median ratio (win / lose / cells) | p95: median ratio (win / lose / cells) | vs random cuts, mean (median) |
|---|---|---|---|---|---|
| reason | Poisson | L1 admission | 1.11 (1 / 9 / 31) | 0.97 (0 / 4 / 31) | 0.99 |
| reason | Poisson | L2 running | 1.22 (0 / 19 / 31) | 0.97 (0 / 6 / 31) | 0.99 |
| reason | bursts | L1 admission | 1.04 (3 / 4 / 30) | 0.87 (11 / 2 / 27) | 0.91 |
| reason | bursts | L2 running | 1.14 (1 / 12 / 30) | 0.91 (8 / 1 / 27) | 0.62 |
| long3k | Poisson | L1 admission | 1.02 (1 / 4 / 27) | 0.97 (2 / 0 / 26) | 0.98 |
| long3k | bursts | L1 admission | 0.87 (3 / 1 / 22) | 0.76 (5 / 0 / 16) | 0.82 |
| long3k | bursts | L2 running | 0.93 (5 / 5 / 22) | 0.86 (7 / 2 / 16) | 0.80 |
| longfull | Poisson | L1 admission | 0.99 (4 / 2 / 24) | 0.91 (5 / 1 / 23) | 0.94 |
| longfull | bursts | L1 admission | 0.89 (6 / 0 / 17) | 0.80 (3 / 0 / 9) | 0.89 |
| longfull | bursts | L2 running | 0.96 (2 / 4 / 17) | 0.86 (4 / 1 / 9) | 0.86 |

Typical cells, bursts, L1 against static (held out):

| workload | rho | target | static: score, latency | L1: score, latency | ratio | score difference (points) |
|---|---|---|---|---|---|---|
| reason, mean | 0.95 | 1.0 | 0.806, 98 s | 0.809, 86 s | 0.87 [0.84, 0.90] | +0.3 [−0.2, +0.9] |
| reason, mean | 1.5 | 2.0 | 0.802, 102 s | 0.803, 82 s | 0.81 [0.77, 0.85] | +0.1 [−0.4, +0.6] |
| reason, p95 | 0.95 | 1.0 | 0.808, 252 s | 0.810, 178 s | 0.71 [0.67, 0.75] | +0.2 [−0.3, +0.8] |
| long3k, mean | 0.95 | 3.0 | 0.585, 174 s | 0.582, 126 s | 0.73 [0.69, 0.78] | −0.3 [−0.5, −0.1] |
| longfull, mean | 0.95 | 2.0 | 0.612, 569 s | 0.612, 435 s | 0.76 [0.68, 0.92] | 0.0 [−0.5, +0.4] |

Reading:

* **Poisson: nothing.** Load-dependent rules are equal or worse (on the reasoning pool 9 and 19 losing cells against 1 and 0 winning). Against random cuts of the same frequency the gain is 1–6%: timing the cuts by queue state has almost no force when arrivals are steady.
* **Bursts: a modest gain, mostly in p95.** Admission switch, median p95: −13% (reasoning), −24% (LongBench 3k), −20% (full document). Median mean latency: +4%, −13%, −11%. A clear win in a minority of cells (3–6 of 17–30 for the mean, 3–11 of 9–27 for p95).
* **Cutting running requests is worse than switching at admission.** L2 / L1 mean latency under bursts: median 1.07 (reasoning), 1.03 (long3k), 1.02 (longfull); L2 is better by more than 3% in 4 of 30, 6 of 22 and 5 of 17 cells. On LongBench L2 is handicapped by the lower bound (the thinking is thrown away), so only the reasoning pool is a fair test of this point.
* **No threshold follows from the step law.** The law says a free slot costs almost nothing, so the natural rule is "cut only when a request is waiting" (n >= 13). The tuned picks do not agree: n = 13 is chosen in 0–5 of 34–62 picks per workload and arrival pattern; n = 4 dominates under Poisson (the pick then behaves like a static mixture) and picks spread from 4 to 48 under bursts.

### 3.3 One configuration for a load that changes

Equal time at rho 0.5 / 0.8 / 0.95 / 1.1 / 1.5, one configuration for all of it, held out, L1 against static:

* reason, bursts: ratio 0.68 [0.59, 0.81] at target 0.5 and 0.55 [0.46, 0.66] at target 1.0 (176 s to 96 s at 0.806 vs 0.809); 0.86–1.05 at looser targets. Poisson: 0.89–1.21.
* long3k, Poisson: 0.21–0.25 at targets 2–3 (226 s to 47 s at 0.586 vs 0.587); longfull, Poisson: 0.40–0.70.

These are large, and they are not a method. The static policy is forced to use one cap for loads on both sides of its own saturation point; any feedback on load fixes that, including an operator's table of caps per load, which is what 3.2 tests. This is the result LASER and CALM-MAS already report.

### 3.4 Against the bar set in the task

"A load-dependent rule beats the best fixed deadline and the early-exit baseline at equal accuracy by a clear margin, and not only because any cap helps at overload."

* Steady load: not met in any workload.
* Bursts: partly met for p95 (−13% to −24% median), not for the mean on the reasoning pool. The gain exists only where the best static policy still has a queue, so it is the overload effect.
* Novelty of what is left: none (admission switch = CALM-MAS, load-scaled budget = LASER).

## 4. Candidates, ranked

### 1. Benchmark result, not a method: "load-aware thinking budgets need moving load; under steady arrivals the best static budget is as good"

* Mechanism: compare a load-dependent switch with the best static policy at equal held-out accuracy, under Poisson and under bursts, on a multi-slot batched server.
* New against the closest papers: LASER compares only with two fixed thresholds on a single-server FIFO model and reports 17–38% under Poisson; CALM-MAS has no equal-accuracy baseline. Our simulation says 0% under Poisson and 4–27% under bursts once the baseline is the best static budget. Also new: in-flight cuts lose to admission switching (CALM-MAS leaves this open).
* Evidence: section 3.2. Simulation only; LongBench accuracy is a lower bound.
* Cheapest GPU check, about 3 hours: LongBench 3k, 600 requests per arm at about 0.17 req/s (rho 1.1), one bursty and one Poisson trace, two arms: "deadline 500 with no-thinking fallback" and "switch from deadline 500 to no thinking when 24 or more requests are in the system". Kill if the bursty p95 ratio is above 0.9 or the Poisson ratio is below 0.9.
* Probability that it holds on the live server: 60%. Probability that it counts as the project's new method: under 5%, because it is a measurement that qualifies someone else's method.

### 2. Load-dependent admission switch as a gateway feature

* Mechanism: below n requests in system use the accurate mode (early exit or a loose deadline), from n use the cheap mode (tight deadline or no thinking).
* New: nothing. It is CALM-MAS with a queue-length signal instead of TTFT, and LASER's budget rule.
* Evidence: −13% to −24% median p95 under bursts; 0.55–0.68 for one configuration over a moving load on the reasoning pool.
* GPU check: the same run as candidate 1.
* Probability new and confirmed: 3%.

### 3. In-flight truncation by queue length (the gap the literature leaves)

* Mechanism: when a queue forms, running requests past a depth are forced to answer at their next checkpoint.
* New: yes on a real batched engine (CALM-MAS and Weir exclude it); the optimal form is Hopp's theorem.
* Evidence: against it. Better than the admission switch in only 4 of 30 burst cells on the reasoning pool, never better than static under Poisson (0 wins, 19 losses of 31). Forced answers after partial thinking are weak value: no thinking scores 0.795 in 17 s, a forced answer at 500 tokens 0.800 in 28 s.
* GPU check: none recommended.
* Probability new and confirmed: 5%.

The one GPU item I would run regardless of this idea, about 30 minutes: forced answers on LongBench with the 3000-token context at 350 / 500 / 700 thinking tokens (300 questions, three short requests each). It replaces the lower bound and tells whether a plain fixed 500-token deadline is free on long documents (lower bound: −2.1 to −2.8 points for 4–8x lower latency near saturation). That is a static, known technique, but it is the largest practical effect in this study.

## 5. Killed, and why

| idea | why |
|---|---|
| Thinking deadline as a function of queue length, steady load | Median ratio 0.99–1.11 against the best static policy; 1–6% against random cuts of the same frequency. The best static policy has no queue to shorten. |
| The same, applied to running requests | Worse than switching at admission (median 1.02–1.07); the only fair test (reasoning pool) has 0 wins and 19 losses under Poisson. |
| Early exit plus a load-dependent deadline on top | Picked alone, held-out mean latency is 1.33x (Poisson) and 1.44x (bursts) the static pick on the reasoning pool, median over cells; best cell 1.00 (`subsets.py`). |
| Three load levels instead of two | Slower than two levels in every workload: median ratio to static 1.65–1.82 vs 1.32–1.37 (reasoning), 1.04–1.40 vs 0.97–1.04 (long3k), for about +1 point of score (`subsets.py`). |
| Threshold derived from the step law (cut only when someone waits, n >= 13) | Tuned thresholds scatter from 4 to 48; n = 13 picked in 0–5 of 34–62 cases. |
| "Any novelty left in load-aware budgets" | LASER (budget and threshold from active requests), CALM-MAS (real engine, admission), Weir (in-flight, search), Hopp 2007 (optimal queue-length cut-off). |
| Oracle headroom as a target | 0.903 at 18 s is the best of up to 7 noisy outcomes per question and needs per-request foresight, already dead in earlier rounds. |

## 6. Limits of this study

* Simulation: the simulator is within −12% to 0% of recorded wall time on replayed runs; live probes and forced answers may cost more than modelled (slot pinning, prompt re-evaluation).
* One burst shape, 8 seeds, one server size (12 slots), one model.
* LongBench accuracy after a cut is a lower bound; the reasoning pool's "no deadline" is capped at 8192 thinking tokens.
* Policies are picked per load on one half of the problems; the held-out accuracy of every family lands about 2 points below no deadline even for a 0.5-point target, so the targets are nominal. The comparison between families is still at matched held-out accuracy (differences within ±1 point in almost all cells).
* Literature: arXiv API and Semantic Scholar were rate-limited for the sub-agent; December 2026 papers with other vocabulary may exist.
