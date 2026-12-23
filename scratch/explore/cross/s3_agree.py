"""Agreement structure across cheap configurations: error correlation, same-wrong-answer rate, unanimity as a correctness certificate."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib, math
from collections import Counter
d = lib.load()
def phi(a, b):
    n = len(a); n11 = sum(x and y for x, y in zip(a, b)); n1_ = sum(a); n_1 = sum(b)
    den = math.sqrt(n1_ * (n - n1_) * n_1 * (n - n_1))
    return (n * n11 - n1_ * n_1) / den if den else float('nan')
PAIRS = [('rerun (same cfg)', 'nothink', 'b0'), ('rerun (same cfg)', 'nothink', 'trace-none'), ('rerun Q3', 'Q3_K_M/nothink', 'casc-Q3/cheap'),
         ('precision Q8~Q6', 'nothink', 'Q6_K/nothink'), ('precision Q8~Q4', 'nothink', 'Q4_K_M/nothink'), ('precision Q8~Q3', 'nothink', 'Q3_K_M/nothink'), ('precision Q8~Q2', 'nothink', 'Q2_K/nothink'),
         ('precision Q4~Q3', 'Q4_K_M/nothink', 'Q3_K_M/nothink'), ('temp samples Q3', 'casc-Q3/s0', 'casc-Q3/s1'), ('temp samples Q3', 'casc-Q3/s1', 'casc-Q3/s2'), ('greedy~temp Q3', 'casc-Q3/cheap', 'casc-Q3/s0'),
         ('paraphrase', 'nothink', 'hint/nohint-nothink'), ('size 8B~1.7B', 'nothink', 'casc-1.7B/cheap'),
         ('budget 0~128', 'b0', 'b128'), ('budget 128~512', 'b128', 'b512'), ('budget 512~2048', 'b512', 'b2048'), ('budget 2048~full', 'b2048', 'think'), ('budget 0~full', 'b0', 'think'),
         ('think rerun', 'think', 'hint/nohint-think'), ('think Q8~Q4', 'think', 'Q4_K_M/think'), ('think Q8~Q3', 'think', 'Q3_K_M/think')]
print('error correlation (phi), disagreement rate, and P(same answer | both wrong)')
print('%-20s %-8s %4s %6s %6s %6s %7s %10s %14s' % ('pair type', 'task', 'n', 'errA', 'errB', 'phi', 'disagr', 'bothwrong', 'same|bothwrong'))
for nm, a, b in PAIRS:
    for t in ['gsm8k', 'math500', 'mmlu', 'mmlupro']:
        A, B = d.get(a, {}).get(t, {}), d.get(b, {}).get(t, {})
        ids = [i for i in A if i in B]
        if len(ids) < 90: continue
        ea = [A[i]['score'] == 0 for i in ids]; eb = [B[i]['score'] == 0 for i in ids]
        bw = [i for i in ids if A[i]['score'] == 0 and B[i]['score'] == 0]
        sw = sum(A[i]['ans'] == B[i]['ans'] and A[i]['ans'] != '' for i in bw)
        print('%-20s %-8s %4d %6.1f %6.1f %6.2f %7.1f %10d %14s' % (nm, t, len(ids), 100 * lib.mean(ea), 100 * lib.mean(eb), phi(ea, eb), 100 * lib.mean([A[i]['ans'] != B[i]['ans'] for i in ids]), len(bw),
              '%.0f%%' % (100 * sw / len(bw)) if bw else '-'))
print('\nunanimity as a certificate: coverage, accuracy when unanimous, accuracy of full thinking on the unanimous / non-unanimous parts')
SETS = {'2 reruns Q8 (nothink,b0)': ['nothink', 'b0'],
        '3 temp samples Q3': ['casc-Q3/s0', 'casc-Q3/s1', 'casc-Q3/s2'],
        'Q8+Q4': ['nothink', 'Q4_K_M/nothink'], 'Q8+Q3': ['nothink', 'Q3_K_M/nothink'],
        'Q8+Q4+Q3': ['nothink', 'Q4_K_M/nothink', 'Q3_K_M/nothink'], 'Q6+Q4+Q3': ['Q6_K/nothink', 'Q4_K_M/nothink', 'Q3_K_M/nothink'],
        'Q8+Q6+Q4+Q3': ['nothink', 'Q6_K/nothink', 'Q4_K_M/nothink', 'Q3_K_M/nothink'], 'Q8+Q6+Q4+Q3+Q2': ['nothink', 'Q6_K/nothink', 'Q4_K_M/nothink', 'Q3_K_M/nothink', 'Q2_K/nothink'],
        'Q4+Q3+Q2': ['Q4_K_M/nothink', 'Q3_K_M/nothink', 'Q2_K/nothink'],
        'b0+b128': ['b0', 'b128'], 'b0+b128+Q4': ['b0', 'b128', 'Q4_K_M/nothink'], 'b0+b128+Q4+Q3': ['b0', 'b128', 'Q4_K_M/nothink', 'Q3_K_M/nothink'],
        'b128+b256': ['b128', 'b256'], 'b128+b512': ['b128', 'b512'], 'Q8+1.7B': ['nothink', 'casc-1.7B/cheap'], 'Q8+paraphrase': ['nothink', 'hint/nohint-nothink']}
for t in ['gsm8k', 'math500', 'mmlu', 'mmlupro']:
    print('--', t)
    F = d['think'][t]
    for nm, S in SETS.items():
        if any(t not in d.get(s, {}) for s in S): continue
        ids = [i for i in F if all(i in d[s][t] for s in S)]
        U = [i for i in ids if len(set(d[s][t][i]['ans'] for s in S)) == 1 and d[S[0]][t][i]['ans'] != '']
        N = [i for i in ids if i not in set(U)]
        tok = lib.mean([sum(d[s][t][i]['ct'] for s in S) for i in ids])
        print('  %-26s n=%3d cover=%5.1f%% acc|unanimous=%5.1f%% (full thinking there %5.1f%%) | rest: first-member acc %5.1f%%, full thinking %5.1f%% | set tokens %5.0f | policy(unanimous->accept else full): acc %5.1f%% tok %5.0f (full: %5.1f%% %5.0f)' % (
            nm, len(ids), 100 * len(U) / len(ids), 100 * lib.mean([d[S[0]][t][i]['score'] for i in U]), 100 * lib.mean([F[i]['score'] for i in U]),
            100 * lib.mean([d[S[0]][t][i]['score'] for i in N]) if N else 0, 100 * lib.mean([F[i]['score'] for i in N]) if N else 0, tok,
            100 * (sum(d[S[0]][t][i]['score'] for i in U) + sum(F[i]['score'] for i in N)) / len(ids), tok + sum(F[i]['ct'] for i in N) / len(ids),
            100 * lib.mean([F[i]['score'] for i in ids]), lib.mean([F[i]['ct'] for i in ids])))
