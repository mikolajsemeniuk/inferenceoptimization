"""Kill-test 4 (offline part): KV-read tax of long prompts. (1) what the recorded long-context runs show about decode speed versus the context
held in the batch; (2) from the step law: GPU-seconds of one request as a function of prompt-compression ratio, thinking length and busy slots,
with the recorded LongBench F1 per ratio (no-think; thinking on LongBench was not recorded)."""
import sys, os; HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from common import *
from speedfit import runs, timeline
import glob, json
def part1():
    print('== 1. recorded long-context runs (LongBench, no thinking, 4 slots): seconds per generated token against context held by the batch')
    rowsout = []
    for s, rows, jp in runs():
        name = os.path.relpath(jp, OUT)
        if 'longbench' not in name or not (name.startswith('promptcompress/') or name.startswith('baseline/Q8_0-long')): continue
        W = s['workers']; iv = timeline(rows, W)
        # generation interval and prompt interval per request
        G = [(e - r.get('predict_s', 0), e, r['prompt_tokens'], r['completion_tokens'], st, r.get('prompt_s', 0)) for r, (st, e) in zip(rows, iv)]
        for i, (g0, g1, pt, n, st, ps) in enumerate(G):
            if n < 16 or g1 <= g0: continue
            K = 12; ctx = 0.0; conc = 0.0; prefill = 0.0
            for q in range(K):
                t = g0 + (g1 - g0) * (q + 0.5) / K
                for j, (h0, h1, p2, n2, st2, ps2) in enumerate(G):
                    if h0 <= t < h1: conc += 1; ctx += p2 + n2 * (t - h0) / (h1 - h0)
                    elif j != i and st2 <= t < h0: prefill += 1          # another slot is processing its prompt
            rowsout.append((name.split('/')[1], (g1 - g0) / n, conc / K, ctx / K, prefill / K, n, pt))
    print(f'  requests with >= 16 generated tokens: {len(rowsout)}')
    print(f'  {"batch ctx tokens":>18} {"n":>5} {"ms/token, no other slot in prefill":>36} {"n":>5} {"ms/token, some prefill overlap":>32}   law (decode only)')
    for lo, hi in [(0, 3000), (3000, 8000), (8000, 16000), (16000, 32000), (32000, 80000)]:
        a = [r for r in rowsout if lo <= r[3] < hi and r[4] == 0]; b = [r for r in rowsout if lo <= r[3] < hi and r[4] > 0]
        f = lambda x: f'{1000*sorted(r[1] for r in x)[len(x)//2]:.0f} (median)' if len(x) >= 5 else '-'
        law = mean([A + B * r[2] + C * r[3] for r in a + b]) * 1000 if a or b else float('nan')
        print(f'  {lo:>8}-{hi:<9} {len(a):5} {f(a):>36} {len(b):5} {f(b):>32}   {law:.0f}')
def part2():
    print('\n== 2. LongBench, recorded F1 and prompt size by compression arm (no thinking, n=50 per task), and GPU-seconds per request from the step law')
    arms = {}
    for jp in sorted(glob.glob(OUT + '/promptcompress/*/nothink/longbench-*.jsonl')):
        tag = jp.split('/')[-3]; task = jp.split('/')[-1].replace('.jsonl', '').replace('longbench-', '')
        rows = [json.loads(l) for l in open(jp) if l.strip()]
        arms.setdefault(tag, {})[task] = (mean([float(r['score']) for r in rows]), mean([float(r['prompt_tokens']) for r in rows]), mean([float(r.get('overhead_s', 0)) for r in rows]), len(rows))
    tasks = ['hotpotqa', '2wikimqa', 'musique']
    def gpu(P, T, k, cached):
        """one request: prefill of P prompt tokens (0 if prefix-cached; else 1/2548 s per token, the recorded single-slot rate) + T generated tokens at depth P.."""
        pre = 0.0 if cached else P / 2548.0
        return pre + T * (A / k + B) + C * (P * T + T * T / 2)
    print(f'  {"arm":16} {"F1 hot/2wiki/mus":>20} {"mean F1":>8} {"prompt tok":>10} | GPU-s per request, prefix cache ON:  T=50,k=4  T=1000,k=4  T=1000,k=12  T=3000,k=12 | prefix cache OFF: T=50,k=4  T=3000,k=12')
    order = ['full', 'embedding-0.50', 'embedding-0.25', 'embedding-0.10', 'bm25-0.50', 'bm25-0.25', 'bm25-0.10', 'llm-0.10', 'llm-0.03', 'first-0.25', 'random-0.25']
    for tag in order:
        if tag not in arms or any(t not in arms[tag] for t in tasks): continue
        f1 = [arms[tag][t][0] for t in tasks]; P = mean([arms[tag][t][1] for t in tasks])
        print(f'  {tag:16} {"/".join(f"{x:.3f}" for x in f1):>20} {mean(f1):8.3f} {P:10.0f} | {gpu(P,50,4,1):27.2f} {gpu(P,1000,4,1):11.1f} {gpu(P,1000,12,1):12.1f} {gpu(P,3000,12,1):12.1f} | {gpu(P,50,4,0):26.2f} {gpu(P,3000,12,0):12.1f}')
    Pf = mean([arms['full'][t][1] for t in tasks])
    print(f'\n  decode slowdown of the full prompt against a ratio-r prompt, per generated token, all k slots holding such prompts (law; k>16 extrapolated):')
    print('  ' + f'{"k":>4}' + ''.join(f'{"r=" + str(r):>9}' for r in [0.5, 0.25, 0.1]) + '    step ms full prompt')
    for k in [1, 4, 8, 12, 16]:
        full = A + B * k + C * k * Pf
        print('  ' + f'{k:>4}' + ''.join(f'{full / (A + B * k + C * k * Pf * r):9.2f}' for r in [0.5, 0.25, 0.1]) + f'    {1000*full:.0f}')
    print(f'  (mean full prompt {Pf:.0f} tokens; thinking tokens add their own depth on top and are ignored in this table)')
    print('  share of a thinking request\'s GPU time that is "re-reading the prompt" (prefix cache ON, k=12):')
    for T in [300, 1000, 3000, 8000]:
        tot = gpu(Pf, T, 12, 1); tax = C * Pf * T
        print(f'    T={T:5} generated tokens: {100*tax/tot:.0f}% of {tot:.1f} GPU-s')
if __name__ == '__main__':
    part1(); part2()
