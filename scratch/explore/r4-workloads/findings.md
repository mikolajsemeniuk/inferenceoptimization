# r4-workloads: new kinds of traffic on a slot engine with a thinking model

Date 2026-12-25. CPU only: literature (arXiv API, 14 keyword queries, 48 ids checked to exist), llama.cpp sources at tag b12444 (commit 47fe133, cloned to `results/llama.cpp`), step-law arithmetic, recorded runs. No request was sent to any local server. Everything marked "code" was read in the sources and not run.

## Verdict

No new method survives as a clean novelty. One protocol is worth a 40-minute GPU test because its effect would be large (law: 2.7x decode at 12 slots) and it reverses two earlier "dead" verdicts, but the idea behind it is published at engine level (Hydragen 2024, PAT 2025, "Read Once, Answer Many" 2026-11). Two further items are measurements, not methods. Multi-turn and agent serving is the most crowded area I have seen in this project: at least 25 titles from the last 6 months in the search results.

| # | candidate | kind | new AND confirmed |
|---|---|---|---|
| 1 | Slot forking: one shared copy of a document / system prompt for all slots of a stock llama-server, read once per decode step | protocol (method) | about 13-15% (confirmed about 50%, accepted as new about 25-30%) |
| 2 | Wall-clock exchange rate between re-reading and remembering, against the count model of "Think or Remember" | corrected model (measurement) | about 15% (confirmed about 75%, new about 20%) |
| 3 | Default idle-slot caching against pinned slots in agent loops | engine setting (measurement) | about 5% |

## What the engine does (b12444, code, not run)

| fact | where | consequence |
|---|---|---|
| Slot choice: `id_slot` if given (a busy one defers the request); else the idle slot whose cached prompt shares the longest prefix, if that is more than `--slot-prompt-similarity` (0.10) of the new prompt; else an empty slot, else the least recently used | `tools/server/server-slot-sched.cpp` 290-417 | A returning conversation finds its slot only if the slot still holds its tokens |
| `--cache-idle-slots` (default on, needs `--cache-ram`): at every launch of any request, every idle slot is copied to the host prompt cache and, with `--kv-unified`, cleared | `server-context.cpp` 1672-1685, 3004-3018 | With our flags a conversation that waits for a tool or a user while anybody else starts a request loses its slot and comes back through a state copy |
| Host prompt cache: default 8192 MiB; a loaded entry is moved into the slot, not copied; oldest entries are dropped when full | `server-slot-sched.cpp` 85-262 | 8 GiB is about 55k tokens of Qwen3-8B state (147 KB per token): four 12.6k documents. One cached document serves one slot at a time; a second concurrent user reads it again from scratch |
| No sharing of a prefix between slots for completions. Children "with their own prompt" exist only for decision models | `server-decision.cpp` 1753-1783, `server-context.cpp` 6476 | The stock server cannot serve one document to two slots without two reads |
| `n_cmpl` (alias `n`, at most the number of slots): the parent slot reads the prompt, children get it by `seq_cp`, which in a unified cache only adds a sequence id to the cells | `server-context.cpp` 4684-4705, `src/llama-kv-cache.cpp` 497-538 | Identical prompts are stored once |
| A slot reuses its cached prefix by `get_common_prefix` and then `seq_rm(slot, p0, end)`; `seq_rm` removes only this sequence's id from cells after p0 | `server-context.cpp` 4043-4047, 4266-4270; `llama-kv-cache.cpp` 440-470 | A child of `n_cmpl` that later gets a different continuation of the same prefix keeps the shared cells. This is the basis of candidate 1 |
| Default attention path under `--kv-unified` ("Flash Attention over K/V rows"): in a decode step each sequence is its own slice with its own list of cells | `llama-kv-cache.cpp` 1316-1405, `ggml/src/ggml-cuda/fattn-common.cuh` 1191, `fattn.cu` 694-698 | Shared cells are read once per sequence, as `r3-idle` said. Idle slots cost nothing |
| Fallback path, switched on by the environment variable `LLAMA_KV_ROWS_DISABLE` (any value): a dense mask over the whole unified pool up to the highest used cell; the CUDA kernel serves up to 64/ncols2 queries per pass over K/V, 16 for Qwen3-8B (32 heads on 8 KV heads) | `src/llama-context.cpp` 384-392, 712-716; `fattn.cu` 161, 172-207 | Up to 16 slots read every pool cell once per step. Shared cells are then read once for all slots; cells of idle slots and holes are read too |
| Qwen3 chat template (read from the GGUF): reasoning is rendered only for assistant turns after the last real user message, and only if the client sends `reasoning_content` back | `models/Qwen3-8B-Q8_0.gguf`, `tokenizer.chat_template` | Chat: the previous answer is evaluated again each turn. Tool loop with reasoning returned: reasoning stays until the next user message, then the whole loop is read again |
| `reasoning_control: true` plus `POST /v1/chat/completions/control` with `action: reasoning_end` ends a running reasoning block | `tools/server/README.md` 1465, 1583-1591 | Not used here; relevant to the dead "deadline" thread (cutting requests that already run) |

