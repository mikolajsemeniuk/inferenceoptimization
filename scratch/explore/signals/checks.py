"""Robustness checks and bootstrap CIs for the top findings.
python3 -I scratch/explore/signals/checks.py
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
    tune, test = D.split()
    cats = {}
    if task == 'mmlupro':
        for l in open(os.path.join(HERE, 'mmlupro_cats.jsonl')):
            c = json.loads(l); cats[c['id']] = c
    print('=' * 115); print(task, 'n variants', len(D.ids), 'problems', len(D.problems))
    cand = lambda i: [r for r in list(D.nt[i]) + [D.nt0[i]] if fin(r)]
    cset = lambda i: {r['answer'] for r in cand(i)}
    gold = lambda i: set(V[i]['answers'])

    # ---------- F1: why does thinking fail where the cheap candidates already contain the answer? ----------
    dis = [i for i in D.ids if len(cset(i)) >= 2]
    dis_cov = [i for i in dis if cset(i) & gold(i)]
    c = collections.Counter()
    for i in dis_cov:
        for t in D.think[i]:
            if not fin(t):
                c['think truncated'] += 1
            elif t['score']:
                c['think right'] += 1
            elif t['answer'] in cset(i):
                c['think picked the wrong candidate from the set'] += 1
            else:
                c['think answered outside the set'] += 1
    n = sum(c.values())
    print('\nF1. Variants where the 4 no-think answers disagree: %d (%.1f%%); gold is in the set in %d of them.' % (len(dis), 100 * len(dis) / len(D.ids), len(dis_cov)))
    print('    On those %d variants (x5 thinking seeds = %d runs) one thinking run:' % (len(dis_cov), n))
    for k, v in c.most_common():
        print('       %-48s %4d  %5.1f%%' % (k, v, 100 * v / n))
    # counterfactual estimates for "thinking restricted to the candidate set" on ALL variants:
    #  (lo) truncated / outside-set runs become a uniform guess among the candidates; inside-set answers stay as they are
    #  (hi) truncated / outside-set runs become as accurate as the inside-set finished runs of the same split
    def restricted(i, how):
        s = cset(i)
        if len(s) < 2:      # unanimous: serve it, no thinking
            return (is_correct(next(iter(s)), V[i]) if s else 0.0, sum(L(r) for r in cand(i)))
        out = []
        cov = 1.0 if s & gold(i) else 0.0
        inside = [t for t in D.think[i] if fin(t) and t['answer'] in s]
        for t in D.think[i]:
            cost = sum(L(r) for r in cand(i)) + L(t)
            if fin(t) and t['answer'] in s:
                out.append((t['score'], cost))
            elif how == 'lo':
                out.append((cov / len(s), cost))
            else:
                out.append((cov * RATE_IN, cost))
        return (mean(o[0] for o in out), mean(o[1] for o in out))
    ins = [(t['score']) for i in dis_cov for t in D.think[i] if fin(t) and t['answer'] in cset(i)]
    RATE_IN = mean(ins)
    print('    thinking runs that answered inside a set that contains gold are right %.1f%% of the time (n=%d)' % (100 * RATE_IN, len(ins)))
    base = {i: mean((t['score'] if fin(t) else 0) for t in D.think[i]) for i in D.ids}
    casc = {i: (is_correct(next(iter(cset(i))), V[i]) if len(cset(i)) == 1 else mean((t['score'] if fin(t) else is_correct(mode_answer([r['answer'] for r in cand(i)]), V[i])) for t in D.think[i])) for i in D.ids}
    for how, label in (('lo', 'pessimistic: off-set / truncated runs become a uniform guess among the candidates'),
                       ('hi', 'optimistic: off-set / truncated runs become as good as in-set runs')):
        per = {i: restricted(i, how)[0] for i in D.ids}
        st = lambda ps: mean(per[i] - base[i] for p in ps for i in D.by_problem[p])
        st2 = lambda ps: mean(per[i] - casc[i] for p in ps for i in D.by_problem[p])
        print('    ESTIMATE restricted thinking, %s: %.1f%% (vs 1 think %+.1f CI %s; vs unanimous-else-think cascade %+.1f CI %s)' % (
            label, 100 * mean(per.values()), 100 * st(D.problems), fmt_ci(boot_ci(D.problems, st, n=500), pct=True),
            100 * st2(D.problems), fmt_ci(boot_ci(D.problems, st2, n=500), pct=True)))
    print('    (these are arithmetic bounds from recorded runs, NOT a replay: the restricted prompt was never run)')
    # coverage on tune / test halves
    for name, part in (('tune', tune), ('test', test)):
        ids = [i for i in D.ids if V[i]['problem'] in part]
        print('    %s half (n=%d): coverage of 4 no-think answers %.1f%%, one think run %.1f%%, 3 think seeds %.1f%%' % (
            name, len(ids), 100 * mean(int(bool(cset(i) & gold(i))) for i in ids), 100 * mean(base[i] for i in ids),
            100 * mean(mean(int(any(fin(t) and t['score'] for t in s)) for s in itertools.combinations(D.think[i], 3)) for i in ids)))
    if task == 'mmlupro':
        by = collections.defaultdict(list)
        for i in D.ids:
            by[cats[V[i]['problem']]['options']].append(i)
        print('    by number of options: ' + '; '.join('%d options n=%d think acc %.0f%% tok %.0f' % (
            k, len(v), 100 * mean(base[i] for i in v), mean(mean(L(t) for t in D.think[i]) for i in v)) for k, v in sorted(by.items())))

    # ---------- F2: gain of thinking by run length, CIs ----------
    print('\nF2. Gain of thinking over no-think (T=0.7 mean) on the same variant, by length of the thinking run (bootstrap over problems)')
    rows = []
    for lo, hi in ((0, 2000), (2000, 4000), (4000, 8190), (8190, 10 ** 9)):
        per = collections.defaultdict(list)
        for i in D.ids:
            for t in D.think[i]:
                if lo <= L(t) < hi:
                    per[V[i]['problem']].append((t['score'] if fin(t) else 0) - mean(r['score'] for r in D.nt[i]))
        ps = sorted(per)
        st = lambda s: mean(x for p in s for x in per[p])
        nruns = sum(len(v) for v in per.values())
        rows.append([f'{lo}-{hi if hi < 10**8 else "cap"}', nruns, len(ps), f"{100*st(ps):+.1f} {fmt_ci(boot_ci(ps, st), pct=True)}"])
    table(rows, ['think tokens', 'n runs', 'n problems', 'think acc - no-think acc [95% CI]'])
    # within-variant: is the right finished run shorter? same statistic as for no-think
    for label, runs_of in (('thinking, finished runs only', lambda i: [t for t in D.think[i] if fin(t)]), ('no-think T=0.7 samples', lambda i: [r for r in D.nt[i] if fin(r)])):
        byp = collections.defaultdict(list)
        for i in D.ids:
            rs = runs_of(i)
            for a in rs:
                for b in rs:
                    if a['score'] and not b['score']:
                        byp[V[i]['problem']].append(1.0 if L(a) < L(b) else 0.5 if L(a) == L(b) else 0.0)
        ps = sorted(byp)
        if ps:
            st = lambda s: mean(x for p in s for x in byp[p])
            print('    %-30s right/wrong pairs within a variant: n=%d (problems %d); P(right run is shorter) = %.3f CI %s' % (
                label, sum(len(v) for v in byp.values()), len(ps), st(ps), fmt_ci(boot_ci(ps, st), d=3)))

    # ---------- F3: shortest no-think sample, robustness ----------
    print('\nF3. Shortest of 3 no-think samples vs one sample, by half and (mmlupro) by category')
    first = {i: min(D.nt[i], key=L)['score'] for i in D.ids}
    one = {i: mean(r['score'] for r in D.nt[i]) for i in D.ids}
    for name, part in (('tune', tune), ('test', test)):
        ids = [i for i in D.ids if V[i]['problem'] in part]
        print('    %s half n=%d: shortest %.1f%% vs one sample %.1f%% (%+.1f)' % (name, len(ids), 100 * mean(first[i] for i in ids), 100 * mean(one[i] for i in ids),
                                                                           100 * mean(first[i] - one[i] for i in ids)))
    clean = [i for i in D.ids if all(fin(r) for r in D.nt[i])]
    print('    variants where all 3 samples finished (n=%d): shortest %.1f%% vs one sample %.1f%%' % (len(clean), 100 * mean(first[i] for i in clean), 100 * mean(one[i] for i in clean)))
    if task == 'mmlupro':
        by = collections.defaultdict(list)
        for i in D.ids:
            by[cats[V[i]['problem']]['category']].append(i)
        print('    per category (shortest - one sample, pts): ' + ', '.join('%s %+.1f (n=%d)' % (k, 100 * mean(first[i] - one[i] for i in v), len(v) // 4)
                                                                     for k, v in sorted(by.items(), key=lambda kv: -len(kv[1]))))
    # no-think race policies vs thinking
    pol = collections.OrderedDict()
    def avg(ts):
        ts = list(ts); return tuple(mean(t[j] for t in ts) for j in range(3))
    pol['1 think run'] = {i: avg(((t['score'] if fin(t) else 0), L(t), L(t)) for t in D.think[i]) for i in D.ids}
    pol['1 no-think sample'] = {i: avg((r['score'], L(r), L(r)) for r in D.nt[i]) for i in D.ids}
    pol['no-think race: first of 2'] = {i: avg((min(p, key=L)['score'], 2 * min(L(r) for r in p), min(L(r) for r in p)) for p in itertools.combinations(D.nt[i], 2)) for i in D.ids}
    pol['no-think race: first of 3'] = {i: (min(D.nt[i], key=L)['score'], 3 * min(L(r) for r in D.nt[i]), min(L(r) for r in D.nt[i])) for i in D.ids}
    def race_then_think(i, fallback_first=True):
        rs = sorted(D.nt[i], key=L); a, b, c3 = rs
        w = L(b); cost = L(a) + L(b) + min(L(c3), L(b))
        if a['answer'] and a['answer'] == b['answer']:
            return (a['score'], cost, w)
        return avg(((t['score'] if fin(t) else a['score']), cost + L(t), w + L(t)) for t in D.think[i])
    pol['no-think race of 3: first two finishers agree -> serve, else think'] = {i: race_then_think(i) for i in D.ids}
    def two_then_think(i):
        out = []
        for a, b in itertools.combinations(D.nt[i], 2):
            if a['answer'] and a['answer'] == b['answer']:
                out.append((a['score'], L(a) + L(b), max(L(a), L(b))))
            else:
                sh = min((a, b), key=L)
                for t in D.think[i]:
                    out.append(((t['score'] if fin(t) else sh['score']), L(a) + L(b) + L(t), max(L(a), L(b)) + L(t)))
        return avg(out)
    pol['2 no-think samples agree -> serve, else think (fallback shorter sample)'] = {i: two_then_think(i) for i in D.ids}
    def three_unanimous_else_shortest(i):
        rs = sorted(D.nt[i], key=L)
        return (rs[0]['score'], sum(L(r) for r in rs), L(rs[-1]))
    def disagree_shortest_no_think(i):
        """never think: 3 samples, majority if 2+ agree... else shortest"""
        rs = sorted(D.nt[i], key=L); c = collections.Counter(r['answer'] for r in rs if fin(r))
        if c and max(c.values()) >= 2:
            a = max(c, key=c.get)
            # 2-1 split: prefer the shortest run's answer
            return (is_correct(a, V[i]), sum(L(r) for r in rs), L(rs[-1]))
        return (rs[0]['score'], sum(L(r) for r in rs), L(rs[-1]))
    pol['3 no-think: majority, all different -> shortest'] = {i: disagree_shortest_no_think(i) for i in D.ids}
    rows = []
    for name, per in pol.items():
        st = lambda ps, per=per: mean(per[i][0] - pol['1 think run'][i][0] for p in ps for i in D.by_problem[p])
        rows.append([name, f"{100*mean(per[i][0] for i in D.ids):.1f}", f"{100*st(D.problems):+.1f} {fmt_ci(boot_ci(D.problems, st, n=500), pct=True)}",
                     f"{mean(per[i][1] for i in D.ids):.0f}", f"{mean(per[i][2] for i in D.ids):.0f}",
                     f"{100*mean(per[i][0] for i in D.ids if V[i]['problem'] in test):.1f}"])
    table(rows, ['policy', 'acc', 'd acc vs 1 think run [95% CI]', 'total tok', 'wall tok', 'acc test half'])

    # ---------- letter position (multiple choice) ----------
    if task == 'mmlupro':
        print('\nLetter position: share of answers by letter (gold vs chosen), and accuracy by gold letter')
        letters = 'ABCDEFGHIJ'
        g = collections.Counter(V[i]['answers'][0] for i in D.ids)
        ch_t = collections.Counter(t['answer'] for i in D.ids for t in D.think[i] if fin(t))
        ch_n = collections.Counter(r['answer'] for i in D.ids for r in D.nt[i] if fin(r))
        rows = []
        for l in letters:
            ids = [i for i in D.ids if V[i]['answers'][0] == l]
            rows.append([l, f"{100*g[l]/len(D.ids):.1f}", f"{100*ch_t[l]/sum(ch_t.values()):.1f}", f"{100*ch_n[l]/sum(ch_n.values()):.1f}",
                         len(ids) // 4, f"{100*mean(mean((t['score'] if fin(t) else 0) for t in D.think[i]) for i in ids):.0f}" if ids else '-',
                         f"{100*mean(mean(r['score'] for r in D.nt[i]) for i in ids):.0f}" if ids else '-'])
        table(rows, ['letter', 'gold %', 'think picks %', 'no-think picks %', 'problems with this gold', 'think acc', 'no-think acc'])
