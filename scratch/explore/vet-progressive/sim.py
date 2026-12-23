"""Queue simulator for cache policies in front of a 12-slot llama-server, on recorded runs.

Server model (cost law pinned in ./stepmodel.json: 35.8 ms + 0.87 ms per active stream + 1.14 ms per 1000 context tokens; 12 slots, inside the fitted range of 1-16 slots): one decoding step serves every active slot with one token and takes
    a + b*k + c*D   seconds   (k = active slots, D = context tokens held by the active slots).
Assumes --kv-unified (no penalty for scattered slots), prompt processing ignored, paused slots cost nothing.
Policies:
    think    cache + full thinking run on a miss (limit 8192, forced answer at the limit)
    nothink  cache + no-think run on a miss
    early    cache + thinking with forced-answer probes, stop when two consecutive probes agree
    adapt    cache + early-exit thinking if a slot is free and nobody waits, otherwise no-think (load shedding, no background work)
    prog     candidate: no-think run on a miss, the entry is deepened in the background (idle slots, preemptible)
A request for a question whose first run is still in flight waits for that run (single flight) in every policy.
"""
import json, os, sys, math, random, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lib import load, timeline, fg_think, fg_early, gold, short_first, vote_timeline, extend_votes, CUTS, HERE
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
# The step law is pinned to a copy in this folder (values of the brief: 35.8 ms + 0.87 ms per stream + 1.14 ms per 1000 context tokens).
# scratch/explore/cross/stepmodel.json was overwritten by another process on 2026-12-22 16:03 (a=45.4 ms, b~0); that fit is kept
# here as stepmodel_alt.json and used for a sensitivity run (STEPMODEL=alt).
M = json.load(open(os.path.join(HERE, "stepmodel_alt.json" if os.environ.get("STEPMODEL") == "alt" else "stepmodel.json")))
A, B, C = M["a"], M["b"], M["c"]
NP = 12
GATE_LAT = 2.0        # seconds: embedding + LLM gate call, recorded median on a loaded server (2.1 s MMLU-Pro, 3.9 s GSM-Sym); same for every policy
RESUME = 1.0 / 80     # penalty steps per context token when a paused deepening job is resumed (prefix re-read at ~0.5 ms/token)
INF = float("inf")

def build_stream(V, k, rnd, problems=None, zipf=None, n=None):
    """k requests per question (class): k <= phrasings -> k distinct phrasings, else phrasings repeated.
    problems: list of problem ids (with repeats, for the bootstrap); each occurrence is a separate question instance.
    zipf: if set, n requests, question drawn with weight 1/rank^zipf, random phrasing.
    Returns list of (instance, variant id)."""
    by = collections.defaultdict(lambda: collections.defaultdict(list))
    for vid, v in V.items(): by[v["problem"]][v["class"]].append(vid)
    ps = problems if problems is not None else sorted(by)
    qs = []
    for inst, p in enumerate(ps):
        for cls in sorted(by[p]): qs.append((inst, sorted(by[p][cls])))
    out = []
    if zipf:
        rnd.shuffle(qs); w = [1.0 / (r + 1) ** zipf for r in range(len(qs))]
        for inst, vids in rnd.choices(qs, weights=w, k=n): out.append((inst, rnd.choice(vids)))
        return out
    for inst, vids in qs:
        full, rest = divmod(k, len(vids))
        pick = vids * full + rnd.sample(vids, rest)
        out += [(inst, x) for x in pick]
    rnd.shuffle(out)
    return out

def poisson(n, rate, rnd):
    t = 0.0; out = []
    for _ in range(n):
        t += rnd.expovariate(rate); out.append(t)
    return out

class Entry:
    __slots__ = ("inst", "vid", "cls", "ans", "ready", "final", "hits", "t0", "waiters", "ev", "ei", "ctx", "left", "running", "cold", "deep", "extra", "prio_static")

