# The sweet spot: brief of the search (research-v4)

State on 2026-12-30 16:12 UTC, after round 164. This file is the live state of `research-v4`. Keep it short, current and contradiction-free; full history from rounds 1-158 (Wikipedia multi-hop, b12444, recipe P, and all 115 old entries) is archived in `ideas/archive-sweetspot-r143.md`.

Common reference setting: ASUS Ascent GX10 (NVIDIA GB10, 128 GB unified memory, ~240 GB/s decode bandwidth), llama.cpp `stock-b13793` with DFlash2 draft head (`--kv-unified -b 2304 -ub 768 --cache-ram 0`), Qwen3-8B Q8_0, 12 workers, cross-encoder `bge-reranker-v2-m3-Q8_0.gguf` (port 8104), embedder `bge-m3-Q8_0.gguf` (port 8103). Intervals are 95% paired bootstrap over questions.

## 0. What changed in research-v4 (lessons from rounds 144-158)

Rounds 144-158 proved that the sweet spot holds outside Wikipedia, **but exposed why the loop stalled**:
1. **No headroom on single-fact QA.** On 9 of 9 mapped workloads (`loogle`, `locomo`, `covid`, `cuad`, `meet`, `gov`, `longmem`, `ldep` terse), the published stack `BM25 -> bge-reranker-v2-m3 -> 500-1500 tokens + chunk headers` already matches or beats the full document. The oracle ceiling (`gold-500`) over `ce-500` is only **+2.5 points** on articles and **+3.1** on conversations — below the 3-point noise floor.
2. **Terse mode erased the re-read tax.** With terse 50-token answers on 500 tokens, LLM generation takes only **0.29 s** while the selector takes **0.21-0.78 s**. The original re-read tax (`step_ms = 36.1 + 0.34k + 0.629kC`) lives where **thinking is needed** (500-2000 output tokens) on long contexts (>=12k-100k tokens) under concurrency (12 slots).
3. **Round 158 is withdrawn from the recipe.** Prefilling `Reasoning: The answer stands at ...` worked only on a synthetic subtask (`logq`: copying raw dataset evidence annotations), **hurt real QA (`loogle`: -3.4 F1)**, lost to bare line retrieval on conversations, and added nothing on contracts. Do NOT spend `sealed` sets on it.

4. **Rounds 159-162 were opened on 2026-12-30 by the session before v4** (entries in `changelog.md`, rows under `output/explore/sel/`). They are closed by the v4 rules; the next new round is 163. Rounds 160-161 hold the best open lead of the search (section 6, first row): a selector on contracts, the dataset's own task, where the ceiling passes Gate 0.

