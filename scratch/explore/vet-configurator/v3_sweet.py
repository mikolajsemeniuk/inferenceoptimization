"""Sweet spots from grid.json (v2_grid.py). Run: python3 -I v3_sweet.py"""
import sys, os, json
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
G = json.load(open(os.path.join(HERE, 'grid.json'))); LAWS = json.load(open(os.path.join(HERE, 'laws.json')))
KS = [1, 2, 4, 8, 12, 16, 24, 32, 48, 64]; LOADS = [0.3, 0.6, 0.9, 1.5, 2.5]
sat = {(r['wl'], r['pol'], r['prec'], r['k']): r for r in G['sat']}
poi = {(r['wl'], r['pol'], r['prec'], r['k'], r['load']): r for r in G['poi']}
M = G['meta']
def pols(wl): return [p for p in M[wl] if not p.startswith('_')]
def law(prec): return LAWS[prec]['a'], LAWS[prec]['b'], LAWS[prec]['c']
def cf_req_h(wl, pol, prec, k):
    """closed form: requests/h = 3600 / (E[g]*(a/k + b) + c*E[S])"""
    a, b, c = law(prec); x = M[wl][pol]; return 3600.0 / (x['tokens'] * (a / k + b) + c * x['depthsum'])
def k50(wl, pol, prec):
    a, b, c = law(prec); return a / (b + c * M[wl][pol]['L'])
def kmax_speed(wl, pol, prec, s):
    a, b, c = law(prec); return (1.0 / s - a) / (b + c * M[wl][pol]['L'])
MAIN = ['think-gsmsym', 'think-mmlupro', 'think-math500-200', 'nothink-gsm8k']
REF = lambda wl: 'cap16384' if 'cap16384' in M[wl] else 'nothink'

print('== S1. One workload number: token-weighted depth L = E[sum of depths] / E[tokens]  (for a plain request: prompt + E[g^2] / (2 E[g]))')
print('   closed form  requests/s(k) = 1 / (E[g]*(a/k + b) + c*E[g]*L);  half-saturation slots k50 = a / (b + c*L);  ceiling = 1/(b + c*L) tokens/s')
dev = []
for wl in M:
    for pol in pols(wl):
        for prec in ['Q8_0', 'Q4_K_M']:
            for k in KS: dev.append(abs(cf_req_h(wl, pol, prec, k) - sat[(wl, pol, prec, k)]['req_h']) / sat[(wl, pol, prec, k)]['req_h'])
print('   closed form vs simulator over %d (workload, policy, precision, slots) cells: mean abs deviation %.1f%%, max %.1f%% (the simulator runs a resampled stream of 3000 requests; on the same stream the two agree within 0.6-5%%: see findings)  -> the simulator adds nothing for saturated throughput' % (len(dev), 100 * sum(dev) / len(dev), 100 * max(dev)))
print('   %-18s %-12s %4s %-22s %-24s %7s %7s %9s %6s %6s' % ('workload', 'policy', 'n', 'accuracy [95% CI]', 'diff to cap16384 [CI]', 'tokens', 'L', 'L/(g/2)', 'k50 Q8', 'k50 Q4'))
for wl in M:
    for pol in pols(wl):
        x = M[wl][pol]
        print('   %-18s %-12s %4d %5.1f [%4.1f, %4.1f]      %+5.1f [%+5.1f, %+5.1f]      %7.0f %7.0f %9.2f %6.1f %6.1f' % (wl, pol, x['n'], 100 * x['acc'], 100 * x['acc_lo'], 100 * x['acc_hi'], 100 * x['dacc'], 100 * x['d_lo'], 100 * x['d_hi'],
              x['tokens'], x['L'], x['L'] / (x['tokens'] / 2), k50(wl, pol, 'Q8_0'), k50(wl, pol, 'Q4_K_M')))

print('\n== S2. Saturated throughput by slots (simulated, Q8_0): requests/h | correct answers/h | mean per-stream tokens/s')
SHOW = [4, 8, 16, 32, 64]
for wl in MAIN:
    print('   %s   (slots %s)' % (wl, SHOW))
    for pol in pols(wl):
        if pol not in ('nothink', 'cap4096', 'cap8192', 'cap16384', 'ee+cap16384', 'ee+cap8192', 'forced4000', 'soft2048', 'soft512'): continue
        print('     %-12s req/h %s | correct/h %s | stream %s | at 16 / 64 slots %2.0f%% / %2.0f%% of the ceiling' % (pol, ' '.join('%5.0f' % sat[(wl, pol, 'Q8_0', k)]['req_h'] for k in SHOW), ' '.join('%5.0f' % sat[(wl, pol, 'Q8_0', k)]['corr_h'] for k in SHOW),
              ' '.join('%4.1f' % sat[(wl, pol, 'Q8_0', k)]['stream'] for k in SHOW), 100 * 16 / (16 + k50(wl, pol, 'Q8_0')), 100 * 64 / (64 + k50(wl, pol, 'Q8_0'))))

