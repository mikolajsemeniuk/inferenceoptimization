"""Kill-test (a): is there a better probe schedule / stopping rule than the untuned one, does it differ by task and by cost unit,
and does a choice made on half of the problems hold on the other half?
Policies: every subset of the recorded cuts {250,500,1000,2000,4000} x rule {first, agree2, agree3, conf>=.9/.99/.999, agree2&conf.99}
x zero checkpoint (greedy no-think answer counted as probe zero, its cost paid). Terminal: continue to 16k (default) or forced answer at 8k.
usage: python3 -I s2_schedule.py [terminal] [L]   (L = bill every probe as L tokens: counterfactual probe length)"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib, core, random, collections
term = sys.argv[1] if len(sys.argv) > 1 else '16k'
Lfix = int(sys.argv[2]) if len(sys.argv) > 2 else None
U = '250-500-1000-2000-4000|agree2'
UNITS = ['tokens', 'gpu k=1', 'gpu k=4', 'gpu k=12', 'gpu k=32']
def val(row, u): return row[1] if u == 0 else row[2][u - 1]
for task in lib.TASKS:
    runs = lib.load(task)[0]
    keys, tab = core.table(runs, term, Lfix)
    prob = [runs[k]['problem'] for k in keys]; plist = sorted(set(prob))
    print('===== %s terminal=%s probeL=%s n=%d problems=%d policies=%d' % (task, term, Lfix or 'recorded', len(keys), len(plist), len(tab)))
    # per-problem sums
    S = {}
    for name, rows in tab.items():
        d = {p: [0.0] * 7 for p in plist}
        for p, r in zip(prob, rows):
            x = d[p]; x[0] += r[0]; x[1] += r[1]; x[6] += 1
            for j in range(4): x[2 + j] += r[2][j]
        S[name] = d
    def A(name, ps):
        t = [0.0] * 7
        for p in ps:
            x = S[name][p]
            for j in range(7): t[j] += x[j]
        return [t[j] / t[6] for j in range(6)]    # acc, tokens, g1, g4, g12, g32
    allp = plist; F = A('full', allp); Uu = A(U, allp)
    # 1. in-sample Pareto view: cheapest policy at accuracy >= full - delta and >= untuned, per unit
    print(' in-sample (all problems): full acc %.1f tokens %.0f gpu12 %.1f | untuned acc %.1f tokens %.0f gpu12 %.1f' % (100 * F[0], F[1], F[4], 100 * Uu[0], Uu[1], Uu[4]))
    allA = {n: A(n, allp) for n in tab}
    for label, floor in [('acc >= full', F[0]), ('acc >= full-1pt', F[0] - .01), ('acc >= untuned', Uu[0]), ('acc >= untuned-1pt', Uu[0] - .01)]:
        for u in [0, 1, 3]:
            c = [(allA[n][1 + u], n) for n in tab if allA[n][0] >= floor - 1e-9]
            c.sort(); best = c[0][1]; b = allA[best]
            print('   %-18s cheapest in %-8s: %-40s acc %.1f tokens %5.0f (x%.2f vs untuned) gpu1 %5.1f (x%.2f) gpu12 %5.1f (x%.2f)' % (
                label, UNITS[u if u < 2 else 3], best, 100 * b[0], b[1], Uu[1] / b[1], b[2], Uu[2] / b[2], b[4], Uu[4] / b[4]))
    # 2. top 8 by gpu12 among acc >= untuned - 0.5pt, to see how flat the optimum is
    c = sorted((allA[n][4], n) for n in tab if allA[n][0] >= Uu[0] - .005)[:8]
    print('   flatness: 8 cheapest (gpu k=12) with acc >= untuned-0.5pt:')
    for g, n in c: print('      %-40s acc %.1f tokens %5.0f gpu12 %.2f' % (n, 100 * allA[n][0], allA[n][1], g))
    # 3. held-out: 300 random half splits by problem
    rnd = random.Random(11); res = collections.defaultdict(list); pick = collections.defaultdict(collections.Counter)
    for it in range(300):
        ps = plist[:]; rnd.shuffle(ps); tr, te = ps[:len(ps) // 2], ps[len(ps) // 2:]
        Atr = {n: A(n, tr) for n in tab}; Fte = A('full', te); Ute = A(U, te)
        for label, floor in [('full', Atr['full'][0]), ('full-1pt', Atr['full'][0] - .01), ('untuned', Atr[U][0])]:
            for u in [0, 1, 3]:
                best = min((Atr[n][1 + u], n) for n in tab if Atr[n][0] >= floor - 1e-9)[1]
                b = A(best, te); pick[(label, u)][best] += 1
                res[(label, u)].append((b[0] - Fte[0], b[0] - Ute[0], Ute[1 + u] / b[1 + u], Fte[1 + u] / b[1 + u]))
    print(' held-out (pick on half of the problems, 300 random splits; test half reported: mean [5%, 95%] over splits)')
    def q(x, f): x = sorted(x); return x[int(f * (len(x) - 1))]
    for (label, u), v in sorted(res.items()):
        d1 = [x[0] for x in v]; d2 = [x[1] for x in v]; r1 = [x[2] for x in v]; r2 = [x[3] for x in v]
        top = pick[(label, u)].most_common(2)
        print('   train floor acc>=%-9s unit %-8s | test acc vs full %+5.1f [%+5.1f,%+5.1f] vs untuned %+5.1f [%+5.1f,%+5.1f] | cost: x%.2f [%.2f,%.2f] cheaper than untuned, x%.2f than full | picks: %s' % (
            label, UNITS[u if u < 2 else 3], 100 * lib.mean(d1), 100 * q(d1, .05), 100 * q(d1, .95), 100 * lib.mean(d2), 100 * q(d2, .05), 100 * q(d2, .95),
            lib.mean(r1), q(r1, .05), q(r1, .95), lib.mean(r2), ', '.join('%s (%d)' % t for t in top)))
