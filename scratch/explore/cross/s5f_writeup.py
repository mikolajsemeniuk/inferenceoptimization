"""How much GPU time is the write-up phase (answer tokens generated on top of the whole thinking trace)? What if the trace were evicted down to its tail before the write-up (the tracecompress tail-150 runs are exactly that writer)? Also: leak as a self-routing signal."""
import sys, os, json; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib, sim
d = lib.load(); E = json.load(open(os.path.join(lib.HERE, 'rebound_events.json')))
k = 12
def seg(depth0, n): return n * (sim.A / k + sim.B) + sim.C * (depth0 * n + n * (n - 1) / 2)
print('== write-up phase after full thinking')
for t in ['gsm8k', 'math500', 'mmlupro']:
    F = d['think'][t]; T150 = d['trace-tail-150'][t]; ids = [i for i in F if i in T150]
    tot = sum(seg(F[i]['pt'], F[i]['ct']) for i in ids)
    think = sum(seg(F[i]['pt'], F[i]['rt']) for i in ids)
    wr = sum(seg(F[i]['pt'] + F[i]['rt'], F[i]['ct'] - F[i]['rt']) for i in ids)
    wr_tail = sum(seg(T150[i]['pt'], T150[i]['ct']) for i in ids)     # recorded tail-150 writer: its own prompt (question + 150 words) and its own output length
    wr_shallow = sum(seg(F[i]['pt'] + 300, F[i]['ct'] - F[i]['rt']) for i in ids)
    print('  %-8s n=%3d write-up = %4.1f%% of tokens but %4.1f%% of GPU time | with the trace evicted to its last ~150 words: write-up cost x%.2f (same length) or x%.2f (recorded tail-150 writer), total GPU time -%4.1f%% / -%4.1f%% | accuracy of tail-150 writer vs thinking run: %+.1f pts' % (
        t, len(ids), 100 * sum(F[i]['ct'] - F[i]['rt'] for i in ids) / sum(F[i]['ct'] for i in ids), 100 * wr / tot, wr_shallow / wr, wr_tail / wr, 100 * (wr - wr_shallow) / tot, 100 * (wr - wr_tail) / tot,
        100 * lib.mean([T150[i]['score'] - F[i]['score'] for i in ids])))
print('== leak at budget 128 as a self-routing signal (model keeps thinking in the answer when it "needs" to)')
for t in ['gsm8k', 'math500', 'mmlupro']:
    ev = E[t]['b128']; F = d['think'][t]; ids = list(ev)
    lk = {i: float(ev[i]['mode'] == 'leak') for i in ids}
    def A(pos): return lib.auc([lk[i] for i in ids if pos(i)], [lk[i] for i in ids if not pos(i)])
    med = lib.median([F[i]['ct'] for i in ids])
    print('  %-8s leak rate %.0f%% | AUC of leak for: no-think wrong %.2f | thinking helps %.2f | full run long (>median) %.2f | P(leak | full run >= 4000 tok) = %.0f%% vs %.0f%% below' % (t, 100 * lib.mean(list(lk.values())),
          A(lambda i: ev[i]['b0score'] == 0), A(lambda i: ev[i]['b0score'] == 0 and ev[i]['fullscore'] == 1), A(lambda i: F[i]['ct'] > med),
          100 * lib.mean([lk[i] for i in ids if F[i]['ct'] >= 4000] or [0]), 100 * lib.mean([lk[i] for i in ids if F[i]['ct'] < 4000] or [0])))
    for m in ['restart', 'leak']:
        I = [i for i in ids if ev[i]['mode'] == m]
        print('      %-7s n=%3d: acc no-think %5.1f | this run %5.1f | full %5.1f || questions where thinking helps: %2d of %d' % (m, len(I), 100 * lib.mean([ev[i]['b0score'] for i in I]), 100 * lib.mean([ev[i]['score'] for i in I]),
              100 * lib.mean([ev[i]['fullscore'] for i in I]), sum(ev[i]['b0score'] == 0 and ev[i]['fullscore'] == 1 for i in I), sum(ev[i]['b0score'] == 0 and ev[i]['fullscore'] == 1 for i in ids)))
