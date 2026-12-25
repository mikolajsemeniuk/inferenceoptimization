"""Event-driven simulator of a batched LLM server where the gateway may stop a request's thinking while it runs.

Same server model as scratch/explore/sched/sim.py (step law + interleaved prefill, FCFS, 12 slots); checked against it in
test_dsim.py. The difference: a request is a Python generator (a "policy script") that yields the number of tokens to
generate until its next decision and can read the server state (requests in system) at that moment.

Stdlib only, run with python3 -I.
"""
import collections
import random

INF = 10 ** 9


class Params:
    def __init__(self, a=36.2, b=0.32, c=0.619, n_batch=2048, prefill=True, nslot=12):
        self.a, self.b, self.c, self.n_batch, self.prefill, self.nslot = a, b, c, n_batch, prefill, nslot
        pts = [(1, 2700.0), (2, 2700.0), (4, 2200.0), (8, 1750.0), (12, 1500.0)]
        tab = [0.0] * (max(nslot, 12) + 1)
        for k in range(1, len(tab)):
            r = 1500.0
            if k < 12:
                for (k0, r0), (k1, r1) in zip(pts, pts[1:]):
                    if k0 <= k <= k1:
                        r = r0 + (r1 - r0) * (k - k0) / (k1 - k0)
                        break
            tab[k] = r
        tab[0] = tab[1]
        self.rate = tab


class Env:
    """What a policy script may look at / do."""
    __slots__ = ('nsys', 'nbusy', 'u', 'i', 'ctx', 't', 'stat')

    def rewind(self, n):
        """n generated tokens are dropped from the context of the current request (failed probe, discarded thinking)."""
        self.ctx[self.i] -= n


def _steps(base, inc, dt):
    """Smallest n >= 1 with n*base + inc*n*(n-1)/2 >= dt."""
    if dt <= base:
        return 1
    B = base - inc / 2.0
    n = int((-B + (B * B + 2.0 * inc * dt) ** 0.5) / inc) if inc > 0 else int(dt / base)
    if n < 1:
        n = 1
    while n * base + inc * n * (n - 1) / 2.0 < dt:
        n += 1
    while n > 1 and (n - 1) * base + inc * (n - 1) * (n - 2) / 2.0 >= dt:
        n -= 1
    return n


def simulate(arr, recs, policy, prm, useed=0):
    """arr: arrival times (ms, sorted). recs: trajectory record per request. policy(rec, env) -> generator.
    Returns per-request lists: latency (s), score, generated tokens, wait (s); and the makespan (s)."""
    N = len(arr)
    a, b, c = prm.a, prm.b, prm.c / 1000.0
    nslot, rate, n_batch = prm.nslot, prm.rate, prm.n_batch
    rng = random.Random(useed * 7919 + 17)
    us = [rng.random() for _ in range(N)]
    pre = [0] * N
    gen = [0] * N
    target = [0] * N
    ctx = [0] * N
    script = [None] * N
    t_adm = [0.0] * N
    t_done = [0.0] * N
    score = [0.0] * N
    env = Env()
    env.ctx = ctx
    env.stat = {}
    active = []
    queue = collections.deque()
    t = 0.0
    nxt = 0
    done = 0
    busy_time = 0.0
    while done < N:
        while nxt < N and arr[nxt] <= t:
            queue.append(nxt)
            nxt += 1
        while queue and len(active) < nslot:
            i = queue.popleft()
            env.nsys = len(active) + 1 + len(queue)
            env.nbusy = len(active) + 1
            env.i, env.u, env.t = i, us[i], t
            r = recs[i]
            ctx[i] = r.P
            pre[i] = r.P if prm.prefill else 0
            g = policy(r, env)
            script[i] = g
            target[i] = next(g)
            active.append(i)
            t_adm[i] = t
        if not active:
            t = arr[nxt]
            continue
        k_busy = len(active)
        t0 = t
        prefilling = [i for i in active if pre[i] > 0]
        if prefilling:
            gens = [i for i in active if pre[i] == 0]
            budget = n_batch
            for i in prefilling:
                r = pre[i]
                take = r if r < budget else budget
                pre[i] = r - take
                budget -= take
                if take == r:
                    gens.append(i)
                if budget == 0:
                    break
            t += (n_batch - budget) / rate[k_busy] * 1000.0
            n = 1
        else:
            gens = active
            k = k_busy
            S0 = 0
            n = 1 << 60
            for i in gens:
                S0 += ctx[i]
                r = target[i] - gen[i]
                if r < n:
                    n = r
            base = a + b * k + c * S0
            inc = c * k
            if nxt < N and k_busy < nslot:
                h = arr[nxt] - t
                nh = _steps(base, inc, h)
                if nh < n:
                    n = nh
            t += n * base + inc * n * (n - 1) / 2.0
        busy_time += (t - t0) * k_busy
        hit = False
        for i in gens:
            gen[i] += n
            ctx[i] += n
            if gen[i] >= target[i]:
                hit = True
        if hit:
            while nxt < N and arr[nxt] <= t:
                queue.append(nxt)
                nxt += 1
            keep = []
            nq = len(queue)
            nact = len(active)
            for i in active:
                if gen[i] >= target[i] and pre[i] == 0:
                    env.nsys = nact + nq
                    env.nbusy = nact
                    env.i, env.u, env.t = i, us[i], t
                    try:
                        target[i] += script[i].send(None)
                        keep.append(i)
                    except StopIteration as e:
                        score[i] = e.value
                        t_done[i] = t
                        script[i] = None
                        done += 1
                        nact -= 1
                else:
                    keep.append(i)
            active = keep
    lat = [(t_done[i] - arr[i]) / 1000.0 for i in range(N)]
    wait = [(t_adm[i] - arr[i]) / 1000.0 for i in range(N)]
    return dict(lat=lat, score=score, tok=gen, wait=wait, makespan=t / 1000.0, occ=busy_time / t if t else 0.0,
                stat=env.stat)


