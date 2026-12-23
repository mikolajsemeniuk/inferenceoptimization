"""Kill-test C6/C7 (depth-priced control): does pricing tokens by depth and load (cost law) change which policy is best, compared
with counting tokens? Policies are replayed on recorded probes; each returns a list of (start depth, tokens) segments so the same
replay can be priced at any load k (streams in the batch): GPU-s = sum g*(A/k + B) + C*(d0*g + g^2/2).
  static(B)        think to B tokens, forced answer there (LearnStop-style static budget); B=0 is no-think
  exit(f, D)       two consecutive probes agree, first probe at f; hard cap D: at depth D the forced answer is served
                   D=8192: recorded behaviour (cut run scores 0) ; D='8192f': forced answer at the cut ; D=16384: recorded continuation
"""
import os, sys, collections; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib
from lib import mean, CUTS, A, B, C

def price(R, ev, k): return sum(g * (A / k + B) + C * ((R['pt'] + d0) * g + g * (g - 1) / 2) for d0, g in ev if g > 0)
def toks(ev): return sum(g for _, g in ev)

def natural(R, cap, ev, depth):
    """the run goes on from `depth` to its end under cap; returns score."""
    if R['fin'] != 'length':
        ev.append((depth, R['T'] - depth)); ev.append((R['T'], R['ans_tokens'])); return R['run_score']
    ev.append((depth, R['T'] - depth))
    if cap == 8192: return 0
    if cap == '8192f': ev.append((R['T'], R['full']['L'])); return R['full']['score']
    c = R['cont']
    if c is None: return None     # no continuation recorded
    ev.append((R['T'], c['add'])); return c['score'] if c['closed'] else 0

def static(R, Bud, cap=8192):
    ev = []
    if Bud == 0:
        n = R['nt0'][0]; return n['score'], [(0, n['ct'])]
    if R['T'] > Bud and Bud in R['probes']:
        p = R['probes'][Bud]; return p['score'], [(0, Bud), (Bud, p['L'])]
    return natural(R, cap, ev, 0), ev

def exit_(R, f=250, D=8192, need=1):
    ev = []; prev = None; depth = 0; streak = 0
    for d, p in lib.traj(R)[:-1]:
        if d < f: continue
        if isinstance(D, int) and d > D: break
        ev.append((depth, d - depth)); ev.append((d, p['L'])); depth = d
        if prev is not None and p['answer'] and p['answer'] == prev:
            streak += 1
            if streak >= need: return p['score'], ev
        else: streak = 0
        if isinstance(D, int) and d == D: return p['score'], ev      # hard cap: serve the forced answer
        prev = p['answer']
    return natural(R, D, ev, depth), ev

