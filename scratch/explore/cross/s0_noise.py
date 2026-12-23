"""Noise floor: the same configuration re-run in different benchmarks. How often does the answer/score flip?
Also: are thinking traces under a budget a prefix of the full trace (same seed)?"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib
d = lib.load()
def cmp(a, b, task):
    A, B = d[a].get(task, {}), d[b].get(task, {})
    ids = [i for i in A if i in B]
    if not ids: return None
    same_pt = sum(A[i]['pt'] == B[i]['pt'] for i in ids)
    same_ans = sum(A[i]['ans'] == B[i]['ans'] for i in ids)
    same_len = sum(A[i]['ct'] == B[i]['ct'] for i in ids)
    flip = sum(A[i]['score'] != B[i]['score'] for i in ids)
    da = 100 * (lib.mean([B[i]['score'] for i in ids]) - lib.mean([A[i]['score'] for i in ids]))
    return len(ids), same_pt, same_len, same_ans, flip, da
print('== no-think greedy replicates of Q8_0 (and neighbours)')
print('%-22s %-22s %-8s %4s %7s %7s %7s %5s %6s' % ('a', 'b', 'task', 'n', 'samePT', 'sameCT', 'sameAns', 'flip', 'dAcc'))
pairs = [('nothink', 'b0'), ('nothink', 'trace-none'), ('nothink', 'hint/nohint-nothink'), ('nothink', 'kv-f16'), ('b0', 'trace-none'), ('kv-f16', 'kv-q8_0'), ('kv-f16', 'kv-q4_0'),
         ('nothink', 'Q6_K/nothink'), ('nothink', 'Q4_K_M/nothink'), ('nothink', 'Q3_K_M/nothink'), ('nothink', 'Q2_K/nothink'),
         ('Q3_K_M/nothink', 'casc-Q3/cheap'), ('casc-Q3/cheap', 'casc-Q3/s0'), ('casc-Q3/s0', 'casc-Q3/s1'), ('Q4_K_M/nothink', 'Q3_K_M/nothink'), ('Q6_K/nothink', 'Q4_K_M/nothink')]
for a, b in pairs:
    for t in lib.TASKS:
        r = cmp(a, b, t)
        if r: print('%-22s %-22s %-8s %4d %7d %7d %7d %5d %+6.1f' % ((a, b, t) + r))
print('\n== thinking replicates (T=0.6, seed fixed)')
for a, b in [('think', 'hint/nohint-think'), ('think', 'think4096'), ('think', 'route'), ('think', 'b2048'), ('think', 'casc-Q3/strong'), ('think', 'Q6_K/think'), ('think', 'Q4_K_M/think')]:
    for t in lib.TASKS:
        r = cmp(a, b, t)
        if r: print('%-22s %-22s %-8s %4d %7d %7d %7d %5d %+6.1f' % ((a, b, t) + r))
# prefix check on reasoning text
print('\n== is reasoning under budget a prefix of the full-thinking reasoning? (chars of common prefix / len of shorter)')
for t in ['gsm8k', 'math500', 'mmlupro']:
    full = {r['id']: r for r in lib.full('think', t)}
    for b in ['b128', 'b512', 'b2048', 'estimate', 'think4096', 'hint/nohint-think']:
        rows = lib.full(b, t)
        if not rows: continue
        exact = 0; fr = []; n = 0
        for r in rows:
            f = full.get(r['id'])
            if not f or not r.get('reasoning') or not f.get('reasoning'): continue
            x, y = r['reasoning'], f['reasoning']; m = min(len(x), len(y)); k = 0
            while k < m and x[k] == y[k]: k += 1
            n += 1; fr.append(k / m); exact += (k >= m - 2)
        print('%-8s %-18s n=%3d full-prefix=%3d (%.0f%%) median common-prefix share=%.2f mean=%.2f' % (t, b, n, exact, 100 * exact / max(n, 1), lib.median(fr), lib.mean(fr)))
