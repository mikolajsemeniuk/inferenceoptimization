# Does a stock llama-server keep the KV of selected document chunks and drop the rest (n_cache_reuse = KV shifting)?
# usage: python3 -I check.py <base url>
import json, sys, urllib.request
U = sys.argv[1]
def post(path, body):
    req = urllib.request.Request(U + path, json.dumps(body).encode(), {"Content-Type": "application/json"})
    return json.loads(urllib.request.urlopen(req, timeout=600).read())
tok = lambda s: post("/tokenize", {"content": s})["tokens"]
row = json.loads(open("/home/mikolajsemeniuk/Projects/inferenceoptimizationbench/datasets/zai-org/LongBench/data/hotpotqa.jsonl").readline())
words = row["context"].split()[:3000]
chunks = [tok(" ".join(words[i:i+100]) + "\n") for i in range(0, len(words), 100)]
pre = tok("<|im_start|>user\n")
suf = tok("\n\nAnswer the question based on the passages above. Only give me the answer and do not output any other words.\n\nQuestion: %s\nAnswer:<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n" % row["input"])
full = pre + [t for c in chunks for t in c] + suf
keep = [2, 7, 8, 15, 22]
sub = pre + [t for i in keep for t in chunks[i]] + suf
def run(prompt, slot, reuse=None, n=24):
    body = {"prompt": prompt, "n_predict": n, "temperature": 0, "cache_prompt": True, "id_slot": slot}
    if reuse is not None: body["n_cache_reuse"] = reuse
    r = post("/completion", body)
    return {"prompt_tokens": len(prompt), "evaluated_now": r["timings"]["prompt_n"], "cached": r.get("tokens_cached"), "prompt_ms": round(r["timings"]["prompt_ms"]), "text": r["content"][:60]}
subset = lambda keep: pre + [t for i in keep for t in chunks[i]] + suf
A, B, C = [2, 7, 8, 15, 22], [1, 9, 10, 20, 27], [4, 5, 13, 21, 29]
print("gold:", row["answers"], "| server started with --cache-ram 0 (no host-memory prompt cache)")
print("full prompt", len(full), "subset prompt", len(subset(A)), "chunks", len(chunks))
print("1 full, slot 0, cold          ", run(full, 0))
print("2 subset A, slot 0, reuse=16  ", run(subset(A), 0, 16))
print("3 subset A, slot 1, cold      ", run(subset(A), 1))
print("4 full, slot 0 again          ", run(full, 0))
print("5 subset B, slot 0, NO reuse  ", run(subset(B), 0))
print("6 subset B, slot 1, cold      ", run(subset(B), 1))
print("7 full, slot 0                ", run(full, 0))
print("  save   ", {k: v for k, v in post("/slots/0?action=save", {"filename": "doc.bin"}).items() if k in ("n_saved", "n_written", "timings")})
print("  restore", {k: v for k, v in post("/slots/1?action=restore", {"filename": "doc.bin"}).items() if k in ("n_restored", "n_read", "timings")})
print("8 subset C, slot 1, reuse=16  ", run(subset(C), 1, 16))
print("9 subset C, slot 0, reuse=16  ", run(subset(C), 0, 16), "(slot 0 still holds the full document)")
print("10 full, slot 1 (after subset)", run(full, 1))