**The two regimes with real headroom in v4:**
* **Regime A (True Class B — accuracy via better selection):** Original tasks (with `thinking=true` where thinking helps) where the **active baseline** (`BM25 -> bge-reranker-v2-m3 + headers`, best fixed budget) loses **>= 8 points** to the full document or gold oracle, while beating both blind arms (`lead`, `random`) by >= 5 points. Examples: contracts (`cuad`), multi-piece dependencies with thinking (`ldep`), LongBench-v2 (32k-128k), repo-level code QA, state-update / contradiction documents, multi-turn agent trajectories.
* **Regime B (Engine KV Selection — time under re-read tax):** Long-context tasks where **thinking is required** (>= 500 output tokens, thinking beats terse by >= 5-8 points) at 12 concurrent slots, where KV re-reading dominates total server time (>= 40% of wall). Selection moves **inside `llama.cpp`** (in-place KV block shedding after prefill or after the first $T$ thinking tokens, guided by the model's own attention), avoiding both a second prefill and an external embedder.

## 1. The map of workloads (reference: active baseline & oracle ceiling)

Class is judged against the **active baseline** (best known fixed single-pass selector: `BM25 -> cross-encoder + headers` at 500-1500 tokens), NOT only the old 3000-token `bge-m3` rule:
* **Class A (saturated for accuracy):** active baseline beats blind arms by >= 5 points and oracle/full ceiling over active baseline is < 8 points. Only viable if a method cuts **>= 30% of total server time (selector + LLM)**.
* **Class B (true accuracy room):** active baseline beats blind arms by >= 5 points AND full document or gold oracle beats active baseline by **>= 8 points**. Primary target for selection methods.
* **Class C (shortcut / no selection effect):** a blind arm comes within 5 points of selection (e.g. Wikipedia multi-hop). No claim allowed.

| workload (original task) | doc tokens | mode | full doc | rule 3000 | active baseline (`ce` + header) | blind (`lead` / `rand`) | oracle ceiling over active | class | status for v4 |
|---|---|---|---|---|---|---|---|---|---|
| `cuad` (contracts, copy clause) | 15k | terse | 0.651 | 0.641 | 0.560 (`ce-500`), 0.587 / 0.622 / 0.658 (`hl-500/1000/1500`) | 0.345 / 0.361 | **+15.1** over `ce-500` (`gold-500`: 0.711); **+5.3 to +9** over `hl-1500/1000` | **B at 500-1000** / A at 1500 | **QUALIFIES** (needs 30-error taxonomy first) |
| `ldep` (LooGLE longdep, 2-7 pieces) | 26k | terse / **think** | 0.393 (8B terse) / **0.424-0.453 (30B-A3B think, two runs, 9.6 s)** | 0.361 / 0.363 (8B) | 0.354 (`ce-1000`, 8B terse) / 0.419 (`cp-3000`, 30B-A3B think, 6.85 s) | 0.284 / 0.258 | full over `cp-3000`, both 30B-A3B with thinking: **+0.5 [-4.5, +5.7]** (second run; the first gave +3.4 [-1.0, +7.9]); `gold-1000` 8B think 0.437 | A | mapped with thinking on 2026-12-30: below Gate 0; the earlier +7.5 was one run |
| `evi` (clinical papers, Evidence Inference 2.0; own task: label + the sentence that says it) | 11k | terse | 0.909 | 0.906 | 0.852 / 0.908 / **0.916** (`w-500/1000/1500`) | 0.809 / 0.825 at 3000; 0.413 / 0.434 at 250 | about 0 (full below `w-1500`) | A (saturated) | time only: CPU profile `bs-1000` 0.545 s against 0.820 s of `w-1000`, label -1.3 [-4.3, +1.7] (not inside -3) |
| `kle` (Kleister Charity: annual reports of UK charities, total income / spending; standing questions; `bkle.py`) | 16k | terse | **0.560** (6.2 s) | **0.523** (evidence 0.943; 1.985 s) | 0.317 / 0.423 / 0.430 (`cp-500/1500/3000`), 0.350 (`w-500`) | 0.020 / 0.043 at 500 | gold row in the view 0.443-0.463 at 500: +0.7 [-2.7, +4.0] over the profile `bs-500` 0.437 (0.338 s) | A against the plain rule (full +3.7 [-1.0, +8.7]) | the gold row is no ceiling: the reader needs the table around it; the 8B copies last year's column; the plain rule beats every cheap arm: bge-m3 finds the tables, BM25 + cross-encoder does not |
| `dfq` (DocFinQA: whole 10-K reports, FinQA numbers; `bdfq.py`) | 100k | terse / think | does not fit | *pending* | 0.51-0.55 / **0.595** / 0.570 (`cp-500/1000/3000`) | evidence 0.01-0.05 | +5.8 [+2.3, +9.4] (`gold-1000` 0.654; thinking 0.654 too) | A / B edge (below 8) | more context hurts (3000 below 1000); 30B-A3B: gold 0.667, `cp-1000` 0.605: same gap |
| `loogle` (articles, 1 fact) | 18k | terse | 0.569 | 0.542 | 0.563 (`ce-500`), 0.596 (`none` allowed) | 0.257 / 0.247 | +2.5 | A (saturated) | Do NOT ideate accuracy here |
| `locomo` (dialogues, 1 fact/date) | 22k | terse | 0.448 | 0.422 | 0.501 (`ce-500` + session date header) | 0.210 / 0.151 | +3.1 (lists cat-1: full 0.52 vs ce 0.34) | A (saturated) | Do NOT ideate accuracy here |
| `covid` (papers, 1 fact) | 11.5k | terse | pending | 0.398 | 0.438 (`ce-500`) | 0.203 / 0.242 | <3 | A (saturated, small N) | Do NOT ideate here |
| `longmem` (assistant chats, 20k) | 20k | terse | pending | 0.546 | 0.617 (`user-shelf` 500, TAKEN: MemPalace) | 0.277 / 0.208 | small overall; check `knowledge-update` subset | A (overall) | Check `knowledge-update` / `longxl` (106k) |
| `meet` (QMSum specific, judge) | 14k | terse | 0.562 | 0.530 | ~0.53-0.54 | 0.409 / 0.409 | +3.2 | A (saturated) | Do NOT ideate accuracy here |
| `gov` (GovReport-QS, judge) | 13k | terse | 0.326 (F1) | 0.314 (F1) | 0.657 / 0.686 / 0.697 (judge 500/1000/1500) | 0.294 / 0.268 (F1) | small | A | Low priority |
| Wikipedia multi-hop (`LongBench`, `sweetspot/*`) | 6-17k | terse / think | 0.596 (old) | 0.627 / 0.663 | `lead` 0.644-0.663 (ties rule!) | beats rule | N/A | **C** | Reference only; never decides acceptance |

*(Synthetic evidence-copying subtasks `logq`, `locq`, `covq` from rounds 153-158 are excluded from the claim table; see section 0.)*

## 2. Priority queue: finding True Class B & Thinking workloads (do BEFORE ideation)

Every workload below is chosen because independent passage-question similarity $s(p_i, q)$ structurally fails there, or because long thinking creates a real re-read tax:

1. ~~`ldep` with thinking~~: mapped on 2026-12-30, class A.
2. **LongBench-v2: partly mapped** (`datasets/sel/lbv`, 137 questions with documents of 24-150k characters, Qwen3-8B thinking, 2026-12-30): `cp-3000` 0.365; full document 0.333 on the 69 questions run before the time limit, paired -7.2 [-18.8, +5.8]; chance is 0.25. No sign that the 8B uses the full document here; too few questions for a verdict. Scorer `scratch/sel/lbvsc.py` (`zai-org/LongBench-v2`, 503 multiple-choice questions on 32k-128k contexts: code repo understanding, long dialogue history, structured data, single/multi-doc reasoning): download, check length distribution and shortcut (`lead`/`random`), run `full` vs `rule-3000` vs `ce-1000` with `thinking=true`. High probability of **Class B (+10 to +25 pts for full over RAG)** AND strong re-read tax!
3. **Repo-level Code QA / localization** (LongBench-v2 Code subset, or RepoQA / CrossCodeEval): definitions, types, and callees lack lexical overlap with the question; non-LLM AST/symbol/import dependency closure is a clean structural selection lever.
4. **State-update / contradiction / claim verification over full long documents** (LongMemEval `knowledge-update` & `multi-session` at full 106k haystack `longxl`, NoCha / NovelQA / BABILong): similarity selects stale facts equally with overriding updates, or misses counter-examples.
5. **Multi-turn agent / tool-use trajectories** (where old tool outputs bloat the prompt and break prefix caching if edited carelessly — high re-read tax across turns).
6. **Optional second model (if Qwen3-8B is too weak on `full` to open a Class B gap):** this machine has **128 GB unified memory**. A stronger reasoning model (e.g. `Qwen3-32B-Q4_K_M` or `Qwen3-30B-A3B` MoE) can run here if 8B fails to utilise long contexts on LongBench-v2 / `ldep` (confirm with a small 50-question probe before downloading/switching).

## 3. Active baseline & server clocks (`stock-b13793` + DFlash2 head, 12 workers)

Any candidate must beat the **complete line** of known parts on its workload, with **selector time included**:
* **Fast published selector:** `BM25 (best part of query) -> bge-reranker-v2-m3` on lines (~40 words) or passages of top 20-30 BM25 hits, with inherited section/session header prepended before ranking:
  * Clocked selector cost (12 concurrent, solo GPU): `BM25` ~0 s; reranker on 20 passages **0.09-0.12 s**; 30 passages **0.14-0.19 s**; lines of 20-30 passages **0.14-0.26 s**; reranker on all passages **0.81 s**.
  * Cold document embedding (`bge-m3`): **0.42 s** (12k) to **0.57-0.78 s** (15-22k) to **~4 s** (106k).
* **LLM answer cost (terse, DFlash2 head, `--cache-ram 0`):** 500 tokens **0.29-0.50 s**; 1000 tokens **0.65-0.71 s**; 1500 tokens **0.82-0.84 s**; 3000 tokens **1.15-1.47 s**.
* **LLM answer cost (thinking, DFlash2 head, `--cache-ram 0`):** 3000 tokens ~**3.1-3.2 s** (700 output tokens); full 12-26k document at 12 slots: **2-5x slower** due to `step_ms = 36.1 + 0.34k + 0.629kC`.
* **Best fixed prompt/answer arms (published, not selection):** question before and after text (`qboth`), 1-line question decomposition (`form`), `"none"` refusal allowed + `"..."` gap markers, session date / clause heading prepended to every unit, user-turn shelf on assistant chats (MemPalace).

## 4. Current recipe

**Active Baseline** (no accepted element of ours in v4).
* **Standing questions** (one question form asked about many documents): the CPU profile `bs` (`scratch/sel/live161.py`: imagined sentences + the reader's own quotes, slots by BM25, neighbour bonus) is a fixed arm made of published parts. Tuning questions, live clock: `cuad` 34% less server time than `w-1500` at +1.7 [-1.2, +4.5]; on `evi` 34% less than `w-1000` but -1.3 [-4.3, +1.7] on the label, which does NOT pass the -3 bound there. **Unseen questions (2026-12-30): `cuad` acc3 +3.9 [+0.5, +7.2] over `w-1000` at 18% less time; `evi` acc1 label +1.3 [-2.0, +4.6], quote +4.2 [+1.4, +7.1] at 34% less.** On `evi` BM25 alone is cheaper still (0.462 s) and not clearly worse. On `kle` the plain rule (bge-m3, 3000 tokens) is more accurate (0.523 against 0.437) and 6x dearer.
* **Tables with a column of last year:** leaving the last amount of every row out of the view (`dl`) gives +3.4 [+0.3, +6.6] on `kls` (652 questions): fewer cells beat the gold row.
* Round 158 (prefilled ranking pointer) is **withdrawn**.

## 5. The 10 hard walls (synthesis of rounds 1-158)

Every candidate must name which wall it could hit and concretely why its mechanism avoids it:
1. **No headroom over `ce-500`:** On single-fact QA, `BM25 -> cross-encoder + header` is within 2-3 points of the gold oracle. Do not look for accuracy gains where oracle headroom < 8 points.
2. **Evidence recall != answer F1:** Raising evidence recall by +5 to +20 points yields only +1 to +2 F1 on meetings, reports and terse `ldep` (slope ~0.1); only strict extraction (`cuad`) has slope ~0.35-0.4.
3. **Pre-reading score thresholds fail:** Setting budget or early-exit from retriever/reranker scores or margins (`Adaptive-k`, `RePAQ`, rounds 152-153) loses to or ties fixed-budget mixtures; missing evidence sits deep in the rank tail.
4. **Control arm ties:** Plain published rules (prepending the header before reranking, cutting the template, fixed budget, plain `ITER-RETGEN` 2nd fetch) beat complex scoring tweaks in ~50% of tested rounds.
5. **The model cannot judge sufficiency:** Self-verdicts, refusal (`"none"` catches only 23% of empty views), and early-stop rules on selected views stop too early or lose accuracy (-4.3 pts on partial views).
6. **Extra calls eat the saving:** A 1.7B reader (0.55 s), cold `bge-m3` embedding (0.57-0.78 s), or slot save/restore (3.3 s) costs as much as reading 1000-3000 extra tokens directly.
7. **Damaging or hiding KV hurts:** Removing function words, showing 15-word stubs, copying approximate FFN rows (r117), or evicting the whole document mid-thought (LookAway) loses 3-10 points.
8. **Second hop needs generated text:** Before reading, the question does not resemble the bridge entity; only text or attention produced *after* reading finds it (71% vs 33%).
9. **Small tuning gains vanish on fresh questions:** Lower CI bounds under +1.0 point shrank below zero 3/3 times (rounds 8, 117, 141); tuned thresholds shrank from +8.0 / +1.6 to +2.7 / -0.3 (rounds 153-154).
10. **Crowded gateway RAG:** Simple 2-line gateway heuristics over BM25/reranker/prompts are almost all published (0/135 FREE in rounds 1-158). Real novelty lives in **document structure / cross-unit dependencies**, **engine-level KV/attention selection under concurrency**, or **resolving real system collisions**.

## 6. High-potential observations & leads for v4

| lead / observation | measured basis | regime | status |
|---|---|---|---|
| **Rounds 160-161: the same question asked about many documents selects its own lines (question history / question profile)** | The server keeps the model's OWN earlier answers to the same question form in OTHER documents (no gold) as word statistics (log odds of a word in those answers against all lines seen); a line is scored by the weights of its words. No reranker, no embedding, no GPU in the selector. Round 161 adds a prior: once per question form the 8B writes 6 imagined answer sentences (152 tokens), which later answers outweigh. `cuad` tune 313, own task, history from 26 other contracts: history alone `hs-500` 0.591 against `w-500` 0.534 = **+5.7 [+2.4, +8.9]**, against `w-1500` 0.595 = -0.4 [-3.1, +2.4]; profile `bp-500` 0.600 = **+6.6 [+3.6, +9.6]** over `w-500`, +0.5 [-2.3, +3.3] against `w-1500` at **0.47x of the total time** (0.49 s against 0.83 + 0.21 s); `bp-1500` 0.626 = +3.2 [+0.5, +5.9] over `w-1500`; over history alone only +0.9 [-1.0, +2.9]. Controls: QUEST with bge-m3 embeddings 0.509 (+8.2 [+5.0, +11.4] for `hs`), the history of another question 0.123, blind `br` 0.089, `bl` 0.075. Evidence kept at 500 tokens: profile 0.784, history 0.753, recipe 0.646; with 0 / 1 / 2 / 4 / 8 / 16 earlier contracts 0.651 / 0.692 / 0.717 / 0.720 / 0.753 / 0.783. | fixed arm | **CLOSED as a fixed arm (2026-12-30 14:20): a tf-idf logistic regression (AutoTAR) and one on bge-m3 (Task Cascades) fed with the same quotes tie it; the published history does the work. Live clock with the selector: `cuad` `bs-1000` 0.612 / 0.715 s against `w-1000` 0.580 / 0.902 and `w-1500` 0.595 / 1.088.** Before that: tuning questions only. Prior art: round 160 **TAKEN** (QUEST 2507.06515 + Contract Discovery 1911.03911 + RSJ weights: the history is a published part); round 161 **NARROW** (CSQE 2402.18031, QUEST; left: a fixed weight of imagined sentences that the reader's own quotes outweigh document by document). Owed: the live run from an empty memory (`scratch/sel/online.py`, rows `output/explore/sel/online.jsonl`), the acceptance on `cuad` acc3 (261 untouched; history from tune + acc1 + acc2) and on `evi` acc1 / acc2 (offline there: evidence at 250 tokens 0.680 against 0.578 for the recipe). Limit: works only where one question form is asked about many documents (41 forms in `cuad`). Round 162 (rejected lines as negatives) ended offline: it hurts by 1.2-4.5 points of evidence. |
| **In-place KV shedding after 300 thinking tokens (round 164, `engine/shed.patch`)** | `ldep` 170 questions, 30B-A3B, 12 slots: blocks chosen by the thought 0.420 / 8.76 s; document withdrawn after 300 tokens 0.423 / 7.03 s; 3000 tokens as text 0.419 / 6.85 s, as KV cells of the cached document 0.426 / 6.99 s; full document 0.424 / 9.64 s | Regime B | **FAILED (control):** kept blocks add nothing over withdrawal; the patch works and stays for later. Reopen only where full + thinking beats selection by >= 8 points and thoughts are > 2000 tokens |
| **Contracts (`cuad`) still have +15.1 oracle headroom over `ce-500` (+5-9 over `hl-1500`)** | `gold-500`: 0.711 vs `ce-500`: 0.560, `full`: 0.651 (`map.jsonl`). A `miner` counted the gap on 2026-12-30 (next three rows); the 30 failures were not yet read by hand. | **Regime A (`break-deep`, `structure`)**: run 30-error taxonomy first (defined terms? cross-section references? amendments? negative clauses?). | **Untested — top priority for `miner`** |
| **`cuad` after the profile (150 tuning questions, 30 failures read by hand, 2026-12-30)** | gold-500 minus `bp-1500` +6.0 [2.1, 9.5], by recall only +3.0 [-0.9, 6.6]; full minus `bp-1500` +0.1; `one-1500` (cross-encoder on ALL passages, 0.81 s) 0.658 ties `bp-1500` 0.651. Left at 1500 tokens: clause absent 29%, cut or partial 21%, over-copying 27%. Missing lines adjoin kept ones (55-57% against 10%), worth about 2 points. | below Gate 0 for accuracy | **closed for accuracy ideation**; the profile's case is time (no neural selector) |
| **`cuad`: a flat cross-encoder curve (score of rank 1 minus rank 20 < 4.05) holds nearly the whole gold-ce gap** | `gold-500` minus `ce-500`, flat minus steep: +20.5 [6.6, 35.4] / +25.3 [17.7, 33.3] (two halves of the contracts); 57% of the questions, 96% of the gap; full minus `ce-500` +15.9 on flat, +0.4 on steep; `locomo`, same cut, +8.6 [2.4, 16.0]. When all gold is kept, gold minus `ce-500` is -0.4: the gap is absence of the clause, not reading (`scratch/sel/ideas/miner2/{l,n,s}.py`). | Regime A | observation, not used (wall 3: a score known before reading has not yet turned into a gain; rounds 160-161 repair the same questions with another signal) |
| **`cuad`, flat curve: the wrong kept passages speak of "either Party / the Parties", the answering clause uses the contract's own party names** | share of gold at ranks 1-5: names only 0.32 / 0.33, "party" only 0.04 / 0.08 (two halves); 163 other questions of the same contracts, AUC minus 0.5: names +0.107 [0.057, 0.154], "party" -0.056 [-0.100, -0.009]; one kind of document, the analogue failed on five others (`miner2/{o,p,q,s}.py`). | Regime A (`structure`) | observation, not used |
| **`cuad`: "there is no such clause" from the 8B marks a view without the clause, and a longer view repairs it** | `w-1500` minus `w-500`: refusal minus rest +10.6 [1.6, 20.9] / +23.2 [11.3, 36.0]; 11-17% of the questions, 33-60% of the gain; known only after the answer (`miner2/l.py`). | Regime A | partly round 149 (failed) |
| **`ldep`: questions that number their events reverse the rankers: BM25 finds more evidence than the cross-encoder** | evidence at 1000 tokens, BM25 minus cross-encoder: numbered +9.8 [1.4, 19.0], others -7.5 [-13.7, -1.1]; 20% of the questions, 73% of the gold-ce gap; 29-35 questions, answers with BM25 not measured (`miner2/{g,k,r}.py`). | Regime A | observation, not used |
| **`ldep` with thinking: the +7.5 and +9.9 ceilings were one run against a weak arm** | 30B-A3B, 170 questions: full document 0.424 (second run), `cp-3000` 0.419, document withdrawn after 300 tokens 0.423, KV view by the question 0.426 | none | **closed** |
| **Selector costs >50% of total wall time at 500 tokens, and `bge-m3` slows 2x at `-np 32 -ub 8192`** | `bge-m3` cold: 0.42 s (`-np 4`) -> 0.83 s (`-np 32 -ub 8192`); reranker 0.14-0.26 s vs LLM 0.29 s. | **Regime B (`systems-stack`, `investigator`)** | Open anomaly |
| **Collision `q8_0 KV` + DFlash2 (+16-24%)** | cause proven 2026-12-30: the MMA kernel copies the whole KV to f16 first (`leads-and-facts.md` §3) | Regime B | **closed**: published fix (draft PR #31802), at most 1.6-4.7% over f16 KV |

## 7. Question sets (`datasets/sel/`)

Documents never overlap between splits. **All `sealed` sets below are UNTOUCHED** — never run them before Step 8 (Confirmation):

* `cuad`: tune 313, acc1-3 304 / 306 / 261 (acc1+acc2 used by r153; acc3 used on 2026-12-30 for the arm check), **sealed 651 (untouched)**
* `evi`: tune 303 (89 papers), acc1 302 (used on 2026-12-30), **acc2 217 (unused)**, **sealed 650 (untouched)**; built by `scratch/sel/bevi.py` from github.com/jayded/evidence-inference
* `kle`: tune 300, **acc1 303 (unused)**, **sealed 782 (untouched)**; `kls` = the same charities, all reports by date: tune 652, acc1 650, acc2 500 (unused), **sealed 958 (untouched; its charities include those of `kle` sealed)**
* `dfq`: tune 309, **acc1 301, acc2 163 (unused; companies of tune, other reports)**, **sealed 572 + sealed2 708 (untouched, other companies)**
* `lbv` (LongBench-v2, documents of 24-150k characters): 137, probe only
* `ldep`: tune 183, **acc1 193 (unused)**, **sealed 348 (untouched; note <600, check source or pair with LongBench-v2)**
* `loogle`: tune 303, acc1-3 301 / 309 / 205 (acc1 used), **sealed 603 (untouched)**
* `locomo`: tune 391, acc1-2 320 / 156 (acc1 used; **acc2 156 unused**), **sealed 615 (untouched)**
* `narr`: tune 300, **acc1-11 300 each (unused)**, **sealed 660 (untouched)**
* `meet`: tune 151, **acc1 170, acc2 124 (unused)**, **sealed 564 (untouched)**
* `gov`: tune 303, **acc1-11 300 each (unused)**, **sealed 655 (untouched)**
* `longmem` (20k) / `longxl` (106k): tune 150 / 100, acc1 290 (used by r154) / **longxl acc1-2 170+170 (unused)**
* Offline helper: `rec(d, text)` in `scratch/sel/w.py`; cached scores under `scratch/sel/vec/`.
