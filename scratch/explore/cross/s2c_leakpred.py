"""What predicts leak vs restart at the cut? And is 'short thinking + restart' better than no thinking on the same questions?"""
import sys, os, json, re; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib
from collections import Counter, defaultdict
E = json.load(open(os.path.join(lib.HERE, 'rebound_events.json')))
BS = ['b128', 'b256', 'b512', 'b1024', 'b2048']
def feats(x):
    tail = x['tail']; last = tail.rstrip(' ')[-1:] if tail.strip() else ''
    f = {}
    f['cut at sentence end (.!?:)'] = last in '.!?:' or tail.endswith('\n')
    f['cut inside math/number'] = bool(re.search(r'[\d=+\-*/^\\${}(]\s*$', tail))
    f['last 80 chars have 1st-person marker'] = bool(re.search(r"(?i)\b(let me|wait|hmm|i think|i need|maybe|i can|let's)\b", tail))
    frac = x['rt'] / max(x['fullrt'], 1)
    f['cut before 25% of natural thinking'] = frac < 0.25
    f['cut after 75% of natural thinking'] = frac > 0.75
    f['b0 answer long (>median)'] = None
    return f, frac
for t in ['gsm8k', 'math500', 'mmlupro']:
    ev = [(i, b, x) for b in BS for i, x in E[t][b].items() if x['capped'] and x['mode'] in ('leak', 'restart')]
    medb0 = lib.median([x['b0ct'] for _, _, x in ev])
    print('\n=====', t, 'capped events', len(ev), 'leak rate %.1f%%' % (100 * lib.mean([x['mode'] == 'leak' for _, _, x in ev])))
    tab = defaultdict(lambda: [0, 0, 0, 0])
    for i, b, x in ev:
        f, frac = feats(x); f['b0 answer long (>median)'] = x['b0ct'] > medb0; f['b0 wrong'] = x['b0score'] == 0
        f['full thinking long (>median)'] = x['fullrt'] > lib.median([y['fullrt'] for _, _, y in ev])
        for k, v in f.items():
            c = tab[k]; lk = x['mode'] == 'leak'
            if v: c[0] += lk; c[1] += 1
            else: c[2] += lk; c[3] += 1
    for k, c in tab.items():
        print('  P(leak | %-40s) = %5.1f%% (n=%4d)   vs otherwise %5.1f%% (n=%4d)' % (k, 100 * c[0] / max(c[1], 1), c[1], 100 * c[2] / max(c[3], 1), c[3]))
    # leak by fraction of natural thinking completed
    bins = [(0, .05), (.05, .1), (.1, .2), (.2, .4), (.4, .7), (.7, 1.0), (1.0, 99)]
    print('  leak rate by (budget / full-run thinking tokens):', '  '.join('%.2f-%.2f: %.0f%% (n=%d)' % (a, b_, 100 * lib.mean([x['mode'] == 'leak' for _, _, x in ev if a <= x['rt'] / max(x['fullrt'], 1) < b_] or [0]),
          sum(1 for _, _, x in ev if a <= x['rt'] / max(x['fullrt'], 1) < b_)) for a, b_ in bins))
    # per-question leak propensity: is mode a property of the question or of the cut?
    byq = defaultdict(list)
    for i, b, x in ev: byq[i].append(x['mode'] == 'leak')
    k = Counter((sum(v), len(v)) for v in byq.values() if len(v) >= 4)
    alll = sum(c for (s, n), c in k.items() if s == n); none = sum(c for (s, n), c in k.items() if s == 0); tot = sum(k.values())
    print('  questions capped >=4 times (n=%d): always leak %d (%.0f%%), never leak %d (%.0f%%), mixed %d (%.0f%%)' % (tot, alll, 100 * alll / tot, none, 100 * none / tot, tot - alll - none, 100 * (tot - alll - none) / tot))
    # restart vs b0 vs full on the same questions
    print('  same-question comparison, restart events only:')
    for b in BS:
        R = [x for x in E[t][b].values() if x['capped'] and x['mode'] == 'restart']
        L = [x for x in E[t][b].values() if x['capped'] and x['mode'] == 'leak']
        def line(X, nm):
            if not X: return
            d1 = lib.boot_ci([x['score'] - x['b0score'] for x in X]); d2 = lib.boot_ci([x['score'] - x['fullscore'] for x in X])
            print('    %-6s %-7s n=%3d acc: b0 %5.1f  this %5.1f  full %5.1f | this-b0 %+.3f [%+.3f,%+.3f] this-full %+.3f [%+.3f,%+.3f] | mean tok: b0 %5.0f this %5.0f full %5.0f | truncated this=%d' % (b, nm, len(X),
                100 * lib.mean([x['b0score'] for x in X]), 100 * lib.mean([x['score'] for x in X]), 100 * lib.mean([x['fullscore'] for x in X]), d1[0], d1[1], d1[2], d2[0], d2[1], d2[2],
                lib.mean([x['b0ct'] for x in X]), lib.mean([x['ct'] for x in X]), lib.mean([x['fullct'] for x in X]), sum(x['fin'] == 'length' for x in X)))
        line(R, 'restart'); line(L, 'leak')
