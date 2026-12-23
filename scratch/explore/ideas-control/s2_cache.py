"""Kill-test C1/C2: what the recorded trajectory of an earlier request u gives to a later request v of the same problem.
Pairs: paraphrase (same numbers, other phrasing) and near-miss (GSM-Symbolic: same template, other numbers: the answer is not reusable).
u was served by the baseline (two consecutive probes agree); the cache keeps u's served answer a_u and its exit depth e_u.
Policies for v (all costs: thinking tokens + every probe's answer tokens, GPU-seconds by the cost law):
  base        two-agree on v alone (no cache)
  classic     serve a_u, no model call (paraphrase pairs only; needs a perfect gate)
  verify      a_u is 'probe zero': v exits at its first probe if that probe equals a_u, else two-agree as usual (answer never shown to the model)
  verify-nt   v answers without thinking; equal to a_u -> serve, else base (blind agree-or-think)
  depth1      answer-free: if u exited at the first possible point (e_u <= 500), v takes ONE probe at 250 and serves it; else base
  depthS      answer-free: as depth1, and when u exited late (e_u >= 2000 or never) v starts its ladder at 500 (skips the 250 probe)
  effort      answer-free competitor (signals/findings.md idea 2): if u's no-think answer equalled u's thinking answer, v answers without thinking; else base
  verify+depthS  both
"""
import os, sys, collections; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib
from lib import mean, CUTS
from s1_stop import rule

def served(R):
    """what the baseline served for this request: (answer, score, exit depth or T)."""
    prev = None
    for d, p in lib.traj(R)[:-1]:
        if prev is not None and p['answer'] and p['answer'] == prev: return p['answer'], p['score'], d
        prev = p['answer']
    if R['fin'] == 'length': return None, 0, 9999
    return R['run_answer'], R['run_score'], R['T'] + 10000   # finished by itself: never exited early
def eq(a, b): return a is not None and b is not None and (a == b or lib._ex.numeq(a, b))

def pol(name, u, v):
    au, su, eu = served(u)
    if name == 'base':
        s, a, _ = rule(v); return s, a.tok, a.gpu
    if name == 'classic': return su, 0, 0.0
    if name in ('verify', 'verify+depthS'):
        sched = CUTS
        if name == 'verify+depthS':
            if eu <= 500:
                tr = lib.traj(v)
                if tr[0][0] == 250:
                    a = lib.Acct(v); a.probe(250, tr[0][1]['L']); return tr[0][1]['score'], a.tok, a.gpu
            elif eu >= 2000: sched = CUTS[1:]
        s, a, _ = rule(v, sched=sched, zero=au); return s, a.tok, a.gpu
    if name == 'verify-nt':
        n = v['nt0'][0]; g = lib.seg(v['pt'], n['ct'])
        if eq(n['answer'], au): return n['score'], n['ct'], g
        s, a, _ = rule(v); return s, a.tok + n['ct'], a.gpu + g
    if name in ('depth1', 'depthS'):
        tr = lib.traj(v)
        if eu <= 500 and tr[0][0] == 250:
            a = lib.Acct(v); a.probe(250, tr[0][1]['L']); return tr[0][1]['score'], a.tok, a.gpu
        sched = CUTS[1:] if (name == 'depthS' and eu >= 2000) else CUTS
        s, a, _ = rule(v, sched=sched); return s, a.tok, a.gpu
    if name == 'effort':
        if u['nt0'] and eq(u['nt0'][0]['answer'], u['run_answer']) and v['nt0']:
            n = v['nt0'][0]; return n['score'], n['ct'], lib.seg(v['pt'], n['ct'])
        s, a, _ = rule(v); return s, a.tok, a.gpu
    if name == 'nothink':
        n = v['nt0'][0]; return n['score'], n['ct'], lib.seg(v['pt'], n['ct'])
    if name == 'base500':
        s, a, _ = rule(v, sched=CUTS[1:]); return s, a.tok, a.gpu
    if name == 'full':
        a = lib.Acct(v); s = a.finish(); return s, a.tok, a.gpu

