"""Print the limitations / future-work text of converted papers.
Usage: python3 -I gaps.py <max_chars> id...   (reads raw/<id>.txt, pdftotext reading order)"""
import re, sys, json, glob
D = "/home/mikolajsemeniuk/Projects/inferenceoptimizationbench/scratch/explore/r3-gaps/"
titles = {}
for f in glob.glob(D + "api/*.jsonl"):
    for l in open(f):
        p = json.loads(l); titles[p["id"]] = p["title"]
HEAD = re.compile(r"\n\s*(?:\d+(?:\.\d+)*\.?\s+|[A-Z]\.?\s+)?(Limitations?(?: and Conclusions?)?|LIMITATIONS(?: AND [A-Z ]+)?|Limitations?(?: and [A-Za-z ]+)?|Threats to Validity|Discussion and Limitations|Limitations and Future Work|Future Work|Discussion|Scope and Limitations|Caveats)\s*\.?\s*\n", re.I)
STRONG = re.compile(r"future work|we leave|left (?:for|to) future|limitation|we do not|we did not|remains? (?:open|unclear|unexplored)|not (?:evaluated|measured|tested|studied)|beyond the scope|out of scope|open question", re.I)
mx = int(sys.argv[1])
for pid in sys.argv[2:]:
    t = open(D + f"raw/{pid}.txt", errors="ignore").read()
    cut = None
    for m in re.finditer(r"\n\s*(References|REFERENCES|Bibliography)\s*\n", t):
        cut = m
    body = t[:cut.start()] if cut and cut.start() > len(t) * 0.3 else t
    body = re.sub(r"\b([A-Z]) ([A-Z]{3,})\b", r"\1\2", body)
    print(f"\n=== {pid} {titles.get(pid, '')}")
    heads = [m for m in HEAD.finditer(body) if re.search(r"limit|threat|future|caveat", m.group(1), re.I)]
    if not heads:
        heads = [m for m in HEAD.finditer(body)][-1:]
    out = ""
    for m in heads[:2]:
        seg = body[m.end(): m.end() + mx]
        out += f"[{m.group(1).strip()}] " + re.sub(r"\s+", " ", re.sub(r"-\n", "", seg)) + "\n"
    if len(out) < 400:
        flat = re.sub(r"\s+", " ", re.sub(r"-\n", "", body))
        sents = [s for s in re.split(r"(?<=[.!?])\s+(?=[A-Z])", flat) if STRONG.search(s) and 40 < len(s) < 450]
        out += "[cue sentences] " + " | ".join(sents[-8:])
    print(out[: mx * 2])
