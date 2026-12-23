"""Smallest GPU grid that would test the predicted sweet spots, with run times from the simulator (published Q8_0 law,
Q4_K_M law from laws.json; expect +-20%). Closed-loop cells: workers = slots, first n requests of the recorded order.
Run: python3 -I v4_gridplan.py"""
import sys, os, json, random
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, '..', 'cross')); sys.path.insert(0, HERE)
import vsim, v2_grid
LAWS = json.load(open(os.path.join(HERE, 'laws.json')))
W = v2_grid.workloads()
def wall(wl, pol, prec, k, n):
    rows = W[wl][pol]; rnd = random.Random(9); reqs = [list(rows[rnd.randrange(len(rows))][0]) for _ in range(n)]
    L = LAWS[prec]; o = vsim.run(reqs, k, a=L['a'], b=L['b'], c=L['c']); return o['wall'], o['tok'] / o['wall']
total = 0.0
def block(title, cells):
    global total; print('\n' + title); sub = 0.0
    for label, wl, pol, prec, k, n in cells:
        w, tps = wall(wl, pol, prec, k, n); sub += w
        print('   %-44s %-7s slots %2d  n=%3d  %5.1f min   (predicted %4.0f tokens/s, %5.0f requests/h)' % (label, prec, k, n, w / 60, tps, 3600 * n / w))
    print('   block total %.1f h' % (sub / 3600)); total += sub
KS = [1, 4, 8, 16, 32, 48, 64]
block('A. slot sweep, Q8_0, --kv-unified, closed loop: is throughput monotone, where is the knee, where does a stream drop below 10 tokens/s',
      [('no-think GSM8K', 'nothink-gsm8k', 'nothink', 'Q8_0', k, 60 if k == 1 else max(120, 8 * k)) for k in KS] +
      [('thinking GSM-Sym, cap 16384', 'think-gsmsym', 'cap16384', 'Q8_0', k, 12 if k == 1 else max(40, 4 * k)) for k in KS] +
      [('thinking MMLU-Pro, cap 16384', 'think-mmlupro', 'cap16384', 'Q8_0', k, 8 if k == 1 else max(32, 3 * k)) for k in KS])
block('C. early exit and cap, replayed as per-request token limits taken from the recorded stop depths (timing only; accuracy is already recorded)',
      [('GSM-Sym, exit when two probes agree', 'think-gsmsym', 'ee+cap16384', 'Q8_0', k, max(60, 5 * k)) for k in [4, 16, 48]] +
      [('MMLU-Pro, exit when two probes agree', 'think-mmlupro', 'ee+cap16384', 'Q8_0', k, max(48, 4 * k)) for k in [4, 16, 48]] +
      [('MMLU-Pro, cap 8192 + no-think fallback', 'think-mmlupro', 'cap8192', 'Q8_0', k, max(32, 3 * k)) for k in [4, 16, 48]])
block('D. Q4_K_M weights: does the gain fall from about 1.5x at 1 slot to about 1.1x at 48 slots',
      [('no-think GSM8K', 'nothink-gsm8k', 'nothink', 'Q4_K_M', k, 60 if k == 1 else max(120, 8 * k)) for k in [1, 16, 48]] +
      [('thinking GSM-Sym, cap 16384', 'think-gsmsym', 'cap16384', 'Q4_K_M', k, 12 if k == 1 else max(40, 4 * k)) for k in [1, 16, 48]] +
      [('thinking MMLU-Pro, cap 16384', 'think-mmlupro', 'cap16384', 'Q4_K_M', k, 8 if k == 1 else max(32, 3 * k)) for k in [16, 48]])
# B: step-time surface: k streams, each prefilled to depth L, 384 tokens generated (the existing "deep" step), plus prompt processing at about 2000 tokens/s
print('\nB. step-time surface T(k, L): k streams prefilled with L context tokens, 384 new tokens each (cmd/research/trajectory -step deep, extended to shallow contexts)')
sub = 0.0
for prec in ['Q8_0', 'Q4_K_M']:
    L_ = LAWS[prec]; line = []
    for k in [1, 4, 12, 24, 40, 64]:
        for depth in [300, 2000, 8000]:
            t = 384 * (L_['a'] + L_['b'] * k + L_['c'] * k * (depth + 192)) + k * depth / 2000.0 + 20; sub += t
    print('   %-7s 6 slot counts x 3 depths = 18 cells' % prec)
print('   both precisions, --kv-unified: %.1f h; Q8_0 again with the default KV layout (full load only): +%.1f h' % (sub / 3600, sub / 7200)); total += 1.5 * sub
# E: Poisson arrivals, fixed duration
print('\nE. Poisson arrivals, 40 min per cell, Q8_0: does p95 latency ever get worse with more slots (model: never; default KV layout: expected yes, slot trap)')
ref = v2_grid.json.load(open(os.path.join(HERE, 'grid.json')))['meta']
cells = 0
for wl, lab in [('think-gsmsym', 'thinking GSM-Sym, cap 16384'), ('nothink-gsm8k', 'no-think GSM8K')]:
    r = ref[wl]['_ref_req_s'] * 3600
    for load in [0.3, 0.9]:
        print('   %-30s load %.1f = %5.0f requests/h; slots 8, 24, 48; --kv-unified and default  -> 6 cells' % (lab, load, load * r)); cells += 6
print('   %d cells x 40 min = %.1f h' % (cells, cells * 40 / 60.0)); total += cells * 2400
print('\nTOTAL about %.0f h of GPU time (model restarts and prompt processing add about 10%%)' % (total / 3600))
