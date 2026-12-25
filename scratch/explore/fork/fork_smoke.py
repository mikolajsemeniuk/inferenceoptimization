# Copy of scratch/explore/r4-workloads/fork_smoke.py with the processed prompt tokens recorded and a second round on the primed slots.
# Smoke test for "slot forking": do k slots that SHARE the cells of one document decode faster than k slots
# that each hold their own copy?  NOT RUN by the agent that wrote it (no requests to local servers were allowed);
# written from the b12444 sources, so expect to fix small things on the first run.
#
# usage: python3 -I fork_smoke.py <base url> <label> <slots,...> [ratios]      e.g.  ... http://localhost:8101 rows 12,4,1 1.0,0.5
#
# Three arms per (k, document length), thinking on, 350 generated tokens, speed measured only in the window
# in which all k streams generate (same rule as scratch/explore/reread/smoke2.py):
#   separate : k requests, same document, k different questions, slot i reads its own copy        (today's behaviour)
#   ncmpl    : ONE request with n_cmpl = k (same question): children get the prompt by seq_cp      (shared cells, identical prompts)
#   fork     : primer = the common token prefix with n_cmpl = k, n_predict = 1; then k requests with
#              different questions sent to the primed slots by id_slot                             (shared cells, different questions)
# Run it against two server configurations (see findings.md):
#   rows  : EXTRA="--kv-unified --cache-ram 0"
#   dense : the same plus environment LLAMA_KV_ROWS_DISABLE=1 (compose.dense.yaml)
# Reading: "fork" must show tokens_evaluated ~ question length (sharing kept); the hypothesis is confirmed if
# step_ms(fork) and step_ms(ncmpl) at k = 12 are at most 0.67 x step_ms(separate) in the dense configuration.
import json, sys, threading, time, urllib.request

U, LABEL = sys.argv[1], sys.argv[2]
KS = [int(x) for x in sys.argv[3].split(",")]
RATIOS = [float(x) for x in sys.argv[4].split(",")] if len(sys.argv) > 4 else [1.0]
ROOT = "/home/mikolajsemeniuk/Projects/inferenceoptimizationbench/datasets/zai-org/LongBench/data/"
Q = "Answer the question based on the passages above. Only give me the answer and do not output any other words.\n\nQuestion: %s\nAnswer:"
N, NSLOTS = 350, 12
SAMPLING = {"temperature": 0.6, "top_p": 0.95, "top_k": 20, "cache_prompt": True}

def post(path, body, timeout=3600):
    req = urllib.request.Request(U + path, json.dumps(body).encode(), {"Content-Type": "application/json"})
    return json.loads(urllib.request.urlopen(req, timeout=timeout).read())

def erase_all():
    for i in range(NSLOTS):
        try: post(f"/slots/{i}?action=erase", {})
        except Exception as e: print(json.dumps({"warn": f"erase slot {i}: {e}"}), file=sys.stderr)

rows = [json.loads(l) for l in open(ROOT + "hotpotqa.jsonl")]
rows = [r for r in rows if 40_000 <= len(r["context"]) <= 70_000][:NSLOTS]
DOC = rows[0]["context"]                      # one document for everybody
QUESTIONS = [r["input"] for r in rows]        # k different questions (speed test: they need not be answerable)

def tokens(question, ratio):
    w = DOC.split(); ctx = " ".join(w[:max(1, int(len(w) * ratio))])
    p = post("/apply-template", {"messages": [{"role": "user", "content": ctx + "\n\n" + Q % question}]})["prompt"] + "<think>\n"
    return post("/tokenize", {"content": p, "add_special": False, "parse_special": True})["tokens"]

def lcp(lists):
    n = min(len(x) for x in lists); i = 0
    while i < n and all(x[i] == lists[0][i] for x in lists): i += 1
    return i

