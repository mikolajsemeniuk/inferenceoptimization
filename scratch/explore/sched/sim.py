#!/usr/bin/env python3
"""Event-driven simulator of a batched LLM server (llama.cpp-like, 12 slots, unified KV).

Pure standard library. Run with `python3 -I`.

Server model
------------
* Decode step: every generating slot gets one token. Step time (ms)
      a + b*k + c*sum_i(context_i)/1000,   a=36.2, b=0.32, c=0.619
  k = number of generating slots, context_i = prompt_i + tokens generated so far.
  Between events the set of generating slots is constant and the step time grows
  linearly, so n steps are advanced in closed form (checked against a per-step
  brute-force loop in test_sim.py).
* Prefill, three models:
    'interleaved' (default, what llama.cpp does): the server builds batches of up to
        n_batch (2048) prompt tokens, taken from prefilling slots in admission order.
        A batch takes tokens/rate(k_busy) seconds; every generating slot gets exactly
        one token during that batch (so prefill of one slot nearly stalls the others).
    'nonblocking' (optimistic bound): a new slot needs prompt/rate(k_busy) seconds of
        wall time before it starts to generate; the other slots keep stepping normally.
    'none': prompt is warm (prefix cache), no prefill at all.
  rate(k): 2700 tok/s at 1-2 busy slots, 2200 at 4, 1750 at 8, 1500 at 12 (linear in between).
* Admission policy picks which queued request goes into a free slot. Non-preemptive
  policies use a static priority key (+ optional cap on slots holding long prompts).
  Preemptive policies (upper bounds that the real server cannot do) re-pick the running
  set at every event.
"""
import glob
import heapq
import json
import math
import os
import random

ROOT = '/home/mikolajsemeniuk/Projects/inferenceoptimizationbench/output'
LONG_THR = 2000  # prompt tokens; above = "long-context" class (known at admission)


class Params:
    def __init__(self, a=36.2, b=0.32, c=0.619, rate_scale=1.0, n_batch=2048,
                 prefill='interleaved', nslot=12):
        self.a = a
        self.b = b
        self.c = c
        self.rate_scale = rate_scale
        self.n_batch = n_batch
        self.prefill = prefill
        self.nslot = nslot
        pts = [(1, 2700.0), (2, 2700.0), (4, 2200.0), (8, 1750.0), (12, 1500.0)]
        tab = [0.0] * (max(nslot, 12) + 1)
        for k in range(1, len(tab)):
            if k >= 12:
                r = 1500.0
            else:
                for (k0, r0), (k1, r1) in zip(pts, pts[1:]):
                    if k0 <= k <= k1:
                        r = r0 + (r1 - r0) * (k - k0) / (k1 - k0)
                        break
            tab[k] = r * rate_scale
        tab[0] = tab[1]
        self.rate = tab  # prompt tokens per second, indexed by busy slots

    def key(self):
        return (self.a, self.b, self.c, self.rate_scale, self.n_batch, self.prefill, self.nslot)

    def cost_ms(self, P, T, k=None):
        """Server time attributable to one request when the batch is full (k slots):
        its prefill + T steps * (share of fixed cost + own per-slot cost + own context cost)."""
        if k is None:
            k = self.nslot
        pre = 0.0 if self.prefill == 'none' else P / self.rate[min(k, len(self.rate) - 1)] * 1000.0
        return pre + T * (self.a / k + self.b + self.c * (P + (T - 1) / 2.0) / 1000.0)


# ----------------------------------------------------------------------------- data

def _rows(pattern):
    out = {}
    for f in sorted(glob.glob(os.path.join(ROOT, pattern))):
        with open(f) as fh:
            for line in fh:
                try:
                    d = json.loads(line)
                except Exception:
                    continue
                p, t = d.get('prompt_tokens'), d.get('completion_tokens')
                if p and t and p > 0 and t > 0:
                    out[d['id']] = (int(p), int(t))
    return out


_POOLS = {}


