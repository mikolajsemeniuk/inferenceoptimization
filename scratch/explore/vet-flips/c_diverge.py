"""Kill-test (c): where do two greedy runs first diverge, is early divergence more predictive of a wrong answer,
and is the flip rate higher where thinking helps? MMLU-Pro stage-B data (two greedy runs per variant)."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
var, runs = load_votedata('mmlupro')
items = collections.defaultdict(list)
for vid, v in var.items():
    R = runs.get(vid)
    if not R or len(R['nothink0']) < 2 or len(R['nothink']) < 3: continue
    g = R['nothink0']; a, b = g[0], g[1]
    k = first_div(a['content'], b['content']); same = a['content'] == b['content']
    tpc = a['completion_tokens'] / max(len(a['content']), 1)       # tokens per char of run 1
    s = R['nothink']
    ks = first_div(s[0]['content'], s[1]['content'])
    th = R['think']
    items[v['problem']].append({
        'same': same, 'pos_tok': k * tpc, 'rel': k / max(1, min(len(a['content']), len(b['content']))),
        'dis': a['answer'] != b['answer'], 'w1': 1 - a['score'], 'w2': 1 - b['score'], 'trunc': a['finish_reason'] == 'length' or b['finish_reason'] == 'length',
        'len1': a['completion_tokens'], 'len2': b['completion_tokens'],
        's_rel': ks / max(1, min(len(s[0]['content']), len(s[1]['content']))), 's_tok': ks * s[0]['completion_tokens'] / max(len(s[0]['content']), 1),
        's_dis': s[0]['answer'] != s[1]['answer'], 's_same': s[0]['content'] == s[1]['content'], 'sw1': 1 - s[0]['score'],
        'think_acc': mean(t['score'] for t in th), 'think_fin_acc': mean([t['score'] for t in th if t['finish_reason'] != 'length'] or [float('nan')]),
        'nothink_acc': mean(x['score'] for x in s), 'think_len': median([t['completion_tokens'] for t in th]), 'think_trunc': mean(t['finish_reason'] == 'length' for t in th),
        'g_acc': (a['score'] + b['score']) / 2,
    })
alls = [it for p in items.values() for it in p]; n = len(alls)
print('n variants %d, problems %d' % (n, len(items)))
r = boot(items, lambda its: (mean(not i['same'] for i in its), mean(i['dis'] for i in its), mean(not i['s_same'] for i in its), mean(i['s_dis'] for i in its)))
print('greedy pair: text differs %s, answer differs %s | sampled pair (s1,s2): text differs %s, answer differs %s' % tuple(fmt(x) for x in r))
dv = [i for i in alls if not i['same']]
print('\n== first divergence of the two greedy texts (pairs whose text differs, n=%d)' % len(dv))
q = lambda xs, p: sorted(xs)[int(p * (len(xs) - 1))]
print('   token position: p10 %.0f, p25 %.0f, median %.0f, p75 %.0f, p90 %.0f; relative to the shorter text: p25 %.2f, median %.2f, p75 %.2f' % (
    q([i['pos_tok'] for i in dv], .1), q([i['pos_tok'] for i in dv], .25), q([i['pos_tok'] for i in dv], .5), q([i['pos_tok'] for i in dv], .75), q([i['pos_tok'] for i in dv], .9),
    q([i['rel'] for i in dv], .25), q([i['rel'] for i in dv], .5), q([i['rel'] for i in dv], .75)))
sv = [i for i in alls if not i['s_same']]
print('   sampled pair for comparison: median token position %.0f, relative %.2f' % (q([i['s_tok'] for i in sv], .5), q([i['s_rel'] for i in sv], .5)))
print('\n== accuracy of greedy run 1 and answer-flip rate by divergence position (absolute tokens)')
print('   %-28s %5s %12s %14s %12s' % ('bucket', 'n', 'answer flips', 'acc of run 1', 'think acc'))
def bucket(i):
    if i['same']: return '0 identical text'
    t = i['pos_tok']
    return '4 diverge at < 10 tok' if t < 10 else '3 diverge at 10-30 tok' if t < 30 else '2 diverge at 30-100 tok' if t < 100 else '1 diverge at >= 100 tok'
bk = collections.defaultdict(list)
for i in alls: bk[bucket(i)].append(i)
for b in sorted(bk):
    x = bk[b]; print('   %-28s %5d %11.1f%% %13.1f%% %11.1f%%' % (b[2:], len(x), 100 * mean(i['dis'] for i in x), 100 * mean(1 - i['w1'] for i in x), 100 * mean(i['think_acc'] for i in x)))
print('\n== same by relative position (share of the shorter text before the first difference)')
def rb(i):
    if i['same']: return '0 identical text'
    t = i['rel']
    return '4 first 10%' if t < .1 else '3 10-30%' if t < .3 else '2 30-60%' if t < .6 else '1 after 60%'
bk = collections.defaultdict(list)
for i in alls: bk[rb(i)].append(i)
for b in sorted(bk):
    x = bk[b]; print('   %-28s %5d %11.1f%% %13.1f%% %11.1f%%' % (b[2:], len(x), 100 * mean(i['dis'] for i in x), 100 * mean(1 - i['w1'] for i in x), 100 * mean(i['think_acc'] for i in x)))

def aucs(its):
    w = [i for i in its if i['w1']]; rgt = [i for i in its if not i['w1']]
    sc_pos = lambda i: -1e9 if i['same'] else -i['pos_tok']           # earlier divergence = more suspicious; identical = least
    sc_rel = lambda i: -1e9 if i['same'] else -i['rel']
    sc_comb = lambda i: 2e9 if i['dis'] else sc_pos(i)                # answer flip first, then divergence position
    sc_txt = lambda i: 0 if i['same'] else 1
    sc_len = lambda i: i['len1']
    dvv = [i for i in its if not i['same']]
    wd = [i for i in dvv if i['w1']]; rd = [i for i in dvv if not i['w1']]
    fl = [i for i in dvv if i['dis']]; nf = [i for i in dvv if not i['dis']]
    sw = [i for i in its if i['sw1']]; sr = [i for i in its if not i['sw1']]
    return (auc([i['dis'] for i in w], [i['dis'] for i in rgt]), auc([sc_txt(i) for i in w], [sc_txt(i) for i in rgt]), auc([sc_pos(i) for i in w], [sc_pos(i) for i in rgt]),
            auc([sc_rel(i) for i in w], [sc_rel(i) for i in rgt]), auc([sc_comb(i) for i in w], [sc_comb(i) for i in rgt]),
            auc([sc_pos(i) for i in wd], [sc_pos(i) for i in rd]), auc([sc_pos(i) for i in fl], [sc_pos(i) for i in nf]), auc([sc_rel(i) for i in fl], [sc_rel(i) for i in nf]),
            auc([sc_len(i) for i in w], [sc_len(i) for i in rgt]),
            auc([i['s_dis'] for i in sw], [i['s_dis'] for i in sr]),
            auc([sc_comb(i) for i in w], [sc_comb(i) for i in rgt]) - auc([i['s_dis'] for i in sw], [i['s_dis'] for i in sr]))
r = boot(items, aucs)
names = ['answer flip (binary) -> run 1 wrong', 'text differs (binary) -> run 1 wrong', 'earlier divergence (tokens; identical = safest) -> run 1 wrong', 'earlier divergence (relative) -> run 1 wrong',
         'answer flip, then divergence position -> run 1 wrong', 'among diverged pairs: earlier divergence -> run 1 wrong', 'among diverged pairs: earlier divergence (tokens) -> answer flips',
         'among diverged pairs: earlier divergence (relative) -> answer flips', 'length of run 1 (tokens) -> run 1 wrong (one run, no repeat)', 'sampled pair: answer differs -> s1 wrong',
         'best greedy score (flip + position) minus sampled pair']
print('\n== AUC (cluster bootstrap over problems)')
for nme, x in zip(names, r): print('   %-66s %s' % (nme, fmt(x, 1, 3, 'minus' in nme)))

print('\n== is the flip rate higher where thinking helps? (gain = mean of 5 thinking seeds minus mean of 3 sampled no-think runs; independent of the greedy pair)')
def grp(i):
    d = i['think_acc'] - i['nothink_acc']
    return '1 thinking helps (gain > +0.3)' if d > .3 else '3 thinking hurts (gain < -0.3)' if d < -.3 else '2 no clear gain'
bk = collections.defaultdict(list)
for i in alls: bk[grp(i)].append(i)
for b in sorted(bk):
    x = bk[b]; print('   %-34s n=%3d greedy flip %5.1f%% | sampled flip %5.1f%% | greedy acc %5.1f%% | no-think sampled acc %5.1f%% | think acc %5.1f%%' % (
        b[2:], len(x), 100 * mean(i['dis'] for i in x), 100 * mean(i['s_dis'] for i in x), 100 * mean(i['g_acc'] for i in x), 100 * mean(i['nothink_acc'] for i in x), 100 * mean(i['think_acc'] for i in x)))
def helps(its):
    pos = [i for i in its if i['think_acc'] - i['nothink_acc'] > .3]; neg = [i for i in its if not (i['think_acc'] - i['nothink_acc'] > .3)]
    return (auc([i['dis'] for i in pos], [i['dis'] for i in neg]), auc([i['s_dis'] for i in pos], [i['s_dis'] for i in neg]),
            mean(i['dis'] for i in pos) - mean(i['dis'] for i in neg), mean(i['s_dis'] for i in pos) - mean(i['s_dis'] for i in neg))
r = boot(items, helps)
print('   AUC for "thinking helps": greedy flip %s, sampled flip %s; flip-rate difference helps minus rest: greedy %s, sampled %s' % (fmt(r[0], 1, 3), fmt(r[1], 1, 3), fmt(r[2], 100, 1, True), fmt(r[3], 100, 1, True)))
print('\n== flip rate by thinking length of the question (median over 5 seeds, cap 8192)')
bk = collections.defaultdict(list)
for i in alls:
    t = i['think_len']; bk['1 < 1000' if t < 1000 else '2 1000-2000' if t < 2000 else '3 2000-4000' if t < 4000 else '4 4000-8191' if t < 8190 else '5 at cap'].append(i)
for b in sorted(bk):
    x = bk[b]; print('   think tokens %-12s n=%3d greedy flip %5.1f%% | sampled flip %5.1f%% | greedy acc %5.1f%% | think acc %5.1f%% | gain %+5.1f' % (
        b[2:], len(x), 100 * mean(i['dis'] for i in x), 100 * mean(i['s_dis'] for i in x), 100 * mean(i['g_acc'] for i in x), 100 * mean(i['think_acc'] for i in x), 100 * (mean(i['think_acc'] for i in x) - mean(i['nothink_acc'] for i in x))))
def rho(its):
    def sp(xs, ys):
        def rk(v):
            o = sorted(range(len(v)), key=lambda j: v[j]); r = [0.0] * len(v); j = 0
            while j < len(o):
                k = j
                while k + 1 < len(o) and v[o[k + 1]] == v[o[j]]: k += 1
                for m in range(j, k + 1): r[o[m]] = (j + k) / 2
                j = k + 1
            return r
        a, b = rk(xs), rk(ys); ma, mb = mean(a), mean(b)
        num = sum((x - ma) * (y - mb) for x, y in zip(a, b)); den = math.sqrt(sum((x - ma) ** 2 for x in a) * sum((y - mb) ** 2 for y in b))
        return num / den if den else float('nan')
    return (sp([i['dis'] for i in its], [i['think_len'] for i in its]), sp([i['s_dis'] for i in its], [i['think_len'] for i in its]))
r = boot(items, rho)
print('   Spearman(flip, thinking length): greedy %s, sampled %s' % (fmt(r[0], 1, 2, True), fmt(r[1], 1, 2, True)))