From recorded runs (`gap.py`, `out_gap.txt`): the part of a request that the server counts neither as reading nor as generating grows with prompt length (median 0.10 s at 0.7k tokens, 0.20 s at 3.3k, 0.68 s at 12.6k). This fits the state copy of the previous prompt to the host cache at every launch, about 0.05 s per 1000 tokens, during which all slots wait. It is an interpretation; I did not see the server log.

## Workload 2: many questions about one document

Published (ids verified through the arXiv API):

| paper | what it does | status |
|---|---|---|
| Read Once, Answer Many (2611.15130, 2026-11-11) | P questions as P streams of one request; a stream-id mask inside the SGLang attention kernel; the document's KV is read once per step. 3.7-6.0x on CodeLlama-7B, 1.3-1.9x on grouped-query models. Admits: offline batches only ("serving requests as they arrive ... we leave to future work"), gain shrinks with long answers, kernel change | read (abstract, sections 1-3, 5.2, 6, 7) |
| PAT (2511.22333) | prefix-aware attention kernel, vLLM plugin, online with continuous batching, agent and conversation traces, Qwen3-8B on A100; TPOT down 17-93% | abstract + summary of the HTML version |
| Hydragen (2402.05099), RelayAttention (2402.14808), ChunkAttention (2402.15220), Bifurcated Attention (2403.08845), CoDec (2505.17694) | shared prefix read once per batch, custom kernels | abstracts only |
| Preble (2407.00023), BatchLLM (2412.03594) | route or group requests by shared prefix | abstracts only |
| Evaluating KV-Cache Eviction Policies ... Shared System Prompt (2612.00909) | shared prefix counted once in memory accounting for agents | abstract only |

What a gateway could gain (`model.py`, `out_model.txt`; document 12.6k tokens, 670 generated tokens, server seconds per question):

| arrangement | 1 slot | 4 slots | 12 slots |
|---|---|---|---|
| every slot holds its own copy, cold | 34.6 | 17.5 | 16.1 |
| every slot holds its own copy, warm | 29.9 | 11.7 | 7.7 |
| fork, default rows path (one read, one copy; decode unchanged) | 34.6 | 13.2 | 8.4 |
| fork, dense path, if shared cells are read once | 34.6 | 9.2 | 3.6 |
| text budget of 3000 tokens per question (cannot be shared) | 32.3 | 10.8 | 6.7 |
| notes, measured arm `self-w150` (changelog) | 18.6 | 5.8 | 3.0 |

