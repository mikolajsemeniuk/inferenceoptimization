"""Bootstrap CIs (over templates / problems) for the near-miss profile predictor, and seed spread of the scheduler result."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
from kt2_profile import spearman, auc, emb, sched
import math, random
t = 'gsmsym'; U = usable(load(t)); E = emb(t); ids = [i for i in sorted(U) if i in E]
L1 = {i: math.log(U[i]['think']['1']['rt'] + 1) for i in ids}; L2 = {i: math.log(U[i]['think']['2']['rt'] + 1) for i in ids if '2' in U[i]['think']}
nm = {}
for a in ids:
    best = None
    for b in ids:
        if b == a or U[a]['cls'] == U[b]['cls'] or b not in L2: continue
        s = sum(x * y for x, y in zip(E[a], E[b]))
        if best is None or s > best[0]: best = (s, b)
    nm[a] = best
byp = {}
for a in ids: byp.setdefault(U[a]['problem'], []).append((L1[a], L2[nm[a][1]], U[a]['problem'] == U[nm[a][1]]['problem']))
def sp(rows): return spearman([r[0] for r in rows], [r[1] for r in rows])
def au(rows): return auc([r[1] for r in rows if r[0] > math.log(2001)], [r[1] for r in rows if r[0] <= math.log(2001)])
allr = [r for v in byp.values() for r in v]
print(f'near-miss neighbour found for {100*mean([r[2] for r in allr]):.1f}% of {len(allr)} requests')
print(f'spearman {sp(allr):.2f} CI {boot(byp, sp, 1000)}   AUC(>2000) {au(allr):.2f} CI {boot(byp, au, 1000)}')
# scheduler: paired difference per seed at load 0.95 and 0.85
glob = math.exp(sorted(math.log(U[i]['think']['1']['g']) for i in ids)[len(ids) // 2])
jobs_all = [(U[i]['think']['1']['p'], U[i]['think']['1']['g'], 0) for i in ids]; cap = len(ids) / max(sched(jobs_all, [0.0] * len(ids), 12, 'fifo'))
for rho in [0.85, 0.95]:
    d = {k: [] for k in ['fifo', 'las', 'sprt', 'srpt']}
    for seed in range(10):
        rnd = random.Random(100 + seed); tt = 0.0; arr = []; pick = []
        for _ in range(3000): tt += rnd.expovariate(rho * cap); arr.append(tt); pick.append(rnd.choice(ids))
        for pol in d:
            jobs = [(U[i]['think']['1']['p'], U[i]['think']['1']['g'], math.exp(L2[nm[i][1]])) for i in pick]
            d[pol].append(mean(sched(jobs, arr, 12, pol)[300:]))
    r1 = sorted(s / f for s, f in zip(d['sprt'], d['fifo'])); r2 = sorted(s / l for s, l in zip(d['sprt'], d['las'])); r3 = sorted(s / o for s, o in zip(d['sprt'], d['srpt']))
    print(f'load {rho}: mean latency ratio over 10 seeds (min/median/max): profile-SPRT / FIFO {r1[0]:.2f}/{r1[5]:.2f}/{r1[-1]:.2f} | / LAS {r2[0]:.2f}/{r2[5]:.2f}/{r2[-1]:.2f} | / oracle SRPT {r3[0]:.2f}/{r3[5]:.2f}/{r3[-1]:.2f}')
