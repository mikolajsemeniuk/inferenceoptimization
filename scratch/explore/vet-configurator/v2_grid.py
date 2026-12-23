"""Kill-test (b): configuration grid on recorded workloads, computed with the step-law simulator (no GPU).
Workloads: no-think GSM8K; thinking GSM-Sym and MMLU-Pro (votedata seed 1, extended to 16k with continue.jsonl, probes from
probe.jsonl); thinking MATH-500 / GSM8K / MMLU-Pro from the baseline (cap 16384) with the recorded soft budgets.
Axes: slots 1..64, thinking cap (2k/4k/8k/16k, no-think fallback or forced answer), early exit ("two consecutive probes
agree"), weight precision (Q8_0 law vs Q4_K_M law from v2a_q4law.py).
Outputs per configuration: saturated throughput (tokens/s, requests/h, correct answers/h), per-stream speed, and mean/p95
latency under Poisson arrivals. Writes grid.json; v3_sweet.py turns it into sweet spots.
Run: python3 -I v2_grid.py"""
import sys, os, json, random, multiprocessing
HERE = os.path.dirname(os.path.abspath(__file__)); CROSS = os.path.join(HERE, '..', 'cross'); sys.path.insert(0, CROSS); sys.path.insert(0, HERE)
import lib, vsim
m = lib.mean
LAWS = json.load(open(os.path.join(HERE, 'laws.json')))
KS = [1, 2, 4, 8, 12, 16, 24, 32, 48, 64]
LOADS = [0.3, 0.6, 0.9, 1.5, 2.5]      # arrival rate as a multiple of the capacity of (Q8_0, cap 16k, no early exit, 16 slots)
NSAT, NPOI, WARM = 3000, 3000, 300
CUTS = [250, 500, 1000, 2000, 4000]

# ---------------------------------------------------------------- workloads -> policies -> [(segments, score, problem)]
def trajectory(task):
    S = json.load(open(os.path.join(HERE, 'slim.json')))[task]
    nt = {}
    for r in S['runs']:
        if r['mode'] == 'nothink0' and r['variant'] not in nt: nt[r['variant']] = r
    pr = {}
    for p in S['probe']:
        if p['seed'] == 1: pr.setdefault(p['variant'], {})['full' if p['full'] else p['cut']] = p
    co = {c['variant']: c for c in S['continue'] if c['seed'] == 1}
    items = []
    for r in S['runs']:
        if r['mode'] != 'think' or r['seed'] != 1 or r['variant'] not in nt: continue
        v = r['variant']; items.append(dict(v=v, prob=S['variants'][v]['problem'], p=r['prompt_tokens'], ct=r['completion_tokens'], rt=r['reasoning_tokens'], score=r['score'],
                                             trunc=r['finish_reason'] == 'length', nt_ct=nt[v]['completion_tokens'], nt_score=nt[v]['score'], pr=pr.get(v, {}), co=co.get(v)))
    return items
def natural(it):
    """(tokens, score, finished) of the plain thinking run under a 16384 cap."""
    if not it['trunc']: return it['ct'], it['score'], True
    c = it['co']
    if c and c['closed'] and it['ct'] + c['tokens_predicted'] <= 16384: return it['ct'] + c['tokens_predicted'], c['score'], True
    return 16384, 0.0, False
def pol_nothink(it): return [(it['p'], it['nt_ct'])], it['nt_score']
def pol_cap(C, how):
    """how='fallback': at C output tokens stop and serve a fresh no-think answer; how='forced': at C thinking tokens force the answer (probe)."""
    def f(it):
        g, sc, done = natural(it); p = it['p']
        if how == 'fallback':
            if done and g <= C: return [(p, g)], sc
            return [(p, C), (p, it['nt_ct'])], it['nt_score']
        key = 'full' if C >= 8000 else C
        if (C >= 8000 and not it['trunc']) or (C < 8000 and key not in it['pr']): return [(p, it['ct'])], it['score']
        q = it['pr'].get(key)
        if q is None: return [(p, it['ct'])], it['score']
        cut = q['cut']; return [(p, cut), (p + cut, q['tokens_predicted'])], q['score']
    return f
