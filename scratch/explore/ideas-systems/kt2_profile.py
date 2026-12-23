"""Kill-test 2: cost-profile cache. A request that the answer cache must reject (near miss: same template, other numbers) still predicts
how long the model will think. (1) predictor quality by neighbour type and by embedding similarity; (2) what it buys as a scheduler
(open system, NP slots, fitted step law, full thinking): FIFO vs shortest-predicted-first vs least-attained-service (no prediction) vs oracle."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import json, math, random
def spearman(x, y):
    def rk(a):
        o = sorted(range(len(a)), key=lambda i: a[i]); r = [0] * len(a); i = 0
        while i < len(o):
            j = i
            while j + 1 < len(o) and a[o[j + 1]] == a[o[i]]: j += 1
            for t in range(i, j + 1): r[o[t]] = (i + j) / 2
            i = j + 1
        return r
    rx, ry = rk(x), rk(y); mx, my = mean(rx), mean(ry)
    den = math.sqrt(sum((a - mx) ** 2 for a in rx) * sum((b - my) ** 2 for b in ry))
    return sum((a - mx) * (b - my) for a, b in zip(rx, ry)) / den if den else float('nan')
def auc(pos, neg):
    if not pos or not neg: return float('nan')
    allv = sorted([(v, 1) for v in pos] + [(v, 0) for v in neg]); r = 0.0; i = 0
    while i < len(allv):
        j = i
        while j + 1 < len(allv) and allv[j + 1][0] == allv[i][0]: j += 1
        for t in range(i, j + 1):
            if allv[t][1]: r += (i + j) / 2 + 1
        i = j + 1
    return (r - len(pos) * (len(pos) + 1) / 2) / (len(pos) * len(neg))
def emb(task):
    E = {}
    for l in open(f'{OUT}/votedata/{task}/embeddings.jsonl'):
        d = json.loads(l); k = d.get('variant') or d.get('id'); v = d.get('vec') or d.get('embedding')
        n = math.sqrt(sum(x * x for x in v)); E[k] = [x / n for x in v]
    return E
def part1(task):
    U = usable(load(task)); E = emb(task); ids = [i for i in sorted(U) if i in E]
    print(f'== {task}: n={len(ids)} requests. Target = thinking tokens of the seed-1 run; neighbour profile = thinking tokens of the neighbour\'s seed-2 run')
    L1 = {i: math.log(U[i]['think']['1']['rt'] + 1) for i in ids}; L2 = {i: math.log(U[i]['think']['2']['rt'] + 1) for i in ids if '2' in U[i]['think']}
    rows = []   # (sim, relation, target, neighbour profile)
    best_nm = {}
    for a in ids:
        ea = E[a]; cand = []
        for b in ids:
            if b == a or b not in L2: continue
            s = sum(x * y for x, y in zip(ea, E[b])); cand.append((s, b))
        cand.sort(reverse=True)
        s, b = cand[0]
        rel = 'paraphrase' if U[a]['cls'] == U[b]['cls'] else ('near miss' if U[a]['problem'] == U[b]['problem'] else 'other')
        rows.append((s, rel, L1[a], L2[b], a))
        # nearest neighbour that is NOT a paraphrase (what is left after the answer cache has served / excluded the paraphrases)
        for s2, b2 in cand:
            if U[a]['cls'] != U[b2]['cls']:
                best_nm[a] = (s2, 'near miss' if U[a]['problem'] == U[b2]['problem'] else 'other', L1[a], L2[b2]); break
    def rep(name, rs):
        if len(rs) < 20: print(f'  {name:46} n={len(rs):4}  (too few)'); return
        x = [r[2] for r in rs]; y = [r[3] for r in rs]
        long_ = [r[3] for r in rs if r[2] > math.log(2001)]; short = [r[3] for r in rs if r[2] <= math.log(2001)]
        mae = mean([abs(a - b) for a, b in zip(x, y)])
        print(f'  {name:46} n={len(rs):4}  spearman {spearman(x, y):5.2f}   AUC(this run > 2000 tok) {auc(long_, short):.2f}   median |log ratio| {sorted(abs(a-b) for a,b in zip(x,y))[len(x)//2]:.2f}')
    print(' nearest neighbour of any kind:')
    for rel in ['paraphrase', 'near miss', 'other']: rep(rel, [r for r in rows if r[1] == rel])
    print(' nearest neighbour that is not a paraphrase (the answer cache cannot serve it), by cosine similarity:')
    nm = list(best_nm.values())
    for rel in ['near miss', 'other']: rep(rel, [r for r in nm if r[1] == rel])
    for lo, hi in [(0, .6), (.6, .7), (.7, .8), (.8, .85), (.85, .9), (.9, .95), (.95, 1.01)]:
        rs = [r for r in nm if lo <= r[0] < hi]
        rep(f'similarity {lo:.2f}-{hi:.2f} (near miss share {100*mean([r[1]=="near miss" for r in rs]) if rs else 0:.0f}%)', rs)
    glob = sorted(L1.values())[len(L1) // 2]
    print(f'  baseline: predict the global median for everyone -> median |log ratio| {sorted(abs(v-glob) for v in L1.values())[len(L1)//2]:.2f}')
    return U, E, best_nm
# ---------- (2) scheduler simulation ----------
def sched(jobs, arr, NP, policy, quantum=64):
    """jobs: list of (prompt, gen, pred); arr: arrival times. Preemptive at quantum boundaries; paused jobs keep their KV and cost nothing.
    policy: fifo | sjf (shortest predicted first, non-preemptive) | sprt (shortest predicted remaining, preemptive) | las | srpt (oracle)"""
    n = len(jobs); t = 0.0; i = 0; live = []; lat = [0.0] * n; seq = 0
    while i < n or live:
        while i < n and arr[i] <= t:
            p, g, pr = jobs[i]; live.append([g, p, i, 0, pr, False]); i += 1     # rem, depth, idx, attained, pred, started
        if not live: t = arr[i]; continue
        if policy == 'fifo': key = lambda x: x[2]
        elif policy == 'sjf': key = lambda x: (0, x[2]) if x[5] else (1, x[4], x[2])
        elif policy == 'sprt': key = lambda x: (max(x[4] - x[3], 0.0) if x[3] < x[4] else x[3] - x[4] + 1e6 * 0, x[2])
        elif policy == 'las': key = lambda x: (x[3], x[2])
        elif policy == 'srpt': key = lambda x: (x[0], x[2])
        live.sort(key=key); run = live[:NP]
        for x in run: x[5] = True
        m = min(quantum, min(x[0] for x in run)); k = len(run); D = sum(x[1] for x in run)
        st = A + B * k + C * D
        if i < n and len(live) <= NP + 10 ** 9: m = max(1, min(m, int((arr[i] - t) / st) + 1))
        t += m * (A + B * k) + C * (D * m + k * m * (m - 1) / 2)
        for x in run: x[0] -= m; x[1] += m; x[3] += m
        for x in [x for x in live if x[0] <= 0]: lat[x[2]] = t - arr[x[2]]
        live = [x for x in live if x[0] > 0]
    return lat
def part2(task, U, best_nm, NP=12):
    ids = sorted(best_nm); rnd0 = random.Random(1)
    cap = None
    print(f'\n== {task}: scheduling full-thinking requests, NP={NP}. Stream = requests whose paraphrases are not in the cache (only near-miss / other neighbours known).')
    # capacity: closed batch
    jobs_all = [(U[i]['think']['1']['p'], U[i]['think']['1']['g'], 0) for i in ids]
    lat = sched(jobs_all, [0.0] * len(ids), NP, 'fifo'); capacity = len(ids) / max(lat)
    print(f'  saturated throughput {capacity:.4f} req/s')
    glob = math.exp(sorted(math.log(U[i]['think']['1']['g']) for i in ids)[len(ids) // 2])
    print(f'  {"load":>5} {"policy":28} {"mean lat s":>10} {"p50":>8} {"p95":>8} {"mean slowdown":>13}')
    for rho in [0.5, 0.7, 0.85, 0.95]:
        res = {}
        for seed in range(5):
            rnd = random.Random(seed); n = 3000; t = 0.0; arr = []; pick = []
            for _ in range(n): t += rnd.expovariate(rho * capacity); arr.append(t); pick.append(rnd.choice(ids))
            alone = {}
            def mk(pred): return [(U[i]['think']['1']['p'], U[i]['think']['1']['g'], pred(i)) for i in pick]
            preds = {'fifo': lambda i: 0, 'las': lambda i: 0, 'srpt': lambda i: 0,
                     'sjf near-miss profile': lambda i: math.exp(best_nm[i][3]), 'sprt near-miss profile': lambda i: math.exp(best_nm[i][3]),
                     'sjf oracle length': lambda i: U[i]['think']['1']['g'],
                     'sjf profile only if sim>=0.8': lambda i: math.exp(best_nm[i][3]) if best_nm[i][0] >= 0.8 else glob}
            for name, pf in preds.items():
                pol = name.split()[0]; jobs = mk(pf); lat = sched(jobs, arr, NP, pol)[300:]
                sl = [l / (j[1] * (A + B + C * (j[0] + j[1] / 2))) for l, j in zip(lat, jobs[300:])]
                s = sorted(lat); res.setdefault(name, []).append((mean(lat), s[len(s) // 2], s[int(.95 * len(s))], mean(sl)))
        for name, v in res.items():
            print(f'  {rho:5.2f} {name:28} {mean([x[0] for x in v]):10.1f} {mean([x[1] for x in v]):8.1f} {mean([x[2] for x in v]):8.1f} {mean([x[3] for x in v]):13.2f}')
        print()
if __name__ == '__main__':
    for task in ['gsmsym', 'mmlupro']:
        U, E, nm = part1(task)
        part2(task, U, nm)
