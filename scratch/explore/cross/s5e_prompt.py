"""Prompt-side speed vs generation speed; tail-of-trace sufficiency (paired)."""
import sys, os, json; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib
R = json.load(open(os.path.join(lib.HERE, 'speed_recs.json')))
print('== prompt processing speed (tokens/s, server-side prompt_s) vs generation speed, by run family')
fam = {}
for r in R:
    if r['pt'] - r['cached'] >= 200 and r['ps'] > 0:
        key = (r['run'].split('/')[0] + '/' + r['run'].split('/')[1], r['W'])
        fam.setdefault(key, []).append(((r['pt'] - r['cached']) / r['ps'], r['tps'], r['pt']))
for k in sorted(fam):
    v = fam[k]
    if len(v) >= 30: print('  %-40s W=%2d n=%4d prompt tokens median %5.0f | prompt %6.0f tok/s | generation %5.1f tok/s per stream | ratio %4.0fx' % (k[0][:40], k[1], len(v), lib.median([x[2] for x in v]), lib.median([x[0] for x in v]), lib.median([x[1] for x in v]),
                             lib.median([x[0] for x in v]) / lib.median([x[1] for x in v])))
d = lib.load()
print('== tail of the trace vs the full trace as input to a no-think writer (paired, same questions)')
for t in ['gsm8k', 'math500', 'mmlupro']:
    full = d['trace-full'][t]; F = d['think'][t]
    for v in ['trace-tail-50', 'trace-tail-150', 'trace-summary-80', 'trace-head-150', 'trace-none']:
        X = d[v][t]; ids = [i for i in X if i in full]
        ci = lib.boot_ci([X[i]['score'] - full[i]['score'] for i in ids]); c2 = lib.boot_ci([X[i]['score'] - F[i]['score'] for i in ids])
        print('  %-8s %-17s n=%3d acc %5.1f | vs full trace %+.3f [%+.3f,%+.3f] | vs the thinking run itself %+.3f [%+.3f,%+.3f] | same answer as thinking run %5.1f%% | prompt tok %4.0f out tok %4.0f' % (t, v, len(ids), 100 * lib.mean([X[i]['score'] for i in ids]),
              ci[0], ci[1], ci[2], c2[0], c2[1], c2[2], 100 * lib.mean([X[i]['ans'] == F[i]['ans'] for i in ids]), lib.mean([X[i]['pt'] for i in ids]), lib.mean([X[i]['ct'] for i in ids])))
