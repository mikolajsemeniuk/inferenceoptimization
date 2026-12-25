# r3-closedbook: a training-free, engine-free follow-up to Closed-Book Thinking (2026-12-23)

Scope: literature (full texts in `papers/*.txt`), step-law arithmetic, offline analysis of the 300 grid questions
(`output/explore/reread/`). No GPU, no requests to the servers. Scripts `t1`..`t8` print the tables quoted here
(`out_t*.txt`). The queued notes arms (`self-w150`, `selft-w150`, `self-w300`) did not exist when I finished;
`t8_self.py` analyses them with the same pairing as soon as they appear.

## Bottom line

* Nothing here is a clean new method. Three candidates remain, the best at about 15% to be both new and confirmed.
* The plain two-request version of the idea (our queued `self-*` arms) was already measured by the same group in
  their video paper (LookAway, appendix G) and loses 3.5 to 4.8 points against in-engine hiding, on top of the
  zero-shot gap. Expect the queued arms to lose F1.
* Our own traces explain the zero-shot gap: the thinking does not "gather, then reason". It keeps pulling new
  facts from the document until about three quarters of the trace.
* One practical finding changes the engineering picture: stock `llama-server` already has the operation
  Closed-Book needs a vLLM plugin for (`n_cache_reuse` / `--cache-reuse`: drop a middle chunk of the context
  and keep the KV of the tail without recomputing it). Verified in upstream source, not on our build.

## 1. What the papers say

Marked "read" = full text opened and the passage checked; "abstract" = abstract page only.

### Closed-Book Thinking (2612.28085, 2026-12-17) — read in full

* Protocol. Prompt order: instructions, document, question. The engine forces the start of a tool call
  `put_away_document(notes)` as the first output tokens, with the thinking block closed empty, so the notes are
  written without thinking while the document is visible. When the call closes the engine hides the document's
  KV blocks (one-way), inserts "The Context is now hidden. Continue from your notes and the Question." and opens
  a thinking block. The KV of the question and of the notes, computed with the document in view, stays visible.
* Zero-shot with thinking, Qwen3.6-27B: 83.5% against 87.3% vanilla at 0.19x modelled decode time. Per benchmark:
  LongBench v2 72.0 vs 79.4, ZeroSCROLLS 66.0 vs 72.7, LooGLE 81.4 vs 84.1, RULER and QMSum about equal.
  Gemma-4-31B loses nothing zero-shot (86.9 vs 86.9).
* Their error analysis. Zero-shot notes are thin: median 18 words, 40% of annotated evidence words (57 words and
  48% after training). Notes keep 61% of evidence words on single-span questions and 35% on multi-span ones; the
  accuracy gap sits in the multi-span sources (-3.3 points against trained vanilla, single-span -0.2). Training
  recovers the gap "mostly during RL rather than SFT". With notes as tags inside the thinking block the model
  keeps reasoning over the visible document: 0.59x cost and -3.5 points.
* Where the remaining cost is: after training the hidden phase is 53% of the steps but 19% of the decode time,
  so about four fifths of what is left is note-writing at full document cost.
* Limitations they state: cost is modelled with a large-batch roofline, "not measured in wall-clock time"; hidden
  KV blocks stay allocated; prefill unchanged (cold end-to-end only 0.80x); one training run per model; "the
  document cannot be reopened after the notes" (tool form). The tag form for non-thinking mode does let the model
  reopen the document by opening a new notes block; no numbers on how often.
* Sensitivity: closed-book beats trained vanilla only when KV reads exceed 32% of decode time. With our step law
  and a 12.6k document that share is 18% at 1 busy slot, 45% at 4, 70% at 12.
* Baselines they did not run: retrieval or prompt compression to a token budget; a zero-shot thinking budget;
  fixed-step withdrawal; KV eviction (SnapKV, H2O: cited only); a two-request text-only version; wall clock;
  a sweep over concurrency; models under 27B; HotpotQA / 2WikiMQA / MuSiQue.

### LookAway (2611.24259, 2026-11-18, same group, video) — read in part (results, controls, appendix G)

This paper already contains several controls that we were about to treat as open:

