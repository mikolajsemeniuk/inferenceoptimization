"""Shared loader for cross-configuration analysis. Stdlib only.
load() -> {run: {task: {id: slim_row}}}; slim rows drop the long texts (kept: lengths, extracted answer).
full(run, task) -> list of full rows (with content/reasoning) straight from disk.
"""
import json, os, re, random, math, glob

ROOT = '/home/mikolajsemeniuk/Projects/inferenceoptimizationbench/output'
HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, 'cache.json')
TASKS = ['gsm8k', 'math500', 'mmlu', 'mmlupro']

_num = re.compile(r'-?\d[\d,]*(\.\d+)?')
def last_number(s):
    m = None
    for m in _num.finditer(s): pass
    if m is None: return ''
    n = m.group(0).replace(',', '')
    if '.' in n: n = n.rstrip('0').rstrip('.')
    return n
_choice = re.compile(r'(?i)answer\s*(?:is)?\s*[:\-]?\s*\(?\*{0,2}([A-J])\b')
_bare = re.compile(r'\b([A-J])\b')
def choice(s):
    m = _choice.findall(s)
    if m: return m[-1].upper()
    m = _bare.findall(s)
    return m[-1] if m else ''
_boxed = re.compile(r'\\boxed\s*\{')
def boxed(s):
    loc = [m.end() for m in _boxed.finditer(s)]
    if not loc: return ''
    start, depth = loc[-1], 1
    for i in range(start, len(s)):
        c = s[i]
        if c == '{': depth += 1
        elif c == '}':
            depth -= 1
            if depth == 0: return s[start:i]
    return ''
_noise = [(" ", ""), ("\\!", ""), ("\\,", ""), ("\\left", ""), ("\\right", ""), ("dfrac", "frac"), ("tfrac", "frac"),
          ("\\$", ""), ("$", ""), ("^\\circ", ""), ("^{\\circ}", ""), ("\\%", ""), ("%", ""), ("\\text{", "{"), ("\\mbox{", "{")]
def math_clean(s):
    s = s.strip()
    for a, b in _noise: s = s.replace(a, b)
    return s[:-1] if s.endswith('.') else s
def extract(kind, out):
    if kind == 'number': return last_number(out)
    if kind == 'choice': return choice(out)
    if kind == 'math': return math_clean(boxed(out))
    return ''
def grade(kind, out, gold):
    if kind == 'number': return float(last_number(out) == last_number(gold))
    if kind == 'choice': return float(choice(out) == gold)
    if kind == 'math':
        a = math_clean(boxed(out)); return float(a != '' and a == math_clean(gold))
    return 0.0

# run name -> path pattern with {task}
RUNS = {
    'think': 'baseline/Q8_0/think/{task}.jsonl',
    'nothink': 'baseline/Q8_0/nothink/{task}.jsonl',
    'think4096': 'baseline/Q8_0/think-cap4096/{task}.jsonl',
}
for q in ['Q6_K', 'Q4_K_M', 'Q3_K_M', 'Q2_K']:
    RUNS[q + '/think'] = 'quantization/%s/think/{task}.jsonl' % q
    RUNS[q + '/nothink'] = 'quantization/%s/nothink/{task}.jsonl' % q
for k in ['f16', 'q8_0', 'q4_0']:
    RUNS['kv-' + k] = 'kvcachequant/%s/nothink/{task}.jsonl' % k
for b in ['0', '128', '256', '512', '1024', '2048']:
    RUNS['b' + b] = 'thinkingbudget/budget-%s/think/{task}.jsonl' % b
RUNS['estimate'] = 'thinkingbudget/estimate/think/{task}.jsonl'
RUNS['route'] = 'thinkingbudget/route/think/{task}.jsonl'
for t in ['none', 'full', 'head-50', 'head-150', 'tail-50', 'tail-150', 'summary-30', 'summary-80', 'cod']:
    RUNS['trace-' + t] = 'tracecompress/%s/nothink/{task}.jsonl' % t
for h in ['hint-qa-nothink', 'hint-qat-nothink', 'nohint-nothink', 'wrong-qa-nothink']:
    RUNS['hint/' + h] = 'cachehint/plain/%s/nothink/{task}.jsonl' % h
for h in ['hint-qa-think256', 'nohint-think', 'wrong-qa-think256']:
    RUNS['hint/' + h] = 'cachehint/plain/%s/think/{task}.jsonl' % h
BUDGETS = ['b0', 'b128', 'b256', 'b512', 'b1024', 'b2048', 'think']
BVAL = {'b0': 0, 'b128': 128, 'b256': 256, 'b512': 512, 'b1024': 1024, 'b2048': 2048, 'think': 16384}

