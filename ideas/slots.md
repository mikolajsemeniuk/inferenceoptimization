# Idea 4: contiguous slots

Status: **known engine issue, not a research novelty** (see "Closest prior work"); kept as a practical note for our server settings. Written 2026-12-22. Numbers below come from this repo (`scratch/explore/depth/pollute.py`, `output/explore/scale.jsonl`), Qwen3-8B Q8_0 on llama.cpp b12444, 12 slots, KV cache not unified (the default when `-np` is given).

## One sentence

llama-server decodes several slots in one pass only when their slot numbers are consecutive; a gateway that keeps the busy slots in one contiguous block gets the batching speed back at partial load, without touching the server.

## Before

* A slot is the server's seat for one request. With `-np 12` there are 12 seats, numbered 0-11.
* One decoding step reads the model weights (8.7 GB for Q8_0) once and serves every busy slot, so 11 requests at once run almost as fast per request as one alone. This is why batching pays.
* The server picks the slot for a new request itself (an idle slot with the most similar cached prompt, otherwise the least recently used one). It does not look at which slots are busy next to it.
* Measured: when the busy slots are not neighbours, each one is decoded in a pass of its own and the weights are read once per pass.

| busy slots | tokens/s per request |
|---|---|
| 1 and 2 | 23.5 |
| 10 and 11 | 23.3 |
| 1 and 11 | 11.9 |
| 5 and 7 (one idle slot between) | 11.8 |
| 11 slots in a row (1-11) | 20.2 |
| 4 scattered slots, each holding 8k tokens | 5.2 (12 slots in a row with the same contexts: 6.3) |

Example: three requests are running on slots 0, 1, 2. The one on slot 1 finishes. Slots 0 and 2 are no longer neighbours, so both drop to about half speed until slot 1 is busy again.

When all slots are busy the problem does not show. Every benchmark in this repo ran with workers = slots, so the numbers in `summary.txt` are not affected. It shows at partial load, which is the normal state of a server that is not saturated.

## After

A thin gateway in front of llama-server chooses the slot for every request with the `id_slot` option:

1. a new request goes to a free slot adjacent to the busy block (or into a hole inside it);
2. if several free slots qualify, prefer the one whose cached prompt matches (keeps prefix-cache hits);
3. nothing else changes: same model, same answers, same API.

One rule, no knob. Optional second step: when a hole stays open (a middle request finished, nothing arrives), move the request at the edge of the block into the hole between two tokens (slot save / restore costs 0.16 s on this box, `output/prefixcache`).

## What it would change

* throughput and latency at partial load: up to 2x for two scattered requests, possibly more for several (every non-adjacent slot adds a full pass);
* accuracy: none;
* tokens: none.

## What we do not know

* The cause ("only consecutive slot numbers are decoded together") is inferred from the timings, not read from the server code.
* One server version (b12444), one KV setting. `--kv-unified` may not have the problem, at some other cost; not measured.
* How often holes appear under realistic arrivals, and how long they stay open. If the server's own slot choice rarely leaves holes, the real gain is small.
* Whether a newer llama.cpp already fixed it.

## Closest prior work and the difference

Searched 2026-12-22. No paper found, but the effect is already reported by users of the engine, with a cause and fixes:

| source | what it says | what is left for us |
|---|---|---|
| Ollama issue #20398 | decode throughput drops ~43% with 3+ concurrent requests when the slots are non-contiguous; proposes `--kv-unified` by default; points to upstream llama.cpp issue #31711 (open; not read) | nothing new in the observation |
| Kronk issue #1050 | "generation runs extra forward passes when active slot IDs have gaps (KVUnified=0)"; cause: the batch is split with `split_equal(n_ubatch, sequential=true)`; 243 vs 414 tokens/s for slots [0 2] vs [0 1] | the cause we inferred is the one they name |
| dashline/llama.cpp PR #4 | fix in a fork: prefer the lowest slot ids when unified KV is off (42-45% degradation otherwise) | this is the "contiguous block" rule, done inside the server |

Conclusion: **not a novelty.** The observation, the cause and two workarounds (`--kv-unified`, lowest-slot-first) are public. What remains for this repo is practical: pick the right server setting for our own runs and for any gateway we build, and measure what `--kv-unified` costs on long thinking contexts (the reports above are about short requests).

## Measured after the search (2026-12-22)

`scratch/explore/depth/slots.py`, second server next to a busy one (absolute speeds are low, ratios matter), `output/explore/slots.jsonl`:

| busy slots | default | `--kv-unified` |
|---|---|---|
| 2 neighbours | 11.5 | 11.6 |
| 2 scattered | 6.0 | 12.0 |
| 4 scattered | 2.9 | 11.4 |
| 6 scattered | 2.0 | 11.0 |
| all 12 | 8.0 | 10.3 |
| 1 deep (8k) + 11 shallow | 8.0 | 8.9 |

`--kv-unified` removes the effect and was not slower in any layout. Practical recommendation: add it to `docker-compose.yaml` (it changes how the context is shared between slots: one pool instead of CTX/NP per slot). To confirm on an idle GPU.

## Kill test (not needed any more; kept for reference)

Same server, same requests, two ways of choosing the slot:
* default: the server chooses;
* contiguous: the gateway pins every request with `id_slot` to keep one block.

Load: Poisson arrivals at several rates (about 10% to 90% of the saturated throughput), request lengths drawn from recorded runs (short no-thinking answers and long thinking runs mixed).

Measure: tokens/s per request, mean and p95 latency, share of decoding time spent with non-adjacent busy slots, and the same with `--kv-unified` as a third arm.

Go: at least 1.3x lower mean latency or 1.3x higher tokens/s per request at some load between 20% and 70%. No-go: default slot choice already keeps the block together, or `--kv-unified` removes the problem at no cost (then the contribution is one line in a README, not a method).

## If it passes

* `pkg/slots/` + `cmd/bench/slots/`: the placement rule and the load generator
* report upstream (llama.cpp issue) with the minimal reproduction from `scratch/explore/depth/pollute.py`
* honest framing: an engine quirk and its workaround, a practical note rather than a paper, unless the same effect exists in other engines
