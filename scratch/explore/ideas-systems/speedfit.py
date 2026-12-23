"""Per-request decode speed with reconstructed batch state, from recorded runs (logic copied from cross/s5a_speed.py and s5c_stepcheck.py;
nothing is imported from cross/, because importing cross/s5b_stepmodel.py rewrites cross/stepmodel.json)."""
import os, json, glob, heapq
from common import OUT
def runs():
    for sp in sorted(glob.glob(OUT + '/**/*.summary.json', recursive=True)):
        jp = sp.replace('.summary.json', '.jsonl')
        if not os.path.exists(jp): continue
        s = json.load(open(sp))
        if isinstance(s, list) or 'workers' not in s: continue
        rows = [json.loads(l) for l in open(jp) if l.strip()]
        if not rows or 'latency_s' not in rows[0]: continue
        yield s, rows, jp
def timeline(rows, W):
    free = [0.0] * W; heapq.heapify(free); out = []
    for r in rows:
        s = heapq.heappop(free); e = s + r.get('latency_s', 0) + r.get('overhead_s', 0)
        out.append((s, e)); heapq.heappush(free, e)
    return out
def solve(A, y):
    k = len(A[0]); M = [[sum(r[i] * r[j] for r in A) for j in range(k)] + [sum(r[i] * v for r, v in zip(A, y))] for i in range(k)]
    for i in range(k):
        p = max(range(i, k), key=lambda r: abs(M[r][i])); M[i], M[p] = M[p], M[i]
        for r in range(k):
            if r != i:
                f = M[r][i] / M[i][i]
                for c in range(i, k + 1): M[r][c] -= f * M[i][c]
    return [M[i][k] / M[i][i] for i in range(k)]
def collect(pred):
    """rows: (run, seconds per generated token, mean active streams, mean context tokens held by all active slots, own mean context, tokens, workers, id)"""
    data = []
    for s, rows, jp in runs():
        name = os.path.relpath(jp, OUT)
        if not pred(name) or 'cnndm' in name or 'longbench' in name or 'humaneval' in name: continue
        W = s['workers']; iv = timeline(rows, W)
        G = [(e - r.get('predict_s', 0), e, r['prompt_tokens'], r['completion_tokens']) for r, (st, e) in zip(rows, iv)]
        for i, (g0, g1, pt, n) in enumerate(G):
            if n < 50 or g1 <= g0: continue
            K = 12; conc = 0.0; ctx = 0.0
            for q in range(K):
                t = g0 + (g1 - g0) * (q + 0.5) / K
                for (h0, h1, p2, n2) in G:
                    if h0 <= t < h1: conc += 1; ctx += p2 + n2 * (t - h0) / (h1 - h0)
            data.append((name, (g1 - g0) / n, conc / K, ctx / K, pt + n / 2, n, W, rows[i].get('id')))
    return data