def pools():
    """Returns dict name -> list of (P, T). Long variants are aligned by question id."""
    if _POOLS:
        return _POOLS
    longs = {}
    for tag in ['full', 'embedding-0.50', 'embedding-b4500', 'embedding-b3000', 'embedding-0.25',
                'embedding-b2000', 'embedding-0.10', 'embedding-b1000']:
        longs[tag] = _rows('explore/reread/%s/think/longbench-*.jsonl' % tag)
    ids = sorted(set.intersection(*[set(v) for v in longs.values()]))
    for tag, v in longs.items():
        _POOLS['long:' + tag] = [v[i] for i in ids]
    short = {}
    for name, pat in [('think', 'baseline/Q8_0/think-cap4096/%s.jsonl'),
                      ('think-nocap', 'baseline/Q8_0/think/%s.jsonl'),
                      ('nothink', 'baseline/Q8_0/nothink/%s.jsonl')]:
        rows = {}
        for task in ['gsm8k', 'mmlupro', 'math500']:
            rows.update(_rows(pat % task))
        short[name] = rows
    ids = sorted(set.intersection(*[set(v) for v in short.values()]))
    for name, v in short.items():
        _POOLS['short:' + name] = [v[i] for i in ids]
    return _POOLS


class Workload:
    __slots__ = ('arr', 'P', 'T', 'cls', 'n')

    def __init__(self, arr, P, T):
        self.arr = arr
        self.P = P
        self.T = T
        self.cls = [1 if p >= LONG_THR else 0 for p in P]
        self.n = len(arr)


def make_workload(seed, n, lam, mix_long, long_pool='long:full', short_pool='short:think',
                  long_delay_ms=0.0, burst=None):
    """Poisson arrivals with rate lam (req/s; None or inf = everything at t=0).
    The class and the question index depend only on the seed, so different pools
    (e.g. full vs compressed documents) see the same questions at the same times.
    long_delay_ms: extra time before a long request reaches the queue (compression).
    burst: None or (hi_mult, lo_mult, hi_dur_s, lo_dur_s): two-phase modulated Poisson process,
        rate lam*hi_mult for exponential periods of mean hi_dur_s, lam*lo_mult for lo_dur_s."""
    pl = pools()
    L, S = pl[long_pool], pl[short_pool]
    Lref, Sref = pl['long:full'], pl['short:think']
    rng = random.Random(seed)
    t = 0.0
    rows = []
    if burst:
        brng = random.Random(seed * 104729 + 7)
        phase = 1 if brng.random() < burst[2] / (burst[2] + burst[3]) else 0
        phase_end = brng.expovariate(1.0 / (burst[2] if phase else burst[3])) * 1000.0
    for i in range(n):
        if burst:
            while True:
                dt = brng.expovariate(lam * (burst[0] if phase else burst[1])) * 1000.0
                if t + dt <= phase_end:
                    t += dt
                    break
                t = phase_end
                phase = 1 - phase
                phase_end = t + brng.expovariate(1.0 / (burst[2] if phase else burst[3])) * 1000.0
        elif lam and lam != float('inf'):
            t += rng.expovariate(lam) * 1000.0
        u = rng.random()
        q = rng.random()
        if u < mix_long:
            p, o = L[int(q * len(Lref))]
            rows.append((t + long_delay_ms, i, t, p, o, 1))
        else:
            p, o = S[int(q * len(Sref))]
            rows.append((t, i, t, p, o, 0))
    rows.sort()
    w = Workload([r[0] for r in rows], [r[3] for r in rows], [r[4] for r in rows])
    w.cls = [r[5] for r in rows]          # class by origin, not by (possibly compressed) length
    true_arr = [r[2] for r in rows]       # latency is counted from the true arrival
    return w, true_arr


# ----------------------------------------------------------------------------- policies

class Policy:
    """Non-preemptive: key(i) static priority (lower first), ties by arrival order.
    max_long: at most this many slots may hold long-context requests (None = no cap).
    soft: with max_long, a long may exceed the cap when no short request is waiting.
    preempt: 'srpt' | 'las' | None. nslot: gateway lets at most this many requests in."""

    def __init__(self, name, key=None, max_long=None, soft=False, preempt=None, quantum=0, nslot=None):
        self.name = name
        self.nslot = nslot      # gateway concurrency cap (None = all server slots)
        self.key = key
        self.max_long = max_long
        self.soft = soft
        self.preempt = preempt
        self.quantum = quantum


