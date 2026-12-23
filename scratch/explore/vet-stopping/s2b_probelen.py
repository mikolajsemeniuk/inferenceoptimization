"""Kill-test (a), cost argument: does the best schedule move with the probe's answer length L, as 'probe when saving > probe cost' predicts?
Counterfactual: every probe is billed as L tokens (the stopping probe too, it is the final answer); the recorded answers are kept
(assumption: a shorter / longer probe would give the same answer; false in part, see s0_facts: bare answers are less accurate).
Rule fixed to agree2 (with and without the zero checkpoint) so only the schedule varies. Terminal: continue to 16k."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib, core
D = '250-500-1000-2000-4000'
for task in lib.TASKS:
    runs = lib.load(task)[0]
    for rule in ['agree2', 'agree2+z']:
        print('===== %s rule %s: cheapest schedule with acc >= dense - 0.5pt (in sample, n=%d)' % (task, rule, len(runs)))
        print('   L      unit      best schedule              acc    cost   | dense: acc   cost   dense/best | sparse 1000-4000: acc cost  /best')
        for L in [None, 5, 20, 50, 100, 200, 400, 800]:
            keys, tab = core.table(runs, '16k', L, zero_opts=((True,) if rule.endswith('+z') else (False,)))
            A = {n: core.agg(r) for n, r in tab.items() if n.endswith('|' + rule)}
            d = A[D + '|' + rule]; sp = A['1000-4000|' + rule]
            for u, name in [(0, 'tokens'), (1, 'gpu k=1'), (3, 'gpu k=12')]:
                v = lambda a: a[1] if u == 0 else a[2][u - 1]
                best = min((v(a), n) for n, a in A.items() if a[0] >= d[0] - .005)[1]; b = A[best]
                print('   %-6s %-9s %-26s %5.1f %7.1f | %5.1f %7.1f   x%.3f    | %5.1f %7.1f x%.3f' % (L or 'rec', name, best.split('|')[0], 100 * b[0], v(b), 100 * d[0], v(d), v(d) / v(b), 100 * sp[0], v(sp), v(sp) / v(b)))
