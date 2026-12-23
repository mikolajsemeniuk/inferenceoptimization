"""Inside the reasoning trace: where the answer first appears, and 'confirm-and-exit':
a no-think probe gives a candidate answer; the thinking stream is cut the moment its own text reaches the same answer.
python3 -I scratch/explore/signals/trace.py
"""
import sys, os, itertools
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *

HERE = os.path.dirname(os.path.abspath(__file__))
EXIT_COST = 6   # tokens to emit "Answer: X" after the cut


def L(r):
    return r['completion_tokens']


def fin(r):
    return r['finish_reason'] == 'stop' and bool(r['answer'])


def agg(D, per, ids=None):
    ids = ids or D.ids
    return mean(per[i][0] for i in ids), mean(per[i][1] for i in ids), mean(per[i][2] for i in ids)


def avg3(ts):
    ts = list(ts)
    return tuple(mean(t[j] for t in ts) for j in range(3))


for task in TASKS:
    D = Data(task, keep_text=False)
    V = D.variants
    F = json.load(open(os.path.join(HERE, f'feats_{task}.json')))
    tune, test = D.split()
    ids_tune = [i for i in D.ids if V[i]['problem'] in tune]
    ids_test = [i for i in D.ids if V[i]['problem'] in test]
    print('=' * 110); print(task, 'tune variants', len(ids_tune), 'test variants', len(ids_test))

    # ---------- A. where does the run's own final answer first appear? ----------
    if task == 'gsmsym':
        fr, after, rest = [], [], []
        skipped = 0
        for i in D.ids:
            for r in D.think[i]:
                f = F[f"{i}|{r['seed']}"]
                if not fin(r):
                    continue
                if f['own_in_prompt'] or not f['own']:
                    skipped += 1; continue
                fr.append(f['own'][0] / max(1, f['rt'])); after.append(f['rt'] - f['own'][0]); rest.append(L(r) - f['rt'])
        print('\nA. Own final answer first appears in the reasoning (finished runs, answer not a number from the prompt): n=%d (skipped %d)' % (len(fr), skipped))
        print('   position as fraction of reasoning: p10 %.2f p25 %.2f median %.2f p75 %.2f p90 %.2f mean %.2f' % tuple(
            [quantile(fr, q) for q in (.1, .25, .5, .75, .9)] + [mean(fr)]))
        tot = mean(a + c + (f_ * 0) for a, c, f_ in zip(after, rest, fr))
        print('   mean reasoning tokens AFTER first appearance: %.0f; mean post-thinking answer text: %.0f; together %.0f%% of the run\'s output tokens' % (
            mean(after), mean(rest), 100 * (sum(after) + sum(rest)) / sum(a + c + f_ * 0 + 0 for a, c, f_ in zip(after, rest, fr)) * 0 +
            100 * (sum(after) + sum(rest)) / sum(L(r) for i in D.ids for r in D.think[i] if fin(r) and not F[f"{i}|{r['seed']}"]['own_in_prompt'] and F[f"{i}|{r['seed']}"]['own'])))
        # gold present in trace but final answer wrong ("had it, lost it") and the reverse
        had = lost = 0; wrong = 0
        for i in D.ids:
            for r in D.think[i]:
                f = F[f"{i}|{r['seed']}"]
                if fin(r) and not r['score']:
                    wrong += 1; had += bool(f['gold'])
                if not fin(r):
                    lost += bool(f['gold'])
        print('   wrong finished runs: %d, of which gold number appears somewhere in the reasoning: %d; truncated runs where gold appears: %d of %d' % (
            wrong, had, lost, sum(1 for i in D.ids for r in D.think[i] if not fin(r))))
    else:
        nc, fe, fpos, lastpos = [], [], [], []
        acc_first = []; acc_final = []
        for i in D.ids:
            for r in D.think[i]:
                f = F[f"{i}|{r['seed']}"]
                if not fin(r):
                    continue
                nc.append(len(f['commit']))
                if f['commit']:
                    fe.append(f['commit'][0][1] == r['answer']); fpos.append(f['commit'][0][0] / max(1, f['rt']))
                    acc_first.append(int(f['commit'][0][1] in V[i]['answers'])); acc_final.append(r['score'])
        print('\nA. Commit statements ("the answer is X") in finished runs: n=%d, runs with >=1 commit: %d' % (len(nc), len(fe)))
        print('   first commit = final answer: %.1f%%; position of first commit (fraction of reasoning): p25 %.2f median %.2f p75 %.2f' % (
            100 * mean(fe), quantile(fpos, .25), quantile(fpos, .5), quantile(fpos, .75)))
        print('   accuracy of first committed letter %.1f%% vs final answer %.1f%% (same runs)' % (100 * mean(acc_first), 100 * mean(acc_final)))

    # ---------- B. confirm-and-exit ----------
    def exit_pos(i, r, cand, cand_key, rule):
        """token position in the reasoning where the candidate answer is confirmed, or None."""
        f = F[f"{i}|{r['seed']}"]
        if not cand:
            return None
        if task == 'gsmsym':
            pos_any, pos_res, in_prompt = cand_key(f)
            if rule == 'any':
                return None if in_prompt or not pos_any else pos_any[0]
            if rule == 'any2':
                return None if in_prompt or len(pos_any) < 2 else pos_any[1]
            if rule == 'result':
                return pos_res[0] if pos_res else None
            if rule == 'result2':
                return pos_res[1] if len(pos_res) > 1 else None
            if rule == 'result_or_any':
                c = [p for p in ([pos_res[0]] if pos_res else []) + ([] if in_prompt or not pos_any else [pos_any[0]])]
                return min(c) if c else None
        else:
            hits = [p for p, l in f['commit'] if l == cand]
            if rule == 'commit':
                return hits[0] if hits else None
            if rule == 'commit2':
                return hits[1] if len(hits) > 1 else None
            if rule == 'first_commit':   # exit only if the FIRST commit of the trace is the candidate
                return f['commit'][0][0] if f['commit'] and f['commit'][0][1] == cand else None
            if rule == 'mention':
                m = [p for p, l in f['mention'] if l == cand]
                return m[0] if m else None
        return None

    def ce_greedy(i, rule):
        """probe = greedy no-think; exact over the 5 thinking seeds."""
        v = V[i]; p0 = D.nt0[i]; a0 = p0['answer'] if p0['finish_reason'] == 'stop' else ''
        out = []
        for r in D.think[i]:
            key = (lambda f: (f['a0'], f['a0_res'], f['a0_in_prompt'])) if task == 'gsmsym' else None
            p = exit_pos(i, r, a0, key, rule)
            if p is not None:
                out.append((is_correct(a0, v), L(p0) + p + EXIT_COST, max(L(p0), p + EXIT_COST)))
            elif fin(r):
                out.append((r['score'], L(p0) + L(r), L(r)))
            else:
                out.append((is_correct(a0, v), L(p0) + L(r), L(r)))
        return avg3(out)

    def ce_sample(i, rule, n_probe=1):
        """probe(s) = temperature-0.7 no-think samples. With 2 probes: they must agree to arm the exit."""
        v = V[i]; out = []
        for r in D.think[i]:
            f = F[f"{i}|{r['seed']}"]
            for combo in itertools.combinations(range(3), n_probe):
                ps = [D.nt[i][k] for k in combo]
                cost = sum(L(x) for x in ps)
                a = ps[0]['answer'] if len({x['answer'] for x in ps}) == 1 else ''
                k0 = combo[0]
                key = (lambda f, k0=k0: (f['nt'][k0], f['nt_res'][k0], f['nt_in_prompt'][k0])) if task == 'gsmsym' else None
                p = exit_pos(i, r, a, key, rule)
                if p is not None:
                    out.append((is_correct(a, v), cost + p + EXIT_COST, max(max(L(x) for x in ps), p + EXIT_COST)))
                elif fin(r):
                    out.append((r['score'], cost + L(r), L(r)))
                else:
                    out.append((is_correct(mode_answer([x['answer'] for x in ps]), v), cost + L(r), L(r)))
        return avg3(out)

    rules = ['any', 'any2', 'result', 'result2', 'result_or_any'] if task == 'gsmsym' else ['commit', 'commit2', 'first_commit', 'mention']
    pol = collections.OrderedDict()
    pol['think (1 run)'] = {i: avg3((r['score'] if fin(r) else 0, L(r), L(r)) for r in D.think[i]) for i in D.ids}
    pol['think, no-think greedy if truncated'] = {i: avg3(((r['score'] if fin(r) else D.nt0[i]['score']), L(r) + L(D.nt0[i]), L(r)) for r in D.think[i]) for i in D.ids}
    pol['no-think greedy'] = {i: (D.nt0[i]['score'], L(D.nt0[i]), L(D.nt0[i])) for i in D.ids}
    pol['2 no-think agree -> serve, else think (sequential)'] = {i: avg3(
        ((a['score'], L(a) + L(b), max(L(a), L(b))) if a['answer'] and a['answer'] == b['answer'] else
         ((t['score'] if fin(t) else a['score']), L(a) + L(b) + L(t), max(L(a), L(b)) + L(t)))
        for t in D.think[i] for a, b in itertools.combinations(D.nt[i], 2)) for i in D.ids}
    for rule in rules:
        pol[f'confirm-exit [{rule}] greedy probe'] = {i: ce_greedy(i, rule) for i in D.ids}
    for rule in rules:
        pol[f'confirm-exit [{rule}] 1 sampled probe'] = {i: ce_sample(i, rule, 1) for i in D.ids}
    for rule in rules:
        pol[f'confirm-exit [{rule}] 2 sampled probes must agree'] = {i: ce_sample(i, rule, 2) for i in D.ids}

    print('\nB. Confirm-and-exit. acc / total tokens / wall tokens (streams start together). tune half | test half | all')
    rows = []
    for name, per in pol.items():
        a1 = agg(D, per, ids_tune); a2 = agg(D, per, ids_test); a3 = agg(D, per)
        rows.append([name] + [f"{100*a[0]:.1f} / {a[1]:.0f} / {a[2]:.0f}" for a in (a1, a2, a3)])
    table(rows, ['policy', 'tune', 'test', 'all'])

    # choose on tune: cheapest confirm-exit whose tune accuracy >= think+fallback accuracy - 0.5 pt
    ref = agg(D, pol['think, no-think greedy if truncated'], ids_tune)[0]
    cands = [(agg(D, per, ids_tune)[1], name) for name, per in pol.items() if name.startswith('confirm-exit') and agg(D, per, ids_tune)[0] >= ref - 0.005]
    if cands:
        best = min(cands)[1]
        per = pol[best]
        base = pol['think (1 run)']; fb = pol['think, no-think greedy if truncated']
        def st(ps, j, a=per, b=base):
            ids = [i for p in ps for i in D.by_problem[p]]
            return mean(a[i][j] for i in ids) - mean(b[i][j] for i in ids) if j == 0 else mean(a[i][j] for i in ids) / mean(b[i][j] for i in ids)
        tp = sorted(test)
        print('\n   picked on tune: %s' % best)
        print('   TEST half (n problems = %d): accuracy vs 1 think run %+.1f pts CI %s; vs think+fallback %+.1f pts CI %s' % (
            len(tp), 100 * st(tp, 0), fmt_ci(boot_ci(tp, lambda ps: st(ps, 0)), pct=True),
            100 * st(tp, 0, per, fb), fmt_ci(boot_ci(tp, lambda ps: st(ps, 0, per, fb)), pct=True)))
        print('   TEST half: total tokens ratio vs 1 think run %.3f CI %s; wall ratio %.3f CI %s' % (
            st(tp, 1), fmt_ci(boot_ci(tp, lambda ps: st(ps, 1)), d=3), st(tp, 2), fmt_ci(boot_ci(tp, lambda ps: st(ps, 2)), d=3)))
        ap = D.problems
        print('   ALL problems (n = %d): accuracy vs 1 think run %+.1f pts CI %s; tokens ratio %.3f CI %s; wall ratio %.3f CI %s' % (
            len(ap), 100 * st(ap, 0), fmt_ci(boot_ci(ap, lambda ps: st(ps, 0)), pct=True),
            st(ap, 1), fmt_ci(boot_ci(ap, lambda ps: st(ps, 1)), d=3), st(ap, 2), fmt_ci(boot_ci(ap, lambda ps: st(ps, 2)), d=3)))

    # ---------- C. anatomy of the exit (greedy probe, first rule in list and the 'result'/'commit' rule) ----------
    for rule in (rules[0], 'result' if task == 'gsmsym' else 'first_commit'):
        cnt = collections.Counter(); saved = []; pos = []
        for i in D.ids:
            v = V[i]; p0 = D.nt0[i]; a0 = p0['answer'] if p0['finish_reason'] == 'stop' else ''
            for r in D.think[i]:
                key = (lambda f: (f['a0'], f['a0_res'], f['a0_in_prompt'])) if task == 'gsmsym' else None
                p = exit_pos(i, r, a0, key, rule)
                tr = r['score'] if fin(r) else 0
                if p is None:
                    cnt['no exit: think %s, probe %s' % ('right' if tr else ('wrong' if fin(r) else 'truncated'), 'right' if is_correct(a0, v) else 'wrong')] += 1
                else:
                    cnt['EXIT: probe %s, full think would be %s' % ('right' if is_correct(a0, v) else 'wrong', 'right' if tr else ('wrong' if fin(r) else 'truncated'))] += 1
                    saved.append(L(r) - p - EXIT_COST); pos.append(p / max(1, r['reasoning_tokens']))
        n = sum(cnt.values())
        print('\nC. Anatomy, rule [%s], greedy probe, n runs = %d; exits fire in %.1f%% of runs, at median %.0f%% of the reasoning, saving mean %.0f tokens per exit' % (
            rule, n, 100 * len(saved) / n, 100 * median(pos), mean(saved)))
        for k, c in sorted(cnt.items()):
            print('   %-55s %5d  %5.1f%%' % (k, c, 100 * c / n))
