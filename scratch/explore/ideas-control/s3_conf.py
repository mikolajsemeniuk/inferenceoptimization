"""Kill-test C3 + C4.
Part 1 (C3): is the probe trajectory a better confidence for the served answer than the free signals?
  Target: the answer served by (a) full thinking, (b) the two-agree early exit is correct. Scores cross-fitted by problem
  (5 folds, logistic regression). Metrics: AUC [cluster bootstrap], accuracy at 80% / 50% coverage.
Part 2 (C4): cache admission by thought stability. Every class (same question, 3-4 phrasings) is a small request stream; all
  orderings are simulated. The first request is a miss served by two-agree. Policies differ in when a later request may be
  served from the entry at zero cost:
    no cache        never
    classic         always (first answer is trusted)
    vote2           after two requests gave the same answer (vote cache)
    traj(q)         when the trajectory score of the request that produced the entry is in the top q of all requests (cross-fitted)
    traj-rule       untuned rule: the entry's request exited at the first possible point (500) with no flip and probe confidence >= .99
    tiered(q)       traj(q), and an untrusted entry is still used as stopping evidence (first probe equals entry -> serve, entry becomes trusted)
  Accuracy is against gold over ALL requests of the stream (first included); cost in GPU-seconds by the cost law."""
import os, sys, math, random, collections, itertools; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib
from lib import mean, CUTS
from s1_stop import rule
from s2_cache import served, eq

def feats(R, upto):
    tr = [(d, p) for d, p in lib.traj(R) if d <= upto]
    if not tr: tr = lib.traj(R)[:1]
    ans = [p['answer'] for d, p in tr]; last = ans[-1]
    flips = sum(1 for a, b in zip(ans, ans[1:]) if a != b)
    conv = tr[-1][0]
    for d, p in reversed(tr):
        if p['answer'] == last: conv = d
        else: break
    cf = [p['conf'] if p['conf'] is not None else 0.5 for d, p in tr]
    lg = lambda c: math.log(max(1e-6, 1 - min(c, 1 - 1e-6)))   # log(1-p): lower = more confident
    cs = [c for pos, c in R['commits'] if pos <= upto]
    return dict(depth=math.log(upto), nprobe=len(tr), flips=flips, distinct=len(set(ans)), convfrac=conv / upto, share_last=ans.count(last) / len(ans),
                lastconf=lg(cf[-1]), minconf=max(lg(c) for c in cf), firstconf=lg(cf[0]), first_eq_last=float(ans[0] == last),
                lastL=math.log(1 + tr[-1][1]['L']), bare_last=float(tr[-1][1]['L'] <= 16),
                ncommit=math.log(1 + len(cs)), ncand=len(set(cs)), commit_eq=float(bool(cs) and eq(cs[-1], last)))
PA = ['depth', 'nprobe', 'flips', 'distinct', 'convfrac', 'share_last', 'first_eq_last']
GROUPS = [('length only (depth; longer = less sure)', ['depth']),
          ('free text signals (depth + commits)', ['depth', 'ncommit', 'ncand', 'commit_eq']),
          ('last probe confidence only', ['lastconf']),
          ('probe answers (flips, stability)', PA),
          ('probe answers + logprobs', PA + ['lastconf', 'minconf', 'firstconf', 'lastL', 'bare_last']),
          ('everything free (probes + logprobs + commits)', None),
          ('paid: second thinking seed agrees (alone)', ['s2']),
          ('paid: no-think answer agrees (alone)', ['nt']),
          ('paid: everything free + no-think agrees', 'nt')]
def logit_cv(X, y, P, folds=5, seed=0, l2=1.0):
    ps = sorted(set(P)); random.Random(seed).shuffle(ps); fold = {p: i % folds for i, p in enumerate(ps)}
    out = [0.0] * len(y); d = len(X[0])
    for k in range(folds):
        tr = [i for i in range(len(y)) if fold[P[i]] != k]; te = [i for i in range(len(y)) if fold[P[i]] == k]
        mu = [mean(X[i][j] for i in tr) for j in range(d)]; sd = [max(1e-6, math.sqrt(mean((X[i][j] - mu[j]) ** 2 for i in tr))) for j in range(d)]
        Z = lambda i: [(X[i][j] - mu[j]) / sd[j] for j in range(d)]
        Ztr = [Z(i) for i in tr]; w = [0.0] * d; b = 0.0; n = len(tr)
        for it in range(300):
            gw = [l2 * wj / n for wj in w]; gb = 0.0
            for z, i in zip(Ztr, tr):
                p = 1 / (1 + math.exp(-max(-30, min(30, b + sum(wj * zj for wj, zj in zip(w, z)))))); e = p - y[i]
                gb += e / n
                for j in range(d): gw[j] += e * z[j] / n
            w = [wj - 0.5 * g for wj, g in zip(w, gw)]; b -= 0.5 * gb
        for i in te: out[i] = b + sum(wj * zj for wj, zj in zip(w, Z(i)))
    return out
def report(name, s, y, P):
    a = lib.boot_stat(P, list(zip(s, y)), lambda S: lib.auc([x for x, t in S if t], [x for x, t in S if not t]), n=500)
    o = sorted(zip(s, y), key=lambda t: -t[0]); c80 = mean(t for _, t in o[:int(.8 * len(o))]); c50 = mean(t for _, t in o[:int(.5 * len(o))])
    print('    %-46s AUC %.3f [%.3f, %.3f]   acc at 80%% coverage %5.1f   at 50%% %5.1f' % (name, a[0], a[1], a[2], 100 * c80, 100 * c50))

