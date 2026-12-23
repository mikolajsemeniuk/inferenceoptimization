"""Within-question natural experiment, controlling for budget order: same question capped at two budgets, one answer leaked, the other restarted."""
import sys, os, json; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib
E = json.load(open(os.path.join(lib.HERE, 'rebound_events.json')))
BS = ['b128', 'b256', 'b512', 'b1024', 'b2048']
for t in ['gsm8k', 'math500', 'mmlupro']:
    print('==', t)
    for nm, want in [('restart at LOWER budget, leak at higher', ('restart', 'leak')), ('leak at LOWER budget, restart at higher', ('leak', 'restart')), ('both restart (lower vs higher budget)', ('restart', 'restart')), ('both leak (lower vs higher budget)', ('leak', 'leak'))]:
        per = {}
        for a in range(len(BS)):
            for b in range(a + 1, len(BS)):
                for i in E[t][BS[a]]:
                    x, y = E[t][BS[a]][i], E[t][BS[b]][i]
                    if x['capped'] and y['capped'] and (x['mode'], y['mode']) == want:
                        per.setdefault(i, []).append((x['score'] - y['score'], x['ct'] - y['ct'], x['score'], y['score']))
        if not per: continue
        dq = [lib.mean([p[0] for p in v]) for v in per.values()]; tq = [lib.mean([p[1] for p in v]) for v in per.values()]
        ci = lib.boot_ci(dq); ct = lib.boot_ci(tq)
        print('  %-42s questions=%3d pairs=%4d | acc lower-budget run %.1f%% vs higher %.1f%% | diff (lower - higher) %+.3f [%+.3f,%+.3f] | tokens diff %+.0f [%+.0f,%+.0f]' % (nm, len(per), sum(len(v) for v in per.values()),
              100 * lib.mean([lib.mean([p[2] for p in v]) for v in per.values()]), 100 * lib.mean([lib.mean([p[3] for p in v]) for v in per.values()]), ci[0], ci[1], ci[2], ct[0], ct[1], ct[2]))
    # restart minus leak pooled within question, split by whether no-think (b0) is right
    for st, nm in [(1, 'b0 right'), (0, 'b0 wrong')]:
        dq = []
        for i in E[t]['b128']:
            R = [E[t][b][i]['score'] for b in BS if E[t][b][i]['capped'] and E[t][b][i]['mode'] == 'restart']; L = [E[t][b][i]['score'] for b in BS if E[t][b][i]['capped'] and E[t][b][i]['mode'] == 'leak']
            if R and L and E[t]['b128'][i]['b0score'] == st: dq.append(lib.mean(R) - lib.mean(L))
        if dq: print('  within-question restart - leak, %s: n=%3d  %s' % (nm, len(dq), lib.fmt_ci(lib.boot_ci(dq))))
