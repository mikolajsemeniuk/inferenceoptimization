# Candidate 3, descriptive part: which questions are answered as well from a tiny context (b1000, about 1150
# tokens, or 5% of the document) as from b3000? usage: python3 -I s10_describe.py
import sys; sys.path.insert(0, "/home/mikolajsemeniuk/Projects/inferenceoptimizationbench/scratch/explore/mine")
from lib import *
Q = questions()
def qtype(i):
    q = Q[i]["input"].lower(); first = q.split()[0]
    if first in ("is", "are", "was", "were", "did", "do", "does", "has", "have", "can") : return "yes/no"
    if re.search(r"\bor\b", q) and first in ("which", "who", "what"): return "choice (A or B)"
    if first == "when" or "what year" in q or "what date" in q: return "when"
    if first == "where": return "where"
    if first == "who": return "who"
    if first in ("what", "which"): return "what/which"
    return "other"
def atype(i):
    a = GOLD[i][0].lower()
    if a in ("yes", "no"): return "yes/no"
    if re.search(r"\d", a): return "number/date"
    return "name/phrase"
def hops(i):
    q = Q[i]["input"].lower(); n = q.count("'s") + q.count(" of the ") + len(re.findall(r"\b(father|mother|spouse|wife|husband|director|performer|author|composer|founder)\b", q))
    return "0-1 relation words" if n <= 1 else ("2 relation words" if n == 2 else "3+ relation words")
def dlen(i):
    p = T["full"][i]["prompt_tokens"]; return "doc < 8k" if p < 8000 else ("doc 8-15k" if p < 15000 else "doc > 15k")
def rlen(i):
    r = T["embedding-b1000"][i]["reasoning_tokens"]; return "thinking at b1000 <= 300" if r <= 300 else ("300-700" if r <= 700 else ("700-1500" if r <= 1500 else "> 1500"))
tiny = "embedding-b1000"; ref = "embedding-b3000"
ok = {i: T[tiny][i]["score"] >= T[ref][i]["score"] - 0.1 for i in IDS}
print(f"tiny context suffices (b1000 within 0.1 F1 of b3000): {sum(ok.values())} of {len(IDS)}; of these b3000 itself is right in {sum(T[ref][i]['score'] >= 0.5 for i in IDS if ok[i])}")
print(f"{'group':34} {'n':>4} {'suffices':>8} {'F1 b1000':>9} {'F1 b3000':>9} {'F1 full':>8} {'loss b1000 vs b3000 [95% CI]':>30}")
rnd = random.Random(3)
for name, fn in (("task", lambda i: TASK[i]), ("question form", qtype), ("gold answer type", atype), ("relation words in question", hops), ("document length", dlen), ("thinking length at b1000", rlen)):
    print(f"-- {name}")
    for g in sorted({fn(i) for i in IDS}):
        S = [i for i in IDS if fn(i) == g]; d = [T[tiny][i]["score"] - T[ref][i]["score"] for i in S]
        bs = sorted(mean(rnd.choices(d, k=len(d))) for _ in range(1000))
        print(f"   {g:31} {len(S):4d} {100*mean([1.0*ok[i] for i in S]):7.0f}% {mean([T[tiny][i]['score'] for i in S]):9.3f} {mean([T[ref][i]['score'] for i in S]):9.3f} {mean([T['full'][i]['score'] for i in S]):8.3f} {100*mean(d):+12.1f} [{100*bs[25]:+5.1f},{100*bs[974]:+5.1f}]")
print("\nreading: 'suffices' is high everywhere because it includes questions that every context gets wrong (wrong at b1000 and wrong at b3000 counts as 'no worse').")
both_wrong = sum(T[tiny][i]["score"] < 0.5 and T[ref][i]["score"] < 0.5 for i in IDS); both_right = sum(T[tiny][i]["score"] >= 0.5 and T[ref][i]["score"] >= 0.5 for i in IDS)
print(f"b1000 and b3000 both right {both_right}, both wrong {both_wrong}, only b3000 right {sum(T[tiny][i]['score'] < 0.5 and T[ref][i]['score'] >= 0.5 for i in IDS)}, only b1000 right {sum(T[tiny][i]['score'] >= 0.5 and T[ref][i]['score'] < 0.5 for i in IDS)}")
