# Round 4 brief: a novelty that survives

Read `scratch/explore/BRIEF3.md` first: setup, measured facts, rules of evidence and the output format are unchanged. This file only lists what changed and what round 4 is for.

## What happened since BRIEF3

* 22 method ideas have been tested and none survived. The full table is in `changelog.md`, sections "Mapa: co sprawdzone, co nie", "Część B i notatki: wyniki", "„Ciepły budżet"", "Stan po trzech rundach" (Polish; M = dead in data, Z = taken in the literature, S = weak). Agent reports: `scratch/explore/*/findings.md`.
* Confirmed on 300 fresh questions: about 3000 retrieved tokens are as good as the full document for the thinking model (F1 0.596 against 0.596), wall time 2.5x shorter at 12 workers. "A token budget beats a ratio" did not replicate.
* Notes written by the model, then thinking on the notes, on a stock server: F1 0.634 against 0.642; core idea published (Closed-Book Thinking, arXiv 2612.28085).
* Keeping a subset of the KV cache (`n_cache_reuse`) instead of resending the same passages as text: same accuracy as text, saves about 1 s per question. Dead as a method.
* Load-dependent thinking deadline: published (LASER 2606.31580 and others) and no gain over the best fixed budget under Poisson arrivals.
* A cost-model configurator was vetted earlier (`scratch/explore/vet-configurator/findings.md`): the step law in this form is published, the optimum is monotone, "not a paper".
* KV-cache quantisation gave only +8% decode speed at 12 streams with 8.3k tokens each, although published byte-traffic models predict about 2x. A clean re-measurement (f16 / q8_0 / q4_0 at 1, 4, 12 slots, five context sizes) is running now; results will be in `output/explore/kvprec.jsonl`.

## Why round 4 is different

Rounds 1-3 generated clever gateway tricks for single-shot question answering and then found them published or inside the noise. Do not do that again. Each round-4 agent has one generator that was not used before; stay inside it.

The supervisor of this work accepts any defensible novelty: a method, a new evaluation protocol, a corrected model, a negative result with a reusable tool. Rank by "new AND confirmable on this machine", not by how clever it sounds.

## Hard limits

* A GPU test is running. Do NOT send requests to local servers (ports 8101-8103); do not touch docker, tmux or other processes. CPU-only analysis and literature work. If you need a GPU measurement, specify it exactly (command, arms, questions, expected time) and the main session will run it.
* Write only inside your own folder `scratch/explore/<your name>/` (scripts + `findings.md`). Put downloaded PDFs into `papers/` and large generated data or source checkouts into `results/` inside your folder (both are git-ignored). Do not edit anything else.
* Never put personal, user, machine or project names into web queries or request headers; generic technical queries only.