print('\n== S3. Interactions: gain of one knob as a function of slots (ratio of requests/h, simulated)')
def ratio(wl, p1, q1, p0, q0, k): return sat[(wl, p1, q1, k)]['req_h'] / sat[(wl, p0, q0, k)]['req_h']
for wl in ['think-gsmsym', 'think-mmlupro']:
    t = M[wl]['cap16384']['tokens'] / M[wl]['ee+cap16384']['tokens']
    print('   %-18s early exit vs full (Q8_0), token ratio %.2fx:        %s' % (wl, t, '  '.join('k=%d %.2fx' % (k, ratio(wl, 'ee+cap16384', 'Q8_0', 'cap16384', 'Q8_0', k)) for k in [1, 4, 16, 64])))
for wl in ['think-gsmsym', 'think-mmlupro', 'think-math500-200']:
    t = M[wl]['cap16384']['tokens'] / M[wl]['cap8192']['tokens']
    print('   %-18s cap 8192 vs 16384 (Q8_0), token ratio %.2fx:          %s' % (wl, t, '  '.join('k=%d %.2fx' % (k, ratio(wl, 'cap8192', 'Q8_0', 'cap16384', 'Q8_0', k)) for k in [1, 4, 16, 64])))
for wl, pol in [('nothink-gsm8k', 'nothink'), ('think-gsmsym', 'cap16384'), ('think-gsmsym', 'ee+cap16384'), ('think-mmlupro', 'cap16384'), ('think-mmlupro', 'ee+cap16384'), ('think-math500-200', 'cap16384')]:
    print('   %-18s Q4_K_M vs Q8_0, policy %-12s                 %s' % (wl, pol, '  '.join('k=%d %.2fx' % (k, ratio(wl, pol, 'Q4_K_M', pol, 'Q8_0', k)) for k in [1, 4, 16, 64])))
for wl in ['think-gsmsym', 'think-mmlupro']:
    print('   %-18s all on (early exit + Q4_K_M) vs full Q8_0:              %s   | product of the two separate gains: %s' % (wl, '  '.join('k=%d %.2fx' % (k, ratio(wl, 'ee+cap16384', 'Q4_K_M', 'cap16384', 'Q8_0', k)) for k in [1, 4, 16, 64]),
          '  '.join('%.2fx' % (ratio(wl, 'ee+cap16384', 'Q8_0', 'cap16384', 'Q8_0', k) * ratio(wl, 'cap16384', 'Q4_K_M', 'cap16384', 'Q8_0', k)) for k in [1, 4, 16, 64])))

print('\n== S4. Where is the best number of slots?')
print('   (i) saturated throughput never peaks: requests/h rises with slots in all %d (workload, policy, precision) rows: %s' % (len(set((r['wl'], r['pol'], r['prec']) for r in G['sat'])),
      all(sat[(wl, pol, prec, KS[i + 1])]['req_h'] > sat[(wl, pol, prec, KS[i])]['req_h'] for wl in M for pol in pols(wl) for prec in ['Q8_0', 'Q4_K_M'] for i in range(len(KS) - 1))))
print('   (ii) rules that do give a number.  k50 = a/(b+cL) (half of the ceiling), 3*k50 (75%), 9*k50 (90%); largest slots with mean stream speed >= 10 and >= 15 tokens/s (closed form (1/s - a)/(b + cL), and the simulated speed at the grid point below it)')
print('   %-18s %-12s %-6s %5s %6s %6s | %9s %9s | req/h at the 10 tok/s limit (closed form) and share of the ceiling' % ('workload', 'policy', 'prec', 'k50', '3*k50', '9*k50', 'k(10t/s)', 'k(15t/s)'))
for wl in MAIN:
    for pol in pols(wl):
        if pol not in ('nothink', 'cap8192', 'cap16384', 'ee+cap16384'): continue
        for prec in ['Q8_0', 'Q4_K_M']:
            h = k50(wl, pol, prec); k10 = kmax_speed(wl, pol, prec, 10); k15 = kmax_speed(wl, pol, prec, 15)
            print('   %-18s %-12s %-6s %5.1f %6.0f %6.0f | %9.1f %9.1f | %6.0f  %2.0f%%' % (wl, pol, prec, h, 3 * h, 9 * h, k10, k15, cf_req_h(wl, pol, prec, k10), 100 * k10 / (k10 + h)))
