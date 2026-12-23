"""Track 5: accuracy vs total tokens for every policy that can be replayed from recorded runs, the Pareto frontier,
and oracle analysis (which single piece of information is worth most).
Each policy returns per variant (accuracy, total tokens, wall tokens), exact over recorded seeds/samples.
python3 -I scratch/explore/signals/pareto.py
"""
import sys, os, itertools
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *

HERE = os.path.dirname(os.path.abspath(__file__))


def L(r):
    return r['completion_tokens']


def fin(r):
    return r['finish_reason'] == 'stop' and bool(r['answer'])


def avg3(ts):
    ts = list(ts)
    return tuple(mean(t[j] for t in ts) for j in range(3))


def margin_of(r):
    lp = r.get('logprobs') or []
    ans = r['answer']
    if not lp or not ans:
        return 0.0
    for k in range(len(lp) - 1, -1, -1):
        tok = lp[k]['token']
        if tok.strip(' *()') == ans or (':' in tok and k + 1 < len(lp)):
            j = k if tok.strip(' *()') == ans else next((m for m in range(k + 1, len(lp)) if re.search(r'\d', lp[m]['token'])), None)
            if j is None:
                return 0.0
            tops = sorted([t['logprob'] for t in lp[j].get('top_logprobs', [])], reverse=True)
            return tops[0] - tops[1] if len(tops) > 1 else 20.0
    return 0.0


