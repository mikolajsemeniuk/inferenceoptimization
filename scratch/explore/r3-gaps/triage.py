"""Rank sweep results by keyword relevance. Usage: python3 -I triage.py sweep.jsonl [min_score] [topic]"""
import json, re, sys
W = {
 r"reasoning model|thinking model|thinking token|reasoning token|thinking budget|reasoning budget|reasoning effort|overthink": 3,
 r"serving|throughput|latency|wall-clock|time-to-first|TTFT|concurren|batch": 2,
 r"KV cache|key-value cache|prefix cach|prompt cach|semantic cach": 3,
 r"llama\.cpp|GGUF|unified memory|memory bandwidth|edge|on-device|consumer": 2,
 r"training-free|without training|no training|plug-and-play|gateway|proxy|black-box": 2,
 r"prompt compression|context compression|context length|long context|long-context": 2,
 r"nondetermin|non-determin|reproducib|run-to-run|label noise|flip": 3,
 r"quantiz": 1, r"early exit|early stopping|early-exit": 2, r"speculative": 1,
 r"small model|small language model|cascade|routing|router": 1,
 r"limitation|future work|open problem|we do not|remains": 1,
}
ps = [json.loads(l) for l in open(sys.argv[1])]
mn = int(sys.argv[2]) if len(sys.argv) > 2 else 6
topic = sys.argv[3] if len(sys.argv) > 3 else None
for p in ps:
    t = p["title"] + " " + p["abstract"]
    p["score"] = sum(w for k, w in W.items() if re.search(k, t, re.I)) + len(p["topics"])
ps.sort(key=lambda p: (-p["score"], p["date"]))
n = 0
for p in ps:
    if p["score"] >= mn and (topic is None or topic in p["topics"]):
        n += 1
        print(f'{p["score"]:2d} {p["id"]} {p["date"]} [{",".join(p["topics"])}] {p["title"][:150]}')
print(n, "of", len(ps), file=sys.stderr)
