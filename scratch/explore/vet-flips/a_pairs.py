"""Kill-test (a): greedy-pair disagreement vs sampled-pair disagreement as an error detector and as an escalation gate.
MMLU-Pro stage-B data: two greedy no-think runs (T=0), three sampled no-think runs (T=0.7), five thinking runs (cap 8192).
Every (served, probe) ordered pair of a kind is one weighted sub-item; bootstrap resamples problems (120)."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import itertools

task = sys.argv[1] if len(sys.argv) > 1 else 'mmlupro'
var, runs = load_votedata(task)
items = collections.defaultdict(list)   # problem -> variants
nvar = 0
for vid, v in var.items():
    R = runs.get(vid)
    if not R: continue
    g, s, t = R['nothink0'], R['nothink'], R['think']
    if len(s) < 3 or len(t) < 1: continue
    if task == 'mmlupro' and len(g) < 2: continue
    items[v['problem']].append({'id': vid, 'g': g, 's': s, 't': t}); nvar += 1
print('task %s: %d variants with complete runs, %d problems' % (task, nvar, len(items)))

def orders(it, kind):
    g, s = it['g'], it['s']
    if kind == 'GG': return [(g[0], g[1]), (g[1], g[0])]
    if kind == 'SS': return [(a, b) for a, b in itertools.permutations(s, 2)]
    if kind == 'GS': return [(a, b) for a in g for b in s]      # serve greedy, probe = one sample
    if kind == 'SG': return [(b, a) for a in g for b in s]      # serve sample, probe = greedy
KINDS = ['GG', 'SS', 'GS', 'SG'] if task == 'mmlupro' else ['SS', 'GS', 'SG']

def tok(r): return r['completion_tokens']
def gs(r): return gpu_cost(r['prompt_tokens'], r['completion_tokens'])

def kind_stats(its, kind, notrunc=False):
    """returns dict of stats for one kind."""
    W = n_agree = acc = acc_ag = n_dis = acc_dis = 0.0
    wrong = wrong_dis = right = right_dis = 0.0
    pol = pol_nf = tokens = gpus = base_tok = base_gpu = think_acc = think_tok = think_gpu = 0.0
    for it in its:
        os_ = orders(it, kind); w = 1.0 / len(os_)
        th = it['t'][0]
        for a, b in os_:
            if notrunc and (a['finish_reason'] == 'length' or b['finish_reason'] == 'length'): continue
            dis = a['answer'] != b['answer']; sc = a['score']
            W += w; acc += w * sc
            if dis: n_dis += w; acc_dis += w * sc
            else: n_agree += w; acc_ag += w * sc
            if sc: right += w; right_dis += w * dis
            else: wrong += w; wrong_dis += w * dis
            th_sc = th['score'] if th['finish_reason'] != 'length' else sc      # truncated thinking: fall back to the served no-think answer
            pol += w * (th_sc if dis else sc); pol_nf += w * (th['score'] if dis else sc)
            tokens += w * (tok(a) + tok(b) + (tok(th) if dis else 0)); gpus += w * (gs(a) + gs(b) + (gs(th) if dis else 0))
            base_tok += w * tok(a); base_gpu += w * gs(a)
            think_acc += w * th_sc; think_tok += w * tok(th); think_gpu += w * gs(th)
    tpr = wrong_dis / wrong if wrong else float('nan'); fpr = right_dis / right if right else float('nan')
    return {'n': W, 'acc': acc / W, 'cov': n_agree / W, 'acc_ag': acc_ag / n_agree, 'acc_dis': acc_dis / n_dis if n_dis else float('nan'),
            'auc': 0.5 + 0.5 * (tpr - fpr), 'tpr': tpr, 'fpr': fpr, 'pol': pol / W, 'pol_nf': pol_nf / W, 'tok': tokens / W, 'gpu': gpus / W,
            'base_tok': base_tok / W, 'base_gpu': base_gpu / W, 'think': think_acc / W, 'think_tok': think_tok / W, 'think_gpu': think_gpu / W,
            'rand': (n_agree / W) * (acc / W) + (n_dis / W) * (think_acc / W)}
KEYS = ['acc', 'cov', 'acc_ag', 'acc_dis', 'auc', 'tpr', 'fpr', 'pol', 'pol_nf', 'rand', 'think', 'tok', 'gpu', 'base_tok', 'base_gpu', 'think_tok', 'think_gpu']

def stat_all(its):
    out = []
    for k in KINDS:
        d = kind_stats(its, k); out.extend(d[x] for x in KEYS)
    return tuple(out)
res = boot(items, stat_all)
idx = {(k, x): i for i, (k, x) in enumerate((k, x) for k in KINDS for x in KEYS)}
LAB = {'GG': 'two greedy runs (T=0)', 'SS': 'two sampled runs (T=0.7)', 'GS': 'greedy served, sample as probe', 'SG': 'sample served, greedy as probe'}
print('\n== detector quality (served = first run of the pair; signal = the two extracted answers differ); 95% CI by cluster bootstrap over problems')
for k in KINDS:
    g = lambda x: res[idx[(k, x)]]
    print('%-32s served acc %s | agree share %s | acc when agree %s | acc when differ %s' % (LAB[k], fmt(g('acc')), fmt(g('cov')), fmt(g('acc_ag')), fmt(g('acc_dis'))))
    print('%-32s AUC for "served answer wrong" %s | errors flagged (TPR) %s | right answers flagged (FPR) %s' % ('', fmt(g('auc'), 1, 3), fmt(g('tpr')), fmt(g('fpr'))))
print('\n== policy "pair agrees -> serve the no-think answer, else one thinking run (seed 1, cap 8192; truncated thinking falls back to the no-think answer)"')
print('%-32s %-18s %-18s %-18s %-20s %-20s' % ('pair', 'accuracy', 'same esc. at random', 'no fallback', 'tokens / request', 'GPU-s / request (k=12)'))
for k in KINDS:
    g = lambda x: res[idx[(k, x)]]
    print('%-32s %-18s %-18s %-18s %-20s %-20s' % (LAB[k], fmt(g('pol')), fmt(g('rand')), fmt(g('pol_nf')), fmt(g('tok'), 1, 0), fmt(g('gpu'), 1, 2)))
k = KINDS[0]; g = lambda x: res[idx[(k, x)]]
print('%-32s %-18s %-18s %-18s %-20s %-20s' % ('always think (+fallback)', fmt(g('think')), '', '', fmt(g('think_tok'), 1, 0), fmt(g('think_gpu'), 1, 2)))
for k in KINDS[:2]:
    g = lambda x: res[idx[(k, x)]]
    print('%-32s %-18s %-18s %-18s %-20s %-20s' % ('one run: ' + ('greedy' if k[0] == 'G' else 'sampled'), fmt(g('acc')), '', '', fmt(g('base_tok'), 1, 0), fmt(g('base_gpu'), 1, 2)))

# paired differences
def diff(k1, k2):
    def st(its):
        a, b = kind_stats(its, k1), kind_stats(its, k2)
        return tuple(a[x] - b[x] for x in ['auc', 'cov', 'acc_ag', 'acc_dis', 'tpr', 'fpr', 'pol', 'tok', 'gpu', 'acc']) + ((a['pol'] - a['rand']) - (b['pol'] - b['rand']), a['pol'] - a['rand'], b['pol'] - b['rand'], a['pol'] - a['think'], b['pol'] - b['think'])
    r = boot(items, st)
    print('\n== paired difference %s minus %s (cluster bootstrap over problems)' % (LAB[k1], LAB[k2]))
    names = ['AUC', 'agree share (pts)', 'acc when agree (pts)', 'acc when differ (pts)', 'TPR (pts)', 'FPR (pts)', 'policy accuracy (pts)', 'policy tokens', 'policy GPU-s', 'served accuracy (pts)', 'gate value over random escalation, difference (pts)',
             'gate value over random escalation: first (pts)', 'gate value over random escalation: second (pts)', 'policy minus always-think: first (pts)', 'policy minus always-think: second (pts)']
    for nme, x in zip(names, r):
        if nme == 'AUC': print('   %-52s %s' % (nme, fmt(x, 1, 3, True)))
        elif 'tokens' in nme: print('   %-52s %s' % (nme, fmt(x, 1, 0, True)))
        elif 'GPU' in nme: print('   %-52s %s' % (nme, fmt(x, 1, 2, True)))
        else: print('   %-52s %s' % (nme, fmt(x, 100, 1, True)))
if task == 'mmlupro':
    diff('GG', 'SS'); diff('GG', 'GS'); diff('GS', 'SS')
else:
    diff('GS', 'SS')

if task == 'mmlupro':
    # how much of the greedy signal is truncated (looping) runs?
    print('\n== greedy pairs: role of truncated runs (finish_reason=length at 4096 tokens)')
    alls = [it for p in items.values() for it in p]
    c = collections.Counter()
    for it in alls:
        g = it['g']; tr = (g[0]['finish_reason'] == 'length') + (g[1]['finish_reason'] == 'length'); dis = g[0]['answer'] != g[1]['answer']
        c[(tr, dis)] += 1
    for tr in (0, 1, 2):
        print('   truncated runs in pair = %d: n=%d, answer differs in %d' % (tr, c[(tr, True)] + c[(tr, False)], c[(tr, True)]))
    def st(its):
        a, b = kind_stats(its, 'GG', True), kind_stats(its, 'SS', True)
        return (a['auc'], a['cov'], a['acc_ag'], a['acc_dis'], b['auc'], b['cov'], b['acc_ag'], b['acc_dis'], a['auc'] - b['auc'])
    r = boot(items, st)
    print('   pairs without any truncated run: GG AUC %s, agree share %s, acc agree %s, acc differ %s' % (fmt(r[0], 1, 3), fmt(r[1]), fmt(r[2]), fmt(r[3])))
    print('                                    SS AUC %s, agree share %s, acc agree %s, acc differ %s' % (fmt(r[4], 1, 3), fmt(r[5]), fmt(r[6]), fmt(r[7])))
    print('                                    AUC difference GG - SS %s' % fmt(r[8], 1, 3, True))
    # 2x2: does a greedy flip add information beyond a sampled disagreement (s1 vs s2)?
    print('\n== 2x2: greedy pair (g1,g2) x sampled pair (s1,s2); cell = n, accuracy of g1, accuracy of s1')
    cell = collections.defaultdict(list)
    for it in alls:
        g, s = it['g'], it['s']
        cell[(g[0]['answer'] != g[1]['answer'], s[0]['answer'] != s[1]['answer'])].append((g[0]['score'], s[0]['score'], it['t'][0]['score']))
    for gd in (False, True):
        for sd in (False, True):
            x = cell[(gd, sd)]
            print('   greedy %-7s sampled %-7s n=%3d  acc g1 %.1f  acc s1 %.1f  acc think seed1 %.1f' % ('differ' if gd else 'agree', 'differ' if sd else 'agree', len(x), 100 * mean(a for a, _, _ in x), 100 * mean(b for _, b, _ in x), 100 * mean(c for _, _, c in x)))
    n_g = sum(len(cell[(True, sd)]) for sd in (False, True)); both = len(cell[(True, True)]); n_s = sum(len(cell[(gd, True)]) for gd in (False, True))
    print('   P(sampled pair differs | greedy pair differs) = %.1f%% (n=%d); P(sampled differs | greedy agrees) = %.1f%%; P(greedy differs | sampled differs) = %.1f%% (n=%d)' % (
        100 * both / n_g, n_g, 100 * len(cell[(False, True)]) / (len(alls) - n_g), 100 * both / n_s, n_s))

# number of repeats on sampled runs: 2 vs 3
print('\n== number of sampled repeats (served = s1): 2 runs (s1,s2) vs 3 runs (unanimous or not)')
def rep(its):
    out = []
    for nrep in (2, 3):
        W = ag = acc_ag = wrong = wrong_d = right = right_d = pol = tk = gp = 0.0
        for it in its:
            s = it['s']; th = it['t'][0]
            for perm in itertools.permutations(s, nrep):
                w = 1.0 / math.perm(3, nrep); a = perm[0]; dis = len({r['answer'] for r in perm}) > 1; sc = a['score']
                W += w; ag += w * (not dis); acc_ag += w * sc * (not dis)
                if sc: right += w; right_d += w * dis
                else: wrong += w; wrong_d += w * dis
                th_sc = th['score'] if th['finish_reason'] != 'length' else sc
                pol += w * (th_sc if dis else sc); tk += w * (sum(tok(r) for r in perm) + (tok(th) if dis else 0)); gp += w * (sum(gs(r) for r in perm) + (gs(th) if dis else 0))
        # with 3 runs also: majority served
            pass
        out += [ag / W, acc_ag / ag, 0.5 + 0.5 * (wrong_d / wrong - right_d / right), wrong_d / wrong, pol / W, tk / W, gp / W]
    return tuple(out)
r = boot(items, rep)
for i, nrep in enumerate((2, 3)):
    x = r[7 * i: 7 * i + 7]
    print('   %d runs: agree share %s | acc when all agree %s | AUC %s | errors flagged %s | policy acc %s | tokens %s | GPU-s %s' % (nrep, fmt(x[0]), fmt(x[1]), fmt(x[2], 1, 3), fmt(x[3]), fmt(x[4]), fmt(x[5], 1, 0), fmt(x[6], 1, 2)))
