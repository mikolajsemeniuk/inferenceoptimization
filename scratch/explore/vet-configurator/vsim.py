"""Batch-decoder simulator under the step law  t_step = a + b*k + c*(context tokens held by the k active slots).
Same law as ../cross/sim.py, extended: a request is a list of segments (start_depth, tokens) run in one slot one after
another (thinking, a forked probe answer, more thinking, a fallback answer ...); arrivals; start and end time per request.
Every active slot gets one token per step. Prompt processing is ignored (0.1-2% of the time on these tasks)."""
import json, os, math, random
HERE = os.path.dirname(os.path.abspath(__file__))
LAW = json.load(open(os.path.join(HERE, 'law_q8.json')))   # copy of the published law (cross/stepmodel.json, balanced fit); a local copy because that file is rewritten whenever cross/s5b or s5c is run
A, B, C = LAW['a'], LAW['b'], LAW['c']
def run(reqs, k, a=A, b=B, c=C, arrivals=None, b2=0.0):
    """reqs: list of segment lists [(start_depth, tokens), ...] in arrival order. k slots, FIFO admission.
    b2: optional quadratic per-stream term (step = a + b*k + b2*k*k + c*ctx), for sensitivity only.
    Returns dict(wall, start[], end[], kv (time reading context), fx (fixed + per-stream time), tok, peak (largest total
    context held by active slots), occ (time-average number of active slots while busy))."""
    n = len(reqs); arr = arrivals or [0.0] * n; nxt = 0; t = 0.0
    act = []   # [remaining in segment, depth, idx, segment no]
    st = [0.0] * n; en = [0.0] * n; kv_t = 0.0; fx_t = 0.0; tok = 0; peak = 0; act_t = 0.0
    while nxt < n or act:
        while nxt < n and len(act) < k and arr[nxt] <= t:
            segs = [s for s in reqs[nxt] if s[1] > 0]; reqs[nxt] = segs
            st[nxt] = t
            if not segs: en[nxt] = t
            else: act.append([segs[0][1], segs[0][0], nxt, 0])
            nxt += 1
        if not act:
            t = max(t, arr[nxt]); continue
        kk = len(act); D = sum(x[1] for x in act); m = min(x[0] for x in act)
        if nxt < n and kk < k:   # a slot is free: do not run past the next arrival
            dt = arr[nxt] - t; base = a + b * kk + b2 * kk * kk + c * D - c * kk / 2.0; q = c * kk
            ms = int(math.ceil((-base + math.sqrt(base * base + 2 * q * dt)) / q)) if q > 0 else int(math.ceil(dt / base))
            m = max(1, min(m, ms))
        kvs = c * (D * m + kk * m * (m - 1) / 2.0); fxs = m * (a + b * kk + b2 * kk * kk)
        t += kvs + fxs; kv_t += kvs; fx_t += fxs; tok += m * kk; peak = max(peak, D + kk * m); act_t += kk * (kvs + fxs)
        keep = []
        for x in act:
            x[0] -= m; x[1] += m
            if x[0] <= 0:
                segs = reqs[x[2]]; j = x[3] + 1
                if j < len(segs): x[0], x[1], x[3] = segs[j][1], segs[j][0], j; keep.append(x)
                else: en[x[2]] = t
            else: keep.append(x)
        act = keep
    return dict(wall=t, start=st, end=en, kv=kv_t, fx=fx_t, tok=tok, peak=peak, occ=act_t / max(kv_t + fx_t, 1e-12))
def plain(p, g): return [(p, g)]
def poisson(n, rate, seed=1):
    rnd = random.Random(seed); t = 0.0; out = []
    for _ in range(n):
        t += rnd.expovariate(rate); out.append(t)
    return out
def pct(v, p):
    s = sorted(v); return s[min(len(s) - 1, int(p * len(s)))] if s else float('nan')
