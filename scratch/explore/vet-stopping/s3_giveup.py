"""Kill-test (b): the give-up point. For the runs still thinking at depth d: accuracy and cost FROM d ON of
  stop    = force the answer now (recorded probe at d),
  cont    = keep thinking to the natural end (cap 16384: votedata run + continue.jsonl),
  restart = drop the trace and serve the greedy no-think answer (a new shallow request).
GPU-seconds from the step law for k busy slots. Part 1 is the unconditional cap curve (think to d, then force), parts 2-4 are conditional
on being alive at d. Bootstrap over problems."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib, core, json
KS = core.KS
def g(parts): return [sum(lib.seg(d, n, k) for d, n in parts) for k in KS]
for task in lib.TASKS:
    runs, var, cont, think, nt0 = lib.load(task)
    R = [r for r in runs.values() if r['nt0'] and (r['fin'] == 'stop' or r['cont'])]
    prob = [r['problem'] for r in R]
    print('===== %s (seed 1, n=%d)' % (task, len(R)))
    # ---- part 1: cap curve
    print(' part 1: think to the cap, then force the answer (cap 0 = no thinking). marginal = points gained per extra GPU-second over the previous cap')
    print('   cap      acc   [95%% CI of step]   tokens |  GPU-s k=1   k=4   k=12   k=32 | marginal pt/GPU-s k=1    k=4    k=12   k=32 | reached cap')
    prev = None
    for cap in [0, 250, 500, 1000, 2000, 4000, 8192, 16384]:
        rows = []
        for r in R:
            if cap == 0: rows.append(core.nothink(r)[:3] + (1,))
            elif cap == 8192: rows.append(core.full(r, '8k-force')[:3] + (int(r['fin'] == 'length'),))
            elif cap == 16384: rows.append(core.full(r, '16k')[:3] + (int(r['fin'] == 'length' and not r['cont']['closed']),))
            else: 
                x = core.run_policy(r, (cap,), 'first', False, '16k'); rows.append(x[:3] + (int(x[3] is not None),))
        a, t, gg = core.agg(rows)
        if prev:
            d = lib.boot(prob, [x[0] - y[0] for x, y in zip(rows, prev[0])]); pa, pt, pg = prev[1]
            mar = ['%6.3f' % (100 * (a - pa) / (gg[j] - pg[j])) for j in range(4)]
            print('   %5d  %5.1f  %+5.1f [%+5.1f,%+5.1f]  %6.0f | %8.1f %6.1f %6.1f %6.1f |            %s | %5.1f%%' % (cap, 100 * a, 100 * d[0], 100 * d[1], 100 * d[2], t, gg[0], gg[1], gg[2], gg[3], ' '.join(mar), 100 * lib.mean([x[3] for x in rows])))
        else: print('   %5d  %5.1f                       %6.0f | %8.1f %6.1f %6.1f %6.1f |' % (cap, 100 * a, t, gg[0], gg[1], gg[2], gg[3]))
        prev = (rows, (a, t, gg))
    # ---- part 2: conditional on alive at d
    print(' part 2: runs still thinking at depth d. accuracy of each option, GPU-s it costs from d on (k=1 / 12 / 32), and points per GPU-s of continuing over the better alternative')
    for d in [250, 500, 1000, 2000, 4000, 8192]:
        if d == 8192: al = [r for r in R if r['fin'] == 'length']
        else: al = [r for r in R if r['T'] > d and d in r['probes']]
        if len(al) < 5: continue
        pb = [r['problem'] for r in al]
        st = []; co = []; rs = []; gs = []; gc = []; gr = []; rem = []
        for r in al:
            p = r['pt']; pr = r['full'] if d == 8192 else r['probes'][d]; dd = r['T'] if d == 8192 else d
            st.append(pr['score']); gs.append(g([(p + dd, pr['L'])]))
            if r['fin'] == 'stop': co.append(r['run_score']); gc.append(g([(p + dd, r['T'] - dd), (p + r['T'], r['ans_tokens'])])); rem.append(r['T'] - dd + r['ans_tokens'])
            else:
                c = r['cont']; co.append(c['score'] if c['closed'] else 0.0); gc.append(g([(p + dd, r['T'] - dd + c['add'])])); rem.append(r['T'] - dd + c['add'])
            n = r['nt0'][0]; rs.append(n['score']); gr.append(g([(n['pt'], n['ct'])]))
        ma = lambda x, j: lib.mean([v[j] for v in x])
        cs = lib.boot(pb, [a - b for a, b in zip(co, st)]); cr = lib.boot(pb, [a - b for a, b in zip(co, rs)]); sr = lib.boot(pb, [a - b for a, b in zip(st, rs)])
        print('   d=%5d alive n=%3d (%4.1f%%) | stop %5.1f  cont %5.1f  restart %5.1f | cont-stop %+5.1f [%+5.1f,%+5.1f]  cont-restart %+5.1f [%+5.1f,%+5.1f]  stop-restart %+5.1f [%+5.1f,%+5.1f] | remaining tokens if cont: mean %5.0f' % (
            d, len(al), 100 * len(al) / len(R), 100 * lib.mean(st), 100 * lib.mean(co), 100 * lib.mean(rs), 100 * cs[0], 100 * cs[1], 100 * cs[2], 100 * cr[0], 100 * cr[1], 100 * cr[2], 100 * sr[0], 100 * sr[1], 100 * sr[2], lib.mean(rem)))
        alt = 'stop' if lib.mean(st) >= lib.mean(rs) else 'restart'; aa = st if alt == 'stop' else rs; ga = gs if alt == 'stop' else gr
        line = '            GPU-s from d on:'
        for j, k in enumerate(KS):
            eta = 100 * (lib.mean(co) - lib.mean(aa)) / (ma(gc, j) - ma(ga, j))
            line += '  k=%-2d stop %5.1f cont %6.1f restart %5.1f -> cont vs %s: %+.3f pt/GPU-s |' % (k, ma(gs, j), ma(gc, j), ma(gr, j), alt, eta)
        print(line)
    # reference price of accuracy for a fresh request: full thinking vs no-think
    F = [core.full(r, '16k') for r in R]; N = [core.nothink(r) for r in R]
    print(' reference: fresh request, full thinking (16k) over no-think: %+.1f pt for' % (100 * (lib.mean([x[0] for x in F]) - lib.mean([x[0] for x in N]))),
          ' | '.join('k=%d: %.1f GPU-s -> %.3f pt/GPU-s' % (k, lib.mean([x[2][j] - y[2][j] for x, y in zip(F, N)]), 100 * (lib.mean([x[0] for x in F]) - lib.mean([x[0] for x in N])) / lib.mean([x[2][j] - y[2][j] for x, y in zip(F, N)])) for j, k in enumerate(KS)))
    # ---- part 3: beyond 8192, all seeds of continue.jsonl
    print(' part 3: runs cut at 8192 and continued (all seeds): alive at depth d = still thinking at d')
    C = []
    for (v, s), c in cont.items():
        t = think[v][s]; n = nt0[v][0] if nt0[v] else None
        if n is None: continue
        C.append(dict(problem=var[v]['problem'], end=c['given'] + c['addthink'], closed=c['closed'], score=c['score'] if c['closed'] else 0.0, tot=c['given'] + c['add'], pt=t['pt'], nt=n['score'], ntct=n['ct'], ntpt=n['pt']))
    for d in [8192, 9000, 10000, 12000, 14000]:
        al = [c for c in C if (c['end'] > d or not c['closed'])] if d > 8192 else C
        if len(al) < 5: continue
        pb = [c['problem'] for c in al]; df = lib.boot(pb, [c['score'] - c['nt'] for c in al])
        gc = [g([(c['pt'] + max(d, 8000), c['tot'] - max(d, 8000))]) for c in al] if d > 8192 else [g([(c['pt'] + c['tot'] - (c['tot'] - 0), 0)]) for c in al]
        gc = [g([(c['pt'] + min(d, c['tot']), max(c['tot'] - d, 0))]) for c in al]
        gr = [g([(c['ntpt'], c['ntct'])]) for c in al]
        print('   d=%5d n=%3d problems=%3d | closes before 16k %5.1f%% | cont %5.1f  restart %5.1f  diff %+5.1f [%+5.1f,%+5.1f] | GPU-s cont/restart k=1 %6.1f/%4.1f  k=12 %5.1f/%3.1f  k=32 %5.1f/%3.1f | pt/GPU-s k=1 %+.3f k=12 %+.3f k=32 %+.3f' % (
            d, len(al), len(set(pb)), 100 * lib.mean([c['closed'] for c in al]), 100 * lib.mean([c['score'] for c in al]), 100 * lib.mean([c['nt'] for c in al]), 100 * df[0], 100 * df[1], 100 * df[2],
            lib.mean([x[0] for x in gc]), lib.mean([x[0] for x in gr]), lib.mean([x[2] for x in gc]), lib.mean([x[2] for x in gr]), lib.mean([x[3] for x in gc]), lib.mean([x[3] for x in gr]),
            *[100 * df[0] / (lib.mean([x[j] for x in gc]) - lib.mean([x[j] for x in gr])) for j in (0, 2, 3)]))
# ---- part 4: baseline 16k runs (one run per question, 200 questions per task)
print('===== part 4: output/baseline/Q8_0 (cap 16384, n=200 per task): questions whose thinking run is longer than d output tokens')
for task in ['gsm8k', 'math500', 'mmlu', 'mmlupro']:
    T = {r['id']: r for r in lib.jl(f'{lib.ROOT}/baseline/Q8_0/think/{task}.jsonl')}; N = {r['id']: r for r in lib.jl(f'{lib.ROOT}/baseline/Q8_0/nothink/{task}.jsonl')}
    ids = [i for i in T if i in N]
    fa = lib.mean([T[i]['score'] for i in ids]); na = lib.mean([N[i]['score'] for i in ids])
    print(' %s n=%d full %.1f nothink %.1f' % (task, len(ids), 100 * fa, 100 * na))
    for d in [0, 1000, 2000, 4000, 8192, 12000]:
        al = [i for i in ids if T[i]['completion_tokens'] > d]
        if len(al) < 5: continue
        df = lib.boot(al, [T[i]['score'] - N[i]['score'] for i in al])
        gc = [g([(T[i]['prompt_tokens'] + d, T[i]['completion_tokens'] - d)]) for i in al]; gr = [g([(N[i]['prompt_tokens'], N[i]['completion_tokens'])]) for i in al]
        print('   d=%5d alive n=%3d | hit 16k cap %2d | cont %5.1f restart %5.1f diff %+5.1f [%+5.1f,%+5.1f] | GPU-s cont/restart k=1 %6.1f/%4.1f k=12 %5.1f/%3.1f | pt/GPU-s k=1 %+.3f k=12 %+.3f k=32 %+.3f' % (
            d, len(al), sum(1 for i in al if T[i]['finish_reason'] == 'length'), 100 * lib.mean([T[i]['score'] for i in al]), 100 * lib.mean([N[i]['score'] for i in al]), 100 * df[0], 100 * df[1], 100 * df[2],
            lib.mean([x[0] for x in gc]), lib.mean([x[0] for x in gr]), lib.mean([x[2] for x in gc]), lib.mean([x[2] for x in gr]),
            *[100 * df[0] / (lib.mean([x[j] for x in gc]) - lib.mean([x[j] for x in gr])) for j in (0, 2, 3)]))
