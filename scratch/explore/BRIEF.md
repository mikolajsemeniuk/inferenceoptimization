# Shared brief for round-2 agents (2026-12-22)

## What we are looking for

A paper topic for this repo that a reviewer would accept as new. It may be a **composition of known techniques plus one small original element on top**. It must have all four:

1. an original element that is not already published (method twist, decision rule, or a characterised quantity);
2. a **benchmark over configurations** (the method's own parameters and the serving settings around it);
3. a **sweet-spot recommendation**: a parameter whose best value nobody has characterised, with a rule or number we can recommend;
4. a realistic chance that a smoke test and a full run confirm the claim. Prefer claims already visible in recorded data.

Constraints: training-free, no fine-tuning; harness in Go, engine = llama.cpp `llama-server` (b12444) in Docker, one NVIDIA GB10 box (128 GB unified memory, memory-bandwidth-bound), Qwen3-8B (Q8_0 reference; Q6/Q4/Q3/Q2 and 1.7B/0.6B available), bge-m3 embeddings.

The owner judged the earlier candidates "mediocre". Obvious ideas are almost certainly taken: the 2025-2026 literature on efficient reasoning, semantic caching and LLM serving is dense. Be adversarial about novelty.

## Read first (in this order)

1. `changelog.md` (Polish): everything tried in the last two days, what died, what is taken, what is measured. The section "Stan wiedzy na 2026-12-22 15:45" is the summary.
2. `summary.txt` (Polish): the earlier benchmark (stage A) and the vote-cache study (stage B). Careful: stage B thinking runs were capped at 8192 tokens, which invalidates its "truncated run = wrong" conclusions.
3. `scratch/explore/{signals,trace,cross,cache}/findings.md`: four mining reports with scripts next to them.
4. `articles/*.md`: summaries of 50 papers the project builds on (caching, speculative decoding, KV compression, routing, quantization, prompt compression, efficient reasoning). `ideas/*.md`: earlier candidate ideas.

## Building blocks that work here (measured)

| block | number | status in literature |
|---|---|---|
| early exit by forced-answer probes (stop when two consecutive probes agree) | ~2x fewer tokens, ~2.4x less GPU time, same accuracy (GSM-Sym 92.0 vs 92.0, MMLU-Pro 70.4 vs 70.8) | known family (Dynasor-CoT, answer convergence, DEER) |
| step cost law: 35.8 ms + 0.87 ms per active stream + 1.14-1.5 ms per 1000 context tokens held by active slots | simulator reproduces wall time of 40 runs within 6.4% | known (roofline) |
| `--kv-unified` | removes the non-adjacent-slot slowdown, up to 4.4x at partial load | known workaround |
| Q4_K_M weights with thinking | same accuracy as Q8_0, 1.2-1.4x faster | known |
| LLM gate "same problem, reworded?" for a semantic cache | accepts 99.3% paraphrases, 0.6% near misses | LLM-judge caches exist (Krites) |
| continue instead of restart at 8k thinking tokens | 40.6% vs 27.1% (GSM-Sym), 30.4% vs 23.8% (MMLU-Pro, partial) | not searched |
| forced answer after 250 thinking tokens is already final | 86% (GSM-Sym) / 62% (MMLU-Pro) of runs | "answer convergence" |
| two identical T=0 requests on a batched server differ | 14.8% of answers (MMLU-Pro); accuracy 71% when equal, 23% when different | mechanism known; use as a signal not found |
| 4 cheap no-think answers contain the gold answer | 79.4% vs 70.6% accuracy of one thinking run (MMLU-Pro) | observation holds; showing candidates to the model did NOT help |
| thinking value by run length | gain over no-think +1..+3 pts below 2000 tokens, +7..+11 pts for 2000-8000 | - |
| thinking length is a property of the question | correlation across seeds 0.88-0.90, across paraphrases 0.76-0.88 | - |

Dead (do not propose again): weak-model scout + strong reader; template cache; pin-and-focus; loop watchdog (n-gram / gzip); no-think probe routing as the whole method (-1..-4 pts); KV quantization for speed (+8%); sliding thought window via context shift (-10 pts on long runs); adjudication among cheap candidates; seed racing; question rewriting; pre-request difficulty signals (AUC 0.43-0.59); draft-then-review prefill (COPT, ThoughtMani, JointThinking, DART); thought eviction (R-KV, ThinKV).

## Data (JSONL, large: process with scripts, never cat)

* `output/votedata/{gsmsym,mmlupro}/runs.jsonl`: variant, mode (think: seeds 1-5, cap 8192; nothink: T=0.7 seeds 1-3; nothink0: greedy, MMLU-Pro has two per variant), seed, answer, score, content, reasoning, finish_reason, prompt_tokens, completion_tokens, reasoning_tokens, latency_s, tokens_per_s. `variants.jsonl`: id, problem, class, phrasing, text, answers, kind. `embeddings.jsonl`, `gate.jsonl`. GSM-Sym: 100 templates x 2 number instances x 3 phrasings. MMLU-Pro: 120 questions x 4 phrasings.
* `output/explore/trajectory/{gsmsym,mmlupro}/probe.jsonl`: forced answer of thinking run (seed 1) after `cut` thinking tokens (250, 500, 1000, 2000, 4000, and `full`=true for the whole trace): answer, score, tokens_predicted (answer length), run_think_tokens, run_answer, run_score, completion_probabilities (logprobs of the last 12 answer tokens, top 5).
* `.../continue.jsonl`: runs truncated at 8192 thinking on up to 8192 more tokens (closed, answer, score, tokens_predicted). GSM-Sym complete (64), MMLU-Pro partial and still growing.
* `.../adjudicate.jsonl`, `.../window.jsonl` (name full = plain thinking with cap 16384 on original phrasings: the clean 16k baseline; w2048 / w1024 = context shift).
* `output/baseline/Q8_0/{think,nothink}/{gsm8k,math500,mmlu,mmlupro}.jsonl` (200 questions, think cap 16384), `output/quantization/*`, `output/thinkingbudget/*`, `output/cascade/*`, `output/tracecompress/*`, `output/cachehint/*`, `output/specdecode/*`, `output/prefixcache/*`, `output/promptcompress/*`, cache simulations in `output/{semanticcache,vcache,votecache,votetraffic}`; vCache request streams in `datasets/vCache/*` (parquet; dumps already in `scratch/explore/cache/*.meta.jsonl`).
* Cost model: `scratch/explore/cross/sim.py`, `stepmodel.json`, `s5*.py`.

## Rules

* The GPU is busy with a long queue: no GPU, no docker. CPU analysis only. Python 3 standard library only (`python3 -I script.py`); Go is allowed for heavy loops (`go run` from the repo root).
* Write only inside your own folder under `scratch/explore/` (given in your task). Do not edit other files, do not commit.
* Prior art: use web search aggressively (arXiv ids from 2025-2026 are real and current; today is 2026-12-22). Try several phrasings per idea, search for the mechanism rather than our name for it. Report each close paper with its URL and one line on what it does and what it leaves open. Say whether you read the abstract / paper or only a search snippet. "Not found after N searches" is a result; "novel" without searches is not.
* Rigor: report n; split by `problem` (not by row) when you tune anything; bootstrap 95% CI over problems for headline numbers; simulate policies on recorded runs instead of arguing. State null results.
* Final message: ranked verdicts with exact numbers, the script that produced each, risks, and the GPU runs (with rough cost) that would confirm the claim. Also write the same to `findings.md` in your folder.
