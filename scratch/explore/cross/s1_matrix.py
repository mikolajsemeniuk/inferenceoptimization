"""Question x configuration matrix; question types by response pattern; cheap predictors of type."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib
from collections import Counter
d = lib.load()
NT = ['nothink', 'b0', 'Q6_K/nothink', 'Q4_K_M/nothink', 'Q3_K_M/nothink', 'Q2_K/nothink']   # no-think family (greedy)
LOW = ['b128', 'b256', 'b512']                                                               # short thinking
HIGH = ['b1024', 'b2048', 'estimate', 'route', 'think']                                      # long thinking
for t in ['gsm8k', 'math500', 'mmlupro']:
    ids = sorted(d['think'][t])
    cfgs = [c for c in NT + LOW + HIGH if t in d[c] and len(d[c][t]) == 200]
    S = {i: [d[c][t][i]['score'] for c in cfgs] for i in ids}
    print('\n=====', t, 'configs', len(cfgs))
    nsolved = Counter(int(sum(S[i])) for i in ids)
    print('number of configs (of %d) that solve the question -> count of questions:' % len(cfgs))
    print('  ', ' '.join('%d:%d' % (k, nsolved[k]) for k in range(len(cfgs) + 1)))
    def fam(i, F):
        F = [c for c in F if c in cfgs]; return sum(d[c][t][i]['score'] for c in F) / len(F)
    types = Counter(); T = {}
    for i in ids:
        a, b, c = fam(i, NT), fam(i, LOW), fam(i, HIGH)
        if a >= 0.8 and b >= 0.66 and c >= 0.8: ty = 'easy (all families solve)'
        elif a <= 0.2 and b <= 0.34 and c <= 0.2: ty = 'never (no family solves)'
        elif a <= 0.34 and c >= 0.8 and b >= 0.66: ty = 'needs-some-thinking (>=128 fixes)'
        elif a <= 0.34 and c >= 0.6 and b <= 0.34: ty = 'needs-long-thinking (>=1024)'
        elif a >= 0.66 and c <= 0.4: ty = 'thinking-hurts'
        else: ty = 'unstable/mixed'
        types[ty] += 1; T[i] = ty
    for k, v in types.most_common(): print('  %-36s %3d (%.1f%%)' % (k, v, v / 2))
    # monotone thresholds along the budget ladder
    lad = [c for c in lib.BUDGETS]
    pat = Counter(''.join(str(int(d[c][t][i]['score'])) for c in lad) for i in ids)
    mono = sum(v for p, v in pat.items() if '10' not in p)
    print('  budget ladder patterns b0,b128,b256,b512,b1024,b2048,full: monotone(0..01..1)=%d (%.0f%%)' % (mono, mono / 2))
    print('   top patterns:', ', '.join('%s:%d' % x for x in pat.most_common(12)))
    first = Counter()
    for p, v in pat.items():
        if '10' not in p and '1' in p and '0' in p: first[lad[p.index('1')]] += v
    print('   clean threshold questions, first budget that solves:', dict(first))
    nonmono = sum(v for p, v in pat.items() if '10' in p)
    print('   non-monotone (some larger budget fails after a smaller one solved): %d (%.0f%%)' % (nonmono, nonmono / 2))
    # cheap predictors of type: from b0 and b128 only
    b0, b128, full = d['b0'][t], d['b128'][t], d['think'][t]
    print('  cheap signals (computed from b0 / nothink-family / b128):')
    def tab(name, key):
        g = {}
        for i in ids: g.setdefault(key(i), []).append(i)
        for k in sorted(g):
            I = g[k]
            print('    %-34s %-12s n=%3d  acc b0=%5.1f b128=%5.1f full=%5.1f | full ct=%5.0f | types: %s' % (name, k, len(I),
                100 * lib.mean([b0[i]['score'] for i in I]), 100 * lib.mean([b128[i]['score'] for i in I]), 100 * lib.mean([full[i]['score'] for i in I]),
                lib.mean([full[i]['ct'] for i in I]), ' '.join('%s:%d' % (a.split(' ')[0], b) for a, b in Counter(T[i] for i in I).most_common(4))))
    tab('b0 answer == b128 answer', lambda i: str(b0[i]['ans'] == b128[i]['ans'] and b0[i]['ans'] != ''))
    ntf = [c for c in NT if c in cfgs]
    def nagree(i):
        c = Counter(d[x][t][i]['ans'] for x in ntf if d[x][t][i]['ans'] != '')
        return c.most_common(1)[0][1] if c else 0
    tab('max agreement among %d no-think' % len(ntf), lambda i: '%d' % nagree(i))
    qs = sorted(b0[i]['ct'] for i in ids); q1, q2 = qs[66], qs[133]
    tab('b0 length tercile', lambda i: 'short' if b0[i]['ct'] <= q1 else ('mid' if b0[i]['ct'] <= q2 else 'long'))
    # AUCs: predict "full thinking is wrong", "b0 wrong", "thinking helps (b0 wrong & full right)"
    def A(sig, pos):
        P = [sig(i) for i in ids if pos(i)]; N = [sig(i) for i in ids if not pos(i)]
        return lib.auc(P, N), len(P)
    for nm, sig in [('b0 tokens', lambda i: b0[i]['ct']), ('b128 answer tokens', lambda i: b128[i]['ct'] - b128[i]['rt']),
                    ('-(no-think agreement)', lambda i: -nagree(i)), ('b0!=b128', lambda i: float(b0[i]['ans'] != b128[i]['ans'])),
                    ('prompt tokens', lambda i: b0[i]['pt'])]:
        a1 = A(sig, lambda i: b0[i]['score'] == 0); a2 = A(sig, lambda i: full[i]['score'] == 0)
        a3 = A(sig, lambda i: b0[i]['score'] == 0 and full[i]['score'] == 1); a4 = A(sig, lambda i: full[i]['ct'] > lib.median([full[j]['ct'] for j in ids]))
        print('    AUC %-24s b0-wrong %.2f (n+=%d) | full-wrong %.2f (n+=%d) | thinking-helps %.2f (n+=%d) | full-long %.2f' % (nm, a1[0], a1[1], a2[0], a2[1], a3[0], a3[1], a4[0]))
    print('    spearman(b0 tokens, full thinking tokens)=%.2f  spearman(b128 answer tokens, full total)=%.2f  spearman(prompt tokens, full total)=%.2f' % (
        lib.spearman([b0[i]['ct'] for i in ids], [full[i]['rt'] for i in ids]), lib.spearman([b128[i]['ct'] - b128[i]['rt'] for i in ids], [full[i]['ct'] for i in ids]),
        lib.spearman([b0[i]['pt'] for i in ids], [full[i]['ct'] for i in ids])))
