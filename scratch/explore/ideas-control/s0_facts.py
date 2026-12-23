"""Facts before any idea: reproduce the baselines of changelog.md, probe anatomy (bare vs worked answers, confidence),
commit statements vs probes, and how much of the convergence depth is a property of the question (siblings)."""
import os, sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib, collections, math
from lib import mean, CUTS

def two_agree(R, zero=None):
    """baseline: stop when two consecutive probes give the same answer; else the run finishes by itself."""
    a = lib.Acct(R); prev = zero
    for d, p in lib.traj(R)[:-1]:
        a.probe(d, p['L'])
        if prev is not None and p['answer'] and p['answer'] == prev: return p['score'], a
        prev = p['answer']
    return a.finish(), a
def full(R):
    a = lib.Acct(R); return a.finish(), a
def conv_depth(R):
    """smallest recorded depth from which the forced answer equals the final forced answer and never changes again."""
    tr = lib.traj(R); fin = tr[-1][1]['answer']; d = tr[-1][0]
    for dd, p in reversed(tr):
        if p['answer'] == fin: d = dd
        else: break
    return d
def exit_depth(R):
    a = lib.Acct(R); prev = None
    for d, p in lib.traj(R)[:-1]:
        if prev is not None and p['answer'] and p['answer'] == prev: return d
        prev = p['answer']
    return R['T']