def _slim(r):
    c, z = r.get('content', ''), r.get('reasoning', '')
    kind = r.get('kind', '')
    return {
        'score': r.get('score', 0), 'ans': extract(kind, c), 'gold': (r.get('answers') or [''])[0], 'kind': kind,
        'ct': r.get('completion_tokens', 0), 'rt': r.get('reasoning_tokens', 0), 'pt': r.get('prompt_tokens', 0),
        'fin': r.get('finish_reason', ''), 'lat': r.get('latency_s', 0), 'tps': r.get('tokens_per_s', 0),
        'ps': r.get('prompt_s', 0), 'gs': r.get('predict_s', 0), 'ttft': r.get('ttft_s', 0),
        'oh_s': r.get('overhead_s', 0), 'oh_t': r.get('overhead_tokens', 0), 'note': r.get('note', ''),
        'clen': len(c), 'rlen': len(z), 'err': r.get('error', ''),
    }

def full(run, task):
    p = os.path.join(ROOT, RUNS[run].format(task=task))
    if not os.path.exists(p): return []
    with open(p) as f: return [json.loads(l) for l in f if l.strip()]

def _casc(name, out):
    for task in ['gsm8k', 'mmlu', 'mmlupro']:
        p = os.path.join(ROOT, 'cascade', name, task + '.jsonl')
        if not os.path.exists(p): continue
        with open(p) as f:
            for l in f:
                r = json.loads(l); kind = r['kind']
                def mk(x):
                    y = dict(x); y['kind'] = kind; y['answers'] = r['answers']
                    y['score'] = grade(kind, x.get('content', ''), r['answers'][0]); return _slim(y)
                short = 'casc-' + ('Q3' if 'Q3' in name else '1.7B')
                out.setdefault(short + '/cheap', {}).setdefault(task, {})[r['id']] = mk(r['cheap'])
                for i, s in enumerate(r.get('samples') or []):
                    out.setdefault(short + '/s%d' % i, {}).setdefault(task, {})[r['id']] = mk(s)
                if r.get('verification'):
                    v = mk(r['verification']); v['verified'] = r.get('verified')
                    out.setdefault(short + '/verify', {}).setdefault(task, {})[r['id']] = v
                if r.get('strong'):
                    out.setdefault(short + '/strong', {}).setdefault(task, {})[r['id']] = mk(r['strong'])

def load(rebuild=False):
    if os.path.exists(CACHE) and not rebuild:
        with open(CACHE) as f: return json.load(f)
    out = {}
    for run in RUNS:
        for task in TASKS:
            rows = full(run, task)
            if rows: out.setdefault(run, {})[task] = {r['id']: _slim(r) for r in rows}
    _casc('Qwen3-8B-Q3_K_M', out); _casc('Qwen3-1.7B-Q8_0', out)
    with open(CACHE, 'w') as f: json.dump(out, f)
    return out

# ---- stats helpers
def mean(x): return sum(x) / len(x) if x else float('nan')
def median(x):
    s = sorted(x); n = len(s)
    return float('nan') if n == 0 else (s[n // 2] if n % 2 else (s[n // 2 - 1] + s[n // 2]) / 2)
def boot_ci(vals, B=4000, seed=7, stat=mean):
    """percentile bootstrap 95% CI for a statistic of a list (use paired differences for paired tests)."""
    rnd = random.Random(seed); n = len(vals)
    if n == 0: return (float('nan'),) * 3
    bs = sorted(stat([vals[rnd.randrange(n)] for _ in range(n)]) for _ in range(B))
    return stat(vals), bs[int(0.025 * B)], bs[int(0.975 * B)]
def fmt_ci(t): return '%.3f [%.3f, %.3f]' % t
def pearson(x, y):
    n = len(x); mx, my = mean(x), mean(y)
    sx = math.sqrt(sum((a - mx) ** 2 for a in x)); sy = math.sqrt(sum((b - my) ** 2 for b in y))
    return sum((a - mx) * (b - my) for a, b in zip(x, y)) / (sx * sy) if sx and sy else float('nan')
def ranks(x):
    o = sorted(range(len(x)), key=lambda i: x[i]); r = [0.0] * len(x); i = 0
    while i < len(o):
        j = i
        while j + 1 < len(o) and x[o[j + 1]] == x[o[i]]: j += 1
        for k in range(i, j + 1): r[o[k]] = (i + j) / 2 + 1
        i = j + 1
    return r
def spearman(x, y): return pearson(ranks(x), ranks(y))
def auc(pos, neg):
    """P(score of pos > score of neg), ties 0.5."""
    if not pos or not neg: return float('nan')
    allv = [(v, 1) for v in pos] + [(v, 0) for v in neg]
    r = ranks([v for v, _ in allv])
    rp = sum(r[i] for i in range(len(pos)))
    return (rp - len(pos) * (len(pos) + 1) / 2) / (len(pos) * len(neg))
def split_half(ids, seed=13):
    s = sorted(ids); random.Random(seed).shuffle(s); h = len(s) // 2
    return s[:h], s[h:]
