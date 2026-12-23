"""Track 1: variance decomposition (problem / number-instance / phrasing / seed) and phrasing effects.
python3 -I scratch/explore/signals/variance.py
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *


def nested(D, getter, runs_of):
    """Balanced nested ANOVA by method of moments. Levels: problem > class > variant > run.
    Returns dict of variance components (share of total)."""
    # values[problem][class][variant] = list of run values
    tree = {}
    for p in D.problems:
        tree[p] = {}
        for i in D.by_problem[p]:
            c = D.variants[i]['class']
            tree[p].setdefault(c, {})[i] = [getter(r) for r in runs_of(i)]
    n = len(next(iter(next(iter(next(iter(tree.values())).values())).values())))
    c_ = len(next(iter(next(iter(tree.values())).values())))
    b_ = len(next(iter(tree.values())))
    a_ = len(tree)
    grand = mean(v for p in tree.values() for c in p.values() for vs in c.values() for v in vs)
    ss_e = ss_v = ss_c = ss_p = 0.0
    for p in tree.values():
        pm = mean(v for c in p.values() for vs in c.values() for v in vs)
        ss_p += b_ * c_ * n * (pm - grand) ** 2
        for c in p.values():
            cm = mean(v for vs in c.values() for v in vs)
            ss_c += c_ * n * (cm - pm) ** 2
            for vs in c.values():
                vm = mean(vs)
                ss_v += n * (vm - cm) ** 2
                ss_e += sum((v - vm) ** 2 for v in vs)
    ms_e = ss_e / (a_ * b_ * c_ * (n - 1))
    ms_v = ss_v / (a_ * b_ * (c_ - 1))
    ms_c = ss_c / (a_ * (b_ - 1)) if b_ > 1 else None
    ms_p = ss_p / (a_ - 1)
    s_e = ms_e
    s_v = max(0.0, (ms_v - ms_e) / n)
    if ms_c is not None:
        s_c = max(0.0, (ms_c - ms_v) / (c_ * n))
        s_p = max(0.0, (ms_p - ms_c) / (b_ * c_ * n))
    else:
        s_c = None
        s_p = max(0.0, (ms_p - ms_v) / (c_ * n))
    tot = s_e + s_v + (s_c or 0) + s_p
    return {'problem': s_p / tot, 'instance': (s_c / tot if s_c is not None else None),
            'phrasing': s_v / tot, 'seed': s_e / tot, 'total_var': tot, 'grand': grand}


def text_feats(t):
    q = t.split('\n\nSolve the problem')[0]
    stem = q.split('\nA. ')[0]
    words = re.findall(r"[A-Za-z']+", stem)
    return {
        'chars': len(stem), 'words': len(words),
        'wordlen': mean(len(w) for w in words) if words else 0,
        'longwords': sum(len(w) >= 9 for w in words) / max(1, len(words)),
        'sentences': len(re.findall(r'[.?!](?:\s|$)', stem)),
        'commas': stem.count(','),
        'numbers': len(re.findall(r'\d[\d,.]*', stem)),
        'ends_q': int(stem.rstrip().endswith('?')),
        'imperative': int(bool(re.search(r'\b(Determine|Calculate|Compute|Find|Identify|Select|Choose)\b', stem))),
    }


for task in TASKS:
    D = Data(task, keep_text=False)
    print('=' * 100); print(task, 'variants', len(D.ids), 'problems', len(D.problems), 'classes', len(D.by_class))
    T = lambda i: D.think[i]
    N = lambda i: D.nt[i]
    rows = []
    specs = [
        ('think completion tokens', lambda r: r['completion_tokens'], T),
        ('think log(reasoning tokens)', lambda r: math.log(max(1, r['reasoning_tokens'])), T),
        ('think correct (0/1)', lambda r: r['score'], T),
        ('think truncated >8192 (0/1)', lambda r: r['trunc'], T),
        ('think tokens/s (load, not model)', lambda r: r['tokens_per_s'], T),
        ('nothink completion tokens', lambda r: r['completion_tokens'], N),
        ('nothink log(tokens)', lambda r: math.log(max(1, r['completion_tokens'])), N),
        ('nothink correct (0/1)', lambda r: r['score'], N),
    ]
    for name, g, ro in specs:
        d = nested(D, g, ro)
        rows.append([name, f"{d['grand']:.3f}", f"{100*d['problem']:.1f}",
                     '-' if d['instance'] is None else f"{100*d['instance']:.1f}",
                     f"{100*d['phrasing']:.1f}", f"{100*d['seed']:.1f}"])
    print('\nVariance shares (%), nested ANOVA, method of moments')
    table(rows, ['metric', 'mean', 'problem', 'instance(numbers)', 'phrasing', 'seed'])

    # ---- fixed effect of phrasing index (paired within class) ----
    print('\nPhrasing index effect (mean over 5 think seeds / 3 nothink seeds per variant; n classes =', len(D.by_class), ')')
    nph = max(v['phrasing'] for v in D.variants.values()) + 1
    cls = sorted(D.by_class)
    byc = {c: {D.variants[i]['phrasing']: i for i in D.by_class[c]} for c in cls}
    prob_of = {c: D.variants[D.by_class[c][0]]['problem'] for c in cls}
    cls_by_prob = collections.defaultdict(list)
    for c in cls:
        cls_by_prob[prob_of[c]].append(c)
    vt = {i: mean(r['completion_tokens'] for r in D.think[i]) for i in D.ids}
    va = {i: mean(r['score'] for r in D.think[i]) for i in D.ids}
    vtr = {i: mean(r['trunc'] for r in D.think[i]) for i in D.ids}
    nta = {i: mean(r['score'] for r in D.nt[i]) for i in D.ids}
    ntt = {i: mean(r['completion_tokens'] for r in D.nt[i]) for i in D.ids}
    pt = {i: D.think[i][0]['prompt_tokens'] for i in D.ids}
    rows = []
    for ph in range(nph):
        def stat(ps, f, ph=ph):
            cs = [c for p in ps for c in cls_by_prob[p]]
            return mean(f[byc[c][ph]] - f[byc[c][0]] for c in cs)
        r = [f'p{ph}', f"{mean(pt[byc[c][ph]] for c in cls):.0f}",
             f"{mean(vt[byc[c][ph]] for c in cls):.0f}", f"{100*mean(va[byc[c][ph]] for c in cls):.1f}",
             f"{100*mean(vtr[byc[c][ph]] for c in cls):.1f}",
             f"{mean(ntt[byc[c][ph]] for c in cls):.0f}", f"{100*mean(nta[byc[c][ph]] for c in cls):.1f}"]
        if ph:
            r += [f"{stat(D.problems, vt):+.0f} {fmt_ci(boot_ci(D.problems, lambda ps: stat(ps, vt)), d=0)}",
                  f"{100*stat(D.problems, va):+.1f} {fmt_ci(boot_ci(D.problems, lambda ps: stat(ps, va)), pct=True)}",
                  f"{100*stat(D.problems, nta):+.1f} {fmt_ci(boot_ci(D.problems, lambda ps: stat(ps, nta)), pct=True)}"]
        else:
            r += ['', '', '']
        rows.append(r)
    table(rows, ['phr', 'prompt tok', 'think tok', 'think acc', 'trunc %', 'nothink tok', 'nothink acc',
                 'd think tok vs p0 [95% CI]', 'd think acc vs p0', 'd nothink acc vs p0'])

    # ---- best vs worst phrasing per class, honest (select on seeds 1-2, evaluate on seeds 3-5) ----
    def half(i, seeds, key):
        return mean(r[key] for r in D.think[i] if r['seed'] in seeds)
    A, B = (1, 2), (3, 4, 5)
    res = collections.defaultdict(list)
    for c in cls:
        ids = D.by_class[c]
        cheap = min(ids, key=lambda i: half(i, A, 'completion_tokens'))
        dear = max(ids, key=lambda i: half(i, A, 'completion_tokens'))
        acc_best = max(ids, key=lambda i: half(i, A, 'score'))
        res['avg_tok'].append(mean(half(i, B, 'completion_tokens') for i in ids))
        res['cheap_tok'].append(half(cheap, B, 'completion_tokens'))
        res['dear_tok'].append(half(dear, B, 'completion_tokens'))
        res['avg_acc'].append(mean(half(i, B, 'score') for i in ids))
        res['cheap_acc'].append(half(cheap, B, 'score'))
        res['dear_acc'].append(half(dear, B, 'score'))
        res['accbest_acc'].append(half(acc_best, B, 'score'))
        res['p0_tok'].append(half(byc[c][0], B, 'completion_tokens'))
        res['p0_acc'].append(half(byc[c][0], B, 'score'))
        # in-sample (naive) gap for comparison
        res['naive_cheap'].append(min(vt[i] for i in ids)); res['naive_dear'].append(max(vt[i] for i in ids))
    print('\nBest-vs-worst phrasing per class. Selected on seeds 1-2, evaluated on seeds 3-5 (n classes = %d)' % len(cls))
    table([
        ['average phrasing', f"{mean(res['avg_tok']):.0f}", f"{100*mean(res['avg_acc']):.1f}"],
        ['original p0', f"{mean(res['p0_tok']):.0f}", f"{100*mean(res['p0_acc']):.1f}"],
        ['cheapest phrasing (picked on other seeds)', f"{mean(res['cheap_tok']):.0f}", f"{100*mean(res['cheap_acc']):.1f}"],
        ['dearest phrasing (picked on other seeds)', f"{mean(res['dear_tok']):.0f}", f"{100*mean(res['dear_acc']):.1f}"],
        ['most accurate phrasing (picked on other seeds)', '-', f"{100*mean(res['accbest_acc']):.1f}"],
        ['naive in-sample min / max of 5-seed means', f"{mean(res['naive_cheap']):.0f} / {mean(res['naive_dear']):.0f}", '-'],
    ], ['choice', 'think tokens', 'think acc'])
    idx = {c: k for k, c in enumerate(cls)}
    def gap(ps):
        ks = [idx[c] for p in ps for c in cls_by_prob[p]]
        return mean(res['cheap_tok'][k] for k in ks) / mean(res['avg_tok'][k] for k in ks)
    print('cheapest/average token ratio (held-out seeds): %.3f CI %s' % (gap(D.problems), fmt_ci(boot_ci(D.problems, gap), d=3)))
    def gapa(ps):
        ks = [idx[c] for p in ps for c in cls_by_prob[p]]
        return mean(res['cheap_acc'][k] - res['avg_acc'][k] for k in ks)
    print('cheapest minus average accuracy (held-out seeds): %+.1f pts CI %s' % (100 * gapa(D.problems), fmt_ci(boot_ci(D.problems, gapa), pct=True)))

    # ---- is the cheap phrasing predictable from text features? within-class deviations ----
    feats = {i: text_feats(D.variants[i]['text']) for i in D.ids}
    for i in D.ids:
        feats[i]['prompt_tokens'] = pt[i]
        feats[i]['nothink_tokens'] = ntt[i]
        feats[i]['nothink0_tokens'] = D.nt0[i]['completion_tokens']
    lt = {i: mean(math.log(r['completion_tokens']) for r in D.think[i]) for i in D.ids}
    print('\nWithin-class correlation: feature deviation vs log think-token deviation / think-accuracy deviation (n variants = %d)' % len(D.ids))
    rows = []
    for f in list(next(iter(feats.values()))):
        xs, ys, zs = [], [], []
        for c in cls:
            ids = D.by_class[c]
            mf = mean(feats[i][f] for i in ids); ml = mean(lt[i] for i in ids); ma = mean(va[i] for i in ids)
            for i in ids:
                xs.append(feats[i][f] - mf); ys.append(lt[i] - ml); zs.append(va[i] - ma)
        rows.append([f, f"{pearson(xs, ys):+.3f}", f"{spearman(xs, ys):+.3f}", f"{pearson(xs, zs):+.3f}"])
    table(rows, ['feature', 'pearson vs log tok', 'spearman vs log tok', 'pearson vs acc'])

    # pairwise rule: within a class, pick the phrasing with the smallest feature; tokens vs average (tune/test split)
    tune, test = D.split()
    print('\nRule "pick the phrasing with min/max feature" -> think tokens relative to class average (tune half | test half)')
    rows = []
    for f in list(next(iter(feats.values()))):
        out = []
        for part in (tune, test):
            for sign in (1, -1):
                num = den = 0.0; acc = []
                for c in cls:
                    if prob_of[c] not in part:
                        continue
                    ids = D.by_class[c]
                    pick = min(ids, key=lambda i: (sign * feats[i][f], i))
                    num += vt[pick]; den += mean(vt[i] for i in ids)
                    acc.append(va[pick] - mean(va[i] for i in ids))
                out.append((num / den, 100 * mean(acc)))
        rows.append([f] + [f"{r:.3f} ({a:+.1f})" for r, a in out])
    table(rows, ['feature', 'tune: min', 'tune: max', 'test: min', 'test: max'])
