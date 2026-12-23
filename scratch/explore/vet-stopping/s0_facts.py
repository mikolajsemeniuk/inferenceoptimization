"""Facts about the recorded probes before any policy: probe answer length, how often a probe is a bare answer, the confidence signal,
and a direct check that a probe's tokens are paid at depth (measured ms per probe token vs cut)."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib, collections, statistics as st
for task in lib.TASKS:
    runs, var, cont, think, nt0 = lib.load(task)
    print('=====', task, 'runs', len(runs), 'problems', len({r['problem'] for r in runs.values()}))
    print(' cut      n  acc   L mean  L median  bare(<=16 tok)  limit(1024)  acc bare  acc worked  conf>=.99  acc|conf>=.99  acc|conf<.99   ms/token')
    for c in lib.CUTS + ['full']:
        P = [(r['full'] if c == 'full' else r['probes'].get(c)) for r in runs.values()]; P = [p for p in P if p]
        Ls = sorted(p['L'] for p in P); bare = [p for p in P if p['L'] <= 16]; wk = [p for p in P if p['L'] > 16 and not p['limit']]
        hi = [p for p in P if p['conf'] is not None and p['conf'] >= .99]; lo = [p for p in P if not (p['conf'] is not None and p['conf'] >= .99)]
        ms = st.median(p['ms'] / p['L'] for p in P if p['L'] >= 8)
        print(' %-5s %4d %5.1f  %6.0f  %6d    %5.1f%%        %5.1f%%     %5.1f     %5.1f     %5.1f%%      %5.1f        %5.1f      %6.1f' % (
            c, len(P), 100 * lib.mean([p['score'] for p in P]), lib.mean(Ls), Ls[len(Ls) // 2], 100 * len(bare) / len(P), 100 * lib.mean([p['limit'] for p in P]),
            100 * lib.mean([p['score'] for p in bare]), 100 * lib.mean([p['score'] for p in wk]), 100 * len(hi) / len(P),
            100 * lib.mean([p['score'] for p in hi]), 100 * lib.mean([p['score'] for p in lo]), ms))
    # ms per token by depth of the probe (all probes with >= 32 answer tokens), bucketed by cut depth
    pts = []
    for r in runs.values():
        for c, p in list(r['probes'].items()) + [(r['T'], r['full'])]:
            if p['L'] >= 32: pts.append((c + r['pt'] + p['L'] / 2, p['ms'] / p['L']))
    for lo, hi in [(0, 400), (400, 800), (800, 1600), (1600, 3000), (3000, 5000), (5000, 7000), (7000, 99999)]:
        x = [m for d, m in pts if lo <= d < hi]
        if x: print('   probe depth %5d-%-5d n %4d  median ms/token %.1f  mean %.1f' % (lo, hi, len(x), st.median(x), lib.mean(x)))
    # least squares slope ms/token per 1000 tokens of own depth
    n = len(pts); mx = lib.mean([d for d, _ in pts]); my = lib.mean([m for _, m in pts])
    sl = sum((d - mx) * (m - my) for d, m in pts) / sum((d - mx) ** 2 for d, _ in pts)
    print('   slope: %.2f ms per token per 1000 tokens of own depth (cost law: %.2f); intercept %.1f ms (16 slots busy)' % (1000 * sl, 1e6 * lib.C, my - sl * mx))
    T = sorted(r['T'] for r in runs.values()); 
    print('   thinking tokens: mean %.0f median %d; share of runs alive at' % (lib.mean(T), T[len(T) // 2]), {c: round(sum(1 for t in T if t > c) / len(T), 3) for c in lib.CUTS + [8000]})
    print('   natural answer tokens after full thinking: mean %.0f median %d | greedy no-think tokens mean %.0f' % (lib.mean([r['ans_tokens'] for r in runs.values()]), sorted(r['ans_tokens'] for r in runs.values())[len(runs) // 2], lib.mean([r['nt0'][0]['ct'] for r in runs.values() if r['nt0']])))
