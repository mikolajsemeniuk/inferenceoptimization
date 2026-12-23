"""Selective thinking from cheap agreement, with an output cap as a runaway guard. Exactly simulable on recorded runs:
a cap K on a recorded run = same output cut at K tokens (no answer if it needed more).
Policy: run the cheap members; if all give the same non-empty answer -> return it; else escalate.
Selected on half of the questions (lowest GPU-time among policies within 1 point of full thinking), reported on the other half."""
import sys, os, json, itertools; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib, sim
d = lib.load()
MEMB = {'gsm8k': ['b0', 'b128', 'Q4_K_M/nothink', 'Q3_K_M/nothink'], 'math500': ['b0', 'b128', 'Q4_K_M/nothink', 'Q3_K_M/nothink'], 'mmlupro': ['b0', 'b128', 'b512', 'Q4_K_M/nothink', 'Q3_K_M/nothink']}
def call(run, t, i, cap):
    r = d[run][t][i]
    if r['ct'] > cap or r['fin'] == 'length': return '', 0.0, min(r['ct'], cap), r['pt']
    return r['ans'], r['score'], r['ct'], r['pt']
def policy(t, i, S, K, esc, K3):
    outs = [call(s, t, i, K) for s in S]
    tok = sum(o[2] for o in outs); g = sum(sim.gpu_cost(o[3], o[2]) for o in outs)
    answers = [o[0] for o in outs]
    if answers[0] != '' and len(set(answers)) == 1: return outs[0][1], tok, g, 0
    if esc is None:   # no escalation: majority (first on ties) of non-empty
        ne = [o for o in outs if o[0] != '']
        if not ne: return 0.0, tok, g, 0
        best = max(ne, key=lambda o: sum(x[0] == o[0] for x in ne)); return best[1], tok, g, 0
    e = call(esc, t, i, K3); tok += e[2]; g += sim.gpu_cost(e[3], e[2])
    if e[0] != '': return e[1], tok, g, 1
    ne = [o for o in outs if o[0] != '']   # escalation ran away: fall back to the cheap answer
    return (ne[0][1] if ne else 0.0), tok, g, 1
for t in ['gsm8k', 'math500', 'mmlupro']:
    ids = sorted(d['think'][t]); A_, B_ = lib.split_half(ids); F = d['think'][t]
    fullg = {i: sim.gpu_cost(F[i]['pt'], F[i]['ct']) for i in ids}
    cands = []
    for n in [1, 2, 3]:
        for S in itertools.combinations(MEMB[t], n):
            for K in [1024, 2048, 4096]:
                for esc, K3 in [('think', 16384), ('think', 8192), ('think', 6144), ('b2048', 8192), (None, 0)]:
                    if n == 1 and esc is not None: continue
                    cands.append((S, K, esc, K3))
    cands += [(('think',), 8192, None, 0), (('think',), 16384, None, 0)]
    def ev(c, I):
        R = [policy(t, i, *c) for i in I]
        return lib.mean([r[0] for r in R]), lib.mean([r[1] for r in R]), lib.mean([r[2] for r in R]), lib.mean([r[3] for r in R]), R
    fa = lib.mean([F[i]['score'] for i in A_])
    ok = [c for c in cands if ev(c, A_)[0] >= fa - 0.01]
    best = min(ok, key=lambda c: ev(c, A_)[2])
    print('\n=====', t, '| %d candidate policies, %d within 1 point of full thinking on the selection half' % (len(cands), len(ok)))
    def show(nm, c):
        for hn, I in [('select', A_), ('HELD-OUT', B_), ('all', ids)]:
            a, tk, g, e, R = ev(c, I)
            ci = lib.boot_ci([r[0] - F[i]['score'] for r, i in zip(R, I)])
            print('  %-34s %-8s n=%3d acc %5.1f (full %5.1f; diff %+.3f [%+.3f,%+.3f]) | tok %5.0f (full %5.0f, x%.1f less) | GPU-s %5.1f (full %5.1f, x%.1f less) | escalated %4.1f%%' % (nm, hn, len(I), 100 * a,
                  100 * lib.mean([F[i]['score'] for i in I]), ci[0], ci[1], ci[2], tk, lib.mean([F[i]['ct'] for i in I]), lib.mean([F[i]['ct'] for i in I]) / tk, g, lib.mean([fullg[i] for i in I]), lib.mean([fullg[i] for i in I]) / g, 100 * e))
    print('  selected: members=%s cheap-cap=%d escalate=%s cap=%d' % (best[0], best[1], best[2], best[3]))
    show('selected policy', best)
    show('fixed: b0+b128 agree else think', (('b0', 'b128'), 2048, 'think', 16384))
    show('fixed: b0+Q4 agree else think', (('b0', 'Q4_K_M/nothink'), 2048, 'think', 16384))
    show('fixed: b0+Q4+Q3 agree else think', (('b0', 'Q4_K_M/nothink', 'Q3_K_M/nothink'), 2048, 'think', 16384))
    show('baseline: think cap 8192 + nothing', (('think',), 8192, None, 0))
    show('baseline: b128 alone, cap 4096', (('b128',), 4096, None, 0))
    show('vote of b0+Q4+Q3 (no escalation)', (('b0', 'Q4_K_M/nothink', 'Q3_K_M/nothink'), 2048, None, 0))
    # top-5 on the whole set for context (not held-out)
    allr = sorted(((ev(c, ids)[2], ev(c, ids)[0], c) for c in cands if ev(c, ids)[0] >= lib.mean([F[i]['score'] for i in ids]) - 0.01))[:4]
    for g, a, c in allr: print('     (all 200, not held-out) GPU-s %5.1f acc %5.1f  %s' % (g, 100 * a, c))
