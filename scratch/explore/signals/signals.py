"""Track 3: free signals available before / early in a request. AUC on held-out problems.
Fitted signals (kNN, category encoding, logistic combos) are cross-fitted over two halves of the PROBLEMS.
python3 -I scratch/explore/signals/signals.py
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *

HERE = os.path.dirname(os.path.abspath(__file__))


def answer_logprob_feats(r, task):
    """From the last-16-token logprobs of the greedy no-think run: features of the answer token(s)."""
    lp = r.get('logprobs') or []
    ans = r['answer']
    if not lp or not ans:
        return None
    idx = None
    if task == 'mmlupro':
        for k in range(len(lp) - 1, -1, -1):
            if lp[k]['token'].strip(' *()') == ans:
                idx = [k]; break
    else:
        # digits after the last ':' token
        for k in range(len(lp) - 1, -1, -1):
            if ':' in lp[k]['token']:
                idx = [j for j in range(k + 1, len(lp)) if re.search(r'\d', lp[j]['token'])]
                break
    if not idx:
        return None
    first = lp[idx[0]]
    tops = sorted([t['logprob'] for t in first.get('top_logprobs', [])], reverse=True)
    ps = [math.exp(x) for x in tops]
    s = sum(ps) or 1.0
    ent = -sum((p / s) * math.log(p / s) for p in ps if p > 0)
    margin = (tops[0] - tops[1]) if len(tops) > 1 else 20.0
    # for multiple choice: probability mass on OTHER option letters among the top-5
    return {'lp_min': min(lp[j]['logprob'] for j in idx), 'lp_first': first['logprob'], 'lp_sum': sum(lp[j]['logprob'] for j in idx),
            'margin': margin, 'entropy': ent,
            'lp_tail_mean': mean(x['logprob'] for x in lp), 'lp_tail_min': min(x['logprob'] for x in lp)}


def dot(a, b):
    return sum(x * y for x, y in zip(a, b))


for task in TASKS:
    D = Data(task, keep_text=False)
    V = D.variants
    E = D.embeddings()
    cats = {}
    if task == 'mmlupro':
        for l in open(os.path.join(HERE, 'mmlupro_cats.jsonl')):
            c = json.loads(l); cats[c['id']] = c
    halves = D.split()
    fold = {i: (0 if V[i]['problem'] in halves[0] else 1) for i in D.ids}
    print('=' * 110); print(task, 'variants', len(D.ids), 'problems', len(D.problems), 'fold sizes', sum(1 for i in D.ids if fold[i] == 0), sum(1 for i in D.ids if fold[i] == 1))

    # ---------- targets (per variant) ----------
    T = {}
    for i in D.ids:
        th = D.think[i]; nt = D.nt[i]; g = D.nt0[i]
        p_think = mean(r['score'] for r in th)
        p_nt = mean([r['score'] for r in nt] + [g['score']])
        think_mode = mode_answer([r['answer'] for r in th])
        T[i] = {
            'need_think_strict': int(g['score'] == 0 and is_correct(think_mode, V[i]) == 1),
            'need_think_soft': int(p_think - p_nt >= 0.4),
            'think_hurts_soft': int(p_nt - p_think >= 0.4),
            'nt_greedy_wrong': int(g['score'] == 0),
            'think_majority_wrong': int(not is_correct(think_mode, V[i])),
            'think_any_trunc': int(any(r['trunc'] for r in th)),
            'think_unstable': int(len({r['answer'] for r in th}) > 1),
            'log_think_tokens': mean(math.log(r['completion_tokens']) for r in th),
            'modes_disagree': int(think_mode != g['answer']),
        }
    print('target base rates (n=%d): ' % len(D.ids) + ', '.join(f"{k} {100*mean(T[i][k] for i in D.ids):.1f}%" for k in T[D.ids[0]] if k != 'log_think_tokens'))

    # ---------- raw signals (no fitting) ----------
    S = collections.defaultdict(dict)
    lpn = 0
    for i in D.ids:
        text = V[i]['text']; stem = text.split('\nA. ')[0]
        g = D.nt0[i]; nt = D.nt[i]
        S['prompt_tokens'][i] = g['prompt_tokens']
        S['stem_chars'][i] = len(stem)
        S['n_numbers_in_prompt'][i] = len(re.findall(r'\d[\d,.]*', stem))
        S['nt0_tokens'][i] = g['completion_tokens']
        S['nt_mean_tokens'][i] = mean(r['completion_tokens'] for r in nt)
        S['nt_max_tokens'][i] = max(r['completion_tokens'] for r in nt)
        S['nt_len_spread'][i] = (max(r['completion_tokens'] for r in nt) - min(r['completion_tokens'] for r in nt)) / mean(r['completion_tokens'] for r in nt)
        S['nt_3samples_distinct'][i] = len({r['answer'] for r in nt})
        S['nt_2samples_disagree'][i] = int(nt[0]['answer'] != nt[1]['answer'])
        S['nt_greedy_vs_samples_disagree'][i] = sum(r['answer'] != g['answer'] for r in nt)
        S['nt_4_distinct'][i] = len({r['answer'] for r in nt} | {g['answer']})
        f = answer_logprob_feats(g, task)
        lpn += f is not None
        for k in ('lp_min', 'lp_first', 'margin', 'entropy', 'lp_tail_mean', 'lp_tail_min'):
            # sign so that HIGHER = more doubt
            val = (f[k] if f else None)
            if val is None:
                val = {'entropy': 2.0}.get(k, -5.0)
            S['nt0_' + k + ('' if k == 'entropy' else '_neg')][i] = val if k == 'entropy' else -val
        if task == 'mmlupro':
            S['n_options'][i] = cats[V[i]['problem']]['options']
            dup = D.nt0_all[i]
            S['greedy_twice_disagree'][i] = int(len(dup) == 2 and dup[0]['answer'] != dup[1]['answer'])
            S['greedy_twice_text_differs'][i] = int(len(dup) == 2 and dup[0]['content'] != dup[1]['content']) if 'content' in dup[0] else 0
    print('greedy runs with a usable answer-token logprob: %d of %d' % (lpn, len(D.ids)))

    # ---------- fitted signals, cross-fitted over problem halves ----------
    def knn(target, k=10, same_problem=False):
        """Leave-one-problem-out kNN on bge-m3: similarity-weighted mean of target over the k nearest variants
        from OTHER problems in the OTHER fold's... (training fold = the other half of problems)."""
        out = {}
        for i in D.ids:
            if same_problem:   # near-miss transfer: other number-instance of the same template (gsmsym only)
                pool = [j for j in D.by_problem[V[i]['problem']] if V[j]['class'] != V[i]['class']]
            else:
                pool = [j for j in D.ids if fold[j] != fold[i]]
            sims = sorted(((dot(E[i], E[j]), j) for j in pool), reverse=True)[:k]
            w = sum(max(s, 0) for s, _ in sims) or 1.0
            out[i] = sum(max(s, 0) * target[j] for s, j in sims) / w
        return out

    def cat_encode(target):
        out = {}
        for f in (0, 1):
            tr = [i for i in D.ids if fold[i] != f]
            m = mean(target[i] for i in tr)
            by = collections.defaultdict(list)
            for i in tr:
                by[cats[V[i]['problem']]['category']].append(target[i])
            for i in D.ids:
                if fold[i] == f:
                    xs = by.get(cats[V[i]['problem']]['category'], [])
                    out[i] = (sum(xs) + 5 * m) / (len(xs) + 5)   # shrunk mean
        return out

    def combo(names, target):
        out = {}
        for f in (0, 1):
            tr = [i for i in D.ids if fold[i] != f]; te = [i for i in D.ids if fold[i] == f]
            Xtr, mu, sg = standardize([[S[n][i] for n in names] for i in tr])
            w, b = logreg_fit(Xtr, [target[i] for i in tr])
            Xte, _, _ = standardize([[S[n][i] for n in names] for i in te], mu, sg)
            for i, z in zip(te, logreg_pred(w, b, Xte)):
                out[i] = z
        return out

    targets = ['need_think_strict', 'need_think_soft', 'think_hurts_soft', 'nt_greedy_wrong', 'think_majority_wrong', 'think_any_trunc', 'think_unstable', 'modes_disagree']
    fitted = collections.defaultdict(dict)
    for t in targets + ['log_think_tokens']:
        tv = {i: T[i][t] for i in D.ids}
        fitted['kNN other problems (k=10)'][t] = knn(tv, 10)
        if task == 'gsmsym':
            fitted['near-miss: same template, other numbers'][t] = knn(tv, 3, same_problem=True)
        if task == 'mmlupro':
            fitted['category (shrunk mean)'][t] = cat_encode(tv)
    probe = ['nt0_tokens', 'nt_3samples_distinct', 'nt_greedy_vs_samples_disagree', 'nt0_margin_neg', 'nt0_entropy', 'nt_len_spread', 'prompt_tokens']
    for t in targets:
        tv = {i: T[i][t] for i in D.ids}
        fitted['logistic: all probe signals'][t] = combo(probe, tv)
        fitted['logistic: pre-request only (prompt feats)'][t] = combo(['prompt_tokens', 'stem_chars', 'n_numbers_in_prompt'], tv)

    # ---------- table ----------
    def cell(sig, t):
        ys = [T[i][t] for i in D.ids]; xs = [sig[i] for i in D.ids]
        if t == 'log_think_tokens':
            return f"{spearman(xs, ys):+.2f}"
        a = auc(xs, ys)
        return f"{a:.2f}"
    header = ['signal (higher = more doubt/effort)'] + [t.replace('think_', 't_').replace('need_t_', 'need_') for t in targets] + ['rho log think tok']
    rows = []
    for name in S:
        rows.append([name] + [cell(S[name], t) for t in targets + ['log_think_tokens']])
    for name in fitted:
        rows.append(['* ' + name] + [(cell(fitted[name][t], t) if t in fitted[name] else '-') for t in targets + ['log_think_tokens']])
    print('\nAUC for each target (all %d variants; fitted signals marked * are cross-fitted across problem halves). Last column: Spearman with log think tokens' % len(D.ids))
    table(rows, header)

    # per-fold AUC of the best few + bootstrap CI over problems for selected pairs
    print('\nBootstrap 95% CI over problems for selected signal/target pairs:')
    sel = [('nt0_tokens', 'think_any_trunc'), ('nt0_tokens', 'need_think_soft'), ('nt_4_distinct', 'need_think_soft'), ('nt_4_distinct', 'nt_greedy_wrong'),
           ('nt_4_distinct', 'think_majority_wrong'), ('nt0_margin_neg', 'nt_greedy_wrong'), ('nt0_entropy', 'nt_greedy_wrong'), ('nt0_tokens', 'nt_greedy_wrong'),
           ('nt0_tokens', 'think_majority_wrong'), ('nt0_tokens', 'think_hurts_soft')]
    if task == 'mmlupro':
        sel += [('greedy_twice_disagree', 'nt_greedy_wrong'), ('greedy_twice_disagree', 'think_majority_wrong'), ('greedy_twice_disagree', 'need_think_soft'), ('greedy_twice_disagree', 'think_unstable')]
    for s, t in sel:
        def st(ps, s=s, t=t):
            ids = [i for p in ps for i in D.by_problem[p]]
            return auc([S[s][i] for i in ids], [T[i][t] for i in ids])
        print('   %-32s -> %-22s AUC %.3f CI %s' % (s, t, st(D.problems), fmt_ci(boot_ci(D.problems, st, n=400), d=3)))
    for name in fitted:
        for t in ('need_think_soft', 'think_any_trunc', 'nt_greedy_wrong'):
            if t in fitted[name]:
                def st(ps, name=name, t=t):
                    ids = [i for p in ps for i in D.by_problem[p]]
                    return auc([fitted[name][t][i] for i in ids], [T[i][t] for i in ids])
                print('   * %-42s -> %-18s AUC %.3f CI %s' % (name, t, st(D.problems), fmt_ci(boot_ci(D.problems, st, n=300), d=3)))

    # ---------- category interaction (mmlupro) ----------
    if task == 'mmlupro':
        print('\nPer category (variants; 4 per problem): no-think greedy acc, think acc (mean of 5 seeds), trunc rate, tokens; AUC of nt_4_distinct for nt wrong within category')
        by = collections.defaultdict(list)
        for i in D.ids:
            by[cats[V[i]['problem']]['category']].append(i)
        rows = []
        for c, ids in sorted(by.items(), key=lambda kv: -len(kv[1])):
            ta = mean(mean(r['score'] for r in D.think[i]) for i in ids); na = mean(mean([r['score'] for r in D.nt[i]]) for i in ids)
            rows.append([c, len(ids) // 4, f"{100*na:.1f}", f"{100*ta:.1f}", f"{100*(ta-na):+.1f}",
                         f"{100*mean(mean(r['trunc'] for r in D.think[i]) for i in ids):.1f}",
                         f"{mean(mean(r['completion_tokens'] for r in D.think[i]) for i in ids):.0f}",
                         f"{mean(mean(r['completion_tokens'] for r in D.nt[i]) for i in ids):.0f}",
                         f"{auc([S['nt_4_distinct'][i] for i in ids], [T[i]['nt_greedy_wrong'] for i in ids]):.2f}",
                         f"{auc([S['nt0_tokens'][i] for i in ids], [T[i]['think_any_trunc'] for i in ids]):.2f}"])
        table(rows, ['category', 'problems', 'nothink acc', 'think acc', 'gain', 'trunc %', 'think tok', 'nothink tok', 'AUC distinct->nt wrong', 'AUC nt0 tok->trunc'])
        # 'computational' = stem contains >= 3 numbers
        for name, pred in (('>=3 numbers in stem', lambda i: S['n_numbers_in_prompt'][i] >= 3), ('<3 numbers in stem', lambda i: S['n_numbers_in_prompt'][i] < 3)):
            ids = [i for i in D.ids if pred(i)]
            ta = mean(mean(r['score'] for r in D.think[i]) for i in ids); na = mean(mean([r['score'] for r in D.nt[i]]) for i in ids)
            print('   %-22s n variants %3d: nothink %.1f think %.1f (gain %+.1f) trunc %.1f%% think tok %.0f nothink tok %.0f' % (
                name, len(ids), 100 * na, 100 * ta, 100 * (ta - na), 100 * mean(mean(r['trunc'] for r in D.think[i]) for i in ids),
                mean(mean(r['completion_tokens'] for r in D.think[i]) for i in ids), mean(mean(r['completion_tokens'] for r in D.nt[i]) for i in ids)))
