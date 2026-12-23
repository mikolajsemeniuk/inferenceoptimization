"""Give-up point: full thinking with an output cap N; a run that would exceed it is stopped and the no-think answer is served instead
(the no-think call is paid for every stopped request, capped at 2048 tokens). Exactly simulable from recorded runs. No tuning: all N shown."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib, sim
d = lib.load()
for t in ['gsm8k', 'math500', 'mmlupro']:
    F = d['think'][t]; B0 = d['b0'][t]; ids = list(F)
    fa = lib.mean([F[i]['score'] for i in ids]); ft = lib.mean([F[i]['ct'] for i in ids]); fg = lib.mean([sim.gpu_cost(F[i]['pt'], F[i]['ct']) for i in ids])
    print('== %s full thinking: acc %.1f tok %.0f GPU-s %.1f' % (t, 100 * fa, ft, fg))
    for N in [16384, 14000, 12000, 10000, 8192, 6000, 4096]:
        sc = []; tk = []; g = []; st = 0
        for i in ids:
            f = F[i]
            if f['ct'] <= N and f['fin'] == 'stop': sc.append(f['score']); tk.append(f['ct']); g.append(sim.gpu_cost(f['pt'], f['ct']))
            else:
                b = B0[i]; ok = b['ct'] <= 2048 and b['fin'] == 'stop'; c2 = min(b['ct'], 2048); st += 1
                sc.append(b['score'] if ok else 0); tk.append(min(f['ct'], N) + c2); g.append(sim.gpu_cost(f['pt'], min(f['ct'], N)) + sim.gpu_cost(b['pt'], c2))
        ci = lib.boot_ci([s - F[i]['score'] for s, i in zip(sc, ids)])
        print('   give up at %5d: stopped %3d | acc %5.1f (%+.3f [%+.3f,%+.3f]) | tok %5.0f (x%.2f less) | GPU-s %5.1f (x%.2f less)' % (N, st, 100 * lib.mean(sc), ci[0], ci[1], ci[2], lib.mean(tk), ft / lib.mean(tk), lib.mean(g), fg / lib.mean(g)))
