"""Rebound in detail: after a forced cut of thinking, does the answer restart (clean write-up) or leak (thinking continues in the answer channel)?"""
import sys, os, json; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib, reg
from collections import Counter, defaultdict
BS = ['b128', 'b256', 'b512', 'b1024', 'b2048', 'estimate']
out = {}   # task -> run -> id -> dict(mode, capped, ...), saved for later scripts
for t in ['gsm8k', 'math500', 'mmlupro']:
    full = {r['id']: r for r in lib.full('think', t)}; b0 = {r['id']: r for r in lib.full('b0', t)}
    print('\n=====', t)
    print('  %-9s %4s %6s | %-27s | %-34s | %-34s' % ('budget', 'n', 'capped', 'capped: leak%  restart%', 'RESTART acc / ans tok med / total med', 'LEAK    acc / ans tok med / total med'))
    ev = []
    for b in BS:
        rows = lib.full(b, t); rec = {}
        for r in rows:
            bud = int(r['note'].split('budget=')[1]) if 'budget=' in r.get('note', '') else 0
            think_on = 'think=true' in r.get('note', '')
            capped = think_on and bud > 0 and r['reasoning_tokens'] >= bud - 2
            m = reg.mode(r['content']) if r['content'] else 'empty'
            at = r['completion_tokens'] - r['reasoning_tokens']
            lk, tot = reg.leak_chars(r['content'])
            rec[r['id']] = dict(mode=m, capped=capped, bud=bud, at=at, ct=r['completion_tokens'], rt=r['reasoning_tokens'], score=r['score'], fin=r['finish_reason'],
                                leak_tok=at * lk / tot, tail=r['reasoning'][-80:], fullrt=full[r['id']]['reasoning_tokens'], fullct=full[r['id']]['completion_tokens'],
                                b0ct=b0[r['id']]['completion_tokens'], b0score=b0[r['id']]['score'], fullscore=full[r['id']]['score'])
        out.setdefault(t, {})[b] = rec
        C = [x for x in rec.values() if x['capped']]
        L = [x for x in C if x['mode'] == 'leak']; R = [x for x in C if x['mode'] == 'restart']
        def s(X): return '%5.1f / %5.0f / %5.0f (n=%3d)' % (100 * lib.mean([x['score'] for x in X]), lib.median([x['at'] for x in X]), lib.median([x['ct'] for x in X]), len(X)) if X else '-'
        print('  %-9s %4d %6d | leak %5.1f%%  restart %5.1f%% | %-34s | %-34s' % (b, len(rec), len(C), 100 * len(L) / max(len(C), 1), 100 * len(R) / max(len(C), 1), s(R), s(L)))
        if b != 'estimate': ev += [(i, b, x) for i, x in rec.items() if x['capped']]
    # reference
    print('  reference medians: b0 total=%d  full-think total=%d (thinking %d, answer %d)' % (lib.median([r['completion_tokens'] for r in b0.values()]),
          lib.median([r['completion_tokens'] for r in full.values()]), lib.median([r['reasoning_tokens'] for r in full.values()]),
          lib.median([r['completion_tokens'] - r['reasoning_tokens'] for r in full.values()])))
    # conservation: in leak mode, thinking + leaked thinking vs full thinking
    L = [x for _, _, x in ev if x['mode'] == 'leak' and x['fin'] == 'stop' and x['fullrt'] < 16000]
    R = [x for _, _, x in ev if x['mode'] == 'restart' and x['fin'] == 'stop' and x['fullrt'] < 16000]
    if L:
        rat = [(x['rt'] + x['leak_tok']) / max(x['fullrt'], 1) for x in L]
        print('  conservation (leak events, n=%d): (budget + leaked thinking tokens) / full-run thinking tokens: median %.2f, IQR %.2f-%.2f; spearman=%.2f' % (
            len(L), lib.median(rat), sorted(rat)[len(rat) // 4], sorted(rat)[3 * len(rat) // 4], lib.spearman([x['rt'] + x['leak_tok'] for x in L], [x['fullrt'] for x in L])))
        print('     total tokens leak / full-think total: median %.2f ; restart events (n=%d): total / full total median %.2f; restart answer / b0 answer median %.2f' % (
            lib.median([x['ct'] / x['fullct'] for x in L]), len(R), lib.median([x['ct'] / x['fullct'] for x in R]), lib.median([x['at'] / max(x['b0ct'], 1) for x in R])))
    # within-question natural experiment: same question, capped at different budgets, one leak one restart
    byq = defaultdict(list)
    for i, b, x in ev: byq[i].append((b, x))
    dacc, dtok, n = [], [], 0
    for i, lst in byq.items():
        Ls = [x for _, x in lst if x['mode'] == 'leak']; Rs = [x for _, x in lst if x['mode'] == 'restart']
        if Ls and Rs:
            dacc.append(lib.mean([x['score'] for x in Rs]) - lib.mean([x['score'] for x in Ls]))
            dtok.append(lib.mean([x['ct'] for x in Rs]) - lib.mean([x['ct'] for x in Ls]))
    if dacc:
        print('  within-question (questions with both a leak and a restart among capped budgets, n=%d):' % len(dacc))
        print('     accuracy restart - leak: %s   tokens restart - leak: %s' % (lib.fmt_ci(lib.boot_ci(dacc)), '%.0f [%.0f, %.0f]' % lib.boot_ci(dtok)))
    # adjacent-budget control: same question, same budget is impossible; so compare within budget, stratified by b0 correctness
    for st, nm in [(1, 'b0 right'), (0, 'b0 wrong')]:
        Ls = [x for _, _, x in ev if x['mode'] == 'leak' and x['b0score'] == st]; Rs = [x for _, _, x in ev if x['mode'] == 'restart' and x['b0score'] == st]
        if Ls and Rs: print('     stratum %-8s: restart acc %.1f%% (n=%d, median total %d) | leak acc %.1f%% (n=%d, median total %d)' % (nm, 100 * lib.mean([x['score'] for x in Rs]), len(Rs),
                            lib.median([x['ct'] for x in Rs]), 100 * lib.mean([x['score'] for x in Ls]), len(Ls), lib.median([x['ct'] for x in Ls])))
with open(os.path.join(lib.HERE, 'rebound_events.json'), 'w') as f: json.dump(out, f)
