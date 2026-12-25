# Step time of k completions that SHARE one prompt (request option n_cmpl), same window rule and row format as
# scratch/explore/reread/smoke2.py: tokens/s inside the window in which all k children are generating.
# In a unified cache the children share the prompt cells (seq_cp only adds a sequence id to the cells).
# usage: python3 -I ncmpl.py <base url> <label> <k,...>     (NOT run by the agent that wrote it: needs the GPU server)
import json, sys, time, urllib.request
U, LABEL = sys.argv[1], sys.argv[2]
KS = [int(x) for x in sys.argv[3].split(",")]
root = "/home/mikolajsemeniuk/Projects/inferenceoptimizationbench/datasets/zai-org/LongBench/data/"
Q = "Answer the question based on the passages above. Only give me the answer and do not output any other words.\n\nQuestion: %s\nAnswer:"
def post(path, body):
    req = urllib.request.Request(U + path, json.dumps(body).encode(), {"Content-Type": "application/json"})
    return json.loads(urllib.request.urlopen(req, timeout=3600).read())
rows = [json.loads(l) for l in open(root + "hotpotqa.jsonl")]
rows = [r for r in rows if 40_000 <= len(r["context"]) <= 70_000][:12]
def prompt(r, ratio):
    w = r["context"].split(); ctx = " ".join(w[:max(1, int(len(w) * ratio))])
    return post("/apply-template", {"messages": [{"role": "user", "content": ctx + "\n\n" + Q % r["input"]}]})["prompt"] + "<think>\n"
N = 350
for k in KS:
    for ratio in (1.0, 0.5, 0.25, 0.1, 0.02):
        p = prompt(rows[0], ratio)
        # no seed: every child must sample its own continuation; cache_prompt off so that every run pays the same prefill
        body = {"prompt": p, "n_predict": N, "temperature": 0.6, "top_p": 0.95, "top_k": 20, "stream": True, "cache_prompt": False, "n_cmpl": k}
        req = urllib.request.Request(U + "/completion", json.dumps(body).encode(), {"Content-Type": "application/json"})
        times, last = {}, {}
        t0 = time.time()
        with urllib.request.urlopen(req, timeout=3600) as res:
            for line in res:
                if not line.startswith(b"data: "): continue
                try: d = json.loads(line[6:])
                except ValueError: continue
                i = d.get("index", 0)
                if d.get("content"): times.setdefault(i, []).append(time.time())
                if d.get("stop"): last[i] = d
        if len(times) != k or len(last) != k:
            print(json.dumps({"label": LABEL, "slots_busy": k, "ratio": ratio, "error": f"got {len(times)} streams, {len(last)} final results"}), flush=True)
            continue
        a = max(t[0] for t in times.values()); b = min(t[-1] for t in times.values())
        rates = [sum(1 for x in t if a <= x <= b) / (b - a) for t in times.values()] if b > a + 3 else []
        row = {"label": LABEL, "slots_busy": k, "ratio": ratio,
               "prompt_tokens": round(sum(l["tokens_evaluated"] for l in last.values()) / k),
               "window_s": round(b - a, 1), "stream_tok_s": round(sum(rates) / k, 2) if rates else None,
               "step_ms": round(1000 * k / sum(rates), 1) if rates else None, "sum_tok_s": round(sum(rates), 1) if rates else None,
               "first_token_s": round(a - t0, 1), "wall_s": round(time.time() - t0, 1),
               "distinct_outputs": len(set(l.get("content", "") for l in last.values()))}
        print(json.dumps(row), flush=True)