if __name__ == '__main__':
    KS = [1, 4, 12, 32]
    for task in lib.TASKS:
        runs, var = lib.load(task); RS = [r for r in runs.values() if r['nt0']]; P = [r['problem'] for r in RS]
        cut = [r for r in RS if r['fin'] == 'length']
        print('=====', task, 'n', len(RS), '| runs cut at 8192:', len(cut), 'with a recorded continuation:', sum(1 for r in cut if r['cont']),
              '(closed %d, correct %d)' % (sum(1 for r in cut if r['cont'] and r['cont']['closed']), sum(1 for r in cut if r['cont'] and r['cont']['score'])))
        pols = [('no-think', lambda r: static(r, 0))]
        for Bu in CUTS: pols.append(('static budget %d' % Bu, lambda r, Bu=Bu: static(r, Bu)))
        pols += [('full, cap 8192 (cut = wrong)', lambda r: static(r, 10 ** 9, 8192)), ('full, cap 8192 + forced answer', lambda r: static(r, 10 ** 9, '8192f')),
                 ('full, cap 16384 (continuation)', lambda r: static(r, 10 ** 9, 16384))]
        for f in [250, 500, 1000]:
            for D in [1000, 2000, 4000, 8192, '8192f', 16384]:
                if isinstance(D, int) and D <= f: continue
                pols.append(('exit f=%d cap=%s' % (f, D), lambda r, f=f, D=D: exit_(r, f, D)))
        res = {}
        for name, fn in pols:
            o = [fn(r) for r in RS]
            if any(s is None for s, _ in o):
                # continuation missing for some cut runs: report on the runs that have it, flagged
                ok = [i for i, (s, _) in enumerate(o) if s is not None]; flag = '*'
            else: ok = list(range(len(RS))); flag = ' '
            res[name] = (o, ok, flag)
        print('  %-34s  acc    tokens | GPU-s at load k=1     k=4     k=12    k=32 | ms per token k=1  k=12  k=32' % 'policy')
        for name, _ in pols:
            o, ok, flag = res[name]
            acc = mean(o[i][0] for i in ok); tk = mean(toks(o[i][1]) for i in ok)
            g = {k: mean(price(RS[i], o[i][1], k) for i in ok) for k in KS}
            print('  %-34s%s %5.1f  %6.0f |            %7.1f %7.2f %7.2f %7.2f |             %5.1f %5.1f %5.1f   n=%d' % (
                name, flag, 100 * acc, tk, g[1], g[4], g[12], g[32], 1000 * g[1] / tk, 1000 * g[12] / tk, 1000 * g[32] / tk, len(ok)))
        # Pareto sets: which policies are efficient under token pricing vs GPU pricing at each load (policies evaluated on all runs only)
        full = [(n, res[n]) for n, _ in pols if res[n][2] == ' ']
        def pareto(cost):
            pts = [(cost(o), mean(s for s, _ in o), n) for n, (o, ok, fl) in full]; out = []
            for c, a, n in pts:
                if not any((c2 <= c and a2 >= a) and (c2 < c or a2 > a) for c2, a2, _ in pts): out.append(n)
            return out
        pt = pareto(lambda o: mean(toks(e) for _, e in o))
        print('  efficient set by TOKENS:', pt)
        for k in KS:
            pk = pareto(lambda o, k=k: mean(price(r, e, k) for r, (_, e) in zip(RS, o)))
            print('  efficient set by GPU-s at k=%-2d: %s%s' % (k, pk, '   (same as tokens)' if set(pk) == set(pt) else '   DIFFERS: +%s -%s' % (sorted(set(pk) - set(pt)), sorted(set(pt) - set(pk)))))
        # where does GPU time go under the baseline exit rule, by depth band, and what accuracy does each band buy
        print('  share of cost spent beyond depth D under exit f=250 cap=8192, and accuracy if the run were force-answered at D instead:')
        o = res['exit f=250 cap=8192'][0]
        for D in [1000, 2000, 4000]:
            def beyond(ev, D): return [(max(d0, D), g - max(0, min(g, D - d0))) for d0, g in ev if d0 + g > D]
            row = []
            for k in KS:
                row.append(sum(price(r, beyond(e, D), k) for r, (_, e) in zip(RS, o)) / sum(price(r, e, k) for r, (_, e) in zip(RS, o)))
            tks = sum(toks(beyond(e, D)) for _, e in o) / sum(toks(e) for _, e in o)
            oc = res['exit f=250 cap=%d' % D][0]
            dm, lo, hi = lib.boot(P, [a[0] - b[0] for a, b in zip(oc, o)])
            print('     D=%4d: tokens %4.1f%% | GPU-s k=1 %4.1f%%  k=4 %4.1f%%  k=12 %4.1f%%  k=32 %4.1f%% | runs alive past D %4.1f%% | d acc of capping at D: %+5.1f [%+5.1f, %+5.1f]' % (
                D, 100 * tks, 100 * row[0], 100 * row[1], 100 * row[2], 100 * row[3], 100 * mean(any(d0 + g > D and d0 >= D for d0, g in e) for _, e in o), 100 * dm, 100 * lo, 100 * hi))
        # the tail decision at 8192 on cut runs with a continuation: force now vs continue vs no-think, priced
        cc = [r for r in cut if r['cont']]
        if cc:
            print('  cut runs with a continuation (n=%d, %d problems): forced answer at 8192 acc %.1f | continue to 16384 acc %.1f | forced at 4000 acc %.1f | no-think acc %.1f' % (
                len(cc), len({r['problem'] for r in cc}), 100 * mean(r['full']['score'] for r in cc), 100 * mean(r['cont']['score'] if r['cont']['closed'] else 0 for r in cc),
                100 * mean(r['probes'][4000]['score'] for r in cc if 4000 in r['probes']), 100 * mean(r['nt0'][0]['score'] for r in cc)))
            for k in KS:
                cont = mean(price(r, [(r['T'], r['cont']['add'])], k) for r in cc); frc = mean(price(r, [(r['T'], r['full']['L'])], k) for r in cc)
                first = mean(price(r, [(0, r['T'])], k) for r in cc); nt = mean(price(r, [(0, r['nt0'][0]['ct'])], k) for r in cc)
                print('     k=%-2d GPU-s: first 8192 tokens %6.1f | continuation %6.1f (%.0f tokens) | forced answer %5.1f | no-think from scratch %5.1f' % (k, first, cont, mean(r['cont']['add'] for r in cc), frc, nt))
