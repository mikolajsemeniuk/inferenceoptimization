"""Reproduce the changelog table (untuned rule: probes at 250/500/1000/2000/4000, stop when two consecutive probes agree) and show
what the terminal behaviour (what to do with a run that reaches the 8192 cap) changes."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib, core
U = '250-500-1000-2000-4000|agree2'
for task in lib.TASKS:
    runs = lib.load(task)[0]
    print('=====', task)
    for term in ['8k-zero', '8k-force', '8k-nothink', '16k']:
        keys, tab = core.table({k: v for k, v in runs.items()}, term)
        prob = [runs[k]['problem'] for k in keys]
        print(' terminal %-10s n=%d' % (term, len(keys)))
        for name in ['full', 'nothink', U, U + '+z', '250-500-1000-2000-4000|agree3', '250-500-1000-2000-4000|conf.99']:
            a, t, g = core.agg(tab[name]); fa, ft, fg = core.agg(tab['full'])
            d = lib.boot(prob, [x[0] - y[0] for x, y in zip(tab[name], tab['full'])])
            print('   %-36s acc %5.1f (vs full %+5.1f [%+5.1f,%+5.1f]) tokens %5.0f (x%.2f) GPU-s k=1 %6.1f (x%.2f) k=4 %5.1f (x%.2f) k=12 %5.1f (x%.2f) k=32 %5.1f (x%.2f)' % (
                name, 100 * a, 100 * d[0], 100 * d[1], 100 * d[2], t, ft / t, g[0], fg[0] / g[0], g[1], fg[1] / g[1], g[2], fg[2] / g[2], g[3], fg[3] / g[3]))
