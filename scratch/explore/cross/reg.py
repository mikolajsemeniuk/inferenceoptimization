"""Register detector: how much of a visible answer is 'thinking register' (first-person exploratory prose) that precedes the clean write-up."""
import re
MARK = re.compile(r"(?i)\b(let me|wait|hmm|okay|i think|i need|i can|i should|i remember|i recall|i have|i get|i guess|i made|i'm|i am|let's see|maybe|hold on|actually|so i|i'll|i just|i must|i know|i don't|i might|i was|i did|let's check|double-check|double check)\b")
OPEN_LEAK = re.compile(r"^(okay|ok|wait|hmm|so|alternatively|but|now|then|therefore|yes|no|also|next|hold on|oh|actually|well|right|similarly|hence|thus|and|or|i|let me|which|because|that|this|for|if|since|another|however|maybe|looking|starting|first)\b", re.I)
def paragraphs(c): return [p for p in re.split(r'\n\s*\n', c) if p.strip()]
def leak_chars(c):
    """chars of content up to and including the last paragraph with a thinking-register marker; (leak, total)."""
    ps = paragraphs(c); last = -1; pos = 0; cut = 0
    for k, p in enumerate(ps):
        pos += len(p)
        if MARK.search(p): last = k; cut = pos
    return cut, max(sum(len(p) for p in ps), 1)
def opener_leak(c):
    c = c.lstrip()
    if not c: return False
    ch = c[0]
    if ch.islower() or ch.isdigit() or ch in '=+-,.;:)]}<>*/^' : return True
    return bool(OPEN_LEAK.match(c)) and not c.startswith(('To ', 'We ', 'Given', 'The '))
def mode(c, thr=0.25):
    """'leak' if the answer continues the thinking (opener looks like a continuation, or >thr of it is thinking-register prose), else 'restart'."""
    l, t = leak_chars(c)
    return 'leak' if (opener_leak(c) or l / t > thr) else 'restart'
