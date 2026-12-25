# T5: is the loss of small contexts a loss of evidence (selection) or of reasoning (the thinker cannot work on short context)?
# Proxy for "the evidence reached the thinker": the gold answer string is written somewhere in its thinking.
import sys; sys.path.insert(0, "/home/mikolajsemeniuk/Projects/inferenceoptimizationbench/scratch/explore/r3-closedbook")
from lib import *
D = docs()
def seen(r, answers):
    R = norm(r["reasoning"] or "")
    return any(norm(a) in R for a in answers if norm(a) not in ("yes", "no") and len(norm(a)) > 1)
ids = [i for i in load("full") if norm(D[i]["answers"][0]) not in ("yes", "no")]
print(f"questions with a span answer: {len(ids)}")
print(f"{'arm':16s} {'prompt':>6s} {'F1':>6s} {'gold seen':>10s} {'F1|seen':>8s} {'F1|not seen':>11s} {'thinking|seen':>13s} {'thinking|not':>12s}")
base = None
for tag in ["full", "embedding-0.50", "embedding-b4500", "embedding-b3000", "embedding-0.25", "embedding-b2000", "embedding-0.10", "embedding-b1000", "embedding-0.05"]:
    rr = load(tag)
    S = [i for i in ids if seen(rr[i], D[i]["answers"])]; N = [i for i in ids if i not in set(S)]
    print(f"{tag:16s} {mean([rr[i]['prompt_tokens'] for i in ids]):6.0f} {mean([rr[i]['score'] for i in ids]):6.3f} {len(S)/len(ids):10.0%} {mean([rr[i]['score'] for i in S]):8.3f} {mean([rr[i]['score'] for i in N]):11.3f} {mean([rr[i]['reasoning_tokens'] for i in S]):13.0f} {mean([rr[i]['reasoning_tokens'] for i in N]):12.0f}")
# paired: questions where the gold is seen both in full and in b1000 -> same accuracy?
f, b = load("full"), load("embedding-b1000")
both = [i for i in ids if seen(f[i], D[i]["answers"]) and seen(b[i], D[i]["answers"])]
d = [b[i]["score"] - f[i]["score"] for i in both]; lo, hi = boot(d)
print(f"\ngold seen in the thinking of both full and b1000: n={len(both)}; F1 full {mean([f[i]['score'] for i in both]):.3f}, b1000 {mean([b[i]['score'] for i in both]):.3f}, difference {mean(d)*100:+.1f} points [{lo*100:+.1f}, {hi*100:+.1f}]; thinking tokens full {mean([f[i]['reasoning_tokens'] for i in both]):.0f}, b1000 {mean([b[i]['reasoning_tokens'] for i in both]):.0f}")
only_f = [i for i in ids if seen(f[i], D[i]["answers"]) and not seen(b[i], D[i]["answers"])]
print(f"gold seen in full but not in b1000: n={len(only_f)}; F1 full {mean([f[i]['score'] for i in only_f]):.3f}, b1000 {mean([b[i]['score'] for i in only_f]):.3f}; by task: " + ", ".join(f"{t} {sum(1 for i in only_f if t in i)}" for t in TASKS))