def build_policies(w, prm, seed=0, which=None):
    arr, P, T = w.arr, w.P, w.T
    n = w.n
    # class-conditional mean output length, learned from the workload itself (history)
    isl = [1 if p >= LONG_THR else 0 for p in P]
    cnt = [isl.count(0), isl.count(1)]
    mT = [sum(T[i] for i in range(n) if isl[i] == c) / max(1, cnt[c]) for c in (0, 1)]
    ecost = [prm.cost_ms(P[i], mT[isl[i]]) for i in range(n)]
    ocost = [prm.cost_ms(P[i], T[i]) for i in range(n)]
    rng = random.Random(seed * 7919 + 13)
    rnd = [rng.random() for _ in range(n)]
    pol = {}

    def add(p):
        pol[p.name] = p

    add(Policy('fcfs', key=arr))
    add(Policy('random', key=rnd))
    add(Policy('scf', key=P))
    add(Policy('lcf', key=[-p for p in P]))
    # ageing: a request is treated as if it had arrived D seconds later per 10k prompt tokens
    for D in (15, 60, 240):
        add(Policy('scf-age%d' % D, key=[arr[i] + P[i] * D * 0.1 for i in range(n)]))
    for m in (1, 2, 4, 6, 8):
        add(Policy('seg%d' % m, key=arr, max_long=m))
        add(Policy('segsoft%d' % m, key=arr, max_long=m, soft=True))
    # shortest expected attributable cost first (uses context + class-mean output length)
    add(Policy('ecost', key=ecost))
    for g in (1, 4, 16):
        add(Policy('ecost-age%d' % g, key=[arr[i] + g * ecost[i] for i in range(n)]))
    # class-only priority ignoring context length inside the class: pure "known size class" SJF
    cl_cost = [prm.cost_ms(sum(P[i] for i in range(n) if isl[i] == c) / max(1, cnt[c]), mT[c]) for c in (0, 1)]
    add(Policy('classsept', key=[cl_cost[isl[i]] for i in range(n)]))
    # oracles (know the output length)
    add(Policy('oracle-T', key=T))
    add(Policy('oracle-cost', key=ocost))
    for g in (1, 4):
        add(Policy('oracle-cost-age%d' % g, key=[arr[i] + g * ocost[i] for i in range(n)]))
    for cap in (6, 8, 10):
        add(Policy('cap%d' % cap, key=arr, nslot=cap))
    add(Policy('oracle-srpt', preempt='srpt'))
    add(Policy('las', preempt='las', quantum=64))
    if which is not None:
        pol = {k: pol[k] for k in which}
    return pol


# ----------------------------------------------------------------------------- core

def _steps_to_reach(base, inc, dt):
    """Smallest n >= 1 with n*base + inc*n*(n-1)/2 >= dt."""
    if dt <= base:
        return 1
    if inc <= 0:
        n = int(math.ceil(dt / base))
    else:
        B = base - inc / 2.0
        n = int(math.ceil((-B + math.sqrt(B * B + 2.0 * inc * dt)) / inc))
    if n < 1:
        n = 1
    while n * base + inc * n * (n - 1) / 2.0 < dt:
        n += 1
    while n > 1 and (n - 1) * base + inc * (n - 1) * (n - 2) / 2.0 >= dt:
        n -= 1
    return n