# ----------------------------------------------------------------------------- arrivals

def arrivals(seed, n, lam, burst=None):
    """Poisson arrivals with rate lam (req/s); lam None = all at t=0.
    burst = (hi_mult, lo_mult, hi_dur_s, lo_dur_s): two-phase modulated Poisson process."""
    if not lam:
        return [0.0] * n
    rng = random.Random(seed * 104729 + 7)
    t = 0.0
    out = []
    if burst:
        hi, lo, dh, dl = burst
        phase = 1 if rng.random() < dh / (dh + dl) else 0
        end = rng.expovariate(1.0 / (dh if phase else dl)) * 1000.0
    for _ in range(n):
        if burst:
            while True:
                dt = rng.expovariate(lam * (hi if phase else lo)) * 1000.0
                if t + dt <= end:
                    t += dt
                    break
                t = end
                phase = 1 - phase
                end = t + rng.expovariate(1.0 / (dh if phase else dl)) * 1000.0
        else:
            t += rng.expovariate(lam) * 1000.0
        out.append(t)
    return out


def draw(seed, n, pool):
    rng = random.Random(seed * 15485863 + 3)
    return [pool[rng.randrange(len(pool))] for _ in range(n)]


# ----------------------------------------------------------------------------- policy scripts
# A deadline D is a number of thinking tokens from the recorded grid; INF = never cut; 0 = answer without thinking
# (only possible at admission).

def _answer(r, D):
    """One-shot script: think until D (or the natural end), then answer."""
    if D == 0:
        return r.nt
    for c, L, s, _, rw in r.cuts:
        if c == D:
            return (c, L, s, rw)
    return None


def fixed(D):
    def run(r, env):
        if D == 0:
            yield r.nt[0]
            return r.nt[1]
        for c, L, s, _, rw in r.cuts:
            if c >= D:
                yield c
                env.rewind(rw)
                yield L
                return s
        yield r.T + r.nat[0]
        return r.nat[1]
    return run


def mix(Da, Db, p):
    """Each request gets deadline Da with probability p, else Db (independent of load)."""
    fa, fb = fixed(Da), fixed(Db)

    def run(r, env):
        return (fa if env.u < p else fb)(r, env)
    return run


def _dfun(levels, signal):
    """levels: ((n1, D1), (n2, D2), ...) sorted by n ascending; deadline = D0 below n1, D1 from n1, ...
    signal: 'sys' = requests in system (running + waiting), 'queue' = waiting only."""
    D0, steps = levels[0], levels[1:]

    def f(env):
        x = env.nsys if signal == 'sys' else env.nsys - env.nbusy
        D = D0
        for n, Dn in steps:
            if x >= n:
                D = Dn
        return D
    return f


def state(levels, signal='sys'):
    """Deadline re-read at every checkpoint of a running request: cut at checkpoint c if c >= D(load now)."""
    f = _dfun(levels, signal)

    def run(r, env):
        prev = 0
        for c, L, s, _, rw in r.cuts:
            yield c - prev
            prev = c
            st = env.stat.setdefault(c, [0, 0])
            st[0] += 1
            if c >= f(env):
                st[1] += 1
                env.rewind(rw)
                yield L
                return s
        yield r.T - prev + r.nat[0]
        return r.nat[1]
    return run


