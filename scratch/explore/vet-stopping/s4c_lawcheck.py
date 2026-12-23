"""How well does the step law reproduce the MEASURED wall time of the recorded budget runs (forward simulation of the 12-worker pool,
scratch/explore/cross/sim.py)? The residual is the noise floor for any claim made in law-based GPU-seconds."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'cross'))
import lib, sim, json
for task in ['gsm8k', 'math500', 'mmlupro']:
    print('=====', task, ' run: measured wall s | simulated | error | mean ttft s | mean overhead s per question')
    for name, path in [('think', 'baseline/Q8_0/think')] + [(b, 'thinkingbudget/%s/think' % b) for b in ['budget-0', 'budget-128', 'budget-256', 'budget-512', 'budget-1024', 'budget-2048', 'estimate', 'route']]:
        S = json.load(open(f'{lib.ROOT}/{path}/{task}.summary.json')); R = list(lib.jl(f'{lib.ROOT}/{path}/{task}.jsonl'))
        w = sim.fifo([(r['prompt_tokens'], r['completion_tokens']) for r in R], S['workers'])[0]
        print('   %-12s %8.0f | %8.0f | %+5.1f%% | %5.2f | %5.2f | sum latency/wall %.2f' % (name, S['wall_s'], w, 100 * (w / S['wall_s'] - 1), lib.mean([r['ttft_s'] for r in R]), lib.mean([r.get('overhead_s', 0) for r in R]), sum(r['latency_s'] for r in R) / S['wall_s']))
