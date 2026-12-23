"""Candidate-answer extraction from reasoning traces. Events: (char_pos, cand, kind)."""
import re
NUM = r"-?\$?€?\s?\d[\d,]*(?:\.\d+)?"
MOD = r"(?:is|was|should be|would be|must be|might be|could be|may be|will be|is likely|is probably|is definitely|is indeed|is still|remains|has to be|comes out to|comes to|=|:)"
L_PATS = [
  # keyword-anchored commitments to an option letter
  (re.compile(r"\banswer\s+(?:here\s+)?" + MOD + r"\s+(?:likely\s+|probably\s+|definitely\s+|indeed\s+|either\s+)?(?:option\s+|choice\s+)?\(?\*{0,2}([A-J])\*{0,2}\)?(?=[\s.,;:)!?*]|$)"), 'ans'),
  (re.compile(r"\bAnswer:\s*\*{0,2}\(?([A-J])\)?\b"), 'ans'),
  (re.compile(r"\b(?:go with|going with|choose|pick|select|stick with|settle on|lean(?:ing)? towards?|opt for)\s+(?:option\s+|choice\s+)?\(?([A-J])\)?(?=[\s.,;:)!?*]|$)"), 'choose'),
  (re.compile(r"\b(?:which is|that is|that's|this is|it's|matches|corresponds to|must be|would be|should be|so|therefore,?|thus,?|hence,?)\s+(?:option|choice)\s+\(?([A-J])\)?(?=[\s.,;:)!?*]|$)"), 'map'),
  (re.compile(r"\b(?:[Oo]ption|[Cc]hoice)\s+\(?([A-J])\)?\s+(?:is|seems|looks|would be|must be|should be)\s+(?:the\s+)?(?:correct|right|best|most likely|answer)"), 'iscorrect'),
  (re.compile(r"\bcorrect\s+(?:answer|option|choice)\s+(?:is|would be|should be|must be)\s+(?:option\s+)?\(?([A-J])\)?(?=[\s.,;:)!?*]|$)"), 'ans'),
  (re.compile(r"\\boxed\{\s*([A-J])\s*\}"), 'ans'),
]
N_PATS = [
  (re.compile(r"\banswer\s+(?:here\s+)?" + MOD + r"\s+(?:likely\s+|probably\s+|definitely\s+|indeed\s+|approximately\s+|about\s+|just\s+)?\*{0,2}(" + NUM + r")"), 'ans'),
  (re.compile(r"\bAnswer:\s*\*{0,2}(" + NUM + r")"), 'ans'),
  (re.compile(r"\\boxed\{\s*(" + NUM + r")\s*\}"), 'ans'),
]
def normnum(s):
    s = s.replace(',', '').replace('$', '').replace('€', '').replace(' ', '')
    s = s.rstrip('.')
    try:
        f = float(s)
    except ValueError:
        return None
    if f == int(f) and abs(f) < 1e15:
        return str(int(f))
    return repr(round(f, 6))
def numeq(a, b):
    try:
        return abs(float(a) - float(b)) < 1e-6
    except (ValueError, TypeError):
        return False
def commits(text, kind):
    """ordered list of (char_pos, cand, pattern_kind)"""
    ev = []
    if kind == 'choice':
        for pat, k in L_PATS:
            for m in pat.finditer(text):
                c = m.group(1)
                # pronoun / article guard: 'I' or 'A' followed by a lowercase word is not an option letter
                if c in 'AI':
                    rest = text[m.end(1):m.end(1)+14]
                    if re.match(r"\*{0,2}\)?\s+[a-z']", rest) and not re.match(r"\*{0,2}\)?\s+(?:or|and|but|because|since|as|if|is|here|then|though)\b", rest):
                        continue
                ev.append((m.start(1), c, k))
    else:
        for pat, k in N_PATS:
            for m in pat.finditer(text):
                c = normnum(m.group(1)); pos = m.start(1)
                # "the answer is 140 minus 65, which is 75" / "answer should be 15 + 30 = 45": take the evaluated result
                rest = text[m.end(1):m.end(1)+90]
                sent = re.split(r"(?<=[a-z0-9%)])[.?!](?:\s|$)|\n", rest)[0]
                if re.match(r"\s*(?:%|percent|[a-z]+)?\s*(?:[-+*/×x÷^]|\\times|\\cdot|minus|plus|times|divided|multiplied|more than|less than|of the)\s", sent) or re.match(r"\s*[-+*/×÷=(]", sent):
                    mm = None
                    for mm in re.finditer(r"(?:=|which is|that is|that's|equals|or|is)\s*\$?€?\s?(" + NUM + r")", sent): pass
                    if mm:
                        c2 = normnum(mm.group(1))
                        if c2 is not None: c = c2; pos = m.end(1) + mm.start(1)
                    else:
                        continue  # an expression we cannot evaluate: not a clean commitment
                if c is not None:
                    ev.append((pos, c, k))
    ev.sort()
    # dedupe same position
    out = []
    for e in ev:
        if out and out[-1][0] == e[0]: continue
        out.append(e)
    return out
NUMRE = re.compile(r"(?<![\w.])\$?€?(\d[\d,]*(?:\.\d+)?)(?![\d])")
def numbers(text):
    """all numeric literals with positions -> (pos, normalized)"""
    out = []
    for m in NUMRE.finditer(text):
        n = normnum(m.group(1))
        if n is not None: out.append((m.start(1), n))
    return out
def gold_ok(cand, gold, kind):
    if cand is None or cand == '': return 0
    if kind == 'choice':
        return int(cand in gold)
    return int(any(numeq(normnum(str(cand)) or 'x', normnum(str(g)) or 'y') for g in gold))
