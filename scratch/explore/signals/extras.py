"""Track 6 and leftovers: greedy vs sampled no-think, non-deterministic greedy, no-think races, accuracy by thinking
length (votedata cap 8192 and baseline cap 16384), effort transfer across number-instances, early detection of
runaway runs, salvage of truncated runs, post-thinking restatement, shortest-job-first scheduling.
python3 -I scratch/explore/signals/extras.py
"""
import sys, os, itertools
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *

HERE = os.path.dirname(os.path.abspath(__file__))


def L(r):
    return r['completion_tokens']


def fin(r):
    return r['finish_reason'] == 'stop' and bool(r['answer'])


def ci_mean(D, per):
    st = lambda ps: mean(per[i] for p in ps for i in D.by_problem[p])
    return st(D.problems), boot_ci(D.problems, st, n=1000)


for task in TASKS:
    D = Data(task)
    V = D.variants
    F = json.load(open(os.path.join(HERE, f'feats_{task}.json')))
    print('=' * 115); print(task, 'n variants', len(D.ids), 'problems', len(D.problems))

    # ---------- (a) greedy vs temperature 0.7 without thinking ----------
    d = {i: D.nt0[i]['score'] - mean(r['score'] for r in D.nt[i]) for i in D.ids}
    m, ci = ci_mean(D, d)
    dt = {i: L(D.nt0[i]) - mean(L(r) for r in D.nt[i]) for i in D.ids}
    mt, cit = ci_mean(D, dt)
    print('\n(a) no-think greedy minus no-think T=0.7: accuracy %+.1f pts CI %s; tokens %+.0f CI %s' % (100 * m, fmt_ci(ci, pct=True), mt, fmt_ci(cit, d=0)))
    print('    runs hitting the 4096-token cap: greedy %d of %d (%.1f%%), T=0.7 %d of %d (%.1f%%)' % (
        sum(r['trunc'] for rs in D.nt0_all.values() for r in rs), sum(len(rs) for rs in D.nt0_all.values()),
        100 * mean(r['trunc'] for rs in D.nt0_all.values() for r in rs),
        sum(r['trunc'] for i in D.ids for r in D.nt[i]), 3 * len(D.ids), 100 * mean(r['trunc'] for i in D.ids for r in D.nt[i])))

    # ---------- (b) two identical greedy requests ----------
    dup = {i: rs for i, rs in D.nt0_all.items() if len(rs) == 2}
    if dup:
        tdiff = {i: int(rs[0]['content'] != rs[1]['content']) for i, rs in dup.items()}
        adiff = {i: int(rs[0]['answer'] != rs[1]['answer']) for i, rs in dup.items()}
        div = []
        for i, rs in dup.items():
            a, b = rs[0]['content'], rs[1]['content']
            if a != b:
                k = 0
                while k < min(len(a), len(b)) and a[k] == b[k]:
                    k += 1
                div.append(k / max(1, min(len(a), len(b))))
        probs = sorted({V[i]['problem'] for i in dup})
        bp = collections.defaultdict(list)
        for i in dup:
            bp[V[i]['problem']].append(i)
        st = lambda ps, x=adiff: mean(x[i] for p in ps for i in bp[p])
        print('\n(b) Two identical greedy (T=0, same seed) no-think requests, n variants = %d' % len(dup))
        print('    text differs: %.1f%%; ANSWER differs: %.1f%% CI %s; first divergence at median %.0f%% of the text (p25 %.0f%%, p75 %.0f%%)' % (
            100 * mean(tdiff.values()), 100 * st(probs), fmt_ci(boot_ci(probs, st), pct=True), 100 * median(div), 100 * quantile(div, .25), 100 * quantile(div, .75)))
        ss = mean(mean(int(a['answer'] != b['answer']) for a, b in itertools.combinations(D.nt[i], 2)) for i in dup)
        print('    for comparison, two T=0.7 samples give different answers in %.1f%% of variants; a greedy run vs a T=0.7 sample: %.1f%%' % (
            100 * ss, 100 * mean(mean(int(r['answer'] != dup[i][0]['answer']) for r in D.nt[i]) for i in dup)))
        ag = [i for i in dup if not adiff[i]]; dg = [i for i in dup if adiff[i]]
        print('    greedy pair agrees (n=%d): greedy acc %.1f%%, think acc %.1f%%; pair disagrees (n=%d): greedy acc %.1f%% (mean of the two), think acc %.1f%%' % (
            len(ag), 100 * mean(dup[i][0]['score'] for i in ag), 100 * mean(mean(t['score'] for t in D.think[i]) for i in ag),
            len(dg), 100 * mean((dup[i][0]['score'] + dup[i][1]['score']) / 2 for i in dg), 100 * mean(mean(t['score'] for t in D.think[i]) for i in dg)))
        s2 = [i for i in dup if D.nt[i][0]['answer'] == D.nt[i][1]['answer']]; s2d = [i for i in dup if D.nt[i][0]['answer'] != D.nt[i][1]['answer']]
        print('    same split with two T=0.7 samples: agree (n=%d) sample acc %.1f%%; disagree (n=%d) sample acc %.1f%%' % (
            len(s2), 100 * mean(D.nt[i][0]['score'] for i in s2), len(s2d), 100 * mean((D.nt[i][0]['score'] + D.nt[i][1]['score']) / 2 for i in s2d)))

    # ---------- (c) races among no-think samples ----------
    first = {i: min(D.nt[i], key=L)['score'] for i in D.ids}
    last = {i: max(D.nt[i], key=L)['score'] for i in D.ids}
    maj = {i: is_correct(mode_answer([r['answer'] for r in D.nt[i]]), V[i]) for i in D.ids}
    one = {i: mean(r['score'] for r in D.nt[i]) for i in D.ids}
    print('\n(c) Race of 3 no-think samples (T=0.7), n variants = %d' % len(D.ids))
    for name, per in (('one sample', one), ('first to finish (shortest)', first), ('last to finish (longest)', last), ('majority of 3', maj)):
        m, ci = ci_mean(D, per)
        print('    %-28s acc %.1f CI %s' % (name, 100 * m, fmt_ci(ci, pct=True)))
    m, ci = ci_mean(D, {i: first[i] - one[i] for i in D.ids}); m2, ci2 = ci_mean(D, {i: first[i] - last[i] for i in D.ids}); m3, ci3 = ci_mean(D, {i: first[i] - maj[i] for i in D.ids})
    print('    shortest minus one sample: %+.1f pts CI %s; shortest minus longest: %+.1f pts CI %s; shortest minus majority: %+.1f pts CI %s' % (
        100 * m, fmt_ci(ci, pct=True), 100 * m2, fmt_ci(ci2, pct=True), 100 * m3, fmt_ci(ci3, pct=True)))
    print('    tokens: one sample %.0f; race wall %.0f, race total (others cancelled) %.0f; majority total %.0f' % (
        mean(mean(L(r) for r in D.nt[i]) for i in D.ids), mean(min(L(r) for r in D.nt[i]) for i in D.ids), 3 * mean(min(L(r) for r in D.nt[i]) for i in D.ids),
        mean(sum(L(r) for r in D.nt[i]) for i in D.ids)))

    # ---------- (d) accuracy by thinking length, same variants without thinking ----------
    print('\n(d) Thinking runs binned by output tokens (cap 8192): accuracy vs the no-think accuracy of the same variants')
    bins = [(0, 500), (500, 1000), (1000, 2000), (2000, 3000), (3000, 4000), (4000, 6000), (6000, 8190), (8190, 10 ** 9)]
    rows = []
    for lo, hi in bins:
        rs = [(i, t) for i in D.ids for t in D.think[i] if lo <= L(t) < hi]
        if not rs:
            continue
        rows.append([f'{lo}-{hi if hi < 10**8 else "cap"}', len(rs), f"{100*len(rs)/(5*len(D.ids)):.1f}", f"{100*mean(t['score'] if fin(t) else 0 for _, t in rs):.1f}",
                     f"{100*mean(mean(r['score'] for r in D.nt[i]) for i, _ in rs):.1f}", f"{100*mean(D.nt0[i]['score'] for i, _ in rs):.1f}",
                     f"{100*sum(L(t) for _, t in rs)/sum(L(t) for i in D.ids for t in D.think[i]):.1f}"])
    table(rows, ['think tokens', 'n runs', 'share %', 'think acc', 'no-think T=0.7 acc', 'no-think greedy acc', 'share of think tokens %'])

    # ---------- (e) effort transfer across number-instances of one template (gsmsym) ----------
    if task == 'gsmsym':
        # label-free history from the OTHER instance: did the modes agree there? (greedy no-think answer == majority thinking answer on all 3 phrasings)
        other = {}
        for p in D.problems:
            cls = sorted({V[i]['class'] for i in D.by_problem[p]})
            for c in cls:
                o = [x for x in cls if x != c][0]
                other[c] = o
        def hist(c):
            ids = D.by_class[c]
            agree = mean(int(D.nt0[i]['answer'] == mode_answer([t['answer'] for t in D.think[i]])) for i in ids)
            nt_unan = mean(int(len({r['answer'] for r in D.nt[i]} | {D.nt0[i]['answer']}) == 1) for i in ids)
            tok = mean(L(t) for i in ids for t in D.think[i]); trunc = mean(t['trunc'] for i in ids for t in D.think[i])
            return agree, nt_unan, tok, trunc
        H = {c: hist(c) for c in D.by_class}
        xs = [math.log(H[V[i]['class']][2]) for i in D.ids]; ys = [math.log(H[other[V[i]['class']]][2]) for i in D.ids]
        print('\n(e) Transfer between the two number-instances of a template (the answer cannot be reused, the effort decision can)')
        print('    log think tokens, instance vs other instance: pearson %.2f (n classes = %d)' % (pearson(xs[::3], ys[::3]), len(D.by_class)))
        def pol(i, rule):
            c = V[i]['class']; agree, nt_unan, tok, trunc = H[other[c]]
            g = D.nt0[i]
            if rule == 'modes agreed on the other instance -> no-think':
                skip = agree == 1.0
            elif rule == 'modes agreed and no-think unanimous on the other instance -> no-think':
                skip = agree == 1.0 and nt_unan == 1.0
            elif rule == 'always think':
                skip = False
            if skip:
                return (g['score'], L(g))
            return (mean((t['score'] if fin(t) else g['score']) for t in D.think[i]), mean(L(t) for t in D.think[i]))
        def cascade_with_hist(i):
            """history says no-think is safe -> 1 greedy run; else greedy + 1 sample agree -> serve, else think."""
            c = V[i]['class']; agree, nt_unan, tok, trunc = H[other[c]]
            g = D.nt0[i]
            if agree == 1.0 and nt_unan == 1.0:
                return (g['score'], L(g))
            out = []
            for s in D.nt[i]:
                if s['answer'] == g['answer'] and g['answer']:
                    out.append((g['score'], L(g) + L(s)))
                else:
                    for t in D.think[i]:
                        out.append(((t['score'] if fin(t) else g['score']), L(g) + L(s) + L(t)))
            return (mean(o[0] for o in out), mean(o[1] for o in out))
        def cascade_plain(i):
            g = D.nt0[i]; out = []
            for s in D.nt[i]:
                if s['answer'] == g['answer'] and g['answer']:
                    out.append((g['score'], L(g) + L(s)))
                else:
                    for t in D.think[i]:
                        out.append(((t['score'] if fin(t) else g['score']), L(g) + L(s) + L(t)))
            return (mean(o[0] for o in out), mean(o[1] for o in out))
        def hist_think_votes(i):
            """history says risky template -> majority of 3 think seeds; else greedy no-think."""
            c = V[i]['class']; agree, nt_unan, tok, trunc = H[other[c]]
            g = D.nt0[i]
            if agree == 1.0 and nt_unan == 1.0:
                return (g['score'], L(g))
            out = []
            for s in itertools.combinations(D.think[i], 3):
                a = mode_answer([t['answer'] for t in s if fin(t)]) or g['answer']
                out.append((is_correct(a, V[i]), sum(L(t) for t in s)))
            return (mean(o[0] for o in out), mean(o[1] for o in out))
        rows = []
        pols = [('always think (+fallback)', lambda i: pol(i, 'always think')),
                ('no-think greedy', lambda i: (D.nt0[i]['score'], L(D.nt0[i]))),
                ('greedy + 1 sample agree, else think (no history)', cascade_plain),
                ('history: modes agreed on the other instance -> no-think, else think', lambda i: pol(i, 'modes agreed on the other instance -> no-think')),
                ('history: modes agreed + no-think unanimous there -> no-think, else think', lambda i: pol(i, 'modes agreed and no-think unanimous on the other instance -> no-think')),
                ('history safe -> 1 greedy run; else greedy + 1 sample agree, else think', cascade_with_hist),
                ('history safe -> 1 greedy run; else majority of 3 think seeds', hist_think_votes)]
        base = {i: pol(i, 'always think') for i in D.ids}
        for name, f in pols:
            per = {i: f(i) for i in D.ids}
            sa = lambda ps: mean(per[i][0] - base[i][0] for p in ps for i in D.by_problem[p])
            stt = lambda ps: mean(per[i][1] for p in ps for i in D.by_problem[p]) / mean(base[i][1] for p in ps for i in D.by_problem[p])
            rows.append([name, f"{100*mean(per[i][0] for i in D.ids):.1f}", f"{mean(per[i][1] for i in D.ids):.0f}",
                         f"{100*sa(D.problems):+.1f} {fmt_ci(boot_ci(D.problems, sa, n=500), pct=True)}", f"{stt(D.problems):.2f} {fmt_ci(boot_ci(D.problems, stt, n=500), d=2)}"])
        table(rows, ['policy (history = recorded runs of the other number-instance, no gold used)', 'acc', 'tokens', 'd acc vs always think', 'token ratio'])
        safe = [c for c in H if H[other[c]][0] == 1.0 and H[other[c]][1] == 1.0]
        print('    templates judged safe from the other instance: %.1f%% of classes; no-think greedy accuracy there %.1f%% vs %.1f%% on the rest; think accuracy %.1f%% vs %.1f%%' % (
            100 * len(safe) / len(H), 100 * mean(D.nt0[i]['score'] for c in safe for i in D.by_class[c]),
            100 * mean(D.nt0[i]['score'] for c in H if c not in safe for i in D.by_class[c]),
            100 * mean(t['score'] for c in safe for i in D.by_class[c] for t in D.think[i]),
            100 * mean(t['score'] for c in H if c not in safe for i in D.by_class[c] for t in D.think[i])))

    # ---------- (f) early detection of runaway (truncated) runs among runs still going at t tokens ----------
    print('\n(f) Runs still thinking at t tokens: which signal says the run will hit the 8192 cap? AUC (runs as units)')
    rows = []
    for t in (1000, 2000, 4000):
        alive = [(i, r) for i in D.ids for r in D.think[i] if r['reasoning_tokens'] >= t]
        y = [r['trunc'] for _, r in alive]
        row = [t, len(alive), f"{100*mean(y):.1f}"]
        for ev in ('wait', 'alt', 'maybe', 'hedge', 'check', 'q'):
            row.append(f"{auc([sum(1 for p in F[f'{i}|{r['seed']}'][ev] if p < t) for i, r in alive], y):.2f}")
        row.append(f"{auc([-F[f'{i}|{r['seed']}']['zwin'].get(str(t), 1.0) for i, r in alive], y):.2f}")
        row.append(f"{auc([L(D.nt0[i]) for i, r in alive], y):.2f}")
        row.append(f"{auc([len({x['answer'] for x in D.nt[i]} | {D.nt0[i]['answer']}) for i, r in alive], y):.2f}")
        rows.append(row)
    table(rows, ['t', 'runs alive', 'will truncate %', '#wait', '#alternatively', '#maybe', '#hedges', '#let me check', '#question marks', 'repetition (zlib)', 'probe length', 'probe distinct answers'])

    # ---------- (g) salvage: what does a truncated trace already contain? ----------
    tr = [(i, r) for i in D.ids for r in D.think[i] if not fin(r)]
    if task == 'mmlupro':
        last = []; mode = []; has = 0; ntfb = []; g0 = []
        for i, r in tr:
            cm = [l for _, l in F[f"{i}|{r['seed']}"]['commit']]
            ntfb.append(mean(x['score'] for x in D.nt[i])); g0.append(D.nt0[i]['score'])
            if cm:
                has += 1
                last.append(is_correct(cm[-1], V[i])); mode.append(is_correct(mode_answer(cm), V[i]))
            else:
                last.append(None); mode.append(None)
        print('\n(g) Truncated thinking runs: n=%d; trace contains at least one "the answer is X": %d (%.0f%%)' % (len(tr), has, 100 * has / len(tr)))
        print('    last committed letter correct: %.1f%% of those with a commit; most frequent committed letter: %.1f%%' % (
            100 * mean(x for x in last if x is not None), 100 * mean(x for x in mode if x is not None)))
        print('    serve last commit if any, else no-think sample: %.1f%%; no-think sample for all: %.1f%%; greedy for all: %.1f%%' % (
            100 * mean((x if x is not None else n) for x, n in zip(last, ntfb)), 100 * mean(ntfb), 100 * mean(g0)))
    else:
        print('\n(g) Truncated thinking runs: n=%d; no-think sample accuracy on them %.1f%%, greedy %.1f%%' % (
            len(tr), 100 * mean(mean(x['score'] for x in D.nt[i]) for i, r in tr), 100 * mean(D.nt0[i]['score'] for i, r in tr)))

    # ---------- (h) text written after thinking ends ----------
    fr = [(L(r) - r['reasoning_tokens'], L(r)) for i in D.ids for r in D.think[i] if fin(r)]
    print('\n(h) Finished thinking runs (n=%d): tokens written AFTER thinking ends: mean %.0f, median %.0f = %.1f%% of all their output tokens' % (
        len(fr), mean(a for a, _ in fr), median([a for a, _ in fr]), 100 * sum(a for a, _ in fr) / sum(b for _, b in fr)))

    # ---------- (i) shortest-job-first with a free length predictor ----------
    rng = random.Random(0)
    jobs = [(i, D.think[i][0]) for i in D.ids]
    def sim(order_key, slots=8, reps=20):
        res = []
        for rep in range(reps):
            js = jobs[:]; rng.shuffle(js)
            if order_key:
                js.sort(key=order_key)
            free = [0.0] * slots; done = []
            for i, r in js:
                k = min(range(slots), key=lambda s: free[s])
                free[k] += L(r); done.append(free[k])
            res.append((mean(done), quantile(done, 0.5), quantile(done, 0.95)))
        return tuple(mean(x[j] for x in res) for j in range(3))
    print('\n(i) %d thinking requests queued at once on 8 slots (time in tokens of one stream; probe cost not charged)' % len(jobs))
    rows = []
    for name, key in (('first come first served', None),
                      ('shortest first by no-think greedy length', lambda j: L(D.nt0[j[0]])),
                      ('shortest first by prompt tokens', lambda j: j[1]['prompt_tokens']),
                      ('shortest first by another seed\'s length (cost memory)', lambda j: L(D.think[j[0]][1])),
                      ('shortest first, oracle', lambda j: L(j[1]))):
        m, p50, p95 = sim(key)
        rows.append([name, f"{m:.0f}", f"{p50:.0f}", f"{p95:.0f}"])
    table(rows, ['order', 'mean completion', 'median', 'p95'])

# ---------- baseline, cap 16384: accuracy by thinking length ----------
print('=' * 115); print('Baseline runs (cap 16384, one run per question and mode, n=200 per task)')
rows = []
for t in ('gsm8k', 'math500', 'mmlu', 'mmlupro'):
    th = {r['id']: r for r in jl(os.path.join(BL, 'think', t + '.jsonl'))}
    nt = {r['id']: r for r in jl(os.path.join(BL, 'nothink', t + '.jsonl'))}
    for lo, hi in ((0, 2000), (2000, 4000), (4000, 8192), (8192, 16380), (16380, 10 ** 9)):
        ids = [i for i in th if lo <= th[i]['completion_tokens'] < hi and i in nt]
        if ids:
            rows.append([t, f'{lo}-{hi if hi < 10**8 else "cap"}', len(ids), f"{100*mean(th[i]['score'] for i in ids):.0f}", f"{100*mean(nt[i]['score'] for i in ids):.0f}",
                         f"{100*sum(th[i]['completion_tokens'] for i in ids)/sum(r['completion_tokens'] for r in th.values()):.0f}"])
table(rows, ['task', 'think tokens', 'n', 'think acc', 'no-think acc (same questions)', 'share of think tokens %'])
