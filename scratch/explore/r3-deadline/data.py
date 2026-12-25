"""Recorded questions as 'trajectory records' for the deadline simulation. Stdlib only, run with python3 -I.

A record says what a request costs and scores under every stopping decision we have data for:
  P        prompt tokens
  T        thinking tokens of the recorded run
  nat      (answer tokens, score) when thinking ends by itself
  cuts     list of (c, L, score, answer, rewind): thinking stopped after c < T tokens, an answer of L tokens follows.
           rewind = thinking tokens dropped from the context before the answer (0 = forced answer on top of the thinking,
           c = the thinking is thrown away and the no-thinking answer is given: a LOWER BOUND, used for LongBench)
  nt       (tokens, score) of the no-thinking answer (deadline 0, decided at admission)
  problem  unit of the train / test split and of the bootstrap
"""
import collections
import glob
import json
import os
import random

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', 'output'))
INF = 10 ** 9
CUTS_REASON = [250, 500, 1000, 2000, 4000]
CUTS_LONG = [200, 350, 500, 700, 1000, 1500, 2000]

Rec = collections.namedtuple('Rec', 'qid problem task P T nat cuts nt')


def jl(path):
    with open(path) as f:
        for line in f:
            if line.strip():
                yield json.loads(line)


def load_reason(task):
    """GSM-Symbolic / MMLU-Pro, seed-1 thinking runs with forced answers at 250..4000 thinking tokens."""
    var = {v['id']: v for v in jl('%s/votedata/%s/variants.jsonl' % (ROOT, task))}
    think, nt0 = {}, {}
    for r in jl('%s/votedata/%s/runs.jsonl' % (ROOT, task)):
        if r['mode'] == 'think' and r['seed'] == 1:
            think[r['variant']] = r
        elif r['mode'] == 'nothink0':
            nt0[r['variant']] = r
    probes = collections.defaultdict(dict)
    for p in jl('%s/explore/trajectory/%s/probe.jsonl' % (ROOT, task)):
        if p.get('error') or p['seed'] != 1:
            continue
        probes[p['variant']]['full' if p['full'] else p['cut']] = p
    out = []
    for vid in sorted(probes):
        pr, t, n = probes[vid], think[vid], nt0[vid]
        full = pr['full']
        T = full['run_think_tokens']
        if t['finish_reason'] == 'stop':
            nat = (max(t['completion_tokens'] - t['reasoning_tokens'], 1), t['score'])
        else:                                   # hit the 8192 limit: forced answer on the whole trace
            nat = (max(full['tokens_predicted'], 1), full['score'])
        cuts = [(c, max(pr[c]['tokens_predicted'], 1), pr[c]['score'], pr[c]['answer'], 0)
                for c in CUTS_REASON if c in pr and c < T]
        out.append(Rec(vid, var[vid]['problem'], task, t['prompt_tokens'], T, nat, cuts,
                       (max(n['completion_tokens'], 1), n['score'])))
    return out


def load_long(arm='embedding-0.25'):
    """LongBench (HotpotQA, 2WikiMQA, MuSiQue) with thinking; a cut request falls back to the no-thinking answer
    of the same context (lower bound: no forced answers were recorded for these runs)."""
    def rows(mode):
        d = {}
        for f in sorted(glob.glob('%s/explore/reread/%s/%s/longbench-*.jsonl' % (ROOT, arm, mode))):
            for r in jl(f):
                d[r['id']] = r
        return d
    T, N = rows('think'), rows('nothink')
    out = []
    for i in sorted(set(T) & set(N)):
        t, n = T[i], N[i]
        rt = t['reasoning_tokens']
        nat = (max(t['completion_tokens'] - rt, 1), t['score'])
        nt = (max(n['completion_tokens'], 1), n['score'])
        cuts = [(c, nt[0], nt[1], None, c) for c in CUTS_LONG if c < rt]
        out.append(Rec(i, i, t.get('task', 'longbench'), t['prompt_tokens'], rt, nat, cuts, nt))
    return out


def pool(name):
    if name == 'reason':
        return load_reason('gsmsym') + load_reason('mmlupro')
    if name in ('gsmsym', 'mmlupro'):
        return load_reason(name)
    if name == 'long3k':
        return load_long('embedding-0.25')
    if name == 'longfull':
        return load_long('full')
    raise KeyError(name)


def split(recs, seed=1):
    """Two halves by problem (all phrasings of a problem stay together), stratified by task."""
    by = collections.defaultdict(set)
    for r in recs:
        by[r.task].add(r.problem)
    half = set()
    for task in sorted(by):
        ps = sorted(by[task])
        random.Random(seed * 1000003 + len(ps)).shuffle(ps)
        half.update(ps[:len(ps) // 2])
    a = [r for r in recs if r.problem in half]
    b = [r for r in recs if r.problem not in half]
    return a, b


if __name__ == '__main__':
    for name in ('gsmsym', 'mmlupro', 'long3k', 'longfull'):
        rs = pool(name)
        m = lambda x: sum(x) / len(x)
        print('%-9s n=%d problems=%d P=%.0f T=%.0f nat=%.3f nothink=%.3f (%.0f tok)' % (
            name, len(rs), len(set(r.problem for r in rs)), m([r.P for r in rs]), m([r.T for r in rs]),
            m([r.nat[1] for r in rs]), m([r.nt[1] for r in rs]), m([r.nt[0] for r in rs])))
        grid = CUTS_LONG if name.startswith('long') else CUTS_REASON
        for D in grid:
            sc, tk = [], []
            for r in rs:
                c = [x for x in r.cuts if x[0] == D]
                if c:
                    sc.append(c[0][2]); tk.append(D + c[0][1])
                else:
                    sc.append(r.nat[1]); tk.append(r.T + r.nat[0])
            print('   fixed deadline %5d: score %.3f, tokens %.0f, cut %.0f%%' % (
                D, m(sc), m(tk), 100 * m([any(x[0] == D for x in r.cuts) for r in rs])))
