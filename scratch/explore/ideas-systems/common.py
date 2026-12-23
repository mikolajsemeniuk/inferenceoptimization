"""Shared loader for the ideas-systems kill-tests. Builds a compact cache (traj_<task>.json) from the recorded runs:
per variant: the seed-1 thinking run, its forced-answer probes, the no-think answers, the continuation past 8192."""
import json, os, random, math
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
OUT = os.path.join(ROOT, 'output')
# Step law hard-coded (do not read cross/stepmodel.json: importing cross/s5b_stepmodel.py rewrites that file).
# step_s = A + B * active_streams + C * (context tokens held by active slots). Fitted on 1-16 slots; beyond 16 slots it is an extrapolation (9-21% off at 40).
A, B, C = 0.0358, 0.00087, 1.14e-06
CUTS = [250, 500, 1000, 2000, 4000]
def build(task):
    V = {}
    for l in open(f'{OUT}/votedata/{task}/variants.jsonl'):
        d = json.loads(l); V[d['id']] = dict(problem=d['problem'], cls=d['class'], phrasing=d['phrasing'], think={}, nothink=[], nothink0=[], probes={})
    for l in open(f'{OUT}/votedata/{task}/runs.jsonl'):
        r = json.loads(l); v = V.get(r['variant'])
        if v is None: continue
        rec = dict(ans=r['answer'], score=int(float(r['score'])), p=int(r['prompt_tokens']), g=int(r['completion_tokens']),
                   rt=int(r['reasoning_tokens']), fin=r['finish_reason'], lat=float(r['latency_s']), tps=float(r['tokens_per_s']))
        if r['mode'] == 'think': v['think'][str(r['seed'])] = rec
        else: v[r['mode']].append(rec)
    for l in open(f'{OUT}/explore/trajectory/{task}/probe.jsonl'):
        p = json.loads(l)
        if p.get('error') or p['variant'] not in V or p['seed'] != 1: continue
        key = 'full' if p['full'] else str(p['cut'])
        V[p['variant']]['probes'][key] = dict(ans=p['answer'], score=p['score'], n=p['tokens_predicted'], cut=p['cut'],
                                              lp=[x['logprob'] for x in (p.get('completion_probabilities') or [])][-12:])
    try:
        for l in open(f'{OUT}/explore/trajectory/{task}/continue.jsonl'):
            c = json.loads(l)
            if c['variant'] in V: V[c['variant']]['cont'] = dict(closed=c['closed'], ans=c['answer'], score=c['score'], n=c.get('tokens_predicted', 0), given=c.get('given_tokens', 0))
    except FileNotFoundError: pass
    json.dump(V, open(f'{HERE}/traj_{task}.json', 'w'))
    return V
def load(task):
    f = f'{HERE}/traj_{task}.json'
    if not os.path.exists(f): return build(task)
    return json.load(open(f))
def usable(V):
    """variants with a seed-1 thinking run, a full probe and a greedy no-think answer"""
    return {k: v for k, v in V.items() if '1' in v['think'] and 'full' in v['probes'] and v['nothink0']}
def tok_cost(depth, n, k=12, a=A, b=B, c=C, marginal=False):
    """GPU-seconds of n tokens generated starting at context depth `depth` in a batch of k (own share of the weight read: a/k).
    marginal=True: the stream rides on a batch that runs anyway (pays only b + c*depth)."""
    fixed = b if marginal else a / k + b
    return n * fixed + c * (depth * n + n * (n - 1) / 2)
def boot(vals_by_problem, fn, B_=2000, seed=0):
    """cluster bootstrap over problems; vals_by_problem: dict problem -> list of items; fn(list of items)->float"""
    rnd = random.Random(seed); ps = list(vals_by_problem); out = []
    for _ in range(B_):
        s = []
        for _ in ps: s.extend(vals_by_problem[rnd.choice(ps)])
        out.append(fn(s))
    out.sort(); return out[int(0.025 * B_)], out[int(0.975 * B_)]
mean = lambda x: sum(x) / len(x) if x else float('nan')
if __name__ == '__main__':
    for t in ['gsmsym', 'mmlupro']:
        V = build(t); U = usable(V)
        print(t, len(V), 'usable', len(U), 'think acc', mean([v['think']['1']['score'] for v in U.values()]), 'tokens', mean([v['think']['1']['g'] for v in U.values()]),
              'prompt', mean([v['think']['1']['p'] for v in U.values()]), 'cont', sum('cont' in v for v in V.values()))