def simulate(w, pol, prm):
    """Returns dict with per-request arrays t_adm, t_first, t_done (ms) and totals."""
    arr, P, T = w.arr, w.P, w.T
    N = w.n
    a, b, c = prm.a, prm.b, prm.c / 1000.0
    nslot = pol.nslot or prm.nslot
    mode = prm.prefill
    n_batch = prm.n_batch
    rate = prm.rate
    INF = float('inf')

    pre_rem = [0] * N if mode == 'none' else list(P)
    gen = [0] * N
    t_adm = [-1.0] * N
    t_first = [0.0] * N
    t_done = [0.0] * N
    ready = [0.0] * N          # nonblocking: time the slot starts generating

    isl = [1 if p >= LONG_THR else 0 for p in P]
    key = pol.key
    max_long = pol.max_long
    soft = pol.soft
    preempt = pol.preempt
    quantum = pol.quantum

    active = []                # request ids holding a slot (admission order)
    n_long = 0
    hq = [[], []]              # waiting heaps by class: (key, id)
    waiting = []               # preemptive: ids in system but not running
    t = 0.0
    nxt = 0
    done = 0
    steps = 0
    t_decode = 0.0
    t_prefill = 0.0
    tok_decode = 0
    ctx_decode = 0.0           # sum over decode-step tokens of context (tokens)
    slot_time = 0.0            # integral of busy slots

    while done < N:
        # ---- arrivals
        while nxt < N and arr[nxt] <= t:
            if preempt:
                waiting.append(nxt)
            else:
                heapq.heappush(hq[isl[nxt]], (key[nxt], nxt))
            nxt += 1
        # ---- admission
        if preempt:
            if waiting:
                cand = active + waiting
                if len(cand) > nslot:
                    if preempt == 'srpt':
                        kk = []
                        for i in cand:
                            rem = T[i] - gen[i]
                            kk.append((pre_rem[i] / rate[nslot] * 1000.0 + rem * (a / nslot + b + c * (P[i] + gen[i] + rem / 2.0)), i))
                    else:  # las: least attained service (generated tokens), then arrival
                        kk = [(gen[i], i) for i in cand]
                    kk.sort()
                    active = [i for _, i in kk[:nslot]]
                    waiting = [i for _, i in kk[nslot:]]
                else:
                    active = cand
                    waiting = []
                for i in active:
                    if t_adm[i] < 0:
                        t_adm[i] = t
        else:
            while len(active) < nslot:
                hs, hl = hq[0], hq[1]
                pick = -1
                if hs and hl:
                    if max_long is not None and n_long >= max_long:
                        pick = 0
                    else:
                        pick = 0 if hs[0] <= hl[0] else 1
                elif hs:
                    pick = 0
                elif hl:
                    if max_long is None or n_long < max_long or soft:
                        pick = 1
                if pick < 0:
                    break
                _, i = heapq.heappop(hq[pick])
                if mode == 'nonblocking':
                    ready[i] = t + P[i] / rate[len(active) + 1] * 1000.0
                    pre_rem[i] = 0
                active.append(i)
                n_long += isl[i]
                t_adm[i] = t
        if not active:
            t = arr[nxt]
            continue
        k_busy = len(active)

        # ---- prefill batch (interleaved model)
        if mode == 'interleaved':
            pre = [i for i in active if pre_rem[i] > 0]
            if pre:
                gens = [i for i in active if pre_rem[i] == 0]
                budget = n_batch
                for i in pre:
                    r = pre_rem[i]
                    take = r if r < budget else budget
                    pre_rem[i] = r - take
                    budget -= take
                    if take == r:
                        gens.append(i)       # last prompt token gives the first output token
                    if budget == 0:
                        break
                dt = (n_batch - budget) / rate[k_busy] * 1000.0
                t += dt
                t_prefill += dt
                slot_time += dt * k_busy
                fin = False
                for i in gens:
                    g = gen[i] + 1
                    gen[i] = g
                    if g == 1:
                        t_first[i] = t
                    if g >= T[i]:
                        t_done[i] = t
                        fin = True
                if fin:
                    keep = []
                    for i in active:
                        if gen[i] >= T[i]:
                            done += 1
                            n_long -= isl[i]
                        else:
                            keep.append(i)
                    active = keep
                continue
            gens = active
            horizon = INF
        elif mode == 'nonblocking':
            gens = [i for i in active if ready[i] <= t]
            horizon = INF
            for i in active:
                if ready[i] > t and ready[i] - t < horizon:
                    horizon = ready[i] - t
        else:
            gens = active
            horizon = INF

        if nxt < N and (k_busy < nslot or preempt):
            h = arr[nxt] - t
            if h < horizon:
                horizon = h
        k = len(gens)
        if k == 0:                           # nonblocking only: everyone is prefilling
            slot_time += horizon * k_busy
            t_prefill += horizon
            t += horizon
            continue

        # ---- decode: n steps in closed form
        S0 = 0
        n = 1 << 60
        for i in gens:
            S0 += P[i] + gen[i]
            r = T[i] - gen[i]
            if r < n:
                n = r
        base = a + b * k + c * S0
        inc = c * k
        if horizon < INF:
            nh = _steps_to_reach(base, inc, horizon)
            if nh < n:
                n = nh
        if quantum and n > quantum and waiting:
            n = quantum
        dt = n * base + inc * n * (n - 1) / 2.0
        steps += n
        tok_decode += n * k
        ctx_decode += n * S0 + k * n * (n - 1) / 2.0
        fin = False
        for i in gens:
            g = gen[i]
            if g == 0:
                t_first[i] = t + base
            g += n
            gen[i] = g
            if g >= T[i]:
                t_done[i] = t + dt
                fin = True
        t += dt
        t_decode += dt
        slot_time += dt * k_busy
        if fin:
            keep = []
            for i in active:
                if gen[i] >= T[i]:
                    done += 1
                    n_long -= isl[i]
                else:
                    keep.append(i)
            active = keep

    return dict(t_adm=t_adm, t_first=t_first, t_done=t_done, makespan=t, steps=steps,
                t_decode=t_decode, t_prefill=t_prefill, tok_decode=tok_decode,
                ctx_decode=ctx_decode, slot_time=slot_time)