def simulate(V, stream, arr, policy, gate="recorded", zero=True, rule="plur", cap=8192, bgmax=12, reserve=0, prio="fifo",
             b0=INF, bhit=INF, np_=NP, detail=False, polite=None, think_max=NP, start=500, votes=0, xvotes=0):
    """b0: thinking tokens an entry may get before it is requested again; bhit: extra allowance per later request (INF = no limit).
    polite: if set, background work runs only while at most `polite` foreground requests are active (0 = only on an empty server).
    think_max: adapt / hybrid think in the foreground only while fewer than think_max foreground runs are active and nobody waits.
    hybrid = adapt + background deepening of the entries that were answered without thinking."""
    N = len(stream); t = 0.0; i = 0; answered = 0
    lat = [0.0] * N; score = [0] * N; stale = [0] * N; shallow = [0] * N
    entries = collections.defaultdict(list)       # inst -> entries of that question instance
    active = []                                   # jobs: [rem, ctx, kind, entry, penalty_pending]
    fgq = collections.deque(); pool = []
    busy = 0.0; tokens = 0; fg_time = []; npre = 0; bg_tokens = 0; fg_start = {}
    samecache = {}
    def match(inst, q):
        for e in entries[inst]:
            if e.vid == q: return e
        best = None
        if gate == "oracle":
            c = V[q]["class"]
            for e in entries[inst]:
                if e.cls == c: return e
            return None
        g = samecache.get(q)
        if g is None:
            g = {x[0]: x[1] for x in V[q]["gate"] if x[2]}; samecache[q] = g
        for e in entries[inst]:
            if e.vid in g and (best is None or g[e.vid] > g[best.vid]): best = e
        return best
    def allow(e):
        return b0 + (bhit * e.hits if e.hits > 0 else 0)
    def eligible(e):
        return (not e.final) and (not e.running) and e.ei < len(e.ev) and e.ev[e.ei][0] <= allow(e)
    def priority(e):
        if prio == "fifo": return (-e.t0,)
        if prio == "lifo": return (e.t0,)
        if prio == "pop": return (e.hits, -e.t0)
        if prio == "short": return (-e.prio_static["ntg"], -e.t0)
        if prio == "long": return (e.prio_static["ntg"], -e.t0)
        if prio == "flip": return (e.prio_static["flip"], -e.t0)
        if prio == "popflip": return ((e.hits + 1) * (1 + 2 * e.prio_static["flip"]), -e.t0)
        if prio == "oracle": return (e.prio_static["gain"], -e.t0)
        if prio == "flipfree": return (e.prio_static["flip"], -e.t0)                       # the disagreement signal at no cost (upper bound for it)
        if prio == "las": return (-e.ei, -e.t0)                                            # least deepened first (breadth first over entries)
        if prio == "dis": return (1 if (e.ei > 0 and e.ans != e.prio_static["nt"]) else 0, -e.t0)   # entries whose probes left the no-think answer first
        if prio == "screen": return (2 if e.ei == 0 else (1 if e.ans != e.prio_static["nt"] else 0), -e.t0)  # first probe for everyone, then the disagreeing ones
        if prio == "popdis": return ((e.hits + 1) * (3 if (e.ei > 0 and e.ans != e.prio_static["nt"]) else 1), -e.t0)
        raise ValueError(prio)
    def arrive(j):
        nonlocal answered
        inst, q = stream[j]; e = match(inst, q)
        if e is not None:
            e.hits += 1
            if e.ready:
                lat[j] = GATE_LAT; score[j] = gold(V[q], e.ans); answered += 1
                stale[j] = 0 if e.final else 1; shallow[j] = 0 if e.deep else 1
            else: e.waiters.append(j)
            return
        v = V[q]; e = Entry(); e.inst = inst; e.vid = q; e.cls = v["class"]; e.ready = False; e.final = False; e.hits = 0; e.t0 = arr[j]
        e.waiters = [j]; e.ev = []; e.ei = 0; e.running = False; e.cold = False; e.deep = False; e.extra = 0; e.left = None
        entries[inst].append(e)
        nt = v["nt0"][0]
        pol = policy
        if pol in ("adapt", "hybrid"):
            nfg = sum(1 for x in active if x[2] == "fg")
            pol = "early" if (nfg < think_max and nfg < np_ and not fgq) else "nothink"
        deepen = policy == "prog" or (policy == "hybrid" and pol == "nothink")
        sf = short_first(v, start=start, cap=cap) if pol in ("short", "progshort") else None
        if pol == "think": g, a, _ = fg_think(v, cap=cap); p = v["think"]["1"]["p"]; e.deep = True
        elif pol == "early": g, a, _ = fg_early(v, cap=cap); p = v["think"]["1"]["p"]; e.deep = True
        elif sf is not None: g, a, p = sf[0], sf[1], v["think"]["1"]["p"]; e.deep = sf[3] or pol == "short"
        else: g, a, p = nt["g"], nt["ans"], nt["p"]
        e.ans = a; e.ctx = p
        if pol == "progshort":
            e.ev = sf[4]; e.ctx = p + sf[0]
            if xvotes: e.ev = extend_votes(v, e.ev, sf[1], sf[2], xvotes); e.ctx = p + sf[0] if sf[4] else p
            fin = e.ev[-1] if e.ev else None
            e.prio_static = {"ntg": nt["g"], "flip": 0, "gain": (fin[3] - sf[2]) if fin else 0, "nt": a}
        if deepen:
            if votes: e.ev = vote_timeline(v, votes)
            elif rule == "noprobe":
                g2, a2, s2 = fg_think(v, cap=cap); e.ev = [(v["think"]["1"]["rt"], g2, a2, s2, True, False)]
            else: e.ev = timeline(v, zero=zero, rule=rule, cap=cap)
            if xvotes and not votes: e.ev = extend_votes(v, e.ev, nt["ans"], nt["score"], xvotes)
            e.ctx = v["think"]["1"]["p"]
            fl = 0
            if prio in ("flip", "popflip", "flipfree"):
                o = v["nt0"][1] if len(v["nt0"]) > 1 else v["nt"]["1"]
                fl = 1 if o["ans"] != nt["ans"] else 0
                if prio != "flipfree": e.extra = o["g"]                       # the second cheap run is charged to the background job
            fin = e.ev[-1] if e.ev else None
            e.prio_static = {"ntg": nt["g"], "flip": fl, "gain": (fin[3] - nt["score"]) if fin else 0, "nt": nt["ans"]}
        fgq.append([g, p, "fg", e, 0])
    while answered < N:
        while i < N and arr[i] <= t: arrive(i); i += 1
        # foreground first
        while fgq:
            if len(active) < np_: pass
            else:
                bgs = [x for x in active if x[2] == "bg"]
                if not bgs: break
                w = min(bgs, key=lambda x: priority(x[3])); active.remove(w); w[3].running = False; w[3].cold = True; w[3].ctx = w[1]; w[3].left = w[0]; pool.append(w[3]); npre += 1
            job = fgq.popleft(); fg_start[id(job[3])] = t; active.append(job)
        if policy in ("prog", "hybrid", "progshort"):
            if polite is not None and sum(1 for x in active if x[2] == "fg") > polite:      # yield the whole server to foreground work
                for w in [x for x in active if x[2] == "bg"]:
                    active.remove(w); w[3].running = False; w[3].cold = True; w[3].ctx = w[1]; w[3].left = w[0]; pool.append(w[3]); npre += 1
            while True:
                nbg = sum(1 for x in active if x[2] == "bg")
                if polite is not None and sum(1 for x in active if x[2] == "fg") > polite: break
                if nbg >= bgmax or np_ - len(active) <= reserve: break
                el = [e for e in pool if eligible(e)]
                if not el: break
                e = max(el, key=priority); pool.remove(e)
                if e.left is not None: rem = e.left                      # preempted in the middle of a segment
                else: rem = e.ev[e.ei][1] - (e.ev[e.ei - 1][1] if e.ei > 0 else 0) + (e.extra if e.ei == 0 else 0)
                pen = int(e.ctx * RESUME) if e.cold else 0
                e.running = True; e.cold = False; e.left = None
                active.append([rem + pen, e.ctx, "bg", e, 0])
            for e in pool:                                               # not picked now: its KV has to be restored later
                if e.ei > 0 or e.left is not None: e.cold = True
        if not active:
            if i < N: t = max(t, arr[i]); continue
            break
        k = len(active); D = sum(x[1] for x in active); m = min(x[0] for x in active)
        if i < N:
            dt = arr[i] - t; qa = C * k / 2; qb = A + B * k + C * D - qa
            ms = (-qb + math.sqrt(qb * qb + 4 * qa * dt)) / (2 * qa) if dt > 0 else 0
            m = min(m, int(ms) + 1)
        m = max(1, m)
        T = m * (A + B * k) + C * (D * m + k * m * (m - 1) / 2)
        t += T; busy += T; tokens += m * k
        done = []
        for x in active:
            x[0] -= m; x[1] += m
            if x[2] == "bg": bg_tokens += m
            if x[0] <= 0: done.append(x)
        for x in done:
            active.remove(x); e = x[3]
            if x[2] == "fg":
                e.ready = True; fg_time.append(t - fg_start[id(e)])
                if not e.ev: e.final = True
                for j in e.waiters:
                    lat[j] = GATE_LAT + (t - arr[j]); score[j] = gold(V[stream[j][1]], e.ans); answered += 1
                    shallow[j] = 0 if e.deep else 1; stale[j] = 0
                e.waiters = []
                if e.ev: pool.append(e)
            else:
                evt = e.ev[e.ei]; a, dn = evt[2], evt[4]; e.ans = a; e.ei += 1; e.running = False; e.deep = True
                e.ctx = V[e.vid]["think"]["1"]["p"] if len(evt) > 6 else x[1]            # a new vote starts from the prompt
                if dn or e.ei >= len(e.ev): e.final = True
                else: pool.append(e)          # next segment: re-enters the pool, no penalty if picked again at once
    end = t
    sl = sorted(lat)
    res = {"acc": 100 * sum(score) / N, "lat_mean": sum(lat) / N, "lat_p50": sl[N // 2], "lat_p95": sl[int(0.95 * N)], "lat_p99": sl[int(0.99 * N)],
           "gpu_s": busy / N, "tok": tokens / N, "stale": 100 * sum(stale) / N, "shallow": 100 * sum(shallow) / N,
           "fg_run": sum(fg_time) / max(len(fg_time), 1), "miss": 100 * len(fg_time) / N, "preempt": npre / N, "bg_tok": bg_tokens / N, "end": end,
           "final_entries": 100 * sum(1 for es in entries.values() for e in es if e.final) / max(1, sum(len(es) for es in entries.values()))}
    if detail: res["lat"] = lat; res["score"] = score
    return res

def capacity(V, stream, policy="think", gate="recorded", **kw):
    """saturated throughput (requests/s) of a policy on this stream: everything arrives at t=0"""
    r = simulate(V, stream, [0.0] * len(stream), policy, gate=gate, **kw)
    return len(stream) / r["end"]

def questions(V, rnd, copies=1, problems=None):
    by = collections.defaultdict(lambda: collections.defaultdict(list))
    for vid, v in V.items(): by[v["problem"]][v["class"]].append(vid)
    ps = problems if problems is not None else sorted(by) * copies
    qs = []
    for inst, p in enumerate(ps):
        for cls in sorted(by[p]): qs.append((inst, sorted(by[p][cls])))
    rnd.shuffle(qs)
    return qs

def pick(vids, k, rnd):
    full, rest = divmod(k, len(vids))
    x = vids * full + rnd.sample(vids, rest); rnd.shuffle(x)
    return x

def stream_shuffled(V, k, rate_q, rnd, copies=1, problems=None):
    """the recorded-study stream: k requests per question, random order, Poisson arrivals; rate_q = questions per second on average"""
    out = []
    for inst, vids in questions(V, rnd, copies, problems): out += [(inst, x) for x in pick(vids, k, rnd)]
    rnd.shuffle(out)
    return out, poisson(len(out), rate_q * k, rnd)

def stream_stationary(V, k, rate_q, tau, rnd, copies=1, problems=None):
    """new questions are born as a Poisson process (rate_q per second); the other k-1 requests for a question come after
    independent exponential delays with mean tau seconds"""
    ev = []; t = 0.0
    for inst, vids in questions(V, rnd, copies, problems):
        t += rnd.expovariate(rate_q)
        for n, x in enumerate(pick(vids, k, rnd)):
            ev.append((t if n == 0 else t + rnd.expovariate(1.0 / tau), inst, x))
    ev.sort()
    return [(e[1], e[2]) for e in ev], [e[0] for e in ev]

def stream_zipf(V, n_per_q, rate_q, s, rnd, copies=1, problems=None):
    """Poisson requests; the question of each request is drawn with weight 1/rank^s; random phrasing.
    rate_q = target rate of first-time questions, averaged over the stream."""
    qs = questions(V, rnd, copies, problems); w = [1.0 / (r + 1) ** s for r in range(len(qs))]
    n = int(n_per_q * len(qs)); ch = rnd.choices(qs, weights=w, k=n)
    out = [(inst, rnd.choice(vids)) for inst, vids in ch]
    distinct = len(set(i for i, _ in out) if False else set((inst, tuple(vids)) for inst, vids in ch))
    return out, poisson(n, rate_q * n / distinct, rnd)

def mu_think(V, copies=1, seeds=5):
    """capacity of the always-think policy in distinct questions per second (all questions at t=0, one phrasing each)"""
    xs = []
    for s in range(seeds):
        rnd = random.Random(1000 + s); st = [(inst, rnd.choice(vids)) for inst, vids in questions(V, rnd, copies)]
        xs.append(len(st) / simulate(V, st, [0.0] * len(st), "think")["end"])
    return sum(xs) / len(xs)