for task in TASKS:
    D = Data(task, keep_text=False)
    V = D.variants
    tune, test = D.split()
    ids_tune = [i for i in D.ids if V[i]['problem'] in tune]
    ids_test = [i for i in D.ids if V[i]['problem'] in test]
    print('=' * 120); print(task, 'n variants', len(D.ids), '(tune %d / test %d), problems %d' % (len(ids_tune), len(ids_test), len(D.problems)))
    pol = collections.OrderedDict()
    kind = {}

    def add(name, f, k='real'):
        pol[name] = {i: f(i) for i in D.ids}; kind[name] = k

    g = D.nt0
    def tscore(t, fb):          # think result with fallback answer score if truncated
        return t['score'] if fin(t) else fb

    add('no-think greedy', lambda i: (g[i]['score'], L(g[i]), L(g[i])))
    add('no-think 1 sample', lambda i: avg3((r['score'], L(r), L(r)) for r in D.nt[i]))
    add('no-think majority of 3 samples', lambda i: (is_correct(mode_answer([r['answer'] for r in D.nt[i]]), V[i]), sum(L(r) for r in D.nt[i]), max(L(r) for r in D.nt[i])))
    add('think', lambda i: avg3((tscore(t, 0), L(t), L(t)) for t in D.think[i]))
    add('think, no-think greedy if truncated', lambda i: avg3((tscore(t, g[i]['score']), L(t) + (0 if fin(t) else L(g[i])), L(t) + (0 if fin(t) else L(g[i]))) for t in D.think[i]))
    add('think majority of 3 seeds', lambda i: avg3((is_correct(mode_answer([D.think[i][j]['answer'] for j in s if fin(D.think[i][j])]), V[i]),
                                                    sum(L(D.think[i][j]) for j in s), max(L(D.think[i][j]) for j in s)) for s in itertools.combinations(range(5), 3)))
    add('think first-of-3 seeds (race)', lambda i: avg3((lambda rs: ((min([r for r in rs if fin(r)], key=L)['score'] if any(fin(r) for r in rs) else 0),
                                                                    3 * min(L(r) for r in rs), min(L(r) for r in rs)))([D.think[i][j] for j in s]) for s in itertools.combinations(range(5), 3)))

    def cascade(i, n_nt, cap=CAP, use_greedy=False):
        """n_nt no-think answers (samples, or greedy + samples) all agree -> serve; else think with cap, fallback to the no-think mode."""
        out = []
        for combo in itertools.combinations(D.nt[i], n_nt - (1 if use_greedy else 0)):
            ps = list(combo) + ([g[i]] if use_greedy else [])
            cost = sum(L(x) for x in ps); wall0 = max(L(x) for x in ps)
            answers = [x['answer'] for x in ps]
            fb = is_correct(mode_answer(answers), V[i])
            if len(set(answers)) == 1 and answers[0]:
                out.append((fb, cost, wall0)); continue
            for t in D.think[i]:
                if fin(t) and L(t) <= cap:
                    out.append((t['score'], cost + L(t), wall0 + L(t)))
                else:
                    out.append((fb, cost + min(L(t), cap), wall0 + min(L(t), cap)))
        return avg3(out)
    add('2 no-think samples agree, else think', lambda i: cascade(i, 2))
    add('3 no-think samples agree, else think', lambda i: cascade(i, 3))
    add('greedy + 1 sample agree, else think', lambda i: cascade(i, 2, use_greedy=True))
    add('greedy + 2 samples agree, else think', lambda i: cascade(i, 3, use_greedy=True))
    add('greedy + 3 samples agree, else think', lambda i: cascade(i, 4, use_greedy=True))
    for cap in (1000, 2000, 4000):
        add(f'greedy + 1 sample agree, else think capped at {cap}', lambda i, cap=cap: cascade(i, 2, cap=cap, use_greedy=True))

    def deadline(i, cap):
        """think with a hard cap; the greedy no-think answer (run alongside) is served if thinking does not finish in time."""
        return avg3(((t['score'] if fin(t) and L(t) <= cap else g[i]['score']), L(g[i]) + min(L(t), cap), max(L(g[i]), min(L(t), cap))) for t in D.think[i])
    for cap in (500, 1000, 1500, 2000, 3000, 4000, 6000, 8192):
        add(f'think capped at {cap} + greedy no-think fallback', lambda i, cap=cap: deadline(i, cap))

    def rel_deadline(i, c, floor=300):
        cap = max(floor, c * L(g[i]))
        return deadline(i, cap)
    for c in (2, 3, 4, 6, 8, 12):
        add(f'think capped at {c} x probe length + fallback', lambda i, c=c: rel_deadline(i, c))

    def skip_long(i, theta):
        """probe-length gate: if the greedy no-think answer is longer than theta tokens, do not think at all."""
        if L(g[i]) > theta:
            return (g[i]['score'], L(g[i]), L(g[i]))
        return avg3((tscore(t, g[i]['score']), L(g[i]) + L(t), L(g[i]) + L(t)) for t in D.think[i])
    for th in (400, 600, 800, 1200):
        add(f'think unless greedy probe > {th} tokens', lambda i, th=th: skip_long(i, th))

    mg = {i: margin_of(g[i]) for i in D.ids}
    def margin_gate(i, m):
        if mg[i] >= m:
            return (g[i]['score'], L(g[i]), L(g[i]))
        return avg3((tscore(t, g[i]['score']), L(g[i]) + L(t), L(g[i]) + L(t)) for t in D.think[i])
    for m in (1, 3, 6, 10):
        add(f'greedy answer-token margin >= {m} nats -> serve, else think', lambda i, m=m: margin_gate(i, m))

    def combo_gate(i, th):
        """greedy + 1 sample agree -> serve. Disagree: think, unless the probe is long (> th) -> serve the greedy answer."""
        out = []
        for s in D.nt[i]:
            cost = L(s) + L(g[i]); w0 = max(L(s), L(g[i]))
            if s['answer'] and s['answer'] == g[i]['answer']:
                out.append((g[i]['score'], cost, w0))
            elif L(g[i]) > th:
                out.append((g[i]['score'], cost, w0))
            else:
                for t in D.think[i]:
                    out.append((tscore(t, g[i]['score']), cost + L(t), w0 + L(t)))
        return avg3(out)
    for th in (600, 1000):
        add(f'greedy + 1 sample agree -> serve; disagree and probe <= {th} -> think', lambda i, th=th: combo_gate(i, th))

    # ---------------- oracles ----------------
    add('ORACLE router: knows if greedy no-think is right; else think', lambda i: (
        (1, L(g[i]), L(g[i])) if g[i]['score'] else avg3((tscore(t, 0), L(g[i]) + L(t), L(g[i]) + L(t)) for t in D.think[i])), 'oracle')
    add('ORACLE router without the probe cost (pre-request knowledge)', lambda i: (
        (1, L(g[i]), L(g[i])) if g[i]['score'] else avg3((tscore(t, 0), L(t), L(t)) for t in D.think[i])), 'oracle')
    add('ORACLE length: knows if thinking would exceed 8192 -> no-think instead', lambda i: avg3(
        ((t['score'], L(t), L(t)) if fin(t) else (g[i]['score'], L(g[i]), L(g[i]))) for t in D.think[i]), 'oracle')
    add('ORACLE best mode per question (higher expected accuracy, ties -> no-think)', lambda i: (
        (lambda pn, pt: (pn, mean(L(r) for r in D.nt[i]), mean(L(r) for r in D.nt[i])) if pn >= pt else
         (pt, mean(L(t) for t in D.think[i]), mean(L(t) for t in D.think[i])))(mean(r['score'] for r in D.nt[i]), mean(t['score'] for t in D.think[i]))), 'oracle')
    add('ORACLE verifier: 1 think + greedy, picks the right one if either is right', lambda i: avg3(
        (max(tscore(t, 0), g[i]['score']), L(t) + L(g[i]), L(t)) for t in D.think[i]), 'oracle')
    add('ORACLE verifier over 3 think seeds', lambda i: avg3(
        (max(tscore(D.think[i][j], 0) for j in s), sum(L(D.think[i][j]) for j in s), max(L(D.think[i][j]) for j in s)) for s in itertools.combinations(range(5), 3)), 'oracle')
    add('ORACLE verifier over 3 no-think samples + greedy', lambda i: (
        max([r['score'] for r in D.nt[i]] + [g[i]['score']]), sum(L(r) for r in D.nt[i]) + L(g[i]), max(L(r) for r in D.nt[i])), 'oracle')
    add('ORACLE ceiling: any of 5 think / 3 no-think / greedy right', lambda i: (
        max([tscore(t, 0) for t in D.think[i]] + [r['score'] for r in D.nt[i]] + [g[i]['score']]), 0, 0), 'oracle')

    def summarize(ids):
        return {n: (mean(p[i][0] for i in ids), mean(p[i][1] for i in ids), mean(p[i][2] for i in ids)) for n, p in pol.items()}
    A = summarize(D.ids); Atu = summarize(ids_tune); Ate = summarize(ids_test)
    real = [n for n in pol if kind[n] == 'real']
    def frontier(S):
        fr = set()
        for n in real:
            if not any((S[m][0] >= S[n][0] and S[m][1] <= S[n][1]) and (S[m][0] > S[n][0] or S[m][1] < S[n][1]) for m in real):
                fr.add(n)
        return fr
    fr_all = frontier(A)
    print('\nAll policies sorted by total tokens. F = on the Pareto frontier of replayable (non-oracle) policies, all variants.')
    rows = []
    for n in sorted(pol, key=lambda n: A[n][1]):
        rows.append([('F ' if n in fr_all else ('O ' if kind[n] == 'oracle' else '  ')) + n, f"{100*A[n][0]:.1f}", f"{A[n][1]:.0f}", f"{A[n][2]:.0f}",
                     f"{100*Atu[n][0]:.1f} / {Atu[n][1]:.0f}", f"{100*Ate[n][0]:.1f} / {Ate[n][1]:.0f}"])
    table(rows, ['policy', 'acc', 'total tok', 'wall tok', 'tune acc / tok', 'test acc / tok'])

    # ---- headroom: at each oracle's token level, the best replayable accuracy at <= those tokens ----
    print('\nHeadroom: oracle accuracy minus the best replayable policy that spends no more tokens (all variants)')
    rows = []
    for n in pol:
        if kind[n] != 'oracle' or A[n][1] == 0:
            continue
        best = max((A[m][0], m) for m in real if A[m][1] <= A[n][1] * 1.02) if any(A[m][1] <= A[n][1] * 1.02 for m in real) else (float('nan'), '-')
        rows.append([n, f"{100*A[n][0]:.1f}", f"{A[n][1]:.0f}", f"{100*best[0]:.1f}", best[1], f"{100*(A[n][0]-best[0]):+.1f}"])
    table(rows, ['oracle', 'acc', 'tokens', 'best real acc', 'best real policy at <= tokens', 'headroom pts'])

    # ---- error anatomy per variant ----
    cnt = collections.Counter()
    for i in D.ids:
        pt = mean(tscore(t, 0) for t in D.think[i]); pn = mean([r['score'] for r in D.nt[i]] + [g[i]['score']])
        key = ('think always right' if pt == 1 else 'think always wrong' if pt == 0 else 'think mixed') + ' / ' + \
              ('no-think always right' if pn == 1 else 'no-think always wrong' if pn == 0 else 'no-think mixed')
        cnt[key] += 1
    print('\nError anatomy per variant (5 think seeds; 3 no-think samples + greedy), n = %d' % len(D.ids))
    for k, c in sorted(cnt.items(), key=lambda kv: -kv[1]):
        print('   %-48s %4d  %5.1f%%' % (k, c, 100 * c / len(D.ids)))

    # ---- bootstrap CI for the headline comparisons ----
    def diff(a, b):
        def st(ps):
            ids = [i for p in ps for i in D.by_problem[p]]
            return mean(pol[a][i][0] - pol[b][i][0] for i in ids)
        return st
    def ratio(a, b):
        def st(ps):
            ids = [i for p in ps for i in D.by_problem[p]]
            return mean(pol[a][i][1] for i in ids) / mean(pol[b][i][1] for i in ids)
        return st
    print('\nHeadline comparisons vs "think" (bootstrap over %d problems)' % len(D.problems))
    for n in ['think, no-think greedy if truncated', 'greedy + 1 sample agree, else think', 'greedy + 2 samples agree, else think', 'greedy + 3 samples agree, else think',
              'think capped at 2000 + greedy no-think fallback', 'think capped at 4000 + greedy no-think fallback', 'think capped at 4 x probe length + fallback',
              'greedy + 1 sample agree, else think capped at 2000', 'ORACLE router: knows if greedy no-think is right; else think',
              'ORACLE verifier: 1 think + greedy, picks the right one if either is right', 'ORACLE verifier over 3 no-think samples + greedy']:
        print('   %-72s acc %+5.1f pts CI %-14s tokens x%.2f CI %s' % (n, 100 * diff(n, 'think')(D.problems), fmt_ci(boot_ci(D.problems, diff(n, 'think'), n=500), pct=True),
                                                                 ratio(n, 'think')(D.problems), fmt_ci(boot_ci(D.problems, ratio(n, 'think'), n=500), d=2)))
