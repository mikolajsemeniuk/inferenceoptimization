"""Phrasings instead of seeds for cheap (no-think) votes and races; category interaction of the agreement signal.
python3 -I scratch/explore/signals/phrasing_votes.py
"""
import sys, os, itertools
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *

HERE = os.path.dirname(os.path.abspath(__file__))
L = lambda r: r['completion_tokens']
fin = lambda r: r['finish_reason'] == 'stop' and bool(r['answer'])

for task in TASKS:
    D = Data(task, keep_text=False); V = D.variants
    print('=' * 110); print(task)
    rng = random.Random(0)
    res = collections.defaultdict(dict)
    for c, ids in D.by_class.items():
        v = V[ids[0]]
        acc = collections.defaultdict(list)
        for trio in itertools.combinations(ids, 3):
            for _ in range(60):
                # phrasing set: one no-think sample from each of 3 phrasings
                ps = [D.nt[i][rng.randrange(3)] for i in trio]
                t = D.think[trio[0]][rng.randrange(5)]
                ans = [r['answer'] for r in ps if fin(r)]
                acc['P: coverage of 3 phrasings x 1 no-think'].append((int(any(a in v['answers'] for a in ans)), sum(L(r) for r in ps)))
                acc['P: majority of 3 phrasings x 1 no-think'].append((is_correct(mode_answer(ans), v), sum(L(r) for r in ps)))
                acc['P: first finisher of 3 phrasings x 1 no-think'].append((min(ps, key=L)['score'] if fin(min(ps, key=L)) else 0, 3 * min(L(r) for r in ps)))
                un = len(set(ans)) == 1 and len(ans) == 3
                acc['P: 3 phrasings unanimous -> serve, else think'].append(((is_correct(ans[0], v), sum(L(r) for r in ps)) if un else
                                                                            ((t['score'] if fin(t) else is_correct(mode_answer(ans), v)), sum(L(r) for r in ps) + L(t))))
                two = ps[:2]; a2 = [r['answer'] for r in two if fin(r)]
                un2 = len(set(a2)) == 1 and len(a2) == 2
                acc['P: 2 phrasings agree -> serve, else think'].append(((is_correct(a2[0], v), sum(L(r) for r in two)) if un2 else
                                                                        ((t['score'] if fin(t) else min(two, key=L)['score']), sum(L(r) for r in two) + L(t))))
                acc['P: 2 phrasings disagree rate'].append((int(not un2), 0))
                # seed set: 3 no-think samples of ONE phrasing
                i = trio[0]; ss = D.nt[i]; sa = [r['answer'] for r in ss if fin(r)]
                acc['S: coverage of 3 samples, same phrasing'].append((int(any(a in v['answers'] for a in sa)), sum(L(r) for r in ss)))
                acc['S: majority of 3 samples, same phrasing'].append((is_correct(mode_answer(sa), v), sum(L(r) for r in ss)))
                acc['S: first finisher of 3 samples'].append((min(ss, key=L)['score'] if fin(min(ss, key=L)) else 0, 3 * min(L(r) for r in ss)))
                un = len(set(sa)) == 1 and len(sa) == 3
                acc['S: 3 samples unanimous -> serve, else think'].append(((is_correct(sa[0], v), sum(L(r) for r in ss)) if un else
                                                                          ((t['score'] if fin(t) else is_correct(mode_answer(sa), v)), sum(L(r) for r in ss) + L(t))))
                tw = rng.sample(ss, 2); b2 = [r['answer'] for r in tw if fin(r)]
                u2 = len(set(b2)) == 1 and len(b2) == 2
                acc['S: 2 samples agree -> serve, else think'].append(((is_correct(b2[0], v), sum(L(r) for r in tw)) if u2 else
                                                                      ((t['score'] if fin(t) else min(tw, key=L)['score']), sum(L(r) for r in tw) + L(t))))
                acc['S: 2 samples disagree rate'].append((int(not u2), 0))
        for k, xs in acc.items():
            res[k][c] = (mean(x[0] for x in xs), mean(x[1] for x in xs))
    prob = {c: V[ids[0]]['problem'] for c, ids in D.by_class.items()}
    cbp = collections.defaultdict(list)
    for c, p in prob.items():
        cbp[p].append(c)
    rows = []
    for k in sorted(res, key=lambda k: (k[3:], k[0])):
        st = lambda ps, k=k: mean(res[k][c][0] for p in ps for c in cbp[p])
        rows.append([k, f"{100*st(D.problems):.1f} {fmt_ci(boot_ci(D.problems, st, n=300), pct=True)}", f"{mean(res[k][c][1] for c in res[k]):.0f}"])
    print('P = votes come from 3 phrasings of the question (paraphrase cost NOT charged), S = from samples of one phrasing. n classes = %d' % len(D.by_class))
    table(rows, ['policy', 'acc / rate [95% CI]', 'tokens'])
    for a, b in (('P: majority of 3 phrasings x 1 no-think', 'S: majority of 3 samples, same phrasing'), ('P: coverage of 3 phrasings x 1 no-think', 'S: coverage of 3 samples, same phrasing'),
                 ('P: 3 phrasings unanimous -> serve, else think', 'S: 3 samples unanimous -> serve, else think'), ('P: 2 phrasings agree -> serve, else think', 'S: 2 samples agree -> serve, else think')):
        st = lambda ps: mean(res[a][c][0] - res[b][c][0] for p in ps for c in cbp[p])
        print('   %s  minus  %s: %+.1f pts CI %s' % (a, b, 100 * st(D.problems), fmt_ci(boot_ci(D.problems, st, n=1000), pct=True)))

    if task == 'mmlupro':
        cats = {}
        for l in open(os.path.join(HERE, 'mmlupro_cats.jsonl')):
            c = json.loads(l); cats[c['id']] = c['category']
        comp = {'math', 'physics', 'chemistry', 'engineering', 'business', 'computer science', 'economics'}
        print('\nInteraction: does "the 4 no-think answers disagree" flag a wrong greedy answer equally in computational and knowledge categories?')
        for name, pred in (('computational (math, physics, chemistry, engineering, business, cs, economics)', lambda i: cats[V[i]['problem']] in comp),
                           ('knowledge (law, history, philosophy, psychology, biology, health, other)', lambda i: cats[V[i]['problem']] not in comp)):
            ids = [i for i in D.ids if pred(i)]
            ps = sorted({V[i]['problem'] for i in ids})
            sig = {i: len({r['answer'] for r in D.nt[i]} | {D.nt0[i]['answer']}) for i in ids}
            def st(s, target):
                xs = [i for p in s for i in D.by_problem[p]]
                return auc([sig[i] for i in xs], [target(i) for i in xs])
            t1 = lambda i: int(D.nt0[i]['score'] == 0)
            t2 = lambda i: int(mean(t['score'] if fin(t) else 0 for t in D.think[i]) - mean(r['score'] for r in D.nt[i]) >= 0.4)
            una = [i for i in ids if sig[i] == 1]
            print('   %s: n problems %d' % (name, len(ps)))
            print('      AUC distinct answers -> greedy wrong %.2f CI %s; -> thinking helps %.2f CI %s' % (
                st(ps, t1), fmt_ci(boot_ci(ps, lambda s: st(s, t1), n=400), d=2), st(ps, t2), fmt_ci(boot_ci(ps, lambda s: st(s, t2), n=400), d=2)))
            print('      unanimous in %.0f%% of variants; accuracy when unanimous %.1f%%; think acc overall %.1f%%, no-think %.1f%%, truncated %.1f%%' % (
                100 * len(una) / len(ids), 100 * mean(D.nt0[i]['score'] for i in una), 100 * mean(mean(t['score'] if fin(t) else 0 for t in D.think[i]) for i in ids),
                100 * mean(mean(r['score'] for r in D.nt[i]) for i in ids), 100 * mean(mean(t['trunc'] for t in D.think[i]) for i in ids)))
