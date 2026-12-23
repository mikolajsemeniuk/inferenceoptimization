"""Speed structure: reconstruct the worker-pool timeline from per-request latencies, then relate per-request generation speed
to concurrency and context length; share of prompt processing; throughput vs workers."""
import sys, os, json, glob, heapq, math; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib
def runs():
    """yield (benchmark, tag, task, think, workers, wall_s, throughput, rows) for every *.summary.json next to a jsonl"""
    for sp in sorted(glob.glob(lib.ROOT + '/**/*.summary.json', recursive=True)):
        jp = sp.replace('.summary.json', '.jsonl')
        if not os.path.exists(jp): continue
        s = json.load(open(sp))
        if isinstance(s, list) or 'workers' not in s: continue
        rows = [json.loads(l) for l in open(jp) if l.strip()]
        if not rows or 'latency_s' not in rows[0]: continue
        yield s, rows, jp
def timeline(rows, W):
    """simulate run.Map: jobs in order, W workers; duration = latency + overhead. Returns list of (start, end)."""
    free = [0.0] * W; heapq.heapify(free); out = []
    for r in rows:
        s = heapq.heappop(free); e = s + r.get('latency_s', 0) + r.get('overhead_s', 0)
        out.append((s, e)); heapq.heappush(free, e)
    return out
def avg_conc(iv):
    """for each interval, the time-average number of concurrently active intervals (including itself)"""
    ev = sorted([(s, 1) for s, e in iv] + [(e, -1) for s, e in iv]); pts = []; c = 0; cum = 0.0; last = 0.0
    # cumulative integral of concurrency over time, sampled at event points
    T = [0.0]; I = [0.0]
    for tt, dlt in ev:
        cum += c * (tt - last); last = tt; c += dlt; T.append(tt); I.append(cum)
    import bisect
    def integ(x):
        k = bisect.bisect_right(T, x) - 1; k = max(0, min(k, len(T) - 2))
        return I[k] + (I[k + 1] - I[k]) * ((x - T[k]) / (T[k + 1] - T[k]) if T[k + 1] > T[k] else 0)
    return [((integ(e) - integ(s)) / (e - s)) if e > s else 1 for s, e in iv]
if __name__ == '__main__':
    print('%-52s %-9s %2s %4s %8s %8s %7s %7s %7s %6s %6s' % ('run', 'task', 'W', 'n', 'wall_s', 'simwall', 'thr t/s', 'tps p50', 'conc', 'prompt%', 'gen%'))
    recs = []
    for s, rows, jp in runs():
        W = s['workers']; iv = timeline(rows, W); simwall = max(e for _, e in iv); ac = avg_conc(iv)
        lat = sum(r['latency_s'] for r in rows); ps = sum(r.get('prompt_s', 0) for r in rows); gs = sum(r.get('predict_s', 0) for r in rows)
        name = os.path.relpath(jp, lib.ROOT).replace('.jsonl', '')
        tw = sum(a * (e - st) for a, (st, e) in zip(ac, iv)) / max(sum(e - st for st, e in iv), 1e-9)
        print('%-52s %-9s %2d %4d %8.0f %8.0f %7.1f %7.1f %7.1f %6.1f %6.1f' % (name[:52], s['task'], W, len(rows), s['wall_s'], simwall, s['throughput_tokens_per_s'],
              lib.median([r['tokens_per_s'] for r in rows if r.get('tokens_per_s')]), tw, 100 * ps / max(lat, 1e-9), 100 * gs / max(lat, 1e-9)))
        for r, a, (st, e) in zip(rows, ac, iv):
            if r.get('completion_tokens', 0) >= 20 and r.get('predict_s', 0) > 0:
                recs.append(dict(run=name, task=s['task'], W=W, conc=a, ct=r['completion_tokens'], pt=r['prompt_tokens'], rt=r.get('reasoning_tokens', 0), tps=r['tokens_per_s'],
                                 gs=r['predict_s'], ps=r.get('prompt_s', 0), lat=r['latency_s'], cached=r.get('cached_tokens', 0), draft=r.get('draft_tokens', 0), think=r.get('think', False)))
    json.dump(recs, open(os.path.join(lib.HERE, 'speed_recs.json'), 'w'))
