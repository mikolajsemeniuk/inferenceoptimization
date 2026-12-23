"""Open-system simulator of a llama-server-like batched decoder under the fitted step law
   step = a + b*k + c*(sum of context depths of the k active streams); every active stream emits one token per step.
Requests arrive (Poisson), wait FIFO for one of NP slots, and run a request program: a sequence of segments decided online.
Used by c1_load.py / c2_shadow.py."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import random
class Stream:
    __slots__ = ('req', 'kind', 'depth', 'rem', 'tag')
    def __init__(s, req, kind, depth, rem, tag=None): s.req, s.kind, s.depth, s.rem, s.tag = req, kind, depth, rem, tag
class Server:
    def __init__(s, NP, a=A, b=B, c=C):
        s.NP, s.a, s.b, s.c = NP, a, b, c; s.t = 0.0; s.act = []; s.queue = []; s.done = []
        s.tok = {'think': 0, 'probe': 0, 'answer': 0, 'shadow_probe': 0}; s.kt = 0.0
    def free(s): return s.NP - len(s.act)
    def start_next(s, req):
        seg = req.next(s)
        if seg is None: req.finish = s.t; s.done.append(req); return
        s.act.append(Stream(req, seg[0], seg[2], seg[1]))
    def spawn_shadow(s, req, n, depth, tag): s.act.append(Stream(req, 'shadow_probe', depth, n, tag))
    def admit(s):
        while s.queue and s.free() > 0:
            r = s.queue.pop(0); r.start_t = s.t; s.start_next(r)
    def run(s, arrivals):
        i = 0; n = len(arrivals)
        while i < n or s.act or s.queue:
            while i < n and arrivals[i][0] <= s.t:
                arrivals[i][1].arrive = arrivals[i][0]; s.queue.append(arrivals[i][1]); i += 1
            s.admit()
            if not s.act:
                if i < n: s.t = max(s.t, arrivals[i][0]); continue
                break
            k = len(s.act); D = sum(x.depth for x in s.act); st = s.a + s.b * k + s.c * D
            m = min(x.rem for x in s.act)
            if i < n: m = max(1, min(m, int((arrivals[i][0] - s.t) / st) + 1))
            dt = m * (s.a + s.b * k) + s.c * (D * m + k * m * (m - 1) / 2)
            s.t += dt; s.kt += dt * k
            fin = []
            for x in s.act:
                x.rem -= m; x.depth += m; s.tok[x.kind] += m
                if x.rem <= 0: fin.append(x)
            for x in fin:
                s.act.remove(x)
                if x.kind == 'shadow_probe': continue
                s.start_next(x.req)
        return s
class Req:
    """Program over one recorded variant (seed-1 thinking run + its forced-answer probes).
       mode: 'full' | 'nothink' | ('cap', N) | ('ee', m, grid)
       adapt: None or f(server, req) -> agreement count needed now (0 = answer at this probe point; -1 at admission = no thinking)
       shadow: 'never' | 'idle' : non-final probes run in an idle slot when nobody queues; the thinking goes on meanwhile"""
    def __init__(s, v, mode, adapt=None, shadow='never', pcap=None, reserve=0):
        s.v = v; s.mode = mode; s.adapt = adapt; s.shadow = shadow; s.pcap = pcap; s.reserve = reserve
        r = v['think']['1']; s.p, s.rt, s.g = r['p'], r['rt'], r['g']
        s.finish = None; s.score = None; s.state = 'init'; s.pos = 0; s.hist = []; s.gi = 0; s.arrive = 0.0; s.start_t = 0.0; s.nshadow = 0; s.exit_cut = None
    def P(s, c): return s.v['probes'].get(str(c))
    def end_full(s):
        r = s.v['think']['1']
        if r['fin'] == 'length':
            f = s.v['probes']['full']; s.score = f['score']; return f['n']
        s.score = r['score']; return s.g - s.rt
    def next(s, srv):
        v = s.v; mode = s.mode
        if s.state == 'answering': return None
        if mode == 'nothink' or (s.state == 'init' and s.adapt and s.adapt(srv, s) == -1):
            n = v['nothink0'][0]; s.score = n['score']; s.state = 'answering'; return ('answer', n['g'], n['p'])
        if mode == 'full':
            if s.state == 'init': s.state = 'thinking'; return ('think', s.rt, s.p)
            s.state = 'answering'; return ('answer', s.end_full(), s.p + s.rt)
        grid = [mode[1]] if mode[0] == 'cap' else mode[2]
        need = 1 if mode[0] == 'cap' else mode[1]
        if s.state in ('init', 'probed'):
            nxt = grid[s.gi] if s.gi < len(grid) else None
            if nxt is None or nxt >= s.rt or s.P(nxt) is None:
                if s.pos >= s.rt: s.state = 'answering'; return ('answer', s.end_full(), s.p + s.rt)
                n = s.rt - s.pos; s.pos = s.rt; s.state = 'thinking_last'; return ('think', n, s.p + s.rt - n)
            n = nxt - s.pos; s.pos = nxt; s.state = 'at_probe'; return ('think', n, s.p + nxt - n)
        if s.state == 'thinking_last':
            s.state = 'answering'; return ('answer', s.end_full(), s.p + s.rt)
        if s.state == 'at_probe':
            c = grid[s.gi]; f = s.P(c); s.gi += 1; s.hist.append(f['ans'])
            m = need
            if s.adapt: m = s.adapt(srv, s)
            if m <= 0 or (len(s.hist) >= m and len(set(s.hist[-m:])) == 1):
                s.score = f['score']; s.exit_cut = c; s.state = 'answering'; return ('answer', f['n'], s.p + c)
            n = f['n'] if s.pcap is None else min(f['n'], s.pcap)
            s.state = 'probed'
            if s.shadow == 'idle' and not srv.queue and srv.free() > s.reserve:
                srv.spawn_shadow(s, n, s.p + c, c); s.nshadow += 1
                return s.next(srv)
            return ('probe', n, s.p + c)
        raise RuntimeError(s.state)
def poisson(rate, n, rnd):
    t = 0.0; out = []
    for _ in range(n): t += rnd.expovariate(rate); out.append(t)
    return out
def simulate(U, make_req, rate, NP=12, n=2000, seed=0, warm=200):
    rnd = random.Random(seed); ids = sorted(U); ts = poisson(rate, n, rnd)
    arr = [(t, make_req(U[rnd.choice(ids)])) for t in ts]
    srv = Server(NP).run(arr); reqs = [r for _, r in arr][warm:]
    lat = sorted(r.finish - r.arrive for r in reqs)
    return dict(acc=mean([r.score for r in reqs]), lat=mean(lat), p50=lat[len(lat) // 2], p95=lat[int(.95 * len(lat))], wall=srv.t,
                util=srv.kt / srv.t / NP, tok=dict(srv.tok), reqs=reqs, horizon=ts[-1], backlog=srv.t - ts[-1])
if __name__ == '__main__':
    from policy import plan, cost, toks
    for t in ['gsmsym', 'mmlupro']:
        U = usable(load(t)); ids = sorted(U)
        for mode in ['full', 'nothink', ('ee', 2, CUTS)]:
            arr = [(0.0, Req(U[i], mode)) for i in ids]; srv = Server(12).run(arr)
            rule = ('full', True) if mode == 'full' else (('nothink',) if mode == 'nothink' else mode)
            print(t, mode, f'sim wall/request {srv.t/len(ids):.2f} s | static GPU-s {mean([cost(plan(U[i], rule)[0]) for i in ids]):.2f} | acc {mean([r.score for _, r in arr]):.3f} | tokens/request {sum(srv.tok.values())/len(ids):.0f} vs {mean([toks(plan(U[i], rule)[0]) for i in ids]):.0f}')
