"""C8 quick check: does the thinking length / convergence point of a NEAR MISS (same template, other numbers) predict this request's?
GSM-Symbolic: problem = template, class = template + numbers, 3 phrasings per class."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import math, itertools, random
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
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry)); den = math.sqrt(sum((a - mx) ** 2 for a in rx) * sum((b - my) ** 2 for b in ry))
    return num / den if den else float('nan')
def conv(v):
    """first cut from which the forced answer equals the final forced answer and stays equal (run length if never)"""
    P = v['probes']; rt = v['think']['1']['rt']; seq = [(c, P[str(c)]['ans']) for c in CUTS if str(c) in P] + [(rt, P['full']['ans'])]
    first = seq[-1][0]
    for c, a in reversed(seq):
        if a == seq[-1][1]: first = c
        else: break
    return first
for t in ['gsmsym', 'mmlupro']:
    U = usable(load(t)); ids = list(U)
    L = {k: math.log(v['think']['1']['rt'] + 1) for k, v in U.items()}; Cv = {k: math.log(conv(v)) for k, v in U.items()}
    L2 = {k: math.log(v['think']['2']['rt'] + 1) for k, v in U.items() if '2' in v['think']}
    pairs = {'same text, other seed': [], 'paraphrase (same class)': [], 'near miss (same template, other numbers)': [], 'other problem': []}
    rnd = random.Random(0)
    for a in ids:
        if a in L2: pairs['same text, other seed'].append((a, a))
        for b in ids:
            if a >= b: continue
            va, vb = U[a], U[b]
            if va['cls'] == vb['cls']: pairs['paraphrase (same class)'].append((a, b))
            elif va['problem'] == vb['problem']: pairs['near miss (same template, other numbers)'].append((a, b))
            elif rnd.random() < 0.01: pairs['other problem'].append((a, b))
    print(f'== {t}')
    for nm, ps in pairs.items():
        if not ps: continue
        if nm.startswith('same text'):
            x = [L[a] for a, _ in ps]; y = [L2[a] for a, _ in ps]; print(f'  {nm:45} n={len(ps):6} spearman(think tokens) {spearman(x, y):.2f}'); continue
        x = [L[a] for a, b in ps]; y = [L[b] for a, b in ps]; cx = [Cv[a] for a, b in ps]; cy = [Cv[b] for a, b in ps]
        # AUC: neighbour long (>2000) predicts this long
        pos = [L[b] for a, b in ps if U[a]['think']['1']['rt'] > 2000]; neg = [L[b] for a, b in ps if U[a]['think']['1']['rt'] <= 2000]
        auc = sum((p > q) + 0.5 * (p == q) for p in pos[:400] for q in neg[:400]) / max(1, len(pos[:400]) * len(neg[:400]))
        print(f'  {nm:45} n={len(ps):6} spearman(think tokens) {spearman(x, y):.2f}  spearman(convergence cut) {spearman(cx, cy):.2f}  AUC(neighbour>2000 -> this length) {auc:.2f}')
    # how much would a profile help: tokens of EE2 vs oracle single probe at convergence
    from policy import plan, toks, cost
    ee = mean([toks(plan(v, ('ee', 2, CUTS))[0]) for v in U.values()])
    orc = []
    for v in U.values():
        r = v['think']['1']; c = conv(v); P = v['probes']
        n = P[str(c)]['n'] if str(c) in P else P['full']['n']; orc.append(min(c, r['rt']) + n)
    print(f'  tokens: full {mean([v["think"]["1"]["g"] for v in U.values()]):.0f}  EE2 {ee:.0f}  oracle (think to convergence cut on this grid, one answer) {mean(orc):.0f}')