* Decode step: 44.6 / 69.8 / 136.9 ms with separate copies, 44.6 / 46.4 / 51.1 ms if shared cells are read once: 1.00x / 1.50x / 2.68x.
* If only half of the 0.619 term is bytes read once per pool and the rest is work per query, the gain at 12 slots is 1.46x; if none, 1.00x.
* First token for a burst of k questions on a new document: 4.7 / 23.1 / 101.6 s today, 4.7 / 4.8 / 5.5 s with a fork (this part follows from code alone).
* KV cells held: 13k / 54k / 160k against 13k / 16k / 22k.
* Consequence if confirmed: for shared documents the full document (lossless) is cheaper than the 3000-token rule from 4 sharers up, because a per-question selection cannot be shared.

## Workload 1: multi-turn chats and tool loops

Published:

| paper | what it does | status |
|---|---|---|
| Think or Remember (2611.10982, 2026-11-07) | cost of keeping or dropping earlier reasoning as C = cN + beta Q, exchange rate P* = c/beta (24K tokens for Qwen3-8B), decoding premium w swept 1-5; dropping loses 9-23 points on a HotpotQA agent. Admits: "Elapsed time, memory traffic and energy need not follow the counts"; appendix B.1 shows decode time at batch 1 / 4 / 16 | read (abstract, sections 1-2, 4.1-4.2, limitations, B.1) |
| Mark Now, Sweep Later (2612.28038) | when to remove dead tool results under prefix caching: rent-or-buy, 2(1+eta)-competitive | abstract only |
| The Complexity Trap (2508.21433) | masking old observations matches LLM summarisation, halves cost | abstract only |
| Residency Is Not Enough (2612.11419) | where agent prompts lose the prefix cache (rewrites, eviction); history stabilizer, residency scheduler | abstract only |
| InferCept (2402.01869), Continuum (2511.02230), ToolKV (2612.27994), PARK (2611.34584), Tandem (2612.14344) | keep, swap or drop the KV of an agent that waits for a tool; routing and retention | abstracts only |
| CoMem (2605.30842), Portal (2612.19499), SPORK (2607.03333), Don't Break the Cache (2601.06007) | async history compaction; visibility bits; speculative tool calls; caching strategies on provider APIs | abstracts only |

Derived (`model.py`, `exchange.py`):

* Chat, 10 turns (user 60, reasoning 500, answer 250): because reasoning is dropped, the previous answer is read again each turn: 250 tokens = 0.09 / 0.11 / 0.17 s against 28 / 7.7 / 3.2 s of generation per turn. Negligible.
* Context where the context term equals the weight term: (36.2/k + 0.32) / 0.619 = 59.0k / 15.1k / 5.4k tokens at 1 / 4 / 12 slots. A conversation of 5k tokens already halves decode speed on a full server.
* Keeping reasoning in the history costs 293 / 90 / 44 server seconds per conversation against 283 / 80 / 35 when dropped: Drop / Keep = 0.97 / 0.90 / 0.80.
* Tool loop (system prompt and tools 8k, 20 steps, reasoning 300, action 60, tool result 1500), generation in server seconds per task at 1 / 4 / 12: keep all results 366 / 171 / 127; mask results older than one step 310 / 114 / 71. Masking at lag 1 adds only about 20 tokens of reading per step, because the dropped reasoning already ends the cached prefix at the last assistant turn.
* Same loop with the 8k system prompt in shared cells (candidate 1): 366 / 144 / 95, with masking 310 / 88 / 38.
* If the client returns `reasoning_content` inside the loop, the next user message makes the server read the whole loop again: 31.2k tokens = 11.6 / 14.2 / 20.8 s.
* More conversations than slots, default flags: 12 agents at about 23k tokens are 41 GB of state against an 8 GiB host cache, so most returns after a long tool wait are full re-reads (23k tokens = 15 s at 12 busy slots against about 68 s of generation per step).

## Workload 3: long outputs

