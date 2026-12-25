"""arXiv sweep: date-sorted queries, several phrasings per topic.

Usage: python3 -I sweep.py <out.jsonl> [queries_file]
Writes one JSON line per unique paper (id, date, title, abstract, cats, topics, queries).
Standard library only. Generic client name, 3.2 s between requests.
"""
import json
import sys
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

NS = {"a": "http://www.w3.org/2005/Atom"}
SINCE = "2026-03-01"

QUERIES = {
    "serve-reasoning": [
        'all:"reasoning models" AND all:serving',
        'all:"reasoning model" AND all:"inference serving"',
        'all:"thinking tokens" AND (all:latency OR all:serving OR all:throughput)',
        'all:"reasoning tokens" AND (all:latency OR all:serving OR all:throughput)',
        'all:"thinking budget"',
        'all:"reasoning budget" AND all:LLM',
        'all:"reasoning effort" AND all:LLM',
        'all:overthinking AND all:"reasoning models"',
        'all:"early exit" AND all:reasoning AND all:LLM',
        'all:"early stopping" AND all:"chain-of-thought"',
        'all:"long reasoning" AND all:"time to first"',
        'all:"reasoning LLM" AND all:scheduling',
    ],
    "test-time-compute": [
        'all:"test-time compute" AND (all:efficient OR all:efficiency OR all:cost)',
        'all:"test-time scaling" AND (all:latency OR all:"wall-clock" OR all:cost)',
        'all:"efficient reasoning" AND all:LLM',
        'all:"self-consistency" AND all:LLM AND (all:cost OR all:adaptive OR all:latency)',
        'all:"inference-time compute" AND all:LLM',
        'all:"token efficiency" AND all:reasoning AND all:LLM',
    ],
    "cache": [
        'all:"semantic cache" AND all:LLM',
        'all:"semantic caching" AND all:LLM',
        'all:"prompt caching"',
        'all:"prefix caching" AND all:LLM',
        'all:"prefix cache" AND all:LLM',
        'all:"cache" AND all:"LLM agents" AND (all:latency OR all:cost)',
        'all:"response cache" AND all:LLM',
        'all:"plan caching" OR all:"agentic plan cache"',
        'all:"semantic cache" AND all:reasoning',
    ],
    "kv": [
        'all:"KV cache" AND (all:serving OR all:throughput)',
        'all:"KV cache" AND all:compression AND all:LLM',
        'all:"KV cache" AND all:reasoning',
        'all:"key-value cache" AND all:LLM AND all:eviction',
        'all:"KV cache" AND all:reuse AND all:LLM',
        'all:"KV cache" AND all:concurrency',
    ],
    "prompt": [
        'all:"prompt compression"',
        'all:"context compression" AND all:LLM AND (all:latency OR all:serving OR all:throughput)',
        'all:"context engineering" AND all:LLM',
        'all:"long context" AND all:LLM AND all:"decoding" AND (all:latency OR all:throughput)',
        'all:"context pruning" AND all:LLM',
        'all:"retrieval-augmented" AND all:latency AND all:"context length"',
        'all:"context management" AND all:agent AND all:LLM AND (all:latency OR all:cost)',
    ],
    "small-large": [
        'all:"small language model" AND all:"large language model" AND all:collaboration',
        'all:"model cascade" AND all:LLM',
        'all:"LLM routing" OR all:"LLM router"',
        'all:"speculative decoding" AND (all:serving OR all:batch OR all:reasoning)',
        'all:"speculative" AND all:reasoning AND all:"small model" AND all:LLM',
        'all:"training-free" AND all:LLM AND all:collaboration AND all:inference',
        'all:"draft" AND all:"reasoning" AND all:"large model" AND all:"small model"',
    ],
    "edge": [
        'all:"llama.cpp"',
        'all:GGUF',
        'all:"on-device" AND all:LLM AND all:inference AND (all:benchmark OR all:quantization)',
        'all:"edge" AND all:LLM AND all:inference AND all:reasoning AND all:quantization',
        'all:"unified memory" AND all:LLM',
        'all:"local LLM" AND (all:inference OR all:benchmark)',
        'all:quantization AND all:"reasoning models"',
        'all:quantization AND all:LLM AND all:"context length"',
        'all:"memory bandwidth" AND all:LLM',
        'all:"consumer hardware" AND all:LLM AND all:inference',
    ],
    "method-noise": [
        'all:nondeterminism AND all:LLM AND (all:batch OR all:inference)',
        'all:"non-determinism" AND all:LLM AND all:inference',
        'all:reproducibility AND all:LLM AND all:"temperature 0"',
        'all:"label noise" AND all:benchmark AND all:LLM AND (all:cache OR all:QA)',
        'all:"wall-clock" AND all:tokens AND all:LLM AND (all:reasoning OR all:benchmark)',
        'all:"run-to-run" AND all:LLM',
        'all:"evaluation noise" AND all:LLM',
        'all:"batch" AND all:"floating-point" AND all:LLM AND all:output',
        'all:"continuous batching" AND all:LLM',
        'all:"LLM serving" AND all:benchmark',
        'all:"LLM inference" AND all:"energy" AND all:reasoning',
    ],
    "sched": [
        'all:"LLM serving" AND all:scheduling',
        'all:"LLM serving" AND all:SLO',
        'all:"LLM inference" AND all:gateway',
        'all:"agentic" AND all:"LLM serving"',
        'all:"multi-agent" AND all:"KV cache"',
        'all:"tool calls" AND all:"LLM serving"',
    ],
}


def fetch(query, n=50):
    url = "https://export.arxiv.org/api/query?" + urllib.parse.urlencode({
        "search_query": query, "sortBy": "submittedDate", "sortOrder": "descending",
        "start": 0, "max_results": n,
    })
    req = urllib.request.Request(url, headers={"User-Agent": "lit-sweep/1.0"})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.read()
        except Exception as e:  # noqa: BLE001
            sys.stderr.write(f"retry {attempt} {query}: {e}\n")
            time.sleep(8 * (attempt + 1))
    return b""


def parse(xml):
    if not xml:
        return []
    out = []
    for e in ET.fromstring(xml).findall("a:entry", NS):
        pid = e.findtext("a:id", "", NS).rsplit("/abs/", 1)[-1]
        out.append({
            "id": pid.split("v")[0],
            "date": e.findtext("a:published", "", NS)[:10],
            "title": " ".join(e.findtext("a:title", "", NS).split()),
            "abstract": " ".join(e.findtext("a:summary", "", NS).split()),
            "cats": [c.get("term") for c in e.findall("a:category", NS)],
        })
    return out


def main():
    out_path = sys.argv[1]
    queries = QUERIES
    if len(sys.argv) > 2:
        queries = json.load(open(sys.argv[2]))
    papers = {}
    for topic, qs in queries.items():
        for q in qs:
            rows = parse(fetch(q))
            kept = 0
            for r in rows:
                if r["date"] < SINCE:
                    continue
                kept += 1
                p = papers.setdefault(r["id"], dict(r, topics=[], queries=[]))
                if topic not in p["topics"]:
                    p["topics"].append(topic)
                p["queries"].append(q)
            sys.stderr.write(f"{topic:18s} {len(rows):3d} got {kept:3d} recent | {q}\n")
            time.sleep(3.2)
    with open(out_path, "w") as f:
        for p in sorted(papers.values(), key=lambda p: p["date"], reverse=True):
            f.write(json.dumps(p) + "\n")
    sys.stderr.write(f"unique recent papers: {len(papers)}\n")


if __name__ == "__main__":
    main()
