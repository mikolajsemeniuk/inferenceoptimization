"""Static exit policies on the recorded seed-1 thinking runs and their forced-answer probes.
plan(v, rule) -> (segments, score, answer) ; a segment is (kind, start_depth, n_tokens), kind in think / probe / answer."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
def plan(v, rule):
    r = v['think']['1']; p, rt, g = r['p'], r['rt'], r['g']; P = v['probes']
    kind = rule[0]
    if kind == 'nothink':
        n = v['nothink0'][0]; return [('answer', n['p'], n['g'])], n['score'], n['ans']
    if kind == 'full':      # as recorded (cap 8192); forced=True: a truncated run gets the forced answer at the cap
        if r['fin'] == 'length' and len(rule) > 1 and rule[1]:
            f = P['full']; return [('think', p, rt), ('answer', p + rt, f['n'])], f['score'], f['ans']
        return [('think', p, rt), ('answer', p + rt, g - rt)], r['score'], r['ans']
    if kind == 'cap':       # think at most N tokens, then a forced answer
        N = rule[1]
        if rt <= N or str(N) not in P: return plan(v, ('full', True))
        f = P[str(N)]; return [('think', p, N), ('answer', p + N, f['n'])], f['score'], f['ans']
    if kind == 'ee':        # probes at grid; exit when m consecutive probes agree (m=1: exit at the first probe); pcap: probe answer length cap for non-final probes
        m, grid = rule[1], rule[2]; pcap = rule[3] if len(rule) > 3 else None
        segs = []; prev = []; last = 0
        if len(rule) > 4 and rule[4]:    # greedy no-think answer as probe zero (costed as its own stream at prompt depth)
            n = v['nothink0'][0]; segs.append(('probe', n['p'], n['g'])); prev.append(n['ans'])
        for c in grid:
            if c >= rt or str(c) not in P: break
            f = P[str(c)]; segs.append(('think', p + last, c - last)); last = c
            prev.append(f['ans'])
            if len(prev) >= m and len(set(prev[-m:])) == 1 and f['ans'] != '':
                segs.append(('answer', p + c, f['n'])); return segs, f['score'], f['ans']
            segs.append(('probe', p + c, f['n'] if pcap is None else min(f['n'], pcap)))
        s2, sc, an = plan(v, ('full', True))
        segs.append(('think', p + last, rt - last)); segs.append(s2[-1]); return segs, sc, an
    raise ValueError(rule)
def cost(segs, k=12, marginal_probes=False):
    return sum(tok_cost(d, n, k, marginal=(marginal_probes and kd == 'probe')) for kd, d, n in segs)
def toks(segs): return sum(n for _, _, n in segs)
def think_toks(segs): return sum(n for kd, _, n in segs if kd == 'think')
G = CUTS
RULES = [('nothink',), ('full',), ('full', True), ('cap', 250), ('cap', 500), ('cap', 1000), ('cap', 2000), ('cap', 4000),
         ('ee', 2, G), ('ee', 3, G), ('ee', 2, G[1:]), ('ee', 2, G[2:]), ('ee', 2, [250, 1000, 4000]), ('ee', 2, [500, 2000]),
         ('ee', 2, G, 16), ('ee', 2, G, None, True), ('ee', 3, G, None, True)]
def name(r):
    if r[0] == 'ee': return f"ee m={r[1]} grid={'/'.join(map(str, r[2]))}" + (f" probe<= {r[3]}" if len(r) > 3 and r[3] else '') + (' +nothink0' if len(r) > 4 and r[4] else '')
    return ' '.join(map(str, r))
if __name__ == '__main__':
    for t in ['gsmsym', 'mmlupro']:
        U = usable(load(t)); print(f'== {t} n={len(U)} variants, {len(set(v["problem"] for v in U.values()))} problems; GPU-s at k=12 (own share of the weight read)')
        base = {k: plan(v, ('full', True)) for k, v in U.items()}
        print(f'{"rule":42} acc    [95% CI of diff vs full+forced]   tokens  think  GPU-s  GPU-s(k=1)')
        for r in RULES:
            pl = {k: plan(v, r) for k, v in U.items()}
            byp = {}
            for k, v in U.items(): byp.setdefault(v['problem'], []).append(pl[k][1] - base[k][1])
            lo, hi = boot(byp, mean, 1000)
            print(f'{name(r):42} {100*mean([x[1] for x in pl.values()]):5.1f}  {100*mean([pl[k][1]-base[k][1] for k in U]):+5.1f} [{100*lo:+5.1f},{100*hi:+5.1f}]   {mean([toks(x[0]) for x in pl.values()]):7.0f} {mean([think_toks(x[0]) for x in pl.values()]):6.0f} {mean([cost(x[0]) for x in pl.values()]):6.2f} {mean([cost(x[0],1) for x in pl.values()]):7.1f}')