if __name__ == '__main__':
    for task in lib.TASKS:
        runs, var = lib.load(task); RS = list(runs.values()); P = [r['problem'] for r in RS]
        print('=====', task, 'runs', len(RS), 'problems', len(set(P)))
        for name, f in [('full thinking (cap 8192)', full), ('two consecutive probes agree', two_agree)]:
            o = [f(r) for r in RS]
            print('  %-30s acc %5.1f  tokens %6.0f  GPU-s %5.2f' % (name, 100 * mean(s for s, _ in o), mean(a.tok for _, a in o), mean(a.gpu for _, a in o)))
        nt = [(r['nt0'][0]['score'], r['nt0'][0]['ct'], lib.seg(r['pt'], r['nt0'][0]['ct'])) for r in RS if r['nt0']]
        print('  %-30s acc %5.1f  tokens %6.0f  GPU-s %5.2f' % ('greedy no-think', 100 * mean(x[0] for x in nt), mean(x[1] for x in nt), mean(x[2] for x in nt)))
        # probe anatomy
        print('  probe anatomy:  cut   n   acc  meanL  bare%  acc|bare  acc|worked  =final|bare  =final|worked   conf>=.99%  acc|hi  acc|lo  =final|hi =final|lo')
        for c in CUTS:
            X = [(r, r['probes'][c]) for r in RS if c in r['probes'] and c < r['T']]
            if not X: continue
            bare = [(r, p) for r, p in X if p['L'] <= 16]; wk = [(r, p) for r, p in X if p['L'] > 16]
            hi = [(r, p) for r, p in X if p['conf'] is not None and p['conf'] >= .99]; lo = [(r, p) for r, p in X if not (p['conf'] is not None and p['conf'] >= .99)]
            eq = lambda S: 100 * mean(p['answer'] == r['full']['answer'] for r, p in S)
            ac = lambda S: 100 * mean(p['score'] for r, p in S)
            print('                %5d %4d %5.1f %5.0f  %5.1f   %5.1f     %5.1f       %5.1f        %5.1f          %5.1f    %5.1f   %5.1f   %5.1f   %5.1f' % (
                c, len(X), ac(X), mean(p['L'] for _, p in X), 100 * len(bare) / len(X), ac(bare), ac(wk), eq(bare), eq(wk), 100 * len(hi) / len(X), ac(hi), ac(lo), eq(hi), eq(lo)))
        nconf = sum(1 for r in RS for c, p in r['probes'].items() if p['conf'] is None); print('  probes without a readable confidence:', nconf, 'of', sum(len(r['probes']) for r in RS))
        # commits vs probes
        print('  commit statements at the checkpoint (approx. token position):')
        print('     cut  alive  committed%  last commit == probe%  probe==final | commit&agree   | commit&differ  | no commit')
        for c in CUTS:
            X = [r for r in RS if c in r['probes'] and c < r['T']]
            if not X: continue
            def lastc(r):
                cs = [cand for pos, cand in r['commits'] if pos <= c]; return cs[-1] if cs else None
            com = [r for r in X if lastc(r) is not None]
            ag = [r for r in com if lib._ex.numeq(lastc(r), r['probes'][c]['answer']) or lastc(r) == r['probes'][c]['answer']]
            df = [r for r in com if r not in ag]; nc = [r for r in X if lastc(r) is None]
            eq = lambda S: '%5.1f (n=%3d, acc %5.1f)' % (100 * mean(r['probes'][c]['answer'] == r['full']['answer'] for r in S), len(S), 100 * mean(r['probes'][c]['score'] for r in S)) if S else '-'
            print('    %5d %5d   %5.1f       %5.1f        | %s | %s | %s' % (c, len(X), 100 * len(com) / len(X), 100 * len(ag) / max(len(com), 1), eq(ag), eq(df), eq(nc)))
        # convergence depth as a property of the question
        cd = {r['variant']: conv_depth(r) for r in RS}; ed = {r['variant']: exit_depth(r) for r in RS}
        byp = collections.defaultdict(list); bycls = collections.defaultdict(list)
        for r in RS: byp[r['problem']].append(r); bycls[r['cls']].append(r)
        def pairs(same_cls):
            out = []
            for p, rs in byp.items():
                for u in rs:
                    for v in rs:
                        if u is v: continue
                        if (u['cls'] == v['cls']) == same_cls: out.append((u, v))
            return out
        def spearman(xs, ys):
            def rk(v):
                o = sorted(range(len(v)), key=lambda i: v[i]); r = [0.0] * len(v); i = 0
                while i < len(o):
                    j = i
                    while j < len(o) and v[o[j]] == v[o[i]]: j += 1
                    for k in range(i, j): r[o[k]] = (i + j - 1) / 2
                    i = j
                return r
            a, b = rk(xs), rk(ys); ma, mb = mean(a), mean(b)
            return sum((x - ma) * (y - mb) for x, y in zip(a, b)) / math.sqrt(sum((x - ma) ** 2 for x in a) * sum((y - mb) ** 2 for y in b))
        for nm, same in [('paraphrase pairs (same numbers)', True), ('near-miss pairs (same template, other numbers)', False)]:
            pr = pairs(same)
            if not pr: continue
            print('  %s: n=%d ordered pairs' % (nm, len(pr)))
            print('     Spearman  log T: %.2f | convergence depth: %.2f | two-agree exit depth: %.2f | exit(u) vs conv(v): %.2f | T(u) vs conv(v): %.2f' % (
                spearman([u['T'] for u, v in pr], [v['T'] for u, v in pr]), spearman([cd[u['variant']] for u, v in pr], [cd[v['variant']] for u, v in pr]),
                spearman([ed[u['variant']] for u, v in pr], [ed[v['variant']] for u, v in pr]), spearman([ed[u['variant']] for u, v in pr], [cd[v['variant']] for u, v in pr]),
                spearman([u['T'] for u, v in pr], [cd[v['variant']] for u, v in pr])))
            print('     final answers equal: %.1f%% | P(conv(v) <= conv(u)) = %.1f%% | P(conv(v) <= 2*conv(u)) = %.1f%% | P(conv(v)<=250) = %.1f%%, given conv(u)<=250: %.1f%%, given conv(u)>250: %.1f%%' % (
                100 * mean(u['full']['answer'] == v['full']['answer'] for u, v in pr), 100 * mean(cd[v['variant']] <= cd[u['variant']] for u, v in pr),
                100 * mean(cd[v['variant']] <= 2 * cd[u['variant']] for u, v in pr), 100 * mean(cd[v['variant']] <= 250 for u, v in pr),
                100 * mean(cd[v['variant']] <= 250 for u, v in pr if cd[u['variant']] <= 250), 100 * mean(cd[v['variant']] <= 250 for u, v in pr if cd[u['variant']] > 250)))