| control | result (two dev sets) |
|---|---|
| notes, then keep the video visible (open-book fallback in the limit) | no significant gain over hiding, higher cost |
| hide at the same step after free reasoning instead of notes | -4.5 / -4.2 points; the model writes twice as many tokens "searching for details it can no longer see" |
| fixed-step withdrawal after K thinking tokens (Ramazzina et al., NeurIPS 2025 workshop) | K=512: 0.0 / +0.4; K=256: -5.0 / -3.4; K=64: -14.3 / -4.6 |
| thinking budget 256-1024 | -2.3 to +0.5 points at 0.29-0.52x cost |
| keep up to four model-selected clips and no notes | -7.3 / -4.4 |
| own notes given to a fresh prompt that never held the video (= our two-request version) | -3.5 [-6.8, -0.5] / -4.8 [-7.1, -2.3] against in-engine hiding |

The last row is the important one: part of the benefit travels through the KV of the question and notes tokens
that were computed while the video was visible. Two plain requests lose that channel.

### Others

* Declarative Attention (2609.02737) — read in part (abstract, section 8). Model declares global / focus / local
  attention, engine masks KV. Zero-shot, non-thinking only ("models did not follow the protocol within thinking
  traces"). Global steps keep over 80% of the attended tokens; a third more decode steps. In Closed-Book's
  reproduction with thinking it costs 0.97-1.25x vanilla.
* CoMem (2605.30842) — read in part (design, tables 1-4). Separate 4B memory model summarises agent history.
  Untrained memory model: resolve rate 40.4 -> 29.9, 57.2 -> 42.2, 69.0 -> 58.3; trained: 41.0, 51.0, 62.7.
  Speed-up 1.02x / 1.30x / 1.70x at concurrency 16 / 32 / 64.
* METIS (2412.10543) — read in part. Chooses stuff / map_reduce / map_rerank per query from an LLM profile of the
  query and free GPU memory.
* SAGE (2604.15583) — read in part. Training-free: one prefill pass of a small local LLM, attention weights
  become a relevance heat map, top units under a token budget go to a downstream LLM; reuses the document KV
  across questions. Needs attention weights (not available from a stock server), a separate scorer, no thinking
  models, no multi-hop sets, no concurrency.
* Cache Engineering for Agents (2610.28577) — read in part. Agents `drop` parts of the KV cache and `repos` the
  rest without re-prefill; custom engine (AKV). Concurrent: SideQuest (2602.22603, abstract; trained model emits
  deletion commands for tool outputs), Context Language Models, AgentKV.
* Copy-as-Decode (2604.18170) — abstract. Output grammar `<copy lines="i-j"/>`; copied spans enter the KV by
  parallel prefill, 6.8-303x faster than decoding them. For code and text editing.
* Pichay (2603.09023) — abstract. Proxy that evicts stale context and handles "page faults" when the model asks
  for evicted material again. Agent sessions.
* Minions (2502.15964) and Recursive Language Models (2512.24601) — abstracts. Reader with the document, reasoner
  without it; cost counted in cloud tokens, not decode speed.
* Cache-Aware Prompt Compression (2607.15516) — read in part. Query-aware compression breaks the prefix cache;
  proposes query-agnostic compression. API prices only.
* Reasoning Shift (2604.01161) — read in part. Reasoning traces up to 74% shorter inside a long context, with less
  self-verification.

## 2. What our data says (300 grid questions, full document, thinking)

Method: a "document fact" is a name or number that occurs in the document and not in the question; its position
is where the thinking first writes it. Strict variant = multi-word names, numbers with 3+ digits, words never
written in lower case. A spot check shows the loose variant includes some noise (single digits, sentence-initial
words), so both are given. Intervals are bootstrap 95% over questions.

1. **Reading and reasoning are interleaved** (`t1_timeline.py`, `t7_strict.py`).
   * The last new document fact enters at 76% of the trace (median; strict 71%). Only 27% [24, 31] of thinking
     tokens come after it (strict 36%).
   * New facts by decile of the trace: 14 / 16 / 17 / 14 / 11 / 9 / 8 / 6 / 4 / 2 %.
   * Among traces longer than 200 tokens, 69% [63, 74] still add a new document fact later (strict 64%), about 5
     per trace. The same share holds at a cut of 300 or 500 tokens.
2. **The answer is on the page before most of the thinking is spent** (`t1`, `t6_boot.py`).
   * In correct traces the gold answer is first written at token 149 (median), 211 (p75), 345 (p90).
   * 62% [57, 67] of the thinking tokens of those traces come after it. But only 36% of correct traces add no
     new document fact afterwards, so the rest is not pure re-reading.
   * Correct traces whose gold answer first appears after token 200 / 300 / 500: 27% / 15% / 4%.
3. **The tail holds the cost** (`t1`, `t4_cost.py`). 90 traces pull 3+ new facts after token 300. They hold 65%
   [57, 71] of all thinking tokens and 21% of the F1 mass (F1 0.45). Any scheme that sends "the questions that
   need the book" back to the book sends back most of the cost.
4. **Passages are chosen early, facts inside them are read late** (`t2_after_answer.py`). A trace cites 2
   passages (median; 82% cite at most 3 of about 10). The last new passage is cited at token 145 (median), 255
   (p75), 425 (p90).
5. **The evidence footprint is tiny** (`t3_footprint.py`). Document sentences that share 5 words with the
   thinking: 4 (median), 14 (p90) of about 550; 118 tokens (median), 437 (p90). With one neighbour sentence each
   side: 254 / 986 tokens. Lower bound, paraphrases are not counted.
6. **Small contexts lose evidence, not reasoning** (`t5_small_context.py`). When the gold answer is written in
   the thinking, F1 is 0.74-0.80 for every context from 700 to 12,700 tokens. At a 1000-token budget it is
   written for 64% of questions against 81% with the full document. On the questions where both write it:
   -1.9 points [-7.0, +3.0]. Thinking is longer on the small context (695 vs 522 tokens). Caveat: "written in
   the thinking" is observed after the fact and correlates with success.
7. **Which questions lose** (`t2`, F1 full thinking / full no thinking / budget 1000): date or number 0.64 / 0.50
   / 0.39; person 0.59 / 0.41 / 0.46; place 0.52 / 0.33 / 0.40; "A or B" 0.92 / 0.64 / 0.85; other 0.62 / 0.56 /
   0.53. By task: HotpotQA 0.68 / 0.68 / 0.58, 2WikiMQA 0.74 / 0.43 / 0.58, MuSiQue 0.50 / 0.39 / 0.44. One-pass
   reading is enough on HotpotQA and fails on the two chain-heavy tasks.

Side note for whoever scores the new arms: verbose answers are punished by F1 (gold "no", answer "No. Duke Energy
is headquartered in ..." scores 0.08). `t2` also prints a lenient score (gold string inside the answer).

## 3. Step-law cost (`t4_cost.py`)

Server seconds per question. Token counts of existing arms are measured means (full: 12,598 prompt, 639
thinking; budget 3000: 3271 prompt, 709 thinking). Assumed for the new protocols: notes 150 tokens, pointers 20
tokens, evidence spans 800 tokens, thinking on notes or spans 650 tokens, slot restore 0.2 s (measured 0.16-0.20
in `output/prefixcache`).

Document cached:

| protocol | k=1 | k=4 | k=12 |
|---|---|---|---|
| full document | 29.1 | 11.3 | 7.4 |
| budget 3000 (never cached) | 30.8 | 11.4 | 7.8 |
| text notes, two requests | 31.3 | 9.2 | 4.3 |
| text notes, KV shift | 31.4 | 9.3 | 4.4 |
| pointer notes, spans read again | 26.0 | 7.5 | 3.5 |
| pointer notes, KV shift | 25.8 | 7.3 | 3.2 |
| pointer notes + 1.5 look-ups of 40 tokens | 29.2 | 9.3 | 5.3 |
| text notes + open-book fallback, real late-look-up set (30% of questions) | 50.4 | 17.0 | 9.6 |

Document cold: every protocol that reads the whole document pays 4.7 / 5.7 / 8.4 s first. At k=12: full 15.8,
text notes 12.7, pointer notes 11.4, budget 3000 7.8. Nothing in this family beats a 3000-token budget on a
document that is asked about once. Break-even is about 2.5 questions per document for text notes and 1.5-2 for
pointer notes at k = 4-12.

Sensitivity to the one unknown, the thinking length on notes: at 885 tokens (what a 1000-token retrieved context
gives) text notes cost 11.5 s at k=4 (no gain) and 5.3 s at k=12. Load rule for text notes: with 150-token notes
and 650 thinking tokens closing the book pays from 2 busy slots; with 300-token notes from 8.

## 4. Candidates, ranked

### 1. Narrowed-book thinking: pointers instead of notes

Mechanism. With the document cached, the model (thinking off) writes about 20 tokens of pointers to the
sentences it needs: the first words of each sentence, or sentence numbers. The gateway copies those sentences
verbatim with a neighbour on each side, and the thinking runs on them alone. A second pointer round, with the
first spans placed next to the question, covers the second hop.

Two ways to hand the spans over: (a) a new request that reads the 500-1000 span tokens again (reading is about
0.5 ms per token, decoding at this context 11-44 ms); (b) `n_cache_reuse`: the follow-up prompt lists the
selected sentences in document order, the server keeps their existing KV and drops the rest, nothing is read
again.

What is new against the closest work:
* Closed-Book Thinking: paraphrased notes of 150-290 tokens written at full document cost are four fifths of its
  remaining decode time, and they keep 35% of multi-span evidence. Pointers cut the document-visible tokens
  about tenfold and the evidence is verbatim.
* SAGE: same goal (selection on the cached document, reduced context to the answerer), but read out of attention
  weights with a separate scorer; not possible on a stock server, single-shot, no thinking, no load.
* Copy-as-Decode: line pointers plus prefill instead of decoding, for edits, not for evidence.
* SideQuest / Cache Engineering: model-directed KV dropping for agent tool outputs with a trained model or a
  custom engine.
* Extractive selection by sentence index is old (SG-FSM 2410.17021, Bactrainus 2501.06286, RankGPT-style
  listwise selection). The claim would be the serving use, not the read-out.

Evidence without a GPU: cost table above (0.43x of full and 0.41x of budget 3000 at 12 slots, 0.64x at 4, 0.89x
at 1; no penalty at one slot, unlike text notes); footprint of 4 sentences / 254 tokens median; items 5 and 6 of
section 2 (the whole loss of small contexts is missing evidence).

Main risk: pointing in one pass without thinking. No-thinking F1 on the full document is 0.43 on 2WikiMQA and
0.39 on MuSiQue against 0.74 and 0.50 with thinking. LookAway's "selected clips, no notes" control lost 4-7
points. Index pointers are known to be less reliable than quoted text.

Cheapest GPU test.
* Stage 0, 10 minutes, one slot: does `n_cache_reuse` with `id_slot` work on build b12444 with `--kv-unified`
  (prompt tokens evaluated near zero, decode speed of a short context, slot not cleared).
* Stage 1, about 45 minutes: pointer request only on the 300 grid questions, three variants (quoted sentence
  starts; sentence numbers; 100 thinking tokens allowed). Measure whether the gold answer string is inside the
  copied spans. Kill below 75% (the budget-3000 arm reaches 78% by the proxy of section 2, the full document 81%).
* Stage 2, about 1 hour per arm at 12 workers: thinker on the spans, one and two rounds. Then the winner on the
  fresh 300 questions and at 1 and 4 workers (2-3 hours).

Probability: new about 40%, confirmed about 35%, both about 15%.

### 2. Closed-Book Thinking on a stock server, measured by the clock, with a load rule

Mechanism. Request 1: cached document + question, notes without thinking, pinned to a slot. Request 2 on the
same slot: the same prompt without the document, `n_cache_reuse` set; the server removes the document's KV and
shifts the KV of question and notes, which keep the values computed with the document in view. Close the book
only when the step law says it pays (from about 2-3 busy slots for a 12.6k document and 150-token notes).

What is new: no plugin and no training; the prefill channel that LookAway shows is worth 3.5-4.8 points is kept,
unlike in two plain requests; the document's KV is really freed (they keep it allocated); wall clock at 1-12
slots (they model one large-batch point). The method itself is theirs: this is a replication and a measurement,
the load rule is close to METIS and CoMem.

Evidence without a GPU: upstream `tools/server/server-context.cpp` (chunk reuse: `seq_rm` of the gap, `seq_add`
shift, no recomputation; refused for slots that share cells with another slot; enabling `--cache-reuse` at
server level turns off prompt sharing between slots); `README.md` (`n_cache_reuse` per request). With the RAM
prompt cache on, the outgoing state is saved first, which also keeps the document for the next question. Cost
table above.

Risk: accuracy. A 27B model loses 3.8 points zero-shot and more on multi-span; ours is 8B; section 2 item 1 says
the reading is not front-loaded in our traces.

Cheapest GPU test: stage 0 as above, then one arm on the 300 grid questions (about 1 hour) next to the queued
`self-w150`. The difference between the two arms is the value of the prefill channel on text.

Probability: new as a method about 10%; that it yields a usable measurement for the benchmark about 60%; that
it matches the full document's F1 zero-shot about 20%.

### 3. Look-ups on the cached prefix for the second hop

Mechanism. The closed-book thinker, when a fact is missing, emits a one-line look-up question; the gateway runs
it without thinking on the cached document (about 40 tokens) and continues the thinking with the answer.

What is new: only the cost argument (long outputs on the short context, short outputs on the long one, same
model, one server). The structure is Minions, Recursive Language Models, ReadAgent, IRCoT; a proxy that pages
evicted context back in on demand is Pichay.

Evidence: 1.5 look-ups add 2 s at 12 slots and 3.4 s at 1 slot (table); at one slot the protocol is no cheaper
than the full document. 64-69% of traces still need a new document fact after token 200, so look-ups would be
frequent.

Cheapest GPU test: only as stage 2b of candidate 1 (second pointer round). Not worth a run of its own.

Probability: both new and confirmed about 5%.

## 5. Killed

| idea | why |
|---|---|
| Open-book fallback when the notes are insufficient | The questions that need the book hold 65% of thinking tokens: notes + fallback costs 9.6 s against 7.4 s for the full document at 12 slots, 50 s against 29 s at 1. LookAway: notes + source visible adds nothing. Closed-Book's tag form already lets the model reopen. Our earlier result: the model's own "insufficient" signal does not find fixable questions. |
| Drop the document at a fixed point of free thinking (thinking prefix as notes) | Published as fixed-step withdrawal and tested in LookAway (free reasoning at the note step: -4.5 points). Our traces: after 200 tokens 64-69% still add document facts and 27% of correct answers are not yet written; a cut safe for 96% of correct traces is token 500, where 46% of tokens remain and a plain cap saves more. |
| Notes written with thinking (`selft`) | Closed-Book's "tags inside thinking": 0.59x cost, -3.5 points; the model reasons over the visible document before closing the notes. Still worth reading when the queued arm finishes, but not new. |
| Plain two-request notes as a method (`self`) | LookAway appendix G measured it: -3.5 / -4.8 points against in-engine hiding. Keep the arm as a baseline. |
| Evidence-chain notes for multi-hop | It is a prompt variant; the queued prompt already asks for linking facts; Chain-of-Note, Self-Ask, notes for iterative RAG (2505.16293). |
| Closing the book on top of a 3000-token budget (cold documents) | Arithmetic: saves 1.2 s of decode, costs 0.8 s of notes plus 0.2 s of reading at 12 slots; a loss below 12. |
| Narrowing to the passages the thinking cites | 2-3 passages are 2.5-3.8k tokens: same decode cost as budget 3000 plus a cold read of them. |
| One-token passage ranking from logprobs | Gives a context of budget-3000 size, where the embedding retriever already matches the full document. |
| Deciding per question whether to close the book | Needs the router that the data-mining round showed does not exist; per load is part of candidate 2. |

## 6. Limits of this report

* arXiv API returned 429 on every keyword query in this session; searches were done with web search and by
  fetching abstract pages. Semantic Scholar and OpenReview not queried. Works citing Closed-Book cannot exist in
  indexes yet (six days old).
* `n_cache_reuse` behaviour was read in upstream master source, not checked on build b12444 and not run.
* All trace statistics are from one model, one run per question, three multi-hop tasks; the "document fact"
  detector is a heuristic (both variants reported).
* No number here was tuned on the questions, so no split-half was needed; the cost of new protocols rests on
  assumed token counts, with the sensitivity shown.