def stream(body, out, key):
    req = urllib.request.Request(U + "/completion", json.dumps(dict(body, stream=True)).encode(), {"Content-Type": "application/json"})
    times, last = {}, {}
    with urllib.request.urlopen(req, timeout=3600) as res:
        for line in res:
            if not line.startswith(b"data: "): continue
            d = json.loads(line[6:]); idx = d.get("index", 0)
            if d.get("content"): times.setdefault(idx, []).append(time.time())
            if d.get("stop"): last[idx] = d
    out[key] = (times, last)

def report(arm, k, ratio, streams, t0, extra):
    # streams: list of (times, final chunk)
    a = max(t[0] for t, _ in streams); b = min(t[-1] for t, _ in streams)
    rates = [sum(1 for x in t if a <= x <= b) / (b - a) for t, _ in streams] if b > a + 3 else []
    row = {"label": LABEL, "arm": arm, "slots_busy": k, "ratio": ratio,
           "tokens_evaluated": [l.get("tokens_evaluated") for _, l in streams],
           "tokens_cached": [l.get("tokens_cached") for _, l in streams],
           "prompt_n": [(l.get("timings") or {}).get("prompt_n") for _, l in streams],
           "id_slot": [l.get("id_slot") for _, l in streams],
           "window_s": round(b - a, 1), "step_ms": round(1000 * k / sum(rates), 1) if rates else None,
           "stream_tok_s": round(sum(rates) / k, 2) if rates else None,
           "first_token_s": round(a - t0, 1), "wall_s": round(time.time() - t0, 1)}
    row.update(extra)
    print(json.dumps(row), flush=True)

for k in KS:
    for ratio in RATIOS:
        toks = [tokens(q, ratio) for q in QUESTIONS[:k]]
        shared = lcp(toks) if k > 1 else len(toks[0]) - 1
        base = dict(SAMPLING, n_predict=N)

        # arm 1: separate copies
        erase_all(); out = {}
        ts = [threading.Thread(target=stream, args=(dict(base, prompt=toks[i], id_slot=i, seed=i), out, i)) for i in range(k)]
        t0 = time.time(); [t.start() for t in ts]; [t.join() for t in ts]
        report("separate", k, ratio, [(out[i][0][0], out[i][1][0]) for i in range(k)], t0, {"shared_prefix_tokens": shared})

        # arm 2: one request, n_cmpl = k (identical prompts, shared cells)
        erase_all(); out = {}; t0 = time.time()
        stream(dict(base, prompt=toks[0], id_slot=0, seed=0, n_cmpl=k), out, 0)
        times, last = out[0]
        report("ncmpl", k, ratio, [(times[i], last[i]) for i in sorted(times)], t0, {"shared_prefix_tokens": len(toks[0])})

        # arm 3: primer on the common prefix, then k different questions on the primed slots
        erase_all(); t0 = time.time()
        res = post("/completion", dict(SAMPLING, prompt=toks[0][:shared], id_slot=0, n_cmpl=k, n_predict=1))
        res = res if isinstance(res, list) else [res]
        ids = [r["id_slot"] for r in res]
        primer_s = time.time() - t0
        out = {}
        ts = [threading.Thread(target=stream, args=(dict(base, prompt=toks[i], id_slot=ids[i], seed=i), out, i)) for i in range(k)]
        t1 = time.time(); [t.start() for t in ts]; [t.join() for t in ts]
        report("fork", k, ratio, [(out[i][0][0], out[i][1][0]) for i in range(k)], t1,
               {"shared_prefix_tokens": shared, "primer_s": round(primer_s, 2), "primer_slots": ids,
                "primer_tokens_evaluated": [r.get("tokens_evaluated") for r in res]})

        # arm 4: the same primed slots serve a second round, every slot gets another question (steady state)
        out = {}
        ts = [threading.Thread(target=stream, args=(dict(base, prompt=toks[(i + 1) % k], id_slot=ids[i], seed=100 + i), out, i)) for i in range(k)]
        t2 = time.time(); [t.start() for t in ts]; [t.join() for t in ts]
        report("fork-again", k, ratio, [(out[i][0][0], out[i][1][0]) for i in range(k)], t2, {"shared_prefix_tokens": shared})