def stream(order, pol, score, thr):
    """one class, requests in `order`. Returns list of (score, gpu) per request."""
    out = []; entry = None; trusted = False; votes = collections.Counter()
    for v in order:
        if entry is not None and trusted and pol != 'none':
            out.append((entry[1], 0.0)); continue
        if pol.startswith('tiered') and entry is not None:
            tr = lib.traj(v); a = lib.Acct(v)
            if tr[0][0] in CUTS and eq(tr[0][1]['answer'], entry[0]):
                a.probe(tr[0][0], tr[0][1]['L']); out.append((tr[0][1]['score'], a.gpu)); trusted = True; entry = (tr[0][1]['answer'], tr[0][1]['score']); continue
        s, a, _ = rule(v); ans, sc, e = served(v); out.append((s, a.gpu))
        if pol == 'none': continue
        if pol == 'classic': entry = (ans, sc); trusted = True
        elif pol == 'vote2':
            if ans is not None:
                votes[ans] += 1
                if votes[ans] >= 2: entry = (ans, sc); trusted = True
                elif entry is None: entry = (ans, sc)
        else:
            ok = score[v['variant']] >= thr
            if ok or entry is None: entry = (ans, sc)
            trusted = ok
    return out

if __name__ == '__main__':
    for task in lib.TASKS:
        runs, var = lib.load(task); RS = [r for r in runs.values() if r['nt0']]; P = [r['problem'] for r in RS]
        keep = {}
        for target in ['full thinking', 'two-agree early exit']:
            F = []; y = []
            for r in RS:
                if target == 'full thinking':
                    f = feats(r, r['T']); y.append(r['run_score'] if r['fin'] != 'length' else 0); a = r['run_answer'] if r['fin'] != 'length' else None
                else:
                    a, s, e = served(r); up = e if e < 9000 else r['T']; f = feats(r, up); y.append(s)
                f['nt'] = float(eq(r['nt0'][0]['answer'], a))
                s2 = r['seeds'].get(2); f['s2'] = float(bool(s2) and s2['fin'] != 'length' and eq(s2['answer'], a)); F.append(f)
            print('=====', task, '| served by:', target, '| n', len(y), 'accuracy %.1f' % (100 * mean(y)))
            allk = [k for k in F[0] if k not in ('nt', 's2')]
            for g, ks in GROUPS:
                if ks is None: ks = allk
                elif ks == 'nt': ks = allk + ['nt']
                X = [[f[k] for k in ks] for f in F]
                if ks == ['depth'] or ks == ['lastconf']: s = [-x[0] for x in X]
                elif len(ks) == 1: s = [x[0] for x in X]
                else: s = logit_cv(X, y, P)
                report(g, s, y, P)
                if g.startswith('everything free') and target.startswith('two'): keep = {r['variant']: v for r, v in zip(RS, s)}
        # ---- part 2: admission ----
        bycls = collections.defaultdict(list)
        for r in RS: bycls[r['cls']].append(r)
        sv = sorted(keep.values())
        def simple(r):
            a, s, e = served(r); tr = lib.traj(r)
            return 1.0 if (e == 500 and tr[1][1]['conf'] is not None and tr[1][1]['conf'] >= .99 and tr[0][1]['conf'] is not None and tr[0][1]['conf'] >= .99) else 0.0
        rule_score = {r['variant']: simple(r) for r in RS}
        pols = [('no cache', 'none', keep, 0), ('classic (admit all)', 'classic', keep, 0), ('vote2 (trust after 2 equal answers)', 'vote2', keep, 0),
                ('traj-rule (untuned)', 'traj', rule_score, 0.5), ('tiered + traj-rule (untuned)', 'tiered', rule_score, 0.5)]
        for q in [0.9, 0.75, 0.5, 0.25]:
            thr = sv[int((1 - q) * (len(sv) - 1))]
            pols.append(('traj(top %.0f%% admitted)' % (100 * q), 'traj', keep, thr)); pols.append(('tiered(top %.0f%%)' % (100 * q), 'tiered', keep, thr))
        pols.append(('tiered(nothing trusted at once = verify+vote)', 'tiered', keep, 1e9))
        print('  --- cache admission, streams of %d-%d phrasings per class, all orderings; accuracy vs gold over all requests ---' % (min(map(len, bycls.values())), max(map(len, bycls.values()))))
        print('  %-48s acc [95%% CI]           GPU-s/request   served from cache   wrong among cache-served' % 'policy')
        base_rows = None
        for name, pol, sc, thr in pols:
            rows = []; Pp = []
            for cls, rs in bycls.items():
                for order in itertools.permutations(rs):
                    o = stream(order, pol, sc, thr)
                    for s, g in o: rows.append((s, g)); Pp.append(rs[0]['problem'])
            m, lo, hi = lib.boot(Pp, [s for s, g in rows], n=400)
            hit = [(s, g) for s, g in rows if g == 0.0]
            if base_rows is None: base_rows = rows
            dm, dlo, dhi = lib.boot(Pp, [a[0] - b[0] for a, b in zip(rows, base_rows)], n=400)
            print('  %-48s %5.1f [%5.1f, %5.1f]   %5.2f           %5.1f%%             %5.1f%%      d acc vs no cache %+5.1f [%+5.1f, %+5.1f]' % (
                name, 100 * m, 100 * lo, 100 * hi, mean(g for s, g in rows), 100 * len(hit) / len(rows), 100 * mean(1 - s for s, g in hit) if hit else float('nan'), 100 * dm, 100 * dlo, 100 * dhi))
