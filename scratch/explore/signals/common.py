"""Shared loaders and statistics helpers (standard library only).

Run scripts with: python3 -I scratch/explore/signals/<script>.py
(-I drops the script dir from sys.path, so each script inserts it by hand.)
"""
import json, math, os, random, re, collections

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
VD = os.path.join(ROOT, 'output', 'votedata')
BL = os.path.join(ROOT, 'output', 'baseline', 'Q8_0')
TASKS = ['gsmsym', 'mmlupro']
CAP = 8192          # votedata thinking cap (generated tokens)
RATE = 15.0         # nominal tokens/s per stream, used to turn tokens into seconds


def jl(path):
    with open(path) as f:
        return [json.loads(l) for l in f if l.strip()]


class Data:
    """variants: id -> variant dict; think[id] -> list of 5 runs (seed order);
    nt[id] -> list of 3 temperature-0.7 no-think runs; nt0[id] -> greedy run (first if duplicated)."""

    def __init__(self, task, keep_text=True):
        self.task = task
        self.variants = {v['id']: v for v in jl(os.path.join(VD, task, 'variants.jsonl'))}
        self.think = collections.defaultdict(list)
        self.nt = collections.defaultdict(list)
        self.nt0 = {}
        self.nt0_all = collections.defaultdict(list)
        for r in jl(os.path.join(VD, task, 'runs.jsonl')):
            if not keep_text:
                r.pop('content', None); r.pop('reasoning', None)
            r['trunc'] = int(r['finish_reason'] == 'length')
            if r['mode'] == 'think':
                self.think[r['variant']].append(r)
            elif r['mode'] == 'nothink':
                self.nt[r['variant']].append(r)
            else:
                self.nt0_all[r['variant']].append(r)
                self.nt0.setdefault(r['variant'], r)
        for d in (self.think, self.nt):
            for k in d:
                d[k].sort(key=lambda r: r['seed'])
        self.ids = sorted(self.variants)
        self.problems = sorted({v['problem'] for v in self.variants.values()})
        self.by_problem = collections.defaultdict(list)
        self.by_class = collections.defaultdict(list)
        for i in self.ids:
            self.by_problem[self.variants[i]['problem']].append(i)
            self.by_class[self.variants[i]['class']].append(i)

    def embeddings(self):
        return {e['id']: e['vec'] for e in jl(os.path.join(VD, self.task, 'embeddings.jsonl'))}

    def split(self, seed=0):
        """Deterministic half split of PROBLEMS: (tune, test) sets of problem ids."""
        ps = list(self.problems)
        random.Random(seed).shuffle(ps)
        h = len(ps) // 2
        return set(ps[:h]), set(ps[h:])


# ---------- statistics ----------
def mean(xs):
    xs = list(xs)
    return sum(xs) / len(xs) if xs else float('nan')


def var(xs):
    xs = list(xs)
    if len(xs) < 2:
        return 0.0
    m = mean(xs)
    return sum((x - m) ** 2 for x in xs) / (len(xs) - 1)


def sd(xs):
    return math.sqrt(var(xs))


def median(xs):
    xs = sorted(xs)
    n = len(xs)
    if not n:
        return float('nan')
    return xs[n // 2] if n % 2 else (xs[n // 2 - 1] + xs[n // 2]) / 2


def quantile(xs, q):
    xs = sorted(xs)
    if not xs:
        return float('nan')
    i = q * (len(xs) - 1)
    lo, hi = int(math.floor(i)), int(math.ceil(i))
    return xs[lo] + (xs[hi] - xs[lo]) * (i - lo)


def pearson(xs, ys):
    n = len(xs)
    if n < 3:
        return float('nan')
    mx, my = mean(xs), mean(ys)
    sxx = sum((x - mx) ** 2 for x in xs); syy = sum((y - my) ** 2 for y in ys)
    if sxx == 0 or syy == 0:
        return float('nan')
    return sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / math.sqrt(sxx * syy)


def ranks(xs):
    idx = sorted(range(len(xs)), key=lambda i: xs[i])
    r = [0.0] * len(xs)
    i = 0
    while i < len(idx):
        j = i
        while j + 1 < len(idx) and xs[idx[j + 1]] == xs[idx[i]]:
            j += 1
        for k in range(i, j + 1):
            r[idx[k]] = (i + j) / 2 + 1
        i = j + 1
    return r


def spearman(xs, ys):
    return pearson(ranks(xs), ranks(ys))


def auc(scores, labels):
    """P(score of a positive > score of a negative), ties = 0.5."""
    pos = sum(labels); neg = len(labels) - pos
    if pos == 0 or neg == 0:
        return float('nan')
    r = ranks(scores)
    s = sum(ri for ri, l in zip(r, labels) if l)
    return (s - pos * (pos + 1) / 2) / (pos * neg)


def boot_ci(problems, stat, n=1000, seed=1):
    """Bootstrap over problems. stat(list_of_problem_ids_with_repeats) -> number."""
    rng = random.Random(seed)
    ps = list(problems)
    out = []
    for _ in range(n):
        s = [ps[rng.randrange(len(ps))] for _ in ps]
        v = stat(s)
        if v == v:
            out.append(v)
    out.sort()
    if not out:
        return (float('nan'), float('nan'))
    return (out[int(0.025 * len(out))], out[min(len(out) - 1, int(0.975 * len(out)))])


def fmt_ci(ci, pct=False, d=1):
    k = 100 if pct else 1
    return f"[{ci[0]*k:.{d}f}, {ci[1]*k:.{d}f}]"


def mode_answer(answers):
    """Most common non-empty answer; ties -> the one seen first. '' if none."""
    c = collections.Counter(a for a in answers if a)
    if not c:
        return ''
    best = max(c.values())
    for a in answers:
        if a and c[a] == best:
            return a


def is_correct(ans, variant):
    return int(bool(ans) and ans in variant['answers'])


def table(rows, header):
    w = [max(len(str(r[i])) for r in [header] + rows) for i in range(len(header))]
    line = lambda r: ' | '.join(str(c).ljust(w[i]) for i, c in enumerate(r))
    print(line(header)); print('-|-'.join('-' * x for x in w))
    for r in rows:
        print(line(r))


# ---------- tiny logistic regression (for combining signals) ----------
def standardize(X, mu=None, sg=None):
    d = len(X[0])
    if mu is None:
        mu = [mean(x[j] for x in X) for j in range(d)]
        sg = [sd(x[j] for x in X) or 1.0 for j in range(d)]
    return [[(x[j] - mu[j]) / sg[j] for j in range(d)] for x in X], mu, sg


def logreg_fit(X, y, l2=1.0, iters=300, lr=0.5):
    n, d = len(X), len(X[0])
    w = [0.0] * d; b = 0.0
    for _ in range(iters):
        gw = [0.0] * d; gb = 0.0
        for x, t in zip(X, y):
            z = b + sum(wi * xi for wi, xi in zip(w, x))
            p = 1 / (1 + math.exp(-max(-30, min(30, z))))
            e = p - t
            gb += e
            for j in range(d):
                gw[j] += e * x[j]
        b -= lr * gb / n
        for j in range(d):
            w[j] -= lr * (gw[j] / n + l2 * w[j] / n)
    return w, b


def logreg_pred(w, b, X):
    return [b + sum(wi * xi for wi, xi in zip(w, x)) for x in X]
