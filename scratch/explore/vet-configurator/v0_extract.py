"""Extract slim rows (no long texts) from the large JSONL files into slim.json, so the other scripts are fast.
Run: python3 -I v0_extract.py"""
import json, os
ROOT = '/home/mikolajsemeniuk/Projects/inferenceoptimizationbench/output/'
HERE = os.path.dirname(os.path.abspath(__file__))
def rows(p):
    if not os.path.exists(p): return
    with open(p) as f:
        for l in f:
            if l.strip(): yield json.loads(l)
out = {}
for task in ['gsmsym', 'mmlupro']:
    d = {}
    d['variants'] = {v['id']: {'problem': v.get('problem'), 'phrasing': v.get('phrasing'), 'cls': v.get('class')} for v in rows(ROOT + 'votedata/%s/variants.jsonl' % task)}
    keep = ['variant', 'mode', 'seed', 'score', 'answer', 'finish_reason', 'prompt_tokens', 'completion_tokens', 'reasoning_tokens', 'latency_s', 'predict_s', 'prompt_s', 'ttft_s', 'tokens_per_s']
    d['runs'] = [{k: r.get(k) for k in keep} for r in rows(ROOT + 'votedata/%s/runs.jsonl' % task) if not r.get('error')]
    keep = ['variant', 'seed', 'cut', 'full', 'run_think_tokens', 'run_finish', 'run_answer', 'run_score', 'answer', 'score', 'tokens_predicted', 'tokens_evaluated', 'tokens_cached', 'latency_s']
    d['probe'] = [{k: r.get(k) for k in keep} for r in rows(ROOT + 'explore/trajectory/%s/probe.jsonl' % task) if not r.get('error')]
    keep = ['variant', 'seed', 'name', 'given_tokens', 'closed', 'answer', 'score', 'tokens_predicted', 'tokens_evaluated', 'tokens_cached', 'stop_type', 'latency_s', 'timings']
    d['continue'] = [{k: r.get(k) for k in keep} for r in rows(ROOT + 'explore/trajectory/%s/continue.jsonl' % task) if not r.get('error')]
    keep = ['variant', 'name', 'seed', 'score', 'answer', 'finish_reason', 'prompt_tokens', 'completion_tokens', 'reasoning_tokens', 'latency_s', 'predict_s', 'prompt_s', 'ttft_s', 'tokens_per_s']
    d['window'] = [{k: r.get(k) for k in keep} for r in rows(ROOT + 'explore/trajectory/%s/window.jsonl' % task) if not r.get('error')]
    out[task] = d
    print(task, {k: len(v) for k, v in d.items()})
json.dump(out, open(os.path.join(HERE, 'slim.json'), 'w'))