def admission(levels, signal='sys'):
    """Deadline chosen once, from the load at admission (budget pre-allocation, as in LASER); may be 0 = no thinking."""
    f = _dfun(levels, signal)

    def run(r, env):
        return fixed(f(env))(r, env)
    return run


def matched(probs):
    """Control for state(): cut at checkpoint c with probability probs[c], whatever the load. The decision uses one
    uniform per request (cut at the first checkpoint whose cumulative hazard passes u), so it is independent of load."""
    def run(r, env):
        prev = 0
        surv = 1.0
        u = env.u
        for c, L, s, _, rw in r.cuts:
            yield c - prev
            prev = c
            p = probs.get(c, 0.0)
            nxt = surv * (1.0 - p)
            if u >= nxt:                    # u in [nxt, surv): cut here
                env.rewind(rw)
                yield L
                return s
            surv = nxt
        yield r.T - prev + r.nat[0]
        return r.nat[1]
    return run


def early_exit(levels=None, signal='sys', cap=INF):
    """Known baseline (Dynasor-like): a forced answer (probe) at every checkpoint, stop when two consecutive probes
    agree. Probe tokens are generated in the request's own slot and paid in full; a probe that does not stop is
    dropped from the context. Optional deadline (fixed cap or load-dependent levels) on top: at the deadline the
    probe just made is the answer."""
    f = _dfun(levels, signal) if levels else None

    def run(r, env):
        prev = 0
        last = None
        for c, L, s, ans, rw in r.cuts:
            yield c - prev
            prev = c
            yield L
            if (ans and ans == last) or c >= cap:
                return s
            if f:
                st = env.stat.setdefault(c, [0, 0])
                st[0] += 1
                if c >= f(env):
                    st[1] += 1
                    return s
            last = ans
            env.rewind(L)
        yield r.T - prev + r.nat[0]
        return r.nat[1]
    return run


def oracle(r, env):
    """Hindsight: the cheapest recorded stopping point whose answer scores as high as the best recorded one."""
    best = max([r.nt[1], r.nat[1]] + [x[2] for x in r.cuts])
    if r.nt[1] >= best:
        yield r.nt[0]
        return r.nt[1]
    for c, L, s, _, rw in r.cuts:
        if s >= best:
            yield c
            env.rewind(rw)
            yield L
            return s
    yield r.T + r.nat[0]
    return r.nat[1]


def oracle_keep(r, env):
    """Hindsight, no gain allowed: the cheapest stopping point that scores at least what the full run scores."""
    ref = r.nat[1]
    if r.nt[1] >= ref:
        yield r.nt[0]
        return r.nt[1]
    for c, L, s, _, rw in r.cuts:
        if s >= ref:
            yield c
            env.rewind(rw)
            yield L
            return s
    yield r.T + r.nat[0]
    return r.nat[1]


def mix2(pa, pb, p):
    """Static mixture of two arbitrary policies: pa with probability p, else pb (independent of load)."""
    def run(r, env):
        return (pa if env.u < p else pb)(r, env)
    return run


def switch(pa, pb, n1, signal='sys'):
    """Mode chosen at admission from the load: pa below n1 requests in system (or waiting), pb from n1."""
    def run(r, env):
        x = env.nsys if signal == 'sys' else env.nsys - env.nbusy
        st = env.stat.setdefault('switch', [0, 0])
        st[0] += 1
        if x >= n1:
            st[1] += 1
            return pb(r, env)
        return pa(r, env)
    return run


def build(spec):
    """spec: tuple, picklable. ('fixed', D) | ('mix', Da, Db, p) | ('state', levels, signal) | ('adm', levels, signal)
    | ('matched', ((c, p), ...)) | ('ee', levels or None, signal, cap) | ('oracle',) | ('oracle_keep',)
    | ('mix2', specA, specB, p) | ('switch', specA, specB, n1, signal)"""
    kind = spec[0]
    if kind == 'fixed':
        return fixed(spec[1])
    if kind == 'mix':
        return mix(spec[1], spec[2], spec[3])
    if kind == 'state':
        return state(spec[1], spec[2])
    if kind == 'adm':
        return admission(spec[1], spec[2])
    if kind == 'matched':
        return matched(dict(spec[1]))
    if kind == 'ee':
        return early_exit(spec[1], spec[2], spec[3])
    if kind == 'mix2':
        return mix2(build(spec[1]), build(spec[2]), spec[3])
    if kind == 'switch':
        return switch(build(spec[1]), build(spec[2]), spec[3], spec[4])
    if kind == 'oracle':
        return oracle
    if kind == 'oracle_keep':
        return oracle_keep
    raise KeyError(kind)
