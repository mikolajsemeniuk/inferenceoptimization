# T4: step-law cost of every protocol at 1 / 4 / 12 busy slots, cached and cold document.
# Server seconds per question = sum over generated tokens of (36.2/k + 0.32 + 0.619*C) ms + prefill tokens / prefill speed.
# Token counts of the existing arms are the measured means; the ones of new protocols are stated assumptions.
import sys, json; sys.path.insert(0, "/home/mikolajsemeniuk/Projects/inferenceoptimizationbench/scratch/explore/r3-closedbook")
from lib import *
full, b3 = load("full"), load("embedding-b3000")
P = mean([r["prompt_tokens"] for r in full.values()]); T = mean([r["reasoning_tokens"] for r in full.values()]); A = mean([r["completion_tokens"] - r["reasoning_tokens"] for r in full.values()])
P3 = mean([r["prompt_tokens"] for r in b3.values()]); T3 = mean([r["reasoning_tokens"] for r in b3.values()])
EMB, RESTORE, Q = 1.56, 0.2, 60   # embedding all chunks (measured upper bound), slot restore from disk (measured 0.16-0.20 s), question + instruction tokens
print(f"measured means: full prompt {P:.0f}, thinking {T:.0f}, answer {A:.0f}; b3000 prompt {P3:.0f}, thinking {T3:.0f}")
def proto(k, cold, N=150, Tn=650, Lp=20, span=800, lookups=0.0, Ll=40, fb=0.0):
    d = {}
    doc = prefill_s(P, k) if cold else 0.0          # paid once per (cold) question by everything that reads the whole document
    d["full document"] = doc + decode_s(P, T + A, k)
    d["budget 3000 (never cached)"] = EMB + prefill_s(P3, k) + decode_s(P3, T3 + A, k)
    notes = decode_s(P, N, k)
    d["text notes, two requests (read-once)"] = doc + prefill_s(Q, k) + notes + prefill_s(Q + N + 40, k) + decode_s(Q + N + 40, Tn + A, k)
    d["text notes, KV shift (stock Closed-Book)"] = doc + (0 if cold else RESTORE) + prefill_s(Q, k) + notes + prefill_s(30, k) + decode_s(Q + N + 30, Tn + A, k)
    ptr = decode_s(P, Lp, k)
    d["pointer notes, spans re-read"] = doc + prefill_s(Q, k) + ptr + prefill_s(span + Q, k) + decode_s(span + Q, Tn + A, k)
    d["pointer notes, KV shift (narrowed book)"] = doc + (0 if cold else RESTORE) + prefill_s(Q, k) + ptr + decode_s(span + Q, Tn + A, k)
    if lookups:
        d[f"  + {lookups:g} look-ups of {Ll} tokens"] = d["pointer notes, spans re-read"] + lookups * (prefill_s(40, k) + decode_s(P, Ll, k) + prefill_s(span + Q + 200, k))
    if fb:
        d[f"  text notes + open-book fallback on {fb:.0%}"] = d["text notes, two requests (read-once)"] + fb * decode_s(P, T + A, k)
    return d
for cold in (False, True):
    print(f"\n== document {'COLD (read once per question)' if cold else 'CACHED (prefix already in the slot / restored)'}: server seconds per question; assumptions: notes 150 tokens, pointers 20 tokens, spans 800 tokens, thinking on notes/spans 650")
    rows = {k: proto(k, cold, lookups=1.5, fb=0.3) for k in (1, 4, 12)}
    for name in rows[1]:
        print(f"{name:46s} " + "  ".join(f"k={k:2d}: {rows[k][name]:5.1f} ({rows[k][name]/rows[k]['full document']:.2f}x full, {rows[k][name]/rows[k]['budget 3000 (never cached)']:.2f}x b3000)" for k in (1, 4, 12)))
print("\n== sensitivity: thinking length on notes/spans (cached, pointer KV shift vs full; text notes two requests vs full)")
for Tn in (450, 650, 885, 1100):
    print(f"thinking {Tn:4d}: " + "  ".join(f"k={k:2d}: pointer {proto(k, False, Tn=Tn)['pointer notes, KV shift (narrowed book)']:5.1f}, text {proto(k, False, Tn=Tn)['text notes, two requests (read-once)']:5.1f}, full {proto(k, False)['full document']:5.1f}" for k in (1, 4, 12)))
print("\n== load rule for text notes (cached): smallest k at which closing the book is cheaper than the full document")
for N in (100, 150, 300):
    for Tn in (450, 650, 885):
        ks = [k for k in (1, 2, 4, 8, 12) if proto(k, False, N=N, Tn=Tn)["text notes, two requests (read-once)"] < proto(k, False)["full document"]]
        print(f"notes {N:3d}, thinking on notes {Tn:3d}: cheaper from k = {ks[0] if ks else 'never'}")
print("\n== questions per document needed for a full-read protocol to beat budget 3000 (cold first read amortised over m questions)")
for k in (1, 4, 12):
    for name in ("text notes, two requests (read-once)", "pointer notes, KV shift (narrowed book)", "full document"):
        warm, b = proto(k, False)[name], proto(k, False)["budget 3000 (never cached)"]
        m = prefill_s(P, k) / (b - warm) if b > warm else float("inf")
        print(f"k={k:2d} {name:42s} m > {m:.1f}")
# open-book fallback with the real distribution of thinking tokens: fallback set = traces that still pull 3+ new document facts after token 300
tl = json.load(open(REPO + "scratch/explore/r3-closedbook/timeline_full.json"))
late = [a for a in tl if a["T"] > 300 and sum(1 for p, _ in a["anchors"] if p > 300) >= 3]
print(f"\n== open-book fallback, real token distribution: {len(late)} of {len(tl)} traces pull 3+ new document facts after token 300; they hold {sum(a['T'] for a in late)/sum(a['T'] for a in tl):.0%} of the thinking tokens")
for k in (1, 4, 12):
    base = proto(k, False)["text notes, two requests (read-once)"]
    fbc = sum(decode_s(a["prompt"], a["T"] + A, k) for a in late) / len(tl)
    print(f"k={k:2d}: notes {base:.1f} + fallback {fbc:.1f} = {base+fbc:.1f} vs full {proto(k, False)['full document']:.1f} vs b3000 {proto(k, False)['budget 3000 (never cached)']:.1f}")
