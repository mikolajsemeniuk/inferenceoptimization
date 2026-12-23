"""Misc: (1) anytime curve from clean forks (restart events only), (2) runaway/loop guard by compressibility,
(3) weight precision with thinking on the SAME questions, (4) is thinking length a property of the question (rerun correlation)."""
import sys, os, json, zlib; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib, sim
d = lib.load()
E = json.load(open(os.path.join(lib.HERE, 'rebound_events.json')))
BS = ['b128', 'b256', 'b512', 'b1024', 'b2048']
print('== (1) anytime curve: restart events = a clean fork of the thinking at B tokens. P(forked answer == final answer of the full run), P(correct), by share of natural thinking done')
for t in ['gsm8k', 'math500', 'mmlupro']:
    F = d['think'][t]; B0 = d['b0'][t]
    ev = []
    for b in BS:
        for i, x in E[t][b].items():
            if x['capped'] and x['mode'] == 'restart' and F[i]['fin'] == 'stop':
                ev.append((x['rt'] / max(F[i]['rt'], 1), d[b][t][i]['ans'] == F[i]['ans'], x['score'], F[i]['score'], i))
    print('  %-8s no-think baseline: P(b0 answer == full-run answer) = %.1f%%' % (t, 100 * lib.mean([B0[i]['ans'] == F[i]['ans'] for i in F if F[i]['fin'] == 'stop'])))
    for lo, hi in [(0, .05), (.05, .1), (.1, .2), (.2, .4), (.4, .7), (.7, 1.01)]:
        X = [e for e in ev if lo <= e[0] < hi]
        if X: print('     thinking done %3.0f-%3.0f%%: n=%3d  same answer as full run %5.1f%%  correct %5.1f%% (full run on these: %5.1f%%)' % (100 * lo, 100 * hi, len(X), 100 * lib.mean([e[1] for e in X]), 100 * lib.mean([e[2] for e in X]), 100 * lib.mean([e[3] for e in X])))
print('\n== (2) runaway guard: zlib ratio of the last 4000 chars seen so far, checked every 1000 chars; flag when ratio < 0.10')
def detect(text, win=4000, step=1000, thr=0.10):
    for end in range(win, len(text) + 1, step):
        w = text[end - win:end].encode('utf-8', 'ignore')
        if len(zlib.compress(w, 6)) / max(len(w), 1) < thr: return end
    return None
for run in ['think', 'b0', 'nothink', 'b128', 'b512', 'Q3_K_M/nothink', 'Q2_K/nothink']:
    for t in ['math500', 'mmlupro']:
        rows = lib.full(run, t)
        if not rows: continue
        tp = fp = 0; pos = []; ntr = 0; nok = 0; saved = 0.0; tot = 0.0; savedg = 0.0; totg = 0.0; lost = 0
        for r in rows:
            text = (r.get('reasoning') or '') + (r.get('content') or ''); ct = r['completion_tokens']; g = sim.gpu_cost(r['prompt_tokens'], ct)
            tot += ct; totg += g
            det = detect(text); tr = r['finish_reason'] == 'length'
            ntr += tr; nok += (not tr)
            if det is not None:
                cut = ct * det / max(len(text), 1)
                if tr: tp += 1; pos.append(cut)
                else: fp += 1; lost += r['score']
                saved += ct - cut; savedg += g - sim.gpu_cost(r['prompt_tokens'], int(cut))
        print('  %-16s %-8s truncated %2d: detected %2d (median at token %5.0f) | false alarms %d/%d (correct answers lost %d) | tokens saved %4.1f%% | GPU time saved %4.1f%%' % (run, t, ntr, tp, lib.median(pos) if pos else 0, fp, nok, lost, 100 * saved / tot, 100 * savedg / totg))
print('\n== (3) weight precision with thinking, same 100 questions')
for t in ['gsm8k', 'mmlupro']:
    ids = sorted(d['Q4_K_M/think'][t])
    for q in ['think', 'Q6_K/think', 'Q4_K_M/think', 'Q3_K_M/think', 'Q2_K/think']:
        R = [d[q][t][i] for i in ids]
        ci = lib.boot_ci([d[q][t][i]['score'] - d['think'][t][i]['score'] for i in ids]); dl = lib.boot_ci([d[q][t][i]['rt'] - d['think'][t][i]['rt'] for i in ids])
        print('  %-8s %-14s n=%d acc %5.1f (vs Q8 %+.3f [%+.3f,%+.3f]) thinking tokens mean %5.0f median %5.0f (vs Q8 %+.0f [%+.0f,%+.0f]) trunc %d' % (t, q, len(ids), 100 * lib.mean([r['score'] for r in R]), ci[0], ci[1], ci[2],
              lib.mean([r['rt'] for r in R]), lib.median([r['rt'] for r in R]), dl[0], dl[1], dl[2], sum(r['fin'] == 'length' for r in R)))
print('\n== (4) thinking length: property of the question? spearman of thinking tokens between runs')
for t in ['gsm8k', 'math500', 'mmlupro']:
    F = d['think'][t]
    out = []
    for other in ['route', 'think4096', 'Q4_K_M/think', 'Q2_K/think', 'hint/nohint-think']:
        O = d.get(other, {}).get(t, {})
        ids = [i for i in F if i in O and O[i]['rt'] > 0 and F[i]['fin'] == 'stop' and O[i]['fin'] == 'stop']
        if len(ids) > 30: out.append('%s %.2f (n=%d)' % (other, lib.spearman([F[i]['rt'] for i in ids], [O[i]['rt'] for i in ids]), len(ids)))
    print('  %-8s %s' % (t, '  '.join(out)))
    ids = list(F)
    print('           answer part after full thinking: mean %.0f tokens = %.1f%% of output; b0 write-up mean (non-truncated) %.0f' % (lib.mean([F[i]['ct'] - F[i]['rt'] for i in ids]), 100 * sum(F[i]['ct'] - F[i]['rt'] for i in ids) / sum(F[i]['ct'] for i in ids),
          lib.mean([d['b0'][t][i]['ct'] for i in ids if d['b0'][t][i]['fin'] == 'stop'])))