# ----------------------------------------------------------------------------- metrics

def pct(xs, p):
    """xs sorted."""
    if not xs:
        return float('nan')
    j = p * (len(xs) - 1)
    lo = int(j)
    hi = min(lo + 1, len(xs) - 1)
    return xs[lo] + (xs[hi] - xs[lo]) * (j - lo)


def metrics(w, true_arr, res, warm=0.1):
    """Latency (s) from true arrival to last token; TTFT to first token; per class."""
    N = w.n
    lo = int(N * warm)
    idx = sorted(range(N), key=lambda i: true_arr[i])[lo:]
    out = {}
    td, tf, ta = res['t_done'], res['t_first'], res['t_adm']
    for name, sel in (('all', None), ('short', 0), ('long', 1)):
        ii = [i for i in idx if sel is None or w.cls[i] == sel]
        lat = sorted((td[i] - true_arr[i]) / 1000.0 for i in ii)
        ttft = sorted((tf[i] - true_arr[i]) / 1000.0 for i in ii)
        wait = [(ta[i] - true_arr[i]) / 1000.0 for i in ii]
        if not ii:
            for m in ('mean', 'p50', 'p95', 'p99', 'ttft_mean', 'ttft_p95', 'wait_mean', 'max'):
                out['%s_%s' % (name, m)] = float('nan')
            out[name + '_n'] = 0
            continue
        out[name + '_n'] = len(ii)
        out[name + '_mean'] = sum(lat) / len(lat)
        out[name + '_p50'] = pct(lat, 0.5)
        out[name + '_p95'] = pct(lat, 0.95)
        out[name + '_p99'] = pct(lat, 0.99)
        out[name + '_max'] = lat[-1]
        out[name + '_ttft_mean'] = sum(ttft) / len(ttft)
        out[name + '_ttft_p95'] = pct(ttft, 0.95)
        out[name + '_wait_mean'] = sum(wait) / len(wait)
    out['makespan'] = res['makespan'] / 1000.0
    out['thr'] = N / (res['makespan'] / 1000.0)
    out['steps'] = res['steps']
    out['occ'] = res['slot_time'] / res['makespan']
    out['tok'] = sum(w.T)
    return out


def saturation_rate(mix_long, prm, long_pool='long:full', short_pool='short:think', n=3000, seeds=(101, 102, 103)):
    """Requests per second the FCFS server completes when the queue never empties."""
    tot = 0.0
    for s in seeds:
        w, ta = make_workload(s, n, None, mix_long, long_pool, short_pool)
        pol = Policy('fcfs', key=w.arr)
        r = simulate(w, pol, prm)
        tot += n / (r['makespan'] / 1000.0)
    return tot / len(seeds)
