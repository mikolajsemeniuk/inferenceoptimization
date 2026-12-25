# Round 3 brief: find a method that is new

Goal of the project: a reproducible benchmark of LLM inference optimisations and ONE new method on top, for a paper. We have solid measurements but no method that is both new and validated. Your job is to find a candidate method in your scope, try hard to kill it yourself (prior work first, then our data), and report honestly. "Nothing survives" is an acceptable result; an oversold candidate is not.

## Setup

* One machine with unified memory, decoding is bound by memory bandwidth. llama.cpp `llama-server` (build b12444) in Docker, 12 slots, `--kv-unified`. Reference model Qwen3-8B Q8_0 (thinking on/off); also Q6/Q4/Q3/Q2 quantisations, Qwen3-1.7B and 0.6B, bge-m3 embeddings.
* Harness and methods are written in Go (`pkg/`, `cmd/bench/`, `cmd/research/`), analysis scripts may be Python (`python3 -I`, standard library). No training, no fine-tuning, no changes to the engine: a method must be a gateway / protocol in front of a stock server.

## Measured facts you may build on

* Step law (one step gives one token to every generating slot), fitted on 1-12 slots, mean error 1.1%: `step_ms = 36.2 + 0.32*k + 0.619*k*C`, k = generating slots, C = mean context of those slots in thousands of tokens. An extra stream is almost free (0.32 ms on a 36 ms step) unless it carries context. Helpers: `scratch/explore/route/common.py`.
* Cold prefill speed of the whole server: about 2700 tokens/s at 1-2 busy slots, 2200 at 4, 1750 at 8, 1500 at 12.
* A simulator that replays recorded 12-worker runs within -12%..0% of wall time and handles Poisson arrivals: `scratch/explore/sched/sim.py` (see `findings.md` there).
* LongBench HotpotQA + 2WikiMQA + MuSiQue, 300 questions, thinking, every arm on the same questions: `output/explore/reread/<arm>/<think|nothink>/longbench-*.jsonl` (arms: full, embedding-0.50/-0.25/-0.10/-0.05, bm25-0.25, embedding-b4500/-b3000/-b2000/-b1000; rows: id, task, answers, score, content, reasoning, reasoning_tokens, prompt_tokens, completion_tokens, finish_reason, latency_s). Full document F1 0.642; a 3000-token budget 0.659; 2000 tokens 0.593. Fresh 300 questions are being produced under `output/explore/held/` (do not tune on them).
* On a 3000-token context, the 94 of 300 questions whose thinking exceeds 700 tokens take 53-67% of server time and score F1 0.43 (0.48 with the full document): the cost sits in long thinking that does not pay.
* When two runs of one question differ in score and one thinks at least twice as long, the shorter is right in 79% of cases.
* Thinking trajectories with forced answers: `output/explore/trajectory/{gsmsym,mmlupro}/probe.jsonl` (forced answer after 250 / 500 / 1000 / 2000 / 4000 thinking tokens and at the end, with top-5 logprobs), `continue.jsonl`, `adjudicate.jsonl`, `window.jsonl`. Tool: `cmd/research/trajectory/main.go`.
* Other outputs: `output/baseline/` (thinking and no-thinking baselines on gsm8k, math500, mmlu, mmlupro, ...), `output/votecache/`, `output/vcache/`, `output/semanticcache/`, `output/prefixcache/`, `output/specdecode/`, `output/quantization/`, `output/thinkingbudget/`, `output/cascade/`. Summaries: `summary.txt`, `research.md`, `milestones.md`, `goal.md`.

## Already tried: read before proposing

`changelog.md`, section "Mapa: co sprawdzone, co nie" near the end (Polish; M = dead in data, Z = taken in the literature, S = weak), and the files in `ideas/`. Prior-art reports: `scratch/explore/lit3/findings.md`. Data-mining report: `scratch/explore/mine/findings.md`. Do not re-propose anything listed there unless you bring a mechanism that changes the verdict.

## Rules of evidence

* Prior work first. Ideas derived from first principles kept turning out to be published weeks ago. For every candidate name the closest 3-5 papers (title, year, arXiv id), say what exactly they do and what is left. If a web search tool fails, use the arXiv API (`https://export.arxiv.org/api/query?search_query=...`) and download PDFs with curl + `pdftotext`. Mark each paper "read" or "abstract only". Never put personal, user, machine or project names into queries or request headers.
* With 300 questions, differences under about 3 F1 points are noise. Choose any configuration on one half of the questions and score it on the other half; give bootstrap 95% intervals over questions.
* An oracle built from several noisy runs overstates the headroom (best of 2 equal arms already gives +6 points).
* Count the full cost of every extra call a method makes, in server seconds at 1, 4 and 12 busy slots.

## Hard limits

* A GPU benchmark is running. Do NOT send requests to local servers (ports 8101-8103), do not touch docker, tmux or other processes. CPU-only analysis and literature work.
* Write only inside your own folder `scratch/explore/<your name>/` (scripts + `findings.md`). Do not edit anything else.

## What to return

A ranked list of at most 3 candidate methods. For each: the mechanism in two sentences; what is new compared with the closest papers; the evidence you could get without a GPU (numbers, intervals); the cheapest GPU experiment that would confirm or kill it (arms, questions, hours); your honest probability that it is both new and confirmed. Then the list of ideas you killed and why.
