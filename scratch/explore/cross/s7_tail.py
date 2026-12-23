"""The expensive tail of full thinking: is it productive? Accuracy by output-length bin (full run vs no-think on the same questions), token and GPU-time shares."""
import sys, os, json; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib, sim
d = lib.load()
for t in ['gsm8k', 'math500', 'mmlupro']:
    F = d['think'][t]; B0 = d['b0'][t]; B128 = d['b128'][t]; ids = list(F)
    T = sum(F[i]['ct'] for i in ids); G = sum(sim.gpu_cost(F[i]['pt'], F[i]['ct']) for i in ids)
    print('==', t)
    for lo, hi in [(0, 1000), (1000, 2000), (2000, 4000), (4000, 8192), (8192, 16384), (16384, 10**9)]:
        I = [i for i in ids if lo <= F[i]['ct'] < hi]
        if not I: continue
        ci = lib.boot_ci([F[i]['score'] - B0[i]['score'] for i in I])
        print('  full-run output %5d-%-6s n=%3d (%4.1f%%) | tokens %4.1f%% | GPU time %4.1f%% | acc: full %5.1f  no-think %5.1f  b128 %5.1f | full - no-think %+.3f [%+.3f,%+.3f] | b0==b128 agree %4.1f%%' % (lo, hi if hi < 10**9 else 'cap', len(I), 100 * len(I) / len(ids),
              100 * sum(F[i]['ct'] for i in I) / T, 100 * sum(sim.gpu_cost(F[i]['pt'], F[i]['ct']) for i in I) / G, 100 * lib.mean([F[i]['score'] for i in I]), 100 * lib.mean([B0[i]['score'] for i in I]), 100 * lib.mean([B128[i]['score'] for i in I]),
              ci[0], ci[1], ci[2], 100 * lib.mean([B0[i]['ans'] == B128[i]['ans'] and B0[i]['ans'] != '' for i in I])))
    # GPU-seconds per correct answer gained over no-think, by bin
    I = [i for i in ids if F[i]['ct'] >= 4000]
    gain = sum(F[i]['score'] - B0[i]['score'] for i in I); g = sum(sim.gpu_cost(F[i]['pt'], F[i]['ct']) for i in I)
    J = [i for i in ids if F[i]['ct'] < 4000]
    gain2 = sum(F[i]['score'] - B0[i]['score'] for i in J); g2 = sum(sim.gpu_cost(F[i]['pt'], F[i]['ct']) for i in J)
    print('  runs >=4000 tok: net answers gained over no-think %+d for %.0f GPU-s | runs <4000 tok: %+d for %.0f GPU-s' % (gain, g, gain2, g2))
