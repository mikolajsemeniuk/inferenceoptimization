"""Extracts per-run trace features from the reasoning text into feats_<task>.json (so other scripts need no text).
Token positions are estimated as char_pos / len(reasoning) * reasoning_tokens.
python3 -I scratch/explore/signals/features.py
"""
import sys, os, zlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *

HERE = os.path.dirname(os.path.abspath(__file__))
EVENTS = {
    'wait': r"\bwait\b",
    'alt': r"\balternatively\b",
    'maybe': r"\b(?:maybe|perhaps)\b",
    'hedge': r"\b(?:not sure|i'm not|not 100%|not certain|not entirely|probably|i guess|i think|i recall|i remember|if i remember|might be|confus\w*|unclear|ambiguous|tricky)\b",
    'check': r"\b(?:let me check|let me verify|double-check|let me re\w*|let me confirm)\b",
    'but': r"\b(?:but|however)\b",
    'q': r"\?",
}
EVRE = {k: re.compile(v) for k, v in EVENTS.items()}
COMMIT = re.compile(r"(?:answer|option|choice)\s+(?:is|would be|should be|must be|might be|could be|is probably|is likely|seems to be)\s+(?:option\s+|choice\s+)?\(?\*{0,2}([A-J])\b(?!')")
# any explicit mention of an option letter as a letter: "option B", "B.", "(B)", "B:" at word boundary
MENTION = re.compile(r"(?:\b(?:option|choice|answer)\s+\(?([A-J])\b(?!'))|(?:\(([A-J])\))")


def norm_num(s):
    return re.sub(r'(?<=\d),(?=\d{3}\b)', '', s)


def num_positions(text, ans):
    """char positions where the number `ans` appears as a whole number."""
    if not ans or not re.fullmatch(r'-?[\d.]+', ans):
        return []
    return [m.start() for m in re.finditer(r'(?<![\d.])' + re.escape(ans) + r'(?!\d|\.\d)', text)]


def result_positions(text, ans):
    """positions where `ans` appears as a computed result: right after '=' (optionally with $ or spaces)."""
    if not ans or not re.fullmatch(r'-?[\d.]+', ans):
        return []
    return [m.start() for m in re.finditer(r'=\s*\$?\s*' + re.escape(ans) + r'(?!\d|\.\d)', text)]


for task in TASKS:
    D = Data(task)
    out = {}
    for i in D.ids:
        v = D.variants[i]
        q = norm_num(v['text'])
        a0 = D.nt0[i]['answer']
        nt_answers = [r['answer'] for r in D.nt[i]]
        for r in D.think[i]:
            raw = r['reasoning']
            low = norm_num(raw.lower()) if task == 'gsmsym' else raw.lower()
            n = max(1, len(low)); rt = r['reasoning_tokens']
            tok = lambda p, n=n, rt=rt: round(p / n * rt)
            f = {'rt': rt, 'ct': r['completion_tokens'], 'chars': len(raw)}
            for k, rx in EVRE.items():
                f[k] = [tok(m.start()) for m in rx.finditer(low)]
            # compression ratio of the whole trace and of 4 equal token quarters (repetition detector)
            b = raw.encode()
            f['zr'] = len(zlib.compress(b)) / max(1, len(b))
            # compression ratio of the prefix up to ~1000/2000/4000 tokens, last 2000 chars of that prefix
            f['zwin'] = {}
            for t in (1000, 2000, 4000):
                if rt >= t:
                    cut = int(len(b) * t / rt)
                    w = b[max(0, cut - 3000):cut]
                    f['zwin'][str(t)] = len(zlib.compress(w)) / max(1, len(w))
            if task == 'gsmsym':
                text = norm_num(raw)
                n2 = max(1, len(text)); tk = lambda p: round(p / n2 * rt)
                f['own'] = [tk(p) for p in num_positions(text, r['answer'])][:5]
                f['own_res'] = [tk(p) for p in result_positions(text, r['answer'])][:5]
                f['own_in_prompt'] = int(bool(num_positions(q, r['answer'])))
                f['a0'] = [tk(p) for p in num_positions(text, a0)][:5]
                f['a0_res'] = [tk(p) for p in result_positions(text, a0)][:5]
                f['a0_in_prompt'] = int(bool(num_positions(q, a0)))
                f['nt'] = [[tk(p) for p in num_positions(text, a)][:5] for a in nt_answers]
                f['nt_res'] = [[tk(p) for p in result_positions(text, a)][:5] for a in nt_answers]
                f['nt_in_prompt'] = [int(bool(num_positions(q, a))) for a in nt_answers]
                f['gold'] = [tk(p) for p in num_positions(text, v['answers'][0])][:5]
                # number of distinct values that appear right after '=' (candidate results)
                f['n_results'] = len(set(re.findall(r'=\s*\$?\s*(-?\d[\d.]*)', text)))
            else:
                f['commit'] = [(tok(m.start()), m.group(1)) for m in COMMIT.finditer(raw)]
                f['mention'] = [(tok(m.start()), m.group(1) or m.group(2)) for m in MENTION.finditer(raw)]
            out[f"{i}|{r['seed']}"] = f
    with open(os.path.join(HERE, f'feats_{task}.json'), 'w') as fh:
        json.dump(out, fh)
    print(task, len(out), 'runs written')
