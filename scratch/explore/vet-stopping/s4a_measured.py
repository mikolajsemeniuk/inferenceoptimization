"""Kill-test (c), measured part: recorded runs of 200 questions with 12 workers. Tokens generated vs MEASURED wall time of the run
(= GPU-seconds, the server did nothing else) vs GPU-seconds predicted by the step law. Do two configurations swap order between units?"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib, json, glob, itertools
RUNS = [('nothink', 'baseline/Q8_0/nothink'), ('think', 'baseline/Q8_0/think'), ('think-cap4096', 'baseline/Q8_0/think-cap4096')] + \
       [(b, 'thinkingbudget/%s/think' % b) for b in ['budget-0', 'budget-128', 'budget-256', 'budget-512', 'budget-1024', 'budget-2048', 'estimate', 'route']]
for task in ['gsm8k', 'math500', 'mmlupro']:
    print('=====', task)
    rows = []
    for name, path in RUNS:
        sp = f'{lib.ROOT}/{path}/{task}.summary.json'
        S = None
        if os.path.exists(sp): S = json.load(open(sp))
        elif os.path.exists(f'{lib.ROOT}/{path}/summary.json'):
            allS = json.load(open(f'{lib.ROOT}/{path}/summary.json'))
            for s in (allS if isinstance(allS, list) else [allS]):
                if s.get('task') == task: S = s
        if not os.path.exists(f'{lib.ROOT}/{path}/{task}.jsonl'): continue
        R = list(lib.jl(f'{lib.ROOT}/{path}/{task}.jsonl'))
        tok = sum(r['completion_tokens'] + r.get('overhead_tokens', 0) for r in R) / len(R)
        g12 = sum(lib.seg(r['prompt_tokens'], r['completion_tokens'], 12) + lib.seg(60, r.get('overhead_tokens', 0), 12) for r in R) / len(R)
        g1 = sum(lib.seg(r['prompt_tokens'], r['completion_tokens'], 1) + lib.seg(60, r.get('overhead_tokens', 0), 1) for r in R) / len(R)
        wall = S['wall_s'] / len(R) if S and 'wall_s' in S else float('nan')
        rows.append(dict(name=name, n=len(R), workers=S.get('workers') if S else None, acc=100 * lib.mean([r['score'] for r in R]), tok=tok, wall=wall, g12=g12, g1=g1,
                         trunc=sum(1 for r in R if r['finish_reason'] == 'length')))
    full = [r for r in rows if r['name'] == 'think'][0]
    print('   run            n  wrk  acc   trunc | tokens/q (x less) | measured wall s/q (x less) | law GPU-s k=12 (x less) | law k=1 (x less) | ms per token measured')
    for r in rows:
        print('   %-14s %3d %3s %5.1f  %3d  | %6.0f  x%5.2f   | %7.2f  x%5.2f          | %6.2f x%5.2f          | %6.1f x%5.2f  | %5.2f' % (r['name'], r['n'], r['workers'], r['acc'], r['trunc'], r['tok'], full['tok'] / r['tok'], r['wall'], full['wall'] / r['wall'],
              r['g12'], full['g12'] / r['g12'], r['g1'], full['g1'] / r['g1'], 1000 * r['wall'] / r['tok']))
    cmp = [r for r in rows if r['workers'] == full['workers'] and r['n'] == full['n'] and r['wall'] == r['wall']]
    sw = []
    for a, b in itertools.combinations(cmp, 2):
        if (a['tok'] - b['tok']) * (a['wall'] - b['wall']) < 0:
            sw.append((abs(a['tok'] / b['tok'] - 1) + abs(a['wall'] / b['wall'] - 1), a, b))
    print('   pairs that swap order between tokens and measured wall time (same workers, same n): %d of %d' % (len(sw), len(cmp) * (len(cmp) - 1) // 2))
    for _, a, b in sorted(sw, key=lambda x: -x[0]):
        print('      %-14s vs %-14s tokens %6.0f vs %6.0f (%+5.1f%%) | wall %6.2f vs %6.2f (%+5.1f%%) | law k=12 %5.2f vs %5.2f (%+5.1f%%) | acc %.1f vs %.1f' % (a['name'], b['name'], a['tok'], b['tok'], 100 * (a['tok'] / b['tok'] - 1), a['wall'], b['wall'], 100 * (a['wall'] / b['wall'] - 1), a['g12'], b['g12'], 100 * (a['g12'] / b['g12'] - 1), a['acc'], b['acc']))
