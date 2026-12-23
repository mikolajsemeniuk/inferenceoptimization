"""Extras on MMLU-Pro stage B: (1) is the greedy flip just a thinned sampling disagreement? likelihood ratios and the ROC chord;
(2) three runs: greedy,greedy,sample vs three samples; (3) flip rate by phrasing; (4) length and truncation of greedy outputs by flip;
(5) single-run baselines a reviewer will ask for: output length of one run as a predictor of the flip and of a wrong answer."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import itertools
var, runs = load_votedata('mmlupro')
items = collections.defaultdict(list)
for vid, v in var.items():
    R = runs.get(vid)
    if not R or len(R['nothink0']) < 2 or len(R['nothink']) < 3: continue
    items[v['problem']].append({'g': R['nothink0'], 's': R['nothink'], 't': R['think'], 'ph': v['phrasing']})
def rates(its, kind):
    wr = wr_d = rt = rt_d = 0.0
    for it in its:
        os_ = [(it['g'][0], it['g'][1]), (it['g'][1], it['g'][0])] if kind == 'GG' else list(itertools.permutations(it['s'], 2))
        for a, b in os_:
            w = 1 / len(os_); dis = a['answer'] != b['answer']
            if a['score']: rt += w; rt_d += w * dis
            else: wr += w; wr_d += w * dis
    return wr_d / wr, rt_d / rt, wr / (wr + rt)
def st(its):
    tg, fg, pw = rates(its, 'GG'); ts, fs, pws = rates(its, 'SS')
    lrg, lrs = tg / fg, ts / fs
    chord = ts * fg / fs                  # TPR of the sampled detector thinned at random to the greedy FPR
    return (lrg, lrs, lrg - lrs, tg - chord, (1 - tg) / (1 - fg), (1 - ts) / (1 - fs))
r = boot(items, st)
print('== 1. greedy flip vs sampled disagreement as evidence')
print('   positive likelihood ratio (TPR/FPR): greedy %s, sampled %s, difference %s' % (fmt(r[0], 1, 2), fmt(r[1], 1, 2), fmt(r[2], 1, 2, True)))
print('   greedy TPR minus the TPR of the sampled detector thinned at random to the same FPR: %s points' % fmt(r[3], 100, 1, True))
print('   negative likelihood ratio ((1-TPR)/(1-FPR), lower is better): greedy %s, sampled %s' % (fmt(r[4], 1, 2), fmt(r[5], 1, 2)))

print('\n== 2. three runs, served = first: (g1,g2,s) vs (s,s,s) vs (g,s,s); signal = not all three answers equal')
def tri(its):
    out = []
    for kind in ('GGS', 'SSS', 'GSS'):
        W = ag = acc_ag = wr = wr_d = rt = rt_d = 0.0
        for it in its:
            g, s = it['g'], it['s']
            if kind == 'GGS': os_ = [(a, b, c) for a, b in ((g[0], g[1]), (g[1], g[0])) for c in s]
            elif kind == 'SSS': os_ = list(itertools.permutations(s, 3))
            else: os_ = [(a, b, c) for a in g for b, c in itertools.combinations(s, 2)]
            for tr in os_:
                w = 1 / len(os_); dis = len({x['answer'] for x in tr}) > 1; sc = tr[0]['score']
                W += w; ag += w * (not dis); acc_ag += w * sc * (not dis)
                if sc: rt += w; rt_d += w * dis
                else: wr += w; wr_d += w * dis
        out += [ag / W, acc_ag / ag, 0.5 + 0.5 * (wr_d / wr - rt_d / rt)]
    out.append(out[2] - out[5])
    return tuple(out)
r = boot(items, tri)
for i, k in enumerate(('greedy, greedy, sample', 'three samples', 'greedy, two samples')):
    print('   %-24s all agree %s | acc when all agree %s | AUC %s' % (k, fmt(r[3 * i]), fmt(r[3 * i + 1]), fmt(r[3 * i + 2], 1, 3)))
print('   AUC (greedy, greedy, sample) minus (three samples): %s' % fmt(r[9], 1, 3, True))

print('\n== 3. greedy flip rate by phrasing (0 = original wording)')
for ph in range(4):
    its = [it for p in items.values() for it in p if it['ph'] == ph]
    k = sum(it['g'][0]['answer'] != it['g'][1]['answer'] for it in its); t = sum(it['g'][0]['content'] != it['g'][1]['content'] for it in its)
    print('   phrasing %d: n=%d, text differs %.1f%%, answer differs %.1f%%' % (ph, len(its), 100 * t / len(its), 100 * k / len(its)))

print('\n== 4. greedy outputs: length and truncation by flip')
alls = [it for p in items.values() for it in p]
for dis in (False, True):
    x = [it for it in alls if (it['g'][0]['answer'] != it['g'][1]['answer']) == dis]
    print('   pair %s: n=%d, mean tokens of a greedy run %.0f, median %.0f, share of runs at the 4096 cap %.1f%%, empty answer %.1f%%' % ('differs' if dis else 'agrees', len(x), mean(g['completion_tokens'] for it in x for g in it['g']),
          median([g['completion_tokens'] for it in x for g in it['g']]), 100 * mean(g['finish_reason'] == 'length' for it in x for g in it['g']), 100 * mean(g['answer'] == '' for it in x for g in it['g'])))

print('\n== 5. single-run baselines (no repeat): output length of greedy run 1')
def base(its):
    fl = [it['g'][0]['completion_tokens'] for it in its if it['g'][0]['answer'] != it['g'][1]['answer']]
    nf = [it['g'][0]['completion_tokens'] for it in its if it['g'][0]['answer'] == it['g'][1]['answer']]
    w = [it['g'][0]['completion_tokens'] for it in its if not it['g'][0]['score']]; rgt = [it['g'][0]['completion_tokens'] for it in its if it['g'][0]['score']]
    wf = [float(it['g'][0]['answer'] != it['g'][1]['answer']) for it in its if not it['g'][0]['score']]; rf = [float(it['g'][0]['answer'] != it['g'][1]['answer']) for it in its if it['g'][0]['score']]
    sw = [it['s'][0]['completion_tokens'] for it in its if not it['s'][0]['score']]; sr = [it['s'][0]['completion_tokens'] for it in its if it['s'][0]['score']]
    return (auc(fl, nf), auc(w, rgt), auc(wf, rf), auc(sw, sr))
r = boot(items, base)
print('   length of run 1 -> the pair flips: AUC %s' % fmt(r[0], 1, 3))
print('   length of run 1 -> run 1 wrong: AUC %s (the flip itself: %s); length of one sampled run -> that run wrong: %s' % (fmt(r[1], 1, 3), fmt(r[2], 1, 3), fmt(r[3], 1, 3)))
