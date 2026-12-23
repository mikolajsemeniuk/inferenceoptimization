"""Use the step model: (1) validate against recorded wall times, (2) throughput headroom vs number of slots,
(3) who pays: share of GPU time spent reading the KV of deep/truncated requests, (4) counterfactuals."""
import sys, os, json; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib, sim
from s5a_speed import runs
print('== (1) validation: simulated vs recorded wall time and mean latency (FIFO, recorded W); Q8_0 runs')
print('%-46s %2s %8s %8s %6s | %8s %8s' % ('run', 'W', 'wall', 'simwall', 'err%', 'meanlat', 'simlat'))
errs = []; W8 = {}
for s, rows, jp in runs():
    name = os.path.relpath(jp, lib.ROOT).replace('.jsonl', '')
    if not name.startswith(('baseline/Q8_0/', 'thinkingbudget/budget', 'kvcachequant/f16', 'specdecode/none', 'tracecompress/none', 'tracecompress/tail-150', 'cachehint/plain/nohint')): continue
    if 'cnndm' in name or 'longbench' in name or 'humaneval' in name: continue
    reqs = [(r['prompt_tokens'], r['completion_tokens']) for r in rows]
    wall, lat, kv, fx = sim.fifo(reqs, s['workers'])
    real = s['wall_s']; ml = lib.mean([r['latency_s'] for r in rows])
    errs.append((wall - real) / real); W8[name] = (reqs, s['workers'], real, rows)
    print('%-46s %2d %8.0f %8.0f %+6.1f | %8.1f %8.1f' % (name[:46], s['workers'], real, wall, 100 * (wall - real) / real, ml, lib.mean(lat)))
print('  mean abs error of simulated wall: %.1f%%, mean signed %.1f%% over %d runs' % (100 * lib.mean([abs(e) for e in errs]), 100 * lib.mean(errs), len(errs)))
print('\n== (2) throughput headroom: same recorded requests, different number of slots (closed batch, FIFO)')
print('%-40s %s' % ('workload', '  '.join('k=%-3d' % k for k in [4, 8, 12, 16, 24, 32, 48, 64, 128])))
for name in ['baseline/Q8_0/nothink/gsm8k', 'baseline/Q8_0/nothink/math500', 'baseline/Q8_0/nothink/mmlupro', 'baseline/Q8_0/think/gsm8k', 'baseline/Q8_0/think/math500', 'baseline/Q8_0/think/mmlupro', 'thinkingbudget/budget-128/think/math500']:
    reqs, W, real, rows = W8[name]; tot = sum(g for _, g in reqs)
    line = []
    for k in [4, 8, 12, 16, 24, 32, 48, 64, 128]:
        wall, lat, kv, fx = sim.fifo(reqs, k); line.append('%5.0f' % (tot / wall))
    print('%-40s %s   tok/s (recorded W=%d: %.0f tok/s)' % (name[-40:], '  '.join(line), W, tot / real))
print('   KV share of busy time at recorded W:')
for name in ['baseline/Q8_0/nothink/gsm8k', 'baseline/Q8_0/nothink/math500', 'baseline/Q8_0/think/gsm8k', 'baseline/Q8_0/think/math500', 'baseline/Q8_0/think/mmlupro']:
    reqs, W, real, rows = W8[name]; wall, lat, kv, fx = sim.fifo(reqs, W)
    print('     %-36s KV-read share of step time = %4.1f%%' % (name[-36:], 100 * kv / (kv + fx)))
print('\n== (3) who pays: token share vs GPU-time share (marginal cost b + c*depth per token; shared fixed part split per token) ')
for name in ['baseline/Q8_0/think/gsm8k', 'baseline/Q8_0/think/math500', 'baseline/Q8_0/think/mmlupro', 'baseline/Q8_0/nothink/math500', 'thinkingbudget/budget-128/think/math500', 'thinkingbudget/budget-0/think/mmlupro']:
    reqs, W, real, rows = W8[name]
    cost = [sim.gpu_cost(p, g, k=W) for p, g in reqs]; kvc = [sim.C * (p * g + g * (g - 1) / 2) for p, g in reqs]
    tok = [g for _, g in reqs]; T = sum(tok); Cs = sum(cost)
    tr = [i for i, r in enumerate(rows) if r['finish_reason'] == 'length']
    order = sorted(range(len(reqs)), key=lambda i: -tok[i]); top = order[:len(order) // 10]
    wrong = [i for i, r in enumerate(rows) if r['score'] == 0]
    print('  %-38s truncated: %2d req = %4.1f%% tokens = %4.1f%% GPU time | top-10%% longest: %4.1f%% tokens = %4.1f%% GPU time | wrong answers: %4.1f%% req = %4.1f%% tokens = %4.1f%% GPU time' % (name[-38:], len(tr),
          100 * sum(tok[i] for i in tr) / T, 100 * sum(cost[i] for i in tr) / Cs, 100 * sum(tok[i] for i in top) / T, 100 * sum(cost[i] for i in top) / Cs,
          100 * len(wrong) / len(reqs), 100 * sum(tok[i] for i in wrong) / T, 100 * sum(cost[i] for i in wrong) / Cs))
    # cost per token by depth decile
print('  GPU-ms per token by position in the output (batch of 12): ' + '  '.join('%d: %.1f' % (L, 1000 * (sim.A / 12 + sim.B + sim.C * L)) for L in [100, 500, 1000, 2000, 4000, 8000, 16000]))
print('\n== (4) counterfactuals on the recorded full-thinking workloads (closed batch of 200)')
for name in ['baseline/Q8_0/think/gsm8k', 'baseline/Q8_0/think/math500', 'baseline/Q8_0/think/mmlupro']:
    reqs, W, real, rows = W8[name]; tot = sum(g for _, g in reqs)
    base = sim.fifo(reqs, W)
    print('  %s  (simulated FIFO k=%d: wall %.0f s, mean latency %.0f s, median %.0f s)' % (name, W, base[0], lib.mean(base[1]), lib.median(base[1])))
    for win in [4096, 2048, 1024, 512]:
        w = sim.fifo(reqs, W, window=win)
        print('    KV window of %4d generated tokens (same tokens generated): wall %.0f s (%.2fx faster), throughput %.0f -> %.0f tok/s' % (win, w[0], base[0] / w[0], tot / base[0], tot / w[0]))
    for cap in [8192, 4096]:
        r2 = [(p, min(g, cap)) for p, g in reqs]; w = sim.fifo(r2, W)
        print('    output cap %5d: wall %.0f s (%.2fx faster), tokens %.0f%% of original, requests hitting cap %d' % (cap, w[0], base[0] / w[0], 100 * sum(g for _, g in r2) / tot, sum(g >= cap for _, g in reqs)))
    for k in [12, 24]:
        l = sim.las(reqs, k); f = sim.fifo(reqs, k)
        print('    k=%2d  FIFO mean/median latency %.0f / %.0f s  ->  least-attained-service %.0f / %.0f s (wall %.0f vs %.0f)' % (k, lib.mean(f[1]), lib.median(f[1]), lib.mean(l[1]), lib.median(l[1]), l[0], f[0]))