def pol_ee(C):
    """probes after 250/500/1000/2000/4000 thinking tokens, stop when two consecutive probes give the same answer; otherwise think on
    to the natural end, or to cap C and then serve a no-think answer. Probe answers are generated in the same slot and then dropped."""
    def f(it):
        g, sc, done = natural(it); p = it['p']; segs = []; pos = 0; prev = None
        for c in CUTS:
            q = it['pr'].get(c)
            if q is None or c >= C: break
            segs.append((p + pos, c - pos)); pos = c; segs.append((p + c, q['tokens_predicted']))
            if prev is not None and q['answer'] != '' and q['answer'] == prev: return segs, q['score']
            prev = q['answer']
        if done and g <= C: return segs + [(p + pos, max(g - pos, 0))], sc
        return segs + [(p + pos, max(C - pos, 0)), (p, it['nt_ct'])], it['nt_score']
    return f
def traj_policies():
    P = {'nothink': pol_nothink}
    for C in [2048, 4096, 8192, 16384]: P['cap%d' % C] = pol_cap(C, 'fallback')
    for C in [2000, 4000, 8192]: P['forced%d' % C] = pol_cap(C, 'forced')
    for C in [2048, 4096, 8192, 16384]: P['ee+cap%d' % C] = pol_ee(C)
    return P
def baseline(task):
    D = lib.load(); out = {}
    ids = sorted(D['think'][task]); nt = D['nothink'][task]
    def rows(f): return [(f(i), i) for i in ids]
    out['nothink'] = [([(nt[i]['pt'], nt[i]['ct'])], nt[i]['score'], i) for i in ids]
    for C in [2048, 4096, 8192, 16384]:
        o = []
        for i in ids:
            r = D['think'][task][i]
            if r['fin'] != 'length' and r['ct'] <= C: o.append(([(r['pt'], r['ct'])], r['score'], i))
            else: o.append(([(r['pt'], C), (nt[i]['pt'], nt[i]['ct'])], nt[i]['score'], i))
        out['cap%d' % C] = o
    for b in ['b128', 'b256', 'b512', 'b1024', 'b2048']:
        if task in D.get(b, {}): out['soft' + b[1:]] = [([(D[b][task][i]['pt'], D[b][task][i]['ct'])], D[b][task][i]['score'], i) for i in ids if i in D[b][task]]
    return out
def workloads():
    W = {}
    for task in ['gsmsym', 'mmlupro']:
        items = trajectory(task); W['think-' + task] = {name: [(*f(it), it['prob']) for it in items] for name, f in traj_policies().items()}
    for task in ['math500', 'gsm8k', 'mmlupro']:
        W['think-%s-200' % task] = baseline(task)
    g = baseline('gsm8k'); W['nothink-gsm8k'] = {'nothink': g['nothink']}
    return W

# ---------------------------------------------------------------- evaluation
def stats(rows):
    """closed-form inputs: mean tokens E[g], mean sum of depths E[S], accuracy."""
    g = m([sum(s[1] for s in segs) for segs, _, _ in rows]); S = m([sum(d * n + n * (n - 1) / 2.0 for d, n in segs) for segs, _, _ in rows])
    return g, S, m([sc for _, sc, _ in rows])
def boot(rows, ref=None, B=2000, seed=5):
    """95% CI of accuracy (and of the paired difference to ref) by bootstrap over problems."""
    by = {}
    for j, (_, sc, pb) in enumerate(rows): by.setdefault(pb, []).append((sc, ref[j][1] if ref else 0.0))
    keys = sorted(by, key=str); rnd = random.Random(seed); acc = []; dif = []
    for _ in range(B):
        x = [v for _ in keys for v in by[rnd.choice(keys)]]
        acc.append(m([a for a, _ in x])); dif.append(m([a - b for a, b in x]))
    acc.sort(); dif.sort(); lo, hi = int(.025 * B), int(.975 * B)
    return (acc[lo], acc[hi]), (dif[lo], dif[hi]), len(keys)
