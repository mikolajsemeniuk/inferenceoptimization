"""Kill-tests C7 and C10.
C7 checkpoint triage: runs still alive at depth t that the two-agree rule has not released (their probes do not agree yet).
   Options, each priced by the cost law (k=12) from the checkpoint on: answer now (forced answer at t), continue (to the end; a run cut at
   8192 gets the forced answer there), restart (thinking seed 2 of the same text from depth 0, as recorded), no-think (greedy).
C10 cross-request convergence: two requests for the same question in flight (other phrasing); both stop at the first checkpoint where
   their forced answers agree; otherwise each follows two-agree. Compared with two-agree alone."""
import os, sys, collections; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib
from lib import mean, CUTS, seg
from s1_stop import rule

for task in lib.TASKS:
    runs, var = lib.load(task); RS = [r for r in runs.values() if r['nt0']]
    print('=====', task)
    print('  C7: runs alive and not released by two-agree at t')
    for t in [1000, 2000, 4000]:
        X = []
        for r in RS:
            if t not in r['probes'] or r['T'] <= t: continue
            s, a, e = rule(r)
            if e is not None and e <= t: continue
            X.append(r)
        if not X: continue
        P = [r['problem'] for r in X]
        def cont(r):
            if r['fin'] == 'length': return r['full']['score'], seg(r['pt'] + t, r['T'] - t) + seg(r['pt'] + r['T'], r['full']['L'])
            return r['run_score'], seg(r['pt'] + t, r['T'] - t) + seg(r['pt'] + r['T'], r['ans_tokens'])
        def restart(r):
            s2 = r['seeds'].get(2)
            return (s2['score'] if s2['fin'] != 'length' else 0), seg(r['pt'], s2['ct'])
        opts = [('answer now', lambda r: (r['probes'][t]['score'], 0.0)), ('continue', cont), ('restart (seed 2)', restart),
                ('no-think', lambda r: (r['nt0'][0]['score'], seg(r['pt'], r['nt0'][0]['ct'])))]
        line = '    t=%4d n=%3d (%2d problems): ' % (t, len(X), len(set(P)))
        base = [r['probes'][t]['score'] for r in X]
        for name, f in opts:
            o = [f(r) for r in X]; m, lo, hi = lib.boot(P, [s - b for (s, _), b in zip(o, base)])
            line += '%s %.1f%% (+%.1f GPU-s, d vs now %+.1f [%+.1f, %+.1f]) | ' % (name, 100 * mean(s for s, _ in o), mean(g for _, g in o), 100 * m, 100 * lo, 100 * hi)
        print(line)
    # C10
    byc = collections.defaultdict(list)
    for r in RS: byc[r['cls']].append(r)
    rows = []; P = []
    for cls, rs in byc.items():
        for u in rs:
            for v in rs:
                if u is v: continue
                a = lib.Acct(v); done = None; prev = None
                tu = dict(lib.traj(u)[:-1])
                for d, p in lib.traj(v)[:-1]:
                    a.probe(d, p['L'])
                    if d in tu and p['answer'] and p['answer'] == tu[d]['answer']: done = p['score']; break
                    if prev is not None and p['answer'] and p['answer'] == prev: done = p['score']; break
                    prev = p['answer']
                if done is None: done = a.finish()
                b, ab, _ = rule(v); rows.append((done, a.gpu, b, ab.gpu, a.tok)); P.append(v['problem'])
    m, lo, hi = lib.boot(P, [x[0] - x[2] for x in rows])
    rt = lib.boot_stat(P, rows, lambda S: sum(x[1] for x in S) / sum(x[3] for x in S), n=500)
    print('  C10 co-flight pairs n=%d: acc %.1f vs two-agree %.1f (d %+.1f [%+.1f, %+.1f]); tokens %.0f; GPU-s ratio %.2f [%.2f, %.2f]' % (
        len(rows), 100 * mean(x[0] for x in rows), 100 * mean(x[2] for x in rows), 100 * m, 100 * lo, 100 * hi, mean(x[4] for x in rows), rt[0], rt[1], rt[2]))
