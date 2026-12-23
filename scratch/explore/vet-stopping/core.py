"""Policy simulator on recorded seed-1 trajectories (votedata thinking run + probes at 250..4000 + forced answer at the 8192 cut
+ continuation to 16384). A policy = (schedule of probe cuts, stopping rule, zero checkpoint, terminal behaviour).
Costs: generated tokens (thinking + every probe answer + final answer) and GPU-seconds from the step law for k busy slots.
Probes run in place: the thinking stream pauses, the probe answer is generated on top of the same KV prefix (cache_prompt),
so a probe costs its answer tokens at the current depth and nothing else."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib, itertools
KS = [1, 4, 12, 32]
SUBSETS = [s for n in range(1, 6) for s in itertools.combinations(lib.CUTS, n)]
RULES = ['first', 'agree2', 'agree3', 'conf.9', 'conf.99', 'conf.999', 'agree2&conf.99']

def cost(parts, c=lib.C):
    """parts: list of (start depth, tokens). Returns (tokens, {k: gpu-s})."""
    return sum(g for _, g in parts), [sum(lib.seg(d, g, k, c) for d, g in parts) for k in KS]

def terminal(R, term):
    """what happens when no probe stopped the run. Returns (score, parts after the thinking prefix handled by caller, thinking end)."""
    p = R['pt']
    if R['fin'] == 'stop':
        return R['run_score'], [(p, R['T']), (p + R['T'], R['ans_tokens'])]
    T = R['T']                                  # truncated at the 8192 cap of the recorded run
    if term == '8k-zero': return 0.0, [(p, R['ct'])]
    if term == '8k-force': return R['full']['score'], [(p, T), (p + T, R['full']['L'])]
    if term == '8k-nothink':
        n = R['nt0'][0]; return n['score'], [(p, T), (n['pt'], n['ct'])]
    if term == '16k':
        c = R['cont']
        if c is None: return None, None
        return (c['score'] if c['closed'] else 0.0), [(p, T + c['add'])]
    raise ValueError(term)

def stops(rule, answers, pr):
    a = pr['answer']
    if not a: return False
    if rule == 'first': return True
    if rule == 'agree2': return len(answers) >= 2 and answers[-2] == a
    if rule == 'agree3': return len(answers) >= 3 and answers[-2] == a and answers[-3] == a
    if rule.startswith('conf'): return pr['conf'] is not None and pr['conf'] >= float(rule[4:])
    if rule == 'agree2&conf.99': return len(answers) >= 2 and answers[-2] == a and pr['conf'] is not None and pr['conf'] >= .99
    raise ValueError(rule)

def run_policy(R, sched, rule, zero, term, L=None, c=lib.C):
    """L: if set, every probe answer is billed as L tokens (counterfactual short / long probe), answers unchanged."""
    p = R['pt']; parts = []; answers = []
    if zero:
        n = R['nt0'][0]; parts.append((n['pt'], n['ct'])); answers.append(n['answer'] if n['fin'] == 'stop' else '')
    for cut in sched:
        if cut >= R['T']: break
        pr = R['probes'].get(cut)
        if pr is None: break
        l = pr['L'] if L is None else L
        parts.append((p + cut, l)); answers.append(pr['answer'])
        if stops(rule, answers, pr):
            parts.append((p, cut)); tok, g = cost(parts, c)
            return pr['score'], tok, g, cut
    sc, tail = terminal(R, term)
    if sc is None: return None
    tok, g = cost(parts + tail, c)
    return sc, tok, g, None

def full(R, term, c=lib.C):
    sc, tail = terminal(R, term)
    if sc is None: return None
    tok, g = cost(tail, c); return sc, tok, g, None
def nothink(R, c=lib.C):
    n = R['nt0'][0]; tok, g = cost([(n['pt'], n['ct'])], c); return n['score'], tok, g, None

def table(runs, term, L=None, c=lib.C, zero_opts=(False, True)):
    """{policy name: [(score, tokens, [gpu per k]) per run]} aligned with the returned list of run keys."""
    keys = [k for k in sorted(runs) if full(runs[k], term) is not None and runs[k]['nt0']]
    out = {'full': [full(runs[k], term, c)[:3] for k in keys], 'nothink': [nothink(runs[k], c)[:3] for k in keys]}
    for s in SUBSETS:
        for r in RULES:
            for z in zero_opts:
                if z and r in ('first',) : continue
                name = '%s|%s%s' % ('-'.join(map(str, s)), r, '+z' if z else '')
                out[name] = [run_policy(runs[k], s, r, z, term, L, c)[:3] for k in keys]
    return keys, out

def agg(rows, idx=None):
    if idx is None: idx = range(len(rows))
    n = len(idx)
    return (sum(rows[i][0] for i in idx) / n, sum(rows[i][1] for i in idx) / n, [sum(rows[i][2][j] for i in idx) / n for j in range(len(KS))])
