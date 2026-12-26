# Stage 3 of round 5: reader factor of shared cells, quantised KV without --kv-unified, drafts on shared cells.
import json, sys
sys.path.insert(0, "/home/mikolajsemeniuk/Projects/inferenceoptimizationbench/scratch/explore/route")
from common import solve
R = "/home/mikolajsemeniuk/Projects/inferenceoptimizationbench/output/explore/"
A, B, C = 36.1, 0.37, 0.611
rows = [json.loads(l) for l in open(R + "readers.jsonl")]
print("readers of shared cells: step ms (effective reads of the shared prompt), n_cmpl = k identical prompts")
for ratio in (1.0, 0.5):
    for lab in ("rows", "dense"):
        out = []
        for r in sorted((r for r in rows if r["label"] == lab and r["ratio"] == ratio), key=lambda r: r["slots_busy"]):
            k = r["slots_busy"]; P = r["tokens_evaluated"][0] / 1000 if isinstance(r["tokens_evaluated"], list) else r["tokens_evaluated"] / 1000
            step = r.get("tok_ms") or r.get("req_step_ms")
            if isinstance(step, list): step = sum(step) / len(step)
            tails = k * 0.175
            reads = ((step - A - B * k) / C - tails) / P
            out.append(f"{k}:{step:.0f}({reads:.2f})")
        print(f"  ratio {ratio} {lab:5} P={P:.1f}k  " + " ".join(out))
print("\nKV type without --kv-unified: fitted law")
by = {}
for l in open(R + "kvprec-nounified.jsonl"):
    r = json.loads(l); by.setdefault(r["label"], []).append(r)
for lab, rs in by.items():
    rs = [r for r in rs if r["step_ms"]]
    a, b, c = solve([[1, r["slots_busy"], r["slots_busy"] * (r["prompt_tokens"] + 175) / 1000] for r in rs], [r["step_ms"] for r in rs])
    err = sum(abs(a + b * r["slots_busy"] + c * r["slots_busy"] * (r["prompt_tokens"] + 175) / 1000 - r["step_ms"]) / r["step_ms"] for r in rs) / len(rs)
    full12 = [r["step_ms"] for r in rs if r["slots_busy"] == 12 and r["ratio"] == 1.0]
    ft = [r["first_token_s"] for r in rs if r["slots_busy"] == 12 and r["ratio"] == 1.0]
    print(f"  {lab}: step = {a:.1f} + {b:.2f} k + {c:.3f} k C  (err {100*err:.1f}%)  12 slots x full doc: {full12} ms, first token {ft} s")
print("\ndrafts on shared cells")
for l in open(R + "spec-share.jsonl"):
    r = json.loads(l)
    f = lambda v: round(sum(v) / len(v), 1) if isinstance(v, list) and v and all(isinstance(x, (int, float)) for x in v) else v
    print(f"  {r['label']:6} {r['arm']:6} k={r['slots_busy']:2} tok_ms={f(r.get('tok_ms'))} req_step_ms={f(r.get('req_step_ms'))} predicted_n={f(r.get('predicted_n'))} draft_n={f(r.get('draft_n'))} accepted={f(r.get('draft_n_accepted'))} prompt_n={r.get('prompt_n')[:3] if isinstance(r.get('prompt_n'), list) else r.get('prompt_n')} wall={r['wall_s']}")
