"""Track 4: selective prediction. Served answer = one thinking run (greedy no-think answer if it was truncated).
Which free/cost signals flag the answers that are probably wrong? AUC and risk-coverage.
Units are (variant, thinking seed); fitted combinations are cross-fitted across halves of the PROBLEMS.
python3 -I scratch/explore/signals/selective.py
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *

HERE = os.path.dirname(os.path.abspath(__file__))


def L(r):
    return r['completion_tokens']


def fin(r):
    return r['finish_reason'] == 'stop' and bool(r['answer'])


for task in TASKS:
    D = Data(task, keep_text=False)
    V = D.variants
    F = json.load(open(os.path.join(HERE, f'feats_{task}.json')))
    halves = D.split()
    print('=' * 115); print(task)
    units = []   # dicts
    # label-free history from the other number-instance (gsmsym)
    safe = {}
    if task == 'gsmsym':
        for p in D.problems:
            cls = sorted({V[i]['class'] for i in D.by_problem[p]})
            for c in cls:
                o = [x for x in cls if x != c][0]
                ids = D.by_class[o]
                safe[c] = mean(int(D.nt0[i]['answer'] == mode_answer([t['answer'] for t in D.think[i]])) for i in ids) + \
                          mean(int(len({r['answer'] for r in D.nt[i]} | {D.nt0[i]['answer']}) == 1) for i in ids)
    for i in D.ids:
        g = D.nt0[i]; nts = [r['answer'] for r in D.nt[i]] + [g['answer']]
        for k, t in enumerate(D.think[i]):
            f = F[f"{i}|{t['seed']}"]
            ans = t['answer'] if fin(t) else g['answer']
            y = is_correct(ans, V[i])
            other = D.think[i][(k + 1) % 5]
            rt = max(1, f['rt'])
            u = {
                'id': i, 'problem': V[i]['problem'], 'fold': 0 if V[i]['problem'] in halves[0] else 1, 'y': y, 'tokens': L(t),
                'short thinking (-tokens)': -L(t),
                'thinking finished (not truncated)': int(fin(t)),
                'agrees with greedy no-think': int(ans == g['answer']),
                'no-think answers that match (0-4)': sum(a == ans for a in nts),
                'no-think samples that match (0-3)': sum(a == ans for a in nts[:3]),
                '4 no-think answers unanimous': int(len(set(nts)) == 1),
                'few distinct no-think answers': -len(set(nts)),
                'short no-think probe (-tokens)': -L(g),
                'second thinking seed agrees (2x cost)': int(fin(other) and other['answer'] == ans),
                'few hedges per 1k tokens': -1000 * len(f['hedge']) / rt,
                'few "wait" per 1k tokens': -1000 * len(f['wait']) / rt,
                'few "maybe" per 1k tokens': -1000 * len(f['maybe']) / rt,
                'few question marks per 1k tokens': -1000 * len(f['q']) / rt,
                'few "wait" (count)': -len(f['wait']),
            }
            if task == 'mmlupro':
                u['few distinct committed letters in trace'] = -len({l for _, l in f['commit']})
                u['first commit = final answer'] = int(bool(f['commit']) and f['commit'][0][1] == ans)
                dup = D.nt0_all[i]
                u['two greedy runs agree'] = int(len(dup) == 2 and dup[0]['answer'] == dup[1]['answer'])
            else:
                u['few distinct "= x" results in trace'] = -f.get('n_results', 0)
                u['template judged safe on the other number-instance'] = safe[V[i]['class']]
            units.append(u)
    names = [k for k in units[0] if k not in ('id', 'problem', 'fold', 'y', 'tokens')]

    def crossfit(feats):
        out = [0.0] * len(units)
        for f in (0, 1):
            tr = [k for k, u in enumerate(units) if u['fold'] != f]; te = [k for k, u in enumerate(units) if u['fold'] == f]
            Xtr, mu, sg = standardize([[units[k][n] for n in feats] for k in tr])
            w, b = logreg_fit(Xtr, [units[k]['y'] for k in tr], iters=200)
            Xte, _, _ = standardize([[units[k][n] for n in feats] for k in te], mu, sg)
            for k, z in zip(te, logreg_pred(w, b, Xte)):
                out[k] = z
        return out
    combos = collections.OrderedDict()
    combos['* logistic: tokens + no-think matches'] = ['short thinking (-tokens)', 'no-think answers that match (0-4)']
    combos['* logistic: tokens + matches + trace words'] = ['short thinking (-tokens)', 'no-think answers that match (0-4)', 'few hedges per 1k tokens',
                                                            'few "wait" per 1k tokens', 'few question marks per 1k tokens'] + (
        ['few distinct committed letters in trace', 'first commit = final answer'] if task == 'mmlupro' else ['few distinct "= x" results in trace'])
    combos['* logistic: single run only (tokens + trace words, no probes)'] = ['short thinking (-tokens)', 'few hedges per 1k tokens', 'few "wait" per 1k tokens',
                                                                              'few question marks per 1k tokens'] + (
        ['few distinct committed letters in trace', 'first commit = final answer'] if task == 'mmlupro' else ['few distinct "= x" results in trace'])
    if task == 'gsmsym':
        combos['* logistic: tokens + matches + template history'] = ['short thinking (-tokens)', 'no-think answers that match (0-4)', 'template judged safe on the other number-instance']
    scores = {n: [u[n] for u in units] for n in names}
    for n, fs in combos.items():
        scores[n] = crossfit(fs)

    y = [u['y'] for u in units]
    base = mean(y)
    print('units (variant x thinking seed): %d; accuracy of the served answer: %.1f%%' % (len(units), 100 * base))
    byp = collections.defaultdict(list)
    for k, u in enumerate(units):
        byp[u['problem']].append(k)

    def sel_acc(s, cov, idx=None):
        idx = idx if idx is not None else range(len(units))
        # random tie-breaking keeps coverage exact
        rng = random.Random(0)
        order = sorted(idx, key=lambda k: (-s[k], rng.random()))
        m = max(1, int(round(cov * len(order))))
        return mean(y[k] for k in order[:m])

    rows = []
    for n, s in scores.items():
        a = auc(s, y)
        st = lambda ps, s=s: auc([s[k] for p in ps for k in byp[p]], [y[k] for p in ps for k in byp[p]])
        ci = boot_ci(D.problems, st, n=200)
        aurc = mean(1 - sel_acc(s, c / 20) for c in range(1, 21))
        rows.append((a, [n, f"{a:.3f} {fmt_ci(ci, d=2)}"] + [f"{100*sel_acc(s, c):.1f}" for c in (0.5, 0.7, 0.8, 0.9)] + [f"{100*aurc:.1f}"]))
    rows.sort(key=lambda r: -r[0])
    print('\nSignal -> served answer is correct. Selective accuracy = accuracy on the most confident X%% of answers (base %.1f%%)' % (100 * base))
    table([r[1] for r in rows], ['signal (higher = more confident)', 'AUC [95% CI]', 'acc@50%', 'acc@70%', 'acc@80%', 'acc@90%', 'area under risk-coverage (lower=better)'])

    # ---------- the single most useful discrete signal: how many cheap answers match the thinking answer ----------
    print('\nServed answer by number of the 4 no-think answers that match it')
    rows = []
    for m in range(5):
        ks = [k for k, u in enumerate(units) if u['no-think answers that match (0-4)'] == m]
        if ks:
            rows.append([m, len(ks), f"{100*len(ks)/len(units):.1f}", f"{100*mean(y[k] for k in ks):.1f}", f"{mean(units[k]['tokens'] for k in ks):.0f}"])
    table(rows, ['matches', 'n units', 'share %', 'accuracy', 'mean think tokens'])

    # 2-D: tokens tercile x matches>=3
    print('\nAccuracy by thinking-length tercile and cross-mode support (>=3 of 4 no-think answers match)')
    ts = sorted(u['tokens'] for u in units); q1, q2 = ts[len(ts) // 3], ts[2 * len(ts) // 3]
    rows = []
    for name, lo, hi in (('short', 0, q1), ('medium', q1, q2), ('long', q2, 10 ** 9)):
        r = [f'{name} ({lo}-{hi if hi < 10**8 else "cap"})']
        for sup in (True, False):
            ks = [k for k, u in enumerate(units) if lo <= u['tokens'] < hi and (u['no-think answers that match (0-4)'] >= 3) == sup]
            r += [len(ks), f"{100*mean(y[k] for k in ks):.1f}" if ks else '-']
        rows.append(r)
    table(rows, ['thinking length', 'n supported', 'acc supported', 'n unsupported', 'acc unsupported'])

    # ---------- escalation: where should extra compute go? ----------
    # unsupported answers (<=1 match): replace by majority of 3 other thinking seeds -> accuracy and tokens
    print('\nEscalation replay: if fewer than m of the 4 no-think answers match the thinking answer, add 2 more thinking seeds and take the majority of 3')
    rows = []
    for m in (0, 1, 2, 3, 5):
        acc = []; tok = []
        for i in D.ids:
            g = D.nt0[i]; nts = [r['answer'] for r in D.nt[i]] + [g['answer']]
            for k, t in enumerate(D.think[i]):
                ans = t['answer'] if fin(t) else g['answer']
                cost = L(t) + sum(L(r) for r in D.nt[i]) + L(g)
                if sum(a == ans for a in nts) < m:
                    o1, o2 = D.think[i][(k + 1) % 5], D.think[i][(k + 2) % 5]
                    votes = [x['answer'] for x in (t, o1, o2) if fin(x)]
                    c = collections.Counter(votes)
                    a2 = (ans if (not votes or (fin(t) and c[t['answer']] == max(c.values()))) else max(c, key=c.get))
                    acc.append(is_correct(a2, V[i])); tok.append(cost + L(o1) + L(o2))
                else:
                    acc.append(is_correct(ans, V[i])); tok.append(cost)
        rows.append([f'm = {m}' + (' (never escalate)' if m == 0 else ' (always escalate)' if m == 5 else ''), f"{100*mean(acc):.1f}", f"{mean(tok):.0f}"])
    table(rows, ['rule', 'acc', 'total tokens incl. 4 no-think probes'])
