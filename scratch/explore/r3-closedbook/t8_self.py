# T8: ready-made analysis of the queued notes arms (self-w150, selft-w150, self-w300), same pairing as the other arms.
# Run when output/explore/reread/<arm>/think/ exists:  python3 -I t8_self.py
import sys, re; sys.path.insert(0, "/home/mikolajsemeniuk/Projects/inferenceoptimizationbench/scratch/explore/r3-closedbook")
from lib import *
D = docs(); full, b3 = load("full"), load("embedding-b3000")
def seen(r, answers):
    R = norm(r["reasoning"] or "")
    return any(norm(a) in R for a in answers if norm(a) not in ("yes", "no") and len(norm(a)) > 1)
def notef(r, key):
    m = re.search(key + r"=([\d.]+)", r.get("note", "")); return float(m.group(1)) if m else 0.0
A = mean([r["completion_tokens"] - r["reasoning_tokens"] for r in full.values()])
for arm in ("self-w150", "selft-w150", "self-w300"):
    rr = load(arm)
    if not rr: print(f"{arm}: no results yet"); continue
    ids = [i for i in full if i in rr]
    print(f"\n== {arm}: n={len(ids)}; truncated {sum(1 for i in ids if rr[i]['finish_reason'] != 'stop')}")
    for ref_name, ref in (("full", full), ("b3000", b3)):
        d = [rr[i]["score"] - ref[i]["score"] for i in ids]; lo, hi = boot(d)
        print(f"F1 {mean([rr[i]['score'] for i in ids]):.3f} vs {ref_name} {mean([ref[i]['score'] for i in ids]):.3f}: {mean(d)*100:+.1f} points [{lo*100:+.1f}, {hi*100:+.1f}]")
    for t in TASKS:
        s = [i for i in ids if t in i]; d = [rr[i]["score"] - full[i]["score"] for i in s]; lo, hi = boot(d)
        print(f"  {t:9s} {mean([rr[i]['score'] for i in s]):.3f} vs full {mean([full[i]['score'] for i in s]):.3f}: {mean(d)*100:+.1f} [{lo*100:+.1f}, {hi*100:+.1f}]")
    N = mean([notef(rr[i], "notes_tokens") for i in ids]); NT = mean([notef(rr[i], "notes_thinking_tokens") for i in ids]); Tn = mean([rr[i]["reasoning_tokens"] for i in ids]); Pn = mean([rr[i]["prompt_tokens"] for i in ids])
    print(f"notes: {N:.0f} completion tokens of which thinking {NT:.0f}; phase 2 prompt {Pn:.0f} tokens, thinking {Tn:.0f} (full: {mean([full[i]['reasoning_tokens'] for i in ids]):.0f}, b3000: {mean([b3[i]['reasoning_tokens'] for i in ids]):.0f})")
    sp = [i for i in ids if norm(D[i]["answers"][0]) not in ("yes", "no")]
    S = [i for i in sp if seen(rr[i], D[i]["answers"])]
    print(f"gold written in the phase-2 thinking: {len(S)/len(sp):.0%} (full 81%, b3000 78%, b1000 64%); F1 when written {mean([rr[i]['score'] for i in S]):.3f}, when not {mean([rr[i]['score'] for i in sp if i not in set(S)]):.3f}")
    P = mean([full[i]["prompt_tokens"] for i in ids])
    for cold in (False, True):
        out = []
        for k in (1, 4, 12):
            c = (prefill_s(P, k) if cold else 0) + sum(decode_s(full[i]["prompt_tokens"], notef(rr[i], "notes_tokens"), k) + prefill_s(rr[i]["prompt_tokens"], k) + decode_s(rr[i]["prompt_tokens"], rr[i]["completion_tokens"], k) for i in ids) / len(ids)
            f = (prefill_s(P, k) if cold else 0) + sum(decode_s(full[i]["prompt_tokens"], full[i]["completion_tokens"], k) for i in ids) / len(ids)
            b = 1.56 + sum(prefill_s(b3[i]["prompt_tokens"], k) + decode_s(b3[i]["prompt_tokens"], b3[i]["completion_tokens"], k) for i in ids) / len(ids)
            out.append(f"k={k}: {c:.1f} s (full {f:.1f}, b3000 {b:.1f})")
        print(("cold  " if cold else "cached") + " step-law cost per question: " + "; ".join(out))
