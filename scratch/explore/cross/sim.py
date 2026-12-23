"""Forward simulator of a llama-server-like batch decoder under the fitted step model:
   step time = a + b*k + c*(sum of context tokens over the k active slots); every active slot gets one token per step.
   Prompt processing is ignored (0.1-2% of time on these tasks)."""
import json, os, heapq
HERE = os.path.dirname(os.path.abspath(__file__))
M = json.load(open(os.path.join(HERE, 'stepmodel.json')))
A, B, C = M['a'], M['b'], M['c']
def fifo(reqs, k, a=A, b=B, c=C, window=None, arrivals=None):
    """reqs: list of (prompt_tokens, gen_tokens) in arrival order; k slots; closed batch unless arrivals (list of times) given.
    window: if set, a slot's KV holds at most prompt+window tokens (sliding window over generated tokens).
    Returns (wall, [latency per request from its arrival], busy_kv_time, busy_fixed_time)."""
    n = len(reqs); arr = arrivals or [0.0] * n; nxt = 0; t = 0.0
    act = []   # [remaining, depth, idx]
    lat = [0.0] * n; kv_t = 0.0; fx_t = 0.0
    def eff(d, p):
        return d if window is None else min(d, p + window)
    while nxt < n or act:
        while nxt < n and len(act) < k and arr[nxt] <= t:
            p, g = reqs[nxt]
            if g <= 0: lat[nxt] = t - arr[nxt]
            else: act.append([g, p, nxt, p])
            nxt += 1
        if not act:
            t = max(t, arr[nxt]); continue
        m = min(x[0] for x in act)
        if nxt < n and len(act) < k:   # a slot is free and a request will arrive: do not run past its arrival
            # estimate steps until arrival
            D = sum(eff(x[1], x[3]) for x in act); st = a + b * len(act) + c * D
            m = max(1, min(m, int((arr[nxt] - t) / st) + 1))
        kk = len(act)
        if window is None:
            D = sum(x[1] for x in act); kvs = c * (D * m + kk * m * (m - 1) / 2)
        else:
            kvs = 0.0
            for x in act:
                capd = x[3] + window
                if x[1] >= capd: kvs += c * capd * m
                else:
                    r = min(m, capd - x[1]); kvs += c * (x[1] * r + r * (r - 1) / 2) + c * capd * (m - r)
        fxs = m * (a + b * kk)
        t += fxs + kvs; kv_t += kvs; fx_t += fxs
        for x in act: x[0] -= m; x[1] += m
        for x in [x for x in act if x[0] <= 0]: lat[x[2]] = t - arr[x[2]]
        act = [x for x in act if x[0] > 0]
    return t, lat, kv_t, fx_t
def las(reqs, k, admit=10**9, quantum=32, a=A, b=B, c=C):
    """Least-attained-service: all requests admitted at t=0 (up to `admit` held at once), each quantum the k slots with the fewest
    generated tokens run; paused slots keep their KV but are not read."""
    n = len(reqs); t = 0.0; lat = [0.0] * n
    pool = [[g, p, i, 0] for i, (p, g) in enumerate(reqs[:admit])]; nxt = min(admit, n)
    while pool:
        pool.sort(key=lambda x: x[3]); run = pool[:k]
        m = min(quantum, min(x[0] for x in run)); kk = len(run); D = sum(x[1] for x in run)
        t += m * (a + b * kk) + c * (D * m + kk * m * (m - 1) / 2)
        for x in run: x[0] -= m; x[1] += m; x[3] += m
        done = [x for x in pool if x[0] <= 0]
        for x in done: lat[x[2]] = t
        pool = [x for x in pool if x[0] > 0]
        while nxt < n and len(pool) < admit:
            p, g = reqs[nxt]; pool.append([g, p, nxt, 0]); nxt += 1
    return t, lat
def gpu_cost(p, g, k=12, a=A, b=B, c=C, window=None):
    """marginal+shared GPU-seconds attributable to one request generating g tokens after p prompt tokens in a batch of k."""
    if window is None or g <= window: kv = c * (p * g + g * (g - 1) / 2)
    else: kv = c * (p * g + window * (window - 1) / 2 + (g - window) * window)
    return g * (a / k + b) + kv