print('   (iii) Poisson arrivals: p95 latency (s) by slots; "-" = arrival rate above capacity; load = multiple of the capacity of (Q8_0, cap 16384, 16 slots)')
def p95row(wl, pol, prec, load):
    out = []
    for k in KS:
        r = poi[(wl, pol, prec, k, load)]
        out.append(None if r.get('overload') or r['late_wait'] > 2 * r['mid_wait'] + 0.2 * r['mean'] + 5 else r['p95'])
    return out
nonmono = 0; rows = 0; kbest = {}
for wl in M:
    for pol in pols(wl):
        for prec in ['Q8_0', 'Q4_K_M']:
            for load in LOADS:
                v = p95row(wl, pol, prec, load); ok = [(k, x) for k, x in zip(KS, v) if x is not None]
                if not ok: continue
                rows += 1; best = min(x for _, x in ok)
                kbest[(wl, pol, prec, load)] = (min(k for k, x in ok if x <= 1.10 * best), min(k for k, x in ok if x <= 1.0001 * best), best)
                if any(ok[i + 1][1] > 1.05 * ok[i][1] for i in range(len(ok) - 1)): nonmono += 1
print('       rows (workload, policy, precision, load) with a stable cell: %d; rows where p95 gets worse by more than 5%% when slots are added: %d' % (rows, nonmono))
for wl in MAIN:
    ref = REF(wl)
    for load in [0.3, 0.9, 1.5] if wl != 'nothink-gsm8k' else [0.3, 0.9]:
        print('       %s, load %.1f (%.0f requests/h), slots %s' % (wl, load, 3600 * load * M[wl]['_ref_req_s'], KS))
        for pol in pols(wl):
            if pol not in ('nothink', 'cap8192', 'cap16384', 'ee+cap16384'): continue
            if pol == 'nothink' and wl != 'nothink-gsm8k': continue
            for prec in ['Q8_0', 'Q4_K_M']:
                v = p95row(wl, pol, prec, load)
                kb = kbest.get((wl, pol, prec, load))
                print('         %-12s %-6s %s   smallest slots within 10%% of the best p95: %s' % (pol, prec, ' '.join('%6.0f' % x if x is not None else '     -' for x in v), kb[0] if kb else '-'))
print('   (iv) does early exit / a lower cap / Q4 move the slot count needed under load?  smallest slots within 10% of the best p95, by load')
for wl in ['think-gsmsym', 'think-mmlupro', 'think-math500-200']:
    for pol in ['cap16384', 'cap8192', 'cap4096', 'ee+cap16384', 'ee+cap8192']:
        if pol not in M[wl]: continue
        print('       %-18s %-12s  Q8_0: %s   Q4_K_M: %s' % (wl, pol, '  '.join('%.1f: %s' % (l, kbest[(wl, pol, 'Q8_0', l)][0] if (wl, pol, 'Q8_0', l) in kbest else '-') for l in LOADS),
              '  '.join('%.1f: %s' % (l, kbest[(wl, pol, 'Q4_K_M', l)][0] if (wl, pol, 'Q4_K_M', l) in kbest else '-') for l in LOADS)))

print('\n== S5. Best joint configuration (accuracy not more than 1 point below cap 16384, point estimate; in brackets: not more than 2.5 points)')
for wl in ['think-gsmsym', 'think-mmlupro', 'think-math500-200', 'think-gsm8k-200', 'think-mmlupro-200']:
    for tol in [0.01, 0.025]:
        okp = [p for p in pols(wl) if M[wl][p]['dacc'] >= -tol - 1e-9]
        c64 = sorted(((cf_req_h(wl, p, q, 64) * M[wl][p]['acc'], p, q) for p in okp for q in ['Q8_0', 'Q4_K_M']), reverse=True)
        base = cf_req_h(wl, 'cap16384', 'Q8_0', 16) * M[wl]['cap16384']['acc']
        lim = sorted(((cf_req_h(wl, p, q, kmax_speed(wl, p, q, 10)) * M[wl][p]['acc'], p, q, kmax_speed(wl, p, q, 10)) for p in okp for q in ['Q8_0', 'Q4_K_M']), reverse=True)
        print('   %-18s tol %.1f pt | allowed: %s' % (wl, 100 * tol, ', '.join(okp)))
        print('       correct/h at 64 slots (closed form): best %s %s %.0f (%.2fx of cap16384 Q8_0 at 16 slots = %.0f); next %s %s %.0f; cap16384 Q8_0 at 64: %.0f' % (c64[0][1], c64[0][2], c64[0][0], c64[0][0] / base, base, c64[1][1], c64[1][2], c64[1][0], cf_req_h(wl, 'cap16384', 'Q8_0', 64) * M[wl]['cap16384']['acc']))
        print('       correct/h with every stream >= 10 tok/s on average: best %s %s at %.0f slots: %.0f; next %s %s at %.0f slots: %.0f' % (lim[0][1], lim[0][2], lim[0][3], lim[0][0], lim[1][1], lim[1][2], lim[1][3], lim[1][0]))
        for load in [0.9, 1.5]:
            c = sorted(((kbest[(wl, p, q, load)][2], p, q, kbest[(wl, p, q, load)][0]) for p in okp for q in ['Q8_0', 'Q4_K_M'] if (wl, p, q, load) in kbest))
            if c: print('       Poisson load %.1f: lowest p95 %s %s %.0f s (needs %d slots); next %s %s %.0f s; cap16384 Q8_0: %s' % (load, c[0][1], c[0][2], c[0][0], c[0][3], c[1][1], c[1][2], c[1][0],
                        ('%.0f s' % kbest[(wl, 'cap16384', 'Q8_0', load)][2]) if (wl, 'cap16384', 'Q8_0', load) in kbest else 'overloaded at every slot count'))

