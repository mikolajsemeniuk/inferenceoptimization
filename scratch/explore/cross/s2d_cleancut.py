"""'Clean cut' counterfactual: a thinking cap whose answer always restarts in the write-up register (never leaks).
Per question at budget B: observed restart -> as is; observed leak -> donor = restart event of the same question at the nearest other budget
(cost = B + donor answer tokens); no donor -> pessimistic (no-think b0 result, answer capped at 4096) / optimistic (leak's score, median restart answer).
Costs: tokens and depth-aware GPU-seconds (step model, batch of 12)."""
import sys, os, json; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib, sim
E = json.load(open(os.path.join(lib.HERE, 'rebound_events.json')))
d = lib.load()
BS = ['b128', 'b256', 'b512', 'b1024', 'b2048']; BV = {'b128': 128, 'b256': 256, 'b512': 512, 'b1024': 1024, 'b2048': 2048}
def gc(p, g): return sim.gpu_cost(p, g, k=12)
for t in ['gsm8k', 'math500', 'mmlupro']:
    F = d['think'][t]; B0 = d['b0'][t]; ids = sorted(F)
    print('\n=====', t, ' reference: full thinking acc %.1f tok %.0f gpu-s %.1f | no-think(b0) acc %.1f tok %.0f gpu-s %.1f' % (100 * lib.mean([F[i]['score'] for i in ids]), lib.mean([F[i]['ct'] for i in ids]),
          lib.mean([gc(F[i]['pt'], F[i]['ct']) for i in ids]), 100 * lib.mean([B0[i]['score'] for i in ids]), lib.mean([B0[i]['ct'] for i in ids]), lib.mean([gc(B0[i]['pt'], B0[i]['ct']) for i in ids])))
    print('  %-6s | %-26s | %-58s | %-30s' % ('budget', 'recorded cap: acc tok gpu-s', 'clean cut: acc pess..opt  tok  gpu-s  (donor%, nodonor%)', 'clean cut(pess) - full thinking acc [95% CI]'))
    res = {}
    for b in BS:
        ev = E[t][b]; rows = {}
        medR = lib.median([x['at'] for x in ev.values() if x['capped'] and x['mode'] == 'restart'] or [0])
        nd = 0; dn = 0
        for i in ids:
            x = ev[i]; pt = F[i]['pt']
            if not x['capped'] or x['mode'] != 'leak':
                rows[i] = (x['score'], x['score'], x['ct']); continue
            # donor: nearest budget with a restart for this question
            cand = [(abs(BS.index(b2) - BS.index(b)), b2) for b2 in BS if b2 != b and E[t][b2][i]['capped'] and E[t][b2][i]['mode'] == 'restart']
            if cand:
                y = E[t][min(cand)[1]][i]; rows[i] = (y['score'], y['score'], BV[b] + y['at']); dn += 1
            else:
                nd += 1; okb0 = B0[i]['ct'] <= 4096
                rows[i] = (B0[i]['score'] if okb0 else 0, x['score'], BV[b] + (min(B0[i]['ct'], 4096)))
        res[b] = rows
        accp = lib.mean([rows[i][0] for i in ids]); acco = lib.mean([rows[i][1] for i in ids]); tok = lib.mean([rows[i][2] for i in ids])
        g = lib.mean([gc(F[i]['pt'], rows[i][2]) for i in ids])
        ci = lib.boot_ci([rows[i][0] - F[i]['score'] for i in ids])
        print('  %-6s | %5.1f %5.0f %6.1f         | %5.1f..%5.1f  %5.0f  %5.1f  (donor %4.1f%%, none %4.1f%%)              | %+.3f [%+.3f, %+.3f]' % (b, 100 * lib.mean([ev[i]['score'] for i in ids]), lib.mean([ev[i]['ct'] for i in ids]),
              lib.mean([gc(F[i]['pt'], ev[i]['ct']) for i in ids]), 100 * accp, 100 * acco, tok, g, 100 * dn / len(ids), 100 * nd / len(ids), ci[0], ci[1], ci[2]))
    # held-out: choose the budget with the best (pessimistic) accuracy per 1000 tokens trade-off on half A (max acc, ties -> fewer tokens), report on half B
    A_, B_ = lib.split_half(ids)
    best = max(BS, key=lambda b: (lib.mean([res[b][i][0] for i in A_]), -lib.mean([res[b][i][2] for i in A_])))
    for nm, S in [('select-half', A_), ('held-out', B_)]:
        print('  chosen on select-half: %s | %-11s n=%d: clean cut acc %.1f (pess) tok %.0f | full thinking acc %.1f tok %.0f | recorded cap acc %.1f tok %.0f | b0 acc %.1f tok %.0f' % (best, nm, len(S),
              100 * lib.mean([res[best][i][0] for i in S]), lib.mean([res[best][i][2] for i in S]), 100 * lib.mean([F[i]['score'] for i in S]), lib.mean([F[i]['ct'] for i in S]),
              100 * lib.mean([E[t][best][i]['score'] for i in S]), lib.mean([E[t][best][i]['ct'] for i in S]), 100 * lib.mean([B0[i]['score'] for i in S]), lib.mean([B0[i]['ct'] for i in S])))
    json.dump({b: {i: res[b][i] for i in ids} for b in BS}, open(os.path.join(lib.HERE, 'cleancut_%s.json' % t), 'w'))
