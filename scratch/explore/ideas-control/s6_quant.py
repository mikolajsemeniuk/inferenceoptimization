"""Kill-test C8: weight precision x early exit x load. Recorded thinking runs of Q8_0 / Q6_K / Q4_K_M / Q3_K_M / Q2_K on the same
questions (output/baseline, output/quantization; cap 16384). Early exit here is the probe-free rule of trace/findings.md
(stop at the second statement of the same answer while the trace has named one candidate only), because probes exist for Q8 only.
Cost: step = A_p + B*k + C*context; the context slope C and B are taken from the Q8 fit (cross/findings.md: the slope does not
shrink with precision); A_p is estimated per precision from the recorded seconds per token of the same runs (12 busy slots assumed).
"""
import os, sys, json, collections; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib
from lib import mean, B, C
ex = lib._ex
PREC = [('Q8_0', 'baseline/Q8_0'), ('Q6_K', 'quantization/Q6_K'), ('Q4_K_M', 'quantization/Q4_K_M'), ('Q3_K_M', 'quantization/Q3_K_M'), ('Q2_K', 'quantization/Q2_K')]
NP = 12
def rows(path):
    out = {}
    if not os.path.exists(path): return out
    for r in lib.jl(path): out[r['id']] = r
    return out
def exit2(r, need=2):
    """(score, thinking tokens used, exited?)"""
    txt = r.get('reasoning') or ''; rt = max(r['reasoning_tokens'], 1); kind = r['kind']
    ev = ex.commits(txt, 'choice' if kind == 'choice' else 'number'); seen = []
    for pos, cand, _ in ev:
        seen.append(cand)
        if len(set(seen)) > 1: break
        if len(seen) >= need:
            return ex.gold_ok(cand, r['answers'], 'choice' if kind == 'choice' else 'number'), int(pos / max(len(txt), 1) * rt) + 12, True
    return None
def price(p, segs, Ap, k): return sum(g * (Ap / k + B) + C * ((p + d0) * g + g * (g - 1) / 2) for d0, g in segs)

if __name__ == '__main__':
    for task in ['gsm8k', 'mmlupro']:
        data = {tag: rows(f'{lib.ROOT}/{path}/think/{task}.jsonl') for tag, path in PREC}
        ids = set.intersection(*[set(d) for d in data.values() if d])
        print('=====', task, 'questions common to all precisions:', len(ids), {t: len(d) for t, d in data.items()})
        Ap = {}
        for tag, d in data.items():
            allr = list(d.values()); tk = sum(r['completion_tokens'] for r in allr); sec = sum(r['predict_s'] for r in allr)
            dbar = sum(r['completion_tokens'] * (r['prompt_tokens'] + r['completion_tokens'] / 2) for r in allr) / tk
            Ap[tag] = sec / tk - NP * B - NP * C * dbar
            print('   %-7s recorded %.1f ms per token per stream, token-weighted depth %.0f -> fixed step part A = %.1f ms' % (tag, 1000 * sec / tk, dbar, 1000 * Ap[tag]))
        print('  %-7s %-12s  acc   think tok  exits | GPU-s/request k=1   k=12   k=32 | GPU-s per correct k=1   k=12   k=32 | speed-up vs Q8 full (per correct) k=1  k=12  k=32' % ('weights', 'rule'))
        ref = None; table = {}
        for tag, _ in PREC:
            d = data[tag]
            for rn in ['full', 'exit@2nd commit', 'exit@1st commit']:
                sc = []; tk = []; g = {1: [], 12: [], 32: []}; nex = 0
                for i in sorted(ids):
                    r = d[i]; p = r['prompt_tokens']
                    e = exit2(r, 2 if '2nd' in rn else 1) if rn != 'full' else None
                    if e: s, t, _ = e; segs = [(0, t)]; nex += 1
                    else:
                        s = r['score'] if r['finish_reason'] != 'length' else 0; t = r['reasoning_tokens']; segs = [(0, r['completion_tokens'])]
                    sc.append(s); tk.append(t)
                    for k in g: g[k].append(price(p, segs, Ap[tag], k))
                acc = mean(sc); row = (acc, mean(tk), {k: mean(v) for k, v in g.items()})
                table[(tag, rn)] = row
                if ref is None: ref = row
                pc = {k: row[2][k] / max(acc, 1e-9) for k in g}; rpc = {k: ref[2][k] / ref[0] for k in g}
                print('  %-7s %-16s %5.1f  %6.0f   %5.1f%% |           %7.1f %6.2f %6.2f |            %7.1f %6.2f %6.2f |            %5.2f %5.2f %5.2f' % (
                    tag, rn, 100 * acc, row[1], 100 * nex / len(ids), row[2][1], row[2][12], row[2][32], pc[1], pc[12], pc[32], rpc[1] / pc[1], rpc[12] / pc[12], rpc[32] / pc[32]))
        for rn in ['full', 'exit@2nd commit']:
            for k in [1, 12, 32]:
                best = min(PREC, key=lambda t: table[(t[0], rn)][2][k] / max(table[(t[0], rn)][0], 1e-9))[0]
                ok = [t for t, _ in PREC if table[(t, rn)][0] >= table[('Q8_0', rn)][0] - 0.02]
                best_ok = min(ok, key=lambda t: table[(t, rn)][2][k])
                print('   cheapest per correct answer, %-16s k=%-2d: %-7s | cheapest within 2 pt of Q8 accuracy: %s' % (rn, k, best, best_ok))
