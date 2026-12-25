# Speed smoke test for round 5 (shared cells x readers, speculation, KV types). NOT RUN by the agent that wrote it
# (no requests to local servers were allowed); adapted from scratch/explore/fork/fork_smoke.py, so expect small fixes.
#
# usage: python3 -I upstream_smoke.py <base url> <label> <arms> <slots,...> [ratios] [n_predict]
#   e.g. python3 -I upstream_smoke.py http://localhost:8101 rows ncmpl 1,2,3,4,6,8,10,12 1.0,0.5
#        python3 -I upstream_smoke.py http://localhost:8101 master burst,separate 12,4 1.0
# arms (comma-separated):
#   ncmpl    : ONE request, n_cmpl = k, identical prompt: k streams on shared cells (works on b12444 and later)
#   burst    : k requests, same document, k different questions, sent together, no primer, no id_slot.
#              On b12444 every slot reads its own copy; on a build with PR #32358 (b13445 or later) the server
#              shares the document (check prompt_n: one slot about the document, the others about the question).
#   separate : like burst but with cache_prompt = false, so a build with PR #32358 does NOT share (own copies)
# Speed is measured in the window in which all k streams generate. With speculation a step can give several
# tokens, so the row also carries per-request timings (predicted_ms, predicted_n, draft_n, draft_n_accepted):
# steps = predicted_n - draft_n_accepted, step time = predicted_ms / steps.
import json, sys, threading, time, urllib.request

U, LABEL = sys.argv[1], sys.argv[2]
ARMS = sys.argv[3].split(",")
KS = [int(x) for x in sys.argv[4].split(",")]
RATIOS = [float(x) for x in sys.argv[5].split(",")] if len(sys.argv) > 5 else [1.0]
N = int(sys.argv[6]) if len(sys.argv) > 6 else 350
NSLOTS = 12
ROOT = "/home/mikolajsemeniuk/Projects/inferenceoptimizationbench/datasets/zai-org/LongBench/data/"
Q = "Answer the question based on the passages above. Only give me the answer and do not output any other words.\n\nQuestion: %s\nAnswer:"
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
DOC = rows[0]["context"]
QUESTIONS = [r["input"] for r in rows]

def tokens(question, ratio):
    w = DOC.split(); ctx = " ".join(w[:max(1, int(len(w) * ratio))])
    p = post("/apply-template", {"messages": [{"role": "user", "content": ctx + "\n\n" + Q % question}]})["prompt"] + "<think>\n"
    return post("/tokenize", {"content": p, "add_special": False, "parse_special": True})["tokens"]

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

def report(arm, k, ratio, streams, t0):
    a = max(t[0] for t, _ in streams); b = min(t[-1] for t, _ in streams)
    rates = [sum(1 for x in t if a <= x <= b) / (b - a) for t, _ in streams] if b > a + 3 else []
    tm = [(l.get("timings") or {}) for _, l in streams]
    steps = [(x.get("predicted_n") or 0) - (x.get("draft_n_accepted") or 0) for x in tm]
    row = {"label": LABEL, "arm": arm, "slots_busy": k, "ratio": ratio,
           "tokens_evaluated": [l.get("tokens_evaluated") for _, l in streams],
           "tokens_cached": [l.get("tokens_cached") for _, l in streams],
           "prompt_n": [x.get("prompt_n") for x in tm],
           "predicted_n": [x.get("predicted_n") for x in tm],
           "draft_n": [x.get("draft_n") for x in tm],
           "draft_n_accepted": [x.get("draft_n_accepted") for x in tm],
           "req_step_ms": [round(x.get("predicted_ms", 0) / s, 1) if s > 0 else None for x, s in zip(tm, steps)],
           "id_slot": [l.get("id_slot") for _, l in streams],
           "window_s": round(b - a, 1),
           "tok_ms": round(1000 * k / sum(rates), 1) if rates else None,      # server ms per token-step without drafts
           "first_token_s": round(a - t0, 1), "wall_s": round(time.time() - t0, 1)}
    print(json.dumps(row), flush=True)

for k in KS:
    for ratio in RATIOS:
        toks = [tokens(q, ratio) for q in QUESTIONS[:k]]
        base = dict(SAMPLING, n_predict=N)
        for arm in ARMS:
            erase_all(); out = {}
            if arm == "ncmpl":
                t0 = time.time()
                stream(dict(base, prompt=toks[0], id_slot=0, seed=0, n_cmpl=k), out, 0)
                times, last = out[0]
                report(arm, k, ratio, [(times[i], last[i]) for i in sorted(times)], t0)
            else:
                body = dict(base, cache_prompt=(arm != "separate"))
                ts = [threading.Thread(target=stream, args=(dict(body, prompt=toks[i], seed=i), out, i)) for i in range(k)]
                t0 = time.time(); [t.start() for t in ts]; [t.join() for t in ts]
                report(arm, k, ratio, [(out[i][0][0], out[i][1][0]) for i in range(k)], t0)