def job(args):
    kind, wl, pol, prec, k, load, rate, segs_scores = args
    law = LAWS[prec]; a, b, c = law['a'], law['b'], law['c']
    rnd = random.Random(1234); n = len(segs_scores)
    N = NSAT if kind == 'sat' else NPOI
    idx = [rnd.randrange(n) for _ in range(N)]
    reqs = [list(segs_scores[i][0]) for i in idx]; toks = [sum(s[1] for s in r) for r in reqs]
    if kind == 'sat':
        o = vsim.run(reqs, k, a=a, b=b, c=c)
        sp = [g / (e - s) for g, s, e in zip(toks, o['start'], o['end']) if g >= 20 and e > s]
        return dict(kind=kind, wl=wl, pol=pol, prec=prec, k=k, tok_s=o['tok'] / o['wall'], req_h=3600 * N / o['wall'], corr_h=3600 * sum(segs_scores[i][1] for i in idx) / o['wall'],
                    stream=m(sp), stream_p10=vsim.pct(sp, .10), kv=o['kv'] / (o['kv'] + o['fx']), peak=o['peak'])
    arr = vsim.poisson(N, rate, seed=77)
    o = vsim.run(reqs, k, a=a, b=b, c=c, arrivals=arr)
    lat = [e - t for t, e in zip(arr, o['end'])][WARM:]; wait = [s - t for t, s in zip(arr, o['start'])][WARM:]
    sp = [g / (e - s) for g, s, e in list(zip(toks, o['start'], o['end']))[WARM:] if g >= 20 and e > s]
    # unstable if the backlog keeps growing: compare the waits of the last fifth with the middle
    late = m(wait[-len(wait) // 5:]); mid = m(wait[len(wait) // 5: 2 * len(wait) // 5])
    return dict(kind=kind, wl=wl, pol=pol, prec=prec, k=k, load=load, rate=rate, mean=m(lat), p50=vsim.pct(lat, .5), p95=vsim.pct(lat, .95), wait=m(wait), stream=m(sp), late_wait=late, mid_wait=mid, peak=o['peak'], occ=o['occ'])
if __name__ == '__main__':
    W = workloads(); out = {'meta': {}, 'sat': [], 'poi': []}
    jobs = []
    for wl, pols in W.items():
        ref = pols.get('cap16384') or pols['nothink']
        out['meta'][wl] = {}
        for pol, rows in pols.items():
            g, S, acc = stats(rows); (alo, ahi), (dlo, dhi), npb = boot(rows, ref if len(ref) == len(rows) else None)
            out['meta'][wl][pol] = dict(n=len(rows), problems=npb, tokens=g, depthsum=S, L=S / g, acc=acc, acc_lo=alo, acc_hi=ahi, dacc=acc - m([r[1] for r in ref]), d_lo=dlo, d_hi=dhi,
                                        tok_p50=vsim.pct([sum(s[1] for s in r[0]) for r in rows], .5), tok_p95=vsim.pct([sum(s[1] for s in r[0]) for r in rows], .95))
            ss = [(r[0], r[1]) for r in rows]
            for prec in ['Q8_0', 'Q4_K_M']:
                for k in KS: jobs.append(('sat', wl, pol, prec, k, None, None, ss))
    with multiprocessing.Pool(10) as pool:
        out['sat'] = pool.map(job, jobs, chunksize=4)
        cap = {(r['wl'], r['pol'], r['prec'], r['k']): r['req_h'] for r in out['sat']}
        jobs = []
        for wl, pols in W.items():
            refpol = 'cap16384' if 'cap16384' in pols else 'nothink'
            base = cap[(wl, refpol, 'Q8_0', 16)] / 3600.0; out['meta'][wl]['_ref_req_s'] = base
            for pol, rows in pols.items():
                ss = [(r[0], r[1]) for r in rows]
                for prec in ['Q8_0', 'Q4_K_M']:
                    for k in KS:
                        for load in LOADS:
                            rate = load * base
                            if rate >= 0.98 * cap[(wl, pol, prec, k)] / 3600.0:
                                out['poi'].append(dict(kind='poi', wl=wl, pol=pol, prec=prec, k=k, load=load, rate=rate, overload=True)); continue
                            jobs.append(('poi', wl, pol, prec, k, load, rate, ss))
        out['poi'] += pool.map(job, jobs, chunksize=4)
    json.dump(out, open(os.path.join(HERE, 'grid.json'), 'w'))
    print('workloads %d, saturated runs %d, Poisson runs %d (%d skipped as overloaded)' % (len(W), len(out['sat']), len(out['poi']), sum(1 for r in out['poi'] if r.get('overload'))))
