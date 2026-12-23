"""Survival view of full thinking: among runs still generating at N tokens, what happens if we let them continue
(final accuracy, remaining tokens / GPU time) vs stop and serve the no-think answer? Also: output length as a 'thinking helps' signal."""
import sys, os, json; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib, sim
d = lib.load()
for t in ['gsm8k', 'math500', 'mmlupro']:
    F = d['think'][t]; B0 = d['b0'][t]; ids = list(F)
    helps = [i for i in ids if B0[i]['score'] == 0 and F[i]['score'] == 1]; rest = [i for i in ids if i not in set(helps)]
    print('== %s | AUC of full-run output length for "thinking helps" (n+=%d): %.2f ; for "full run wrong": %.2f' % (t, len(helps), lib.auc([F[i]['ct'] for i in helps], [F[i]['ct'] for i in rest]),
          lib.auc([F[i]['ct'] for i in ids if F[i]['score'] == 0], [F[i]['ct'] for i in ids if F[i]['score'] == 1])))
    for N in [500, 1000, 2000, 3000, 4000, 6000, 8000, 10000, 12000, 14000]:
        I = [i for i in ids if F[i]['ct'] > N]
        if len(I) < 5: continue
        rem = lib.mean([F[i]['ct'] - N for i in I])
        gr = lib.mean([sim.gpu_cost(F[i]['pt'], F[i]['ct']) - sim.gpu_cost(F[i]['pt'], N) for i in I])
        gain = lib.mean([F[i]['score'] - B0[i]['score'] for i in I]); ci = lib.boot_ci([F[i]['score'] - B0[i]['score'] for i in I])
        tr = sum(F[i]['fin'] == 'length' for i in I)
        print('   still running at %5d tok: n=%3d (%4.1f%%) | if continued: acc %5.1f, +%5.0f tok, +%5.1f GPU-s, %2d will hit the 16k cap | no-think answer acc %5.1f | value of continuing %+.3f [%+.3f,%+.3f] = %.0f GPU-s per extra correct answer' % (
            N, len(I), 100 * len(I) / len(ids), 100 * lib.mean([F[i]['score'] for i in I]), rem, gr, tr, 100 * lib.mean([B0[i]['score'] for i in I]), ci[0], ci[1], ci[2], gr / gain if gain > 0 else float('inf')))