Published: Skeleton-of-Thought (2307.15337, abstract only), Making Preemption Productive in Long-Output LLM Serving (2611.20106, abstract only), Hogwild! Inference (2504.06261, abstract only), When Does Decomposition Help? (2611.29104, abstract only).

Derived: a 3000-token answer on a 500-token prompt costs 113 / 32 / 14 server seconds at 1 / 4 / 12 slots; the context term (the answer reading itself) is 3% / 12% / 27% of the step. Outline plus 8 parallel sections on free slots: 4.8x faster for one request on an empty server, 1.0x on a full one. Nothing is left for a gateway: the gain is the published one and the load rule is "use free slots".

## Candidates

### 1. Slot forking (shared cells on a stock server)

Mechanism. The gateway sends one primer request with the common token prefix (document, or system prompt plus tool list) and `n_cmpl` = number of free slots, `n_predict` = 1; the server reads the prefix once and all those slots point at the same cells. Later requests that start with that prefix go to those slots (`id_slot`, or plain prefix similarity) and evaluate only their own suffix; with `LLAMA_KV_ROWS_DISABLE=1` and `--cache-ram 0` every decode step should then read the shared cells once for all slots.

Closest prior work and what is left. The effect is Hydragen / RelayAttention (2024), PAT (online, vLLM plugin, 2025) and Read Once, Answer Many (SGLang kernel, 2026-11). All need a custom attention kernel or engine patch. Left for us: the same effect on an unmodified llama.cpp server through two requests and one environment variable; online arrivals on a slot engine (the gap that 2611.15130 names); a thinking model on a bandwidth-bound unified-memory machine; the step law with a third term (unique cells, not per-slot context). I found no description of the primer trick or of a decode gain from shared cells in llama.cpp discussions (discussion #13606 asks the question and gets no answer; an Elixir binding deferred `seq_cp` sharing).

This changes two earlier verdicts: `r3-gaps` killed "different questions on a stock server" because `n_cmpl` forks only identical prompts (the primer plus prefix reuse removes that); `r3-idle` found no read-once effect, which holds for the default rows path only.

Numbers: tables above. Decode 1.00x / 1.50x / 2.68x at 1 / 4 / 12 slots for a 12.6k document; agent fleet with an 8k shared system prompt 1.00x / 1.32x / 1.93x. Follows from code alone (not run): one read instead of k (first token 101.6 s to 5.5 s at 12), 7x fewer cells.

Open risks: (a) whether the 0.619 term is bytes (then the dense path reads them once) or work per query (then no gain); both terms of the law imply the same 240 GB/s, which speaks for bytes; (b) the dense path may be slower than the rows path for traffic that shares nothing; (c) in the dense path idle slots are read too, so the gateway must trim a slot back to the shared prefix after each answer (a one-token request); (d) the protocol was not run.

Cheapest experiment. Stage 0, about 40 minutes, decides the decode half. `r4-mechanism` wrote an overlapping test of the identical-prompt case (`scratch/explore/r4-mechanism/ncmpl.py`); mine adds the different-question arm.

```
make up SERVICES=llm MODEL=Qwen3-8B-Q8_0.gguf NP=12 CTX=240000 EXTRA="--kv-unified --cache-ram 0"
python3 -I scratch/explore/r4-workloads/fork_smoke.py http://localhost:8101 rows 12,4,1 1.0 >> output/explore/fork-smoke.jsonl
COMPOSE_FILE=docker-compose.yaml:scratch/explore/r4-workloads/compose.dense.yaml make up SERVICES=llm MODEL=Qwen3-8B-Q8_0.gguf NP=12 CTX=240000 EXTRA="--kv-unified --cache-ram 0"
python3 -I scratch/explore/r4-workloads/fork_smoke.py http://localhost:8101 dense 12,4,1 1.0 >> output/explore/fork-smoke.jsonl
```

Arms inside the script, per k: `separate` (k own copies), `ncmpl` (one request, identical prompts), `fork` (primer, then k different questions by `id_slot`). The dense server log must say "LLAMA_KV_ROWS_DISABLE set, disabling kv_rows". Read: `fork` must show `tokens_evaluated` near the question length (sharing kept). Kill the decode half if `step_ms` of dense `fork` at k = 12 is above 0.67 x `step_ms` of rows `separate` (law: 51 against 137 ms). Also record dense `separate` against rows `separate` (price of the dense path without sharing). The script was compiled but never run.

Stage 1, only if stage 0 passes, about 2.5 hours: LongBench QMSum (196 questions on 33 meetings, about 13k tokens each) and NarrativeQA (200 questions on 20 documents, truncated to 16k tokens), thinking on, 12 workers, the questions of one document sent as a burst. Arms: A stock server per question; B fork on the rows path; C fork on the dense path; D text budget 3000 on the stock server. Report score, wall time, first-token time, step time; bootstrap over documents (53 clusters), not questions. Success: wall time of C at most 0.67 x A and 0.83 x D with the score inside 3 points of A.

### 2. Wall-clock exchange rate for "keep or drop the reasoning" (measurement)

Mechanism. Replay fixed multi-turn transcripts through the stock server under Keep and Drop at 1, 4 and 12 concurrent conversations and compare wall time with the count model of 2611.10982 and with our step law. No policy is proposed; the claim is that the published prices are off by more than an order of magnitude on a batched, bandwidth-bound engine.

Closest prior work and what is left. Think or Remember gives the model, states that elapsed time need not follow it, and sweeps the decoding premium w from 1 to 5. On this machine one generated token costs 99 / 21 / 5 input tokens (w outside their range except at 12 slots), and one input position read again costs as much as carrying 600 / 730 / 1080 context tokens for one generated token, against their 24K for the same model. `r3-gaps` listed this gap and dropped it for lack of multi-turn data; synthetic transcripts remove that need.

Numbers (`exchange.py`): Drop / Keep on a 10-turn chat: count model 1.17 (w = 1) and 1.04 (w = 5); step law 0.97 / 0.90 / 0.80 at 1 / 4 / 12 slots, so the ranking flips. On agent-like transcripts both models say Drop is cheaper (count 0.96-0.98, law 0.78-0.97). I could not reproduce their 1.74 without their traces.

Cheapest experiment, about 1.5 hours: server with `--kv-unified --no-cache-idle-slots`, raw `/completion` with token arrays, `id_slot` per conversation, `ignore_eos` and fixed `n_predict` (content does not matter for timing). Transcripts `chat`, `agent-short`, `agent-long` from `exchange.py`; arms Keep and Drop; k = 1, 4, 12. Success: measured Drop / Keep within 5 points of the law in every cell and below 1 on `chat`. A small replay tool has to be written.

### 3. Default idle-slot caching in agent loops (engine setting)

Mechanism. Same replay tool with a tool wait between calls; compare default flags with `--no-cache-idle-slots` plus `id_slot` pinning. Expected: with waits of 5 s or more most returns pay a state copy or, once the 8 GiB host cache is full, a full re-read.

Prior work: InferCept, Continuum, ToolKV decide keep / swap / drop in vLLM; nothing found on this llama.cpp default. This is a setting, not research.

Numbers: copy about 0.05 s per 1000 tokens with all slots waiting; a re-read of 23k tokens is 15 s at 12 busy slots against about 68 s of generation per step, so up to about 20% of wall time.

Experiment, about 1 hour: 12 agents, transcript `agent-long`, tool wait 0.5 / 5 / 20 s, arms default / pinned / `--cache-ram 0`.

## Killed

| idea | why |
|---|---|
| Keep the answer's cells when reasoning is dropped (`n_cache_reuse` shift) | Saves 250 tokens = 0.1-0.2 s per turn; with 3000-token answers 1.1-2.0 s, at most 15% at 12 slots. Weak, and visibility editing is Portal (2612.19499) |
| Keep or drop reasoning by load, as a method | Think or Remember has the model; only the measurement is left (candidate 2) |
| History compaction or summarisation by load | CoMem 2605.30842, Complexity Trap 2508.21433, Mark Now Sweep Later 2612.28038 |
| Hide a long tool result after one step without re-reading (KV shift) | Masking at lag 1 already costs only about 20 tokens of reading per step on a thinking model; the idea is Portal |
| Park or evict a waiting conversation by expected return time | InferCept 2402.01869, Continuum 2511.02230, ToolKV 2612.27994, PARK 2611.34584 |
| Slot affinity for returning conversations | Preble 2407.00023, Residency Is Not Enough 2612.11419; on this server it is `id_slot` |
| Admission and ordering with more conversations than slots | CARTA 2612.14381, Tandem 2612.14344 |
| Strip `reasoning_content` at the gateway to avoid the re-read at the end of a tool loop | It is the Drop policy; costs 9-23 points in 2611.10982 |
| Idle cached conversations slow running ones | Not in the default rows path (code); in the dense path the engine clears idle slots |
| All questions in one prompt on one slot | One token per step: 44.6 ms per token against 11.4 ms with 12 separate copies; answers interfere (2611.15130, Table 9) |
| Notes written once per document for all questions | MEMENTO 2612.10360, Closed-Book 2612.28085 |
| Race or vote over seeds at almost no cost through shared cells | First Finish Search 2505.18149, Bifurcated Attention; +0.6 to +2.3 points in `r3-idle` data. A by-product if stage 0 passes |
| Reuse of document chunks across different documents | CacheBlend 2405.16444, KVCOMM 2510.12872, PIC 2611.41720 |
| Parallel sections of a long answer on free slots | Skeleton-of-Thought 2307.15337; 4.8x on an empty server, 1.0x on a full one |
| Thrash control for long outputs | Stint 2611.20106 |

## Datasets

On disk (`datasets/`, `shared_docs.py`, `out_shared_docs.txt`):

* Many questions per document: LongBench `narrativeqa` (200 questions on 20 documents, up to 19 per document, median 18k words), `qmsum` (196 questions on 33 meetings, up to 11, median 9.4k words; answers are short summaries), `qasper_e` (5 documents with 4 or more questions). HotpotQA, 2WikiMQA and MuSiQue have one question per document.
* Long outputs: LongBench `gov_report`, `multi_news`, `qmsum`; `abisee/cnn_dailymail`; `openai/openai_humaneval`.
* Agent loop that can be built locally: `hotpotqa/hotpot_qa/distractor` as a paragraph-opening agent (the setup of 2611.10982).
* Single-shot only: GSM8K, GSM-Symbolic, MATH-500, MMLU, MMLU-Pro, GLUE QQP, vCache SemBenchmark sets.

Not on disk: any multi-turn chat or tool-calling traces. Candidates to download: QuALITY (several multiple-choice questions per article), WildChat or ShareGPT (multi-turn chats), BFCL multi-turn or tau-bench (tool calling), SWE-agent trajectories. Candidates 2 and 3 need none of them (synthetic transcripts).

## Files

* `findings.md` (this file), `model.py` + `out_model.txt`, `exchange.py` + `out_exchange.txt`, `gap.py` + `out_gap.txt`, `shared_docs.py` + `out_shared_docs.txt`, `arxiv.py` (API helper, cache in `results/api`).
* `fork_smoke.py`, `compose.dense.yaml`: stage 0 of candidate 1, for the main session; not run.
* `results/llama.cpp`: sources at b12444.

## Limits

* arXiv API and two web searches only; no Scholar. Most papers are abstract only, as marked.
* The numbers for candidate 1 assume the fitted law holds with shared cells; no recorded run had any.
* My re-implementation of the count model of 2611.10982 is simplified and does not reproduce their 1.74.