print('\n== S6. "Correct answers per GPU-hour" as the objective for the cap (Q8_0): it is maximised by not thinking at all')
for wl in ['think-gsmsym', 'think-mmlupro', 'think-math500-200']:
    seq = [p for p in ['nothink', 'cap2048', 'cap4096', 'cap8192', 'cap16384'] if p in M[wl]]
    for k in [16, 64]:
        print('   %-18s %2d slots: %s' % (wl, k, '  '.join('%s %.0f/h (acc %.1f)' % (p, sat[(wl, p, 'Q8_0', k)]['corr_h'], 100 * M[wl][p]['acc']) for p in seq)))
    # marginal: GPU-seconds per extra correct answer when the cap is raised one step (64 slots)
    k = 64; line = []
    for p0, p1 in zip(seq[:-1], seq[1:]):
        t0 = 3600 / sat[(wl, p0, 'Q8_0', k)]['req_h']; t1 = 3600 / sat[(wl, p1, 'Q8_0', k)]['req_h']; da = M[wl][p1]['acc'] - M[wl][p0]['acc']
        line.append('%s->%s: %+.1f pt for %+.1f GPU-s/request = %s' % (p0, p1, 100 * da, t1 - t0, ('%.0f GPU-s per extra correct answer' % ((t1 - t0) / da)) if da > 0 else 'no gain'))
    print('       marginal price at 64 slots: ' + ' | '.join(line))

print('\n== S7. Memory wall (KV f16 = 147 456 bytes per token for Qwen3-8B; 128 GB box, about 113 GB left for KV with Q8_0 weights => about 766 000 tokens)')
for cap in [2048, 4096, 8192, 16384]:
    print('   cap %5d: per-slot reservation (default KV) allows %3d slots; ' % (cap, 766000 // (cap + 512)) + ' '.join('%s peak held context at 64 slots %.0fk tokens' % (wl.replace('think-', ''), sat[(wl, 'cap%d' % cap, 'Q8_0', 64)]['peak'] / 1000) for wl in ['think-gsmsym', 'think-mmlupro', 'think-math500-200']))

print('\n== S8. How sharp are the rules? k50 under the uncertainty of the law (b in [0.58, 1.11] ms, c in [1.01, 1.50] ms/1000, a in [34.9, 37.2] ms; c up to 1.5 from the direct deep-slot measurement)')
for wl, pol in [('nothink-gsm8k', 'nothink'), ('think-gsmsym', 'cap16384'), ('think-gsmsym', 'ee+cap16384'), ('think-mmlupro', 'cap16384'), ('think-mmlupro', 'ee+cap16384'), ('think-math500-200', 'cap16384'), ('think-math500-200', 'cap8192')]:
    L = M[wl][pol]['L']; lo = 0.0349 / (0.00111 + 1.50e-6 * L); hi = 0.0372 / (0.00058 + 1.01e-6 * L); mid = k50(wl, pol, 'Q8_0')
    print('   %-18s %-12s L=%5.0f  k50 %.1f  range [%.1f, %.1f]   slots for stream >= 10 tok/s: %.0f [%.0f, %.0f]' % (wl, pol, L, mid, lo, hi, kmax_speed(wl, pol, 'Q8_0', 10), (0.1 - 0.0372) / (0.00111 + 1.50e-6 * L), (0.1 - 0.0349) / (0.00058 + 1.01e-6 * L)))