if __name__ == '__main__':
    for task in lib.TASKS:
        runs, var = lib.load(task); RS = [r for r in runs.values() if r['nt0']]
        byp = collections.defaultdict(list)
        for r in RS: byp[r['problem']].append(r)
        for kind, same in [('PARAPHRASE pairs (same numbers, other phrasing)', True), ('NEAR-MISS pairs (same template, other numbers)', False)]:
            pr = [(u, v) for rs in byp.values() for u in rs for v in rs if u is not v and (u['cls'] == v['cls']) == same]
            if not pr: continue
            P = [v['problem'] for u, v in pr]
            print('=====', task, kind, 'n ordered pairs', len(pr), 'problems', len(set(P)))
            names = ['full', 'base', 'base500', 'nothink'] + (['classic', 'verify', 'verify-nt', 'verify+depthS'] if same else []) + ['depth1', 'depthS', 'effort']
            res = {n: [pol(n, u, v) for u, v in pr] for n in names}
            b = res['base']
            print('  %-15s  acc [95%% CI]            tokens  GPU-s | vs base: d acc [95%% CI]      GPU-s ratio [95%% CI]' % 'policy for v')
            for n in names:
                o = res[n]; m, lo, hi = lib.boot(P, [x[0] for x in o]); dm, dlo, dhi = lib.boot(P, [x[0] - y[0] for x, y in zip(o, b)])
                if n == 'classic': rt = (0, 0, 0)
                else: rt = lib.boot_stat(P, [(x[2], y[2]) for x, y in zip(o, b)], lambda S: sum(x for x, _ in S) / sum(y for _, y in S), n=600)
                print('  %-15s %5.1f [%5.1f, %5.1f]   %6.0f  %5.2f |  %+5.1f [%+5.1f, %+5.1f]   %.2f [%.2f, %.2f]' % (
                    n, 100 * m, 100 * lo, 100 * hi, mean(x[1] for x in o), mean(x[2] for x in o), 100 * dm, 100 * dlo, 100 * dhi, rt[0], rt[1], rt[2]))
            if same:
                # anatomy of 'verify': how often the first probe matches the cached answer, and how good the served answer then is
                hit = [(u, v) for u, v in pr if eq(lib.traj(v)[0][1]['answer'], served(u)[0]) and lib.traj(v)[0][0] in CUTS]
                print('  verify anatomy: first probe of v equals a_u in %.1f%% of pairs; served accuracy there %.1f%% (classic on the same pairs %.1f%%, v final %.1f%%); a_u wrong in %.1f%% of all pairs, of those caught (first probe differs) %.1f%%' % (
                    100 * len(hit) / len(pr), 100 * mean(lib.traj(v)[0][1]['score'] for u, v in hit), 100 * mean(served(u)[1] for u, v in hit), 100 * mean(v['run_score'] for u, v in hit),
                    100 * mean(1 - served(u)[1] for u, v in pr), 100 * mean(not eq(lib.traj(v)[0][1]['answer'], served(u)[0]) for u, v in pr if not served(u)[1])))
            # false hit: u from a DIFFERENT problem (gate failure). verify must degrade gracefully.
            if same:
                import random
                rnd = random.Random(1); allr = RS; fp = []
                for v in RS:
                    for _ in range(3):
                        u = rnd.choice(allr)
                        if u['problem'] != v['problem']: fp.append((u, v))
                P2 = [v['problem'] for u, v in fp]
                for n in ['base', 'classic', 'verify', 'verify-nt']:
                    o = [pol(n, u, v) if n != 'classic' else ((1 if served(u)[0] in var[v['variant']]['answers'] else 0), 0, 0.0) for u, v in fp]
                    m, lo, hi = lib.boot(P2, [x[0] for x in o])
                    print('  FALSE HIT (u is a different problem, n=%d): %-10s acc %5.1f [%5.1f, %5.1f]  tokens %6.0f  GPU-s %5.2f' % (len(fp), n, 100 * m, 100 * lo, 100 * hi, mean(x[1] for x in o), mean(x[2] for x in o)))
