"""Coverage analysis: is the right answer inside a CHEAP candidate set (no-think samples) more often than a thinking
run finds it? What would a selector need? Which free features pick the right candidate?
python3 -I scratch/explore/signals/candidates.py
"""
import sys, os, itertools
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
    cats = {}
    if task == 'mmlupro':
        for l in open(os.path.join(HERE, 'mmlupro_cats.jsonl')):
            c = json.loads(l); cats[c['id']] = c
    print('=' * 115); print(task, 'n variants', len(D.ids), 'problems', len(D.problems))
    gold = lambda i: V[i]['answers']

    # ---------- 1. coverage vs cost ----------
    def cover(i, runs):
        return int(any(fin(r) and r['answer'] in gold(i) for r in runs))
    def ndist(runs):
        return len({r['answer'] for r in runs if fin(r)})
    rows = []
    specs = []
    for k in (1, 2, 3):
        specs.append((f'{k} no-think samples', lambda i, k=k: [list(c) for c in itertools.combinations(D.nt[i], k)]))
    specs.append(('greedy + 3 no-think samples', lambda i: [list(D.nt[i]) + [D.nt0[i]]]))
    for k in (1, 2, 3, 5):
        specs.append((f'{k} think seeds', lambda i, k=k: [list(c) for c in itertools.combinations(D.think[i], k)]))
    specs.append(('1 think + 2 no-think samples', lambda i: [[t] + list(c) for t in D.think[i] for c in itertools.combinations(D.nt[i], 2)]))
    specs.append(('1 think + greedy + 3 no-think', lambda i: [[t] + list(D.nt[i]) + [D.nt0[i]] for t in D.think[i]]))
    per = {}
    for name, gen in specs:
        per[name] = {}
        for i in D.ids:
            sets = gen(i)
            per[name][i] = (mean(cover(i, s) for s in sets), mean(sum(L(r) for r in s) for s in sets), mean(max(L(r) for r in s) for s in sets),
                            mean(ndist(s) for s in sets),
                            mean(is_correct(mode_answer([r['answer'] for r in s if fin(r)]), V[i]) for s in sets))
        A = [mean(per[name][i][j] for i in D.ids) for j in range(5)]
        def st(ps, name=name):
            ids = [i for p in ps for i in D.by_problem[p]]
            return mean(per[name][i][0] for i in ids)
        rows.append([name, f"{100*A[0]:.1f} {fmt_ci(boot_ci(D.problems, st, n=400), pct=True)}", f"{100*A[4]:.1f}", f"{A[3]:.2f}", f"{A[1]:.0f}", f"{A[2]:.0f}",
                     f"{100*A[0]/A[1]*1000:.1f}"])
    print('\n1. Candidate-set coverage = P(gold answer is among the answers produced). "vote" = accuracy of the plain majority of the same set.')
    table(rows, ['candidate set', 'coverage [95% CI]', 'vote acc', 'distinct answers', 'total tok', 'wall tok', 'coverage pts per 1k tok'])
    # paired difference: 4 no-think vs 1 think, and vs 3 think
    for a, b in (('greedy + 3 no-think samples', '1 think seeds'), ('greedy + 3 no-think samples', '3 think seeds'), ('3 no-think samples', '1 think seeds')):
        def st(ps, a=a, b=b):
            ids = [i for p in ps for i in D.by_problem[p]]
            return mean(per[a][i][0] - per[b][i][0] for i in ids)
        print('   coverage(%s) - coverage(%s) = %+.1f pts CI %s' % (a, b, 100 * st(D.problems), fmt_ci(boot_ci(D.problems, st, n=1000), pct=True)))

    # ---------- 2. anatomy by agreement of the 4 no-think answers ----------
    print('\n2. By number of distinct answers among greedy + 3 no-think samples')
    by = collections.defaultdict(list)
    for i in D.ids:
        runs = list(D.nt[i]) + [D.nt0[i]]
        by[ndist(runs)].append(i)
    rows = []
    for d in sorted(by):
        ids = by[d]
        cov = mean(cover(i, list(D.nt[i]) + [D.nt0[i]]) for i in ids)
        vote = mean(is_correct(mode_answer([r['answer'] for r in list(D.nt[i]) + [D.nt0[i]] if fin(r)]), V[i]) for i in ids)
        th = mean(mean(t['score'] if fin(t) else 0 for t in D.think[i]) for i in ids)
        tin = mean(mean(int(fin(t) and t['answer'] in {r['answer'] for r in list(D.nt[i]) + [D.nt0[i]]}) for t in D.think[i]) for i in ids)
        rows.append([d, len(ids), f"{100*len(ids)/len(D.ids):.1f}", f"{100*cov:.1f}", f"{100*vote:.1f}", f"{100*th:.1f}", f"{100*tin:.1f}",
                     f"{mean(mean(L(t) for t in D.think[i]) for i in ids):.0f}", f"{100*mean(mean(t['trunc'] for t in D.think[i]) for i in ids):.1f}"])
    table(rows, ['distinct', 'n variants', 'share %', 'gold in set', 'majority acc', 'think acc', 'think answer in set %', 'think tok', 'think trunc %'])
    dis = [i for d in by if d >= 2 for i in by[d]]
    if task == 'mmlupro':
        # chance level: if the extra candidates were random wrong options
        ch = []
        for i in dis:
            runs = list(D.nt[i]) + [D.nt0[i]]
            n_opt = cats[V[i]['problem']]['options']; d = ndist(runs)
            ch.append(min(1.0, d / n_opt))
        print('   disagreeing variants: n=%d; gold in set %.1f%%; a random set of the same size would contain gold %.1f%% of the time' % (
            len(dis), 100 * mean(cover(i, list(D.nt[i]) + [D.nt0[i]]) for i in dis), 100 * mean(ch)))

    # ---------- 3. what replayable selector gets closest to the coverage? ----------
    print('\n3. Selectors over the candidate set {greedy + 3 no-think samples} (+ one think run where stated). n variants = %d' % len(D.ids))
    def sel_stats(f):
        accs = {i: f(i) for i in D.ids}
        st = lambda ps: mean(accs[i] for p in ps for i in D.by_problem[p])
        return f"{100*st(D.problems):.1f} {fmt_ci(boot_ci(D.problems, st, n=300), pct=True)}", f"{100*mean(accs[i] for i in dis):.1f}"
    def nts(i):
        return [r for r in list(D.nt[i]) + [D.nt0[i]] if fin(r)]
    sels = collections.OrderedDict()
    sels['greedy answer'] = lambda i: D.nt0[i]['score']
    sels['majority (ties -> greedy)'] = lambda i: is_correct((lambda c: D.nt0[i]['answer'] if c and c[D.nt0[i]['answer']] == max(c.values()) else (max(c, key=c.get) if c else ''))(collections.Counter(r['answer'] for r in nts(i))), V[i])
    sels['shortest no-think run'] = lambda i: (min(nts(i), key=L)['score'] if nts(i) else 0)
    sels['longest no-think run'] = lambda i: (max(nts(i), key=L)['score'] if nts(i) else 0)
    sels['one think run alone (no candidates)'] = lambda i: mean(t['score'] if fin(t) else 0 for t in D.think[i])
    sels['think run if its answer is in the set, else majority'] = lambda i: mean(
        (t['score'] if fin(t) and t['answer'] in {r['answer'] for r in nts(i)} else is_correct(mode_answer([r['answer'] for r in nts(i)]), V[i])) for t in D.think[i])
    sels['majority of {think, greedy, 3 samples}, think breaks ties'] = lambda i: mean(
        is_correct((lambda c, t=t: t['answer'] if fin(t) and c[t['answer']] == max(c.values()) else max(c, key=c.get))(collections.Counter([r['answer'] for r in nts(i)] + ([t['answer']] if fin(t) else []))) if (nts(i) or fin(t)) else '', V[i])
        for t in D.think[i])
    sels['unanimous -> serve, else one think run (fallback majority)'] = lambda i: (
        D.nt0[i]['score'] if len({r['answer'] for r in nts(i)}) == 1 and len(nts(i)) == 4 else
        mean((t['score'] if fin(t) else is_correct(mode_answer([r['answer'] for r in nts(i)]), V[i])) for t in D.think[i]))
    sels['ORACLE selector (coverage)'] = lambda i: cover(i, nts(i))
    sels['ORACLE selector incl. one think run'] = lambda i: mean(max(cover(i, nts(i)), (t['score'] if fin(t) else 0)) for t in D.think[i])
    rows = [[n] + list(sel_stats(f)) for n, f in sels.items()]
    table(rows, ['selector', 'acc all [95% CI]', 'acc on the %d disagreeing variants' % len(dis)])

    # ---------- 4. free features that identify the right candidate among disagreeing no-think samples ----------
    pairs = []
    for i in dis:
        rs = D.nt[i]   # only the 3 samples (same temperature)
        good = [r for r in rs if fin(r) and r['score']]; bad = [r for r in rs if fin(r) and not r['score']]
        for gr in good:
            for b in bad:
                pairs.append((V[i]['problem'], L(gr), L(b)))
    if pairs:
        byp = collections.defaultdict(list)
        for p, a, b in pairs:
            byp[p].append((a, b))
        st = lambda ps: mean((1.0 if a < b else 0.5 if a == b else 0.0) for p in ps for a, b in byp[p])
        print('\n4. Disagreeing no-think samples of the same variant, one right and one wrong: n pairs = %d (problems %d)' % (len(pairs), len(byp)))
        print('   P(the right one is the SHORTER one) = %.3f CI %s; mean tokens right %.0f vs wrong %.0f' % (
            st(list(byp)), fmt_ci(boot_ci(list(byp), st), d=3), mean(a for _, a, _ in pairs), mean(b for _, _, b in pairs)))
    # minority vs majority: when 3 samples split 2-1, how often is the majority right / the minority right
    c21 = [0, 0, 0]
    for i in D.ids:
        ans = [r['answer'] for r in D.nt[i]]
        c = collections.Counter(ans)
        if sorted(c.values()) == [1, 2]:
            maj = max(c, key=c.get); mino = min(c, key=c.get)
            c21[0] += 1; c21[1] += is_correct(maj, V[i]); c21[2] += is_correct(mino, V[i])
    if c21[0]:
        print('   3 samples split 2-1: n=%d; majority right %.1f%%, minority right %.1f%%, neither %.1f%%' % (
            c21[0], 100 * c21[1] / c21[0], 100 * c21[2] / c21[0], 100 * (c21[0] - c21[1] - c21[2]) / c21[0]))

    # ---------- 5. runner-up by logprob (multiple choice): is gold the second-ranked letter of the greedy answer token? ----------
    if task == 'mmlupro':
        n = top2 = wrong = wrong_top2 = 0; top3 = 0
        for i in D.ids:
            r = D.nt0[i]; lp = r.get('logprobs') or []
            for k in range(len(lp) - 1, -1, -1):
                if lp[k]['token'].strip(' *()') == r['answer'] and r['answer']:
                    letters = []
                    for t in sorted(lp[k].get('top_logprobs', []), key=lambda t: -t['logprob']):
                        s = t['token'].strip(' *()')
                        if re.fullmatch(r'[A-J]', s) and s not in letters:
                            letters.append(s)
                    n += 1
                    if not r['score']:
                        wrong += 1
                        wrong_top2 += int(len(letters) > 1 and letters[1] in gold(i))
                        top3 += int(any(l in gold(i) for l in letters[1:3]))
                    break
        print('\n5. Greedy answer token top-5: greedy wrong in %d of %d; gold is the runner-up letter in %.1f%% of those, in letters ranked 2-3 in %.1f%% (chance about 11%% / 22%%)' % (
            wrong, n, 100 * wrong_top2 / max(1, wrong), 100 * top3 / max(1, wrong)))

    # ---------- 6. does the thinking trace itself visit the gold answer? (candidate inside ONE think run) ----------
    if task == 'mmlupro':
        vis = []; viswrong = []; ncand = []
        for i in D.ids:
            for t in D.think[i]:
                f = F[f"{i}|{t['seed']}"]
                letters = {l for _, l in f['commit']}
                ncand.append(len(letters))
                ok = int(bool(letters & set(gold(i))))
                vis.append(ok)
                if not (fin(t) and t['score']):
                    viswrong.append(ok)
        print('\n6. One thinking trace: distinct letters it ever commits to ("the answer is X"): mean %.2f; gold among them %.1f%% of runs; in WRONG or truncated runs gold was committed to at some point in %.1f%% (n=%d)' % (
            mean(ncand), 100 * mean(vis), 100 * mean(viswrong), len(viswrong)))
    else:
        viswrong = []; tr = []
        for i in D.ids:
            for t in D.think[i]:
                f = F[f"{i}|{t['seed']}"]
                if fin(t) and not t['score']:
                    viswrong.append(int(bool(f['gold'])))
                if not fin(t):
                    tr.append(int(bool(f['gold'])))
        print('\n6. One thinking trace: gold number appears somewhere in the reasoning of %.1f%% of wrong finished runs (n=%d) and %.1f%% of truncated runs (n=%d) (includes chance matches of intermediate values)' % (
            100 * mean(viswrong), len(viswrong), 100 * mean(tr), len(tr)))
