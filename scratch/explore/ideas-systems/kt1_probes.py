"""Kill-test 1: probe economics and load. Open-system simulation (Poisson arrivals, NP slots, fitted step law) on the recorded
seed-1 thinking runs and their forced-answer probes.
Arms:
  full            think to the end (forced answer at the 8192 cap)
  ee2-inslot      probes at 250/500/1000/2000/4000 in the request's own slot (thinking pauses), exit when two consecutive agree  [strongest simple baseline]
  ee2-shadow      same rule; a probe runs in an idle slot when one is free and nobody queues (thinking goes on; if the probe says exit, the request
                  ends when the probe ends and the thinking done meanwhile is wasted); otherwise in-slot
  ee2-shadow-always  Dynasor-like: probe in any free slot even when requests queue (takes the slot from the queue)
  priced          ee2-shadow + exit pressure: a queued request lowers the needed agreement to 1 (answer at this probe point); queue >= NP: no thinking
  cap500, nothink static cheap arms
pcap: None = probes are the recorded forced answers (mean 220-490 tokens); 20 = decision probes cut to 20 tokens (Dynasor's max_tokens=20; the recorded
answer is assumed unchanged: needs a GPU check), the final answer is then written in-slot at full recorded length."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
from opensim import Server, Stream, poisson
import random
class R:
    def __init__(s, v, arm, pcap=None, grid=CUTS, m=2, NP=12):
        s.v = v; s.arm = arm; s.pcap = pcap; s.grid = grid; s.m = m; s.NP = NP
        r = v['think']['1']; s.p, s.rt, s.g = r['p'], r['rt'], r['g']
        s.finish = None; s.score = None; s.state = 'init'; s.pos = 0; s.hist = []; s.gi = 0; s.arrive = 0.0; s.start_t = 0.0
        s.pending = None; s.waiting = False; s.main = None; s.waste = 0; s.nprobe = 0; s.nshadow = 0
    def P(s, c): return s.v['probes'].get(str(c))
    def end_full(s):
        r = s.v['think']['1']
        if r['fin'] == 'length':
            f = s.v['probes']['full']; s.score = f['score']; return f['n']
        s.score = r['score']; return s.g - s.rt
    def need(s, srv):
        if s.arm == 'priced' and srv.queue: return 1
        if s.arm == 'cap500': return 1
        return s.m
    def next(s, srv):
        v = s.v; arm = s.arm
        if s.state == 'answering': return None
        if arm == 'nothink' or (arm == 'priced' and s.state == 'init' and len(srv.queue) >= s.NP):
            n = v['nothink0'][0]; s.score = n['score']; s.state = 'answering'; return ('answer', n['g'], n['p'])
        if arm == 'full':
            if s.state == 'init': s.state = 'thinking'; return ('think', s.rt, s.p)
            s.state = 'answering'; return ('answer', s.end_full(), s.p + s.rt)
        grid = [500] if arm == 'cap500' else s.grid
        if s.state in ('init', 'probed'):
            nxt = grid[s.gi] if s.gi < len(grid) else None
            if nxt is None or nxt >= s.rt or s.P(nxt) is None:
                if s.pos >= s.rt: s.state = 'answering'; return ('answer', s.end_full(), s.p + s.rt)
                n = s.rt - s.pos; s.pos = s.rt; s.state = 'thinking_last'; return ('think', n, s.p + s.rt - n)
            n = nxt - s.pos; s.pos = nxt; s.state = 'at_probe'; return ('think', n, s.p + nxt - n)
        if s.state == 'thinking_last':
            s.state = 'answering'; return ('answer', s.end_full(), s.p + s.rt)
        if s.state == 'at_probe':
            c = grid[s.gi]; f = s.P(c); s.gi += 1; s.hist.append(f['ans']); m = s.need(srv); s.nprobe += 1
            ex = f['ans'] != '' and len(s.hist) >= m and len(set(s.hist[-m:])) == 1
            if arm == 'cap500': ex = True
            n = f['n'] if s.pcap is None else min(f['n'], s.pcap)
            shadow_ok = (arm in ('ee2-shadow', 'priced') and not srv.queue and srv.free() > 0) or (arm == 'ee2-shadow-always' and srv.free() > 0)
            if shadow_ok and arm != 'cap500':
                s.nshadow += 1; s.pending = (ex, f, c); srv.act.append(Stream(s, 'shadow_probe', s.p + c, n, c))
                s.state = 'probed'; return s.next(srv)     # keep thinking meanwhile
            if s.pcap is None:      # the probe IS the answer when it triggers the exit
                if ex: s.score = f['score']; s.state = 'answering'; return ('answer', f['n'], s.p + c)
                s.state = 'probed'; return ('probe', n, s.p + c)
            s.state = 'decide'; s.dec = (ex, f, c); return ('probe', n, s.p + c)
        if s.state == 'decide':
            ex, f, c = s.dec
            if ex: s.score = f['score']; s.state = 'answering'; return ('answer', f['n'], s.p + c)
            s.state = 'probed'; return s.next(srv)
        raise RuntimeError(s.state)
class Srv(Server):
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
                if x not in s.act: continue
                s.act.remove(x); r = x.req
                if x.kind == 'shadow_probe':
                    ex, f, c = r.pending; r.pending = None
                    if ex:
                        # the request ends here; drop its main stream (the thinking since the probe point was wasted)
                        for y in [y for y in s.act if y.req is r]:
                            r.waste += (y.depth - (r.p + c)) if y.kind == 'think' else 0; s.act.remove(y)
                        if r.pcap is None:
                            r.score = f['score']; r.finish = s.t; s.done.append(r)
                        else:
                            r.score = f['score']; r.state = 'answering'; s.act.append(Stream(r, 'answer', r.p + c, f['n']))
                    elif r.waiting:
                        r.waiting = False; s.start_next(r)
                    continue
                if r.pending is not None and r.state in ('at_probe', 'thinking_last'):
                    r.waiting = True; continue      # wait for the outstanding shadow probe before the next decision
                s.start_next(r)
        return s
def sim(U, arm, rate, NP=12, n=3000, seed=0, warm=300, pcap=None, grid=CUTS, m=2):
    rnd = random.Random(seed); ids = sorted(U); ts = poisson(rate, n, rnd)
    arr = [(t, R(U[rnd.choice(ids)], arm, pcap, grid, m, NP)) for t in ts]
    srv = Srv(NP).run(arr); reqs = [r for _, r in arr][warm:]
    lat = sorted(r.finish - r.arrive for r in reqs)
    return dict(acc=100 * mean([r.score for r in reqs]), lat=mean(lat), p50=lat[len(lat) // 2], p95=lat[int(.95 * len(lat))], util=srv.kt / srv.t / NP,
                tok=sum(srv.tok.values()) / n, ptok=(srv.tok['probe'] + srv.tok['shadow_probe']) / n, backlog=srv.t - ts[-1], waste=mean([r.waste for r in reqs]),
                shadow=sum(r.nshadow for r in reqs) / max(1, sum(r.nprobe for r in reqs)), gpu=srv.t / n)
ARMS = ['full', 'ee2-inslot', 'ee2-shadow', 'ee2-shadow-always', 'priced', 'cap500', 'nothink']
if __name__ == '__main__':
    NP = int(sys.argv[1]) if len(sys.argv) > 1 else 12
    for t, rates in [('gsmsym', [0.005, 0.02, 0.05, 0.1, 0.15, 0.18, 0.25, 0.4]), ('mmlupro', [0.005, 0.02, 0.04, 0.07, 0.09, 0.11, 0.15, 0.25])]:
        U = usable(load(t))
        for pcap in [None, 20]:
            print(f'\n== {t}  NP={NP}  probes: {"recorded forced answers" if pcap is None else "cut to 20 tokens (assumed same answer)"}   (3 seeds x 3000 requests, mean)')
            print(f'{"rate req/s":>10} {"arm":18} {"acc":>5} {"mean lat s":>10} {"p50":>7} {"p95":>8} {"util":>5} {"tok/req":>8} {"probe tok":>9} {"shadowed":>8} {"wasted think":>12} {"backlog s":>9}')
            for rate in rates:
                for arm in ARMS:
                    if pcap and arm in ('full', 'nothink', 'cap500'): continue
                    rs = [sim(U, arm, rate, NP, seed=s, pcap=pcap) for s in range(3)]
                    g = lambda k: mean([r[k] for r in rs])
                    print(f'{rate:10.3f} {arm:18} {g("acc"):5.1f} {g("lat"):10.1f} {g("p50"):7.1f} {g("p95"):8.1f} {g("util"):5.2f} {g("tok"):8.0f} {g("ptok"):9.0f} {100*g("shadow"):7.0f}% {g("waste"):12.0f} {g("backlog"):9.0f}')
                print()
