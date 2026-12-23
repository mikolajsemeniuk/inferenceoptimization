import sys
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
task = sys.argv[1]; kind = sys.argv[2]; n = int(sys.argv[3]); seed = int(sys.argv[4]) if len(sys.argv)>4 else 0
V, R = load(task)
T = [r for r in R if r['mode']=='think']
if kind=='short_right': S=[r for r in T if r['score']==1 and r['reasoning_tokens']<600]
elif kind=='long_right': S=[r for r in T if r['score']==1 and r['reasoning_tokens']>4000 and r['finish_reason']=='stop']
elif kind=='long_wrong': S=[r for r in T if r['score']==0 and r['reasoning_tokens']>4000 and r['finish_reason']=='stop']
elif kind=='short_wrong': S=[r for r in T if r['score']==0 and r['reasoning_tokens']<1500]
elif kind=='trunc': S=[r for r in T if r['finish_reason']=='length']
elif kind=='mid_right': S=[r for r in T if r['score']==1 and 1200<r['reasoning_tokens']<2500]
random.Random(seed).shuffle(S)
def exc(s, a=900, b=900):
    if len(s) <= a+b: return s
    return s[:a] + f'\n   [...{len(s)-a-b} chars...]\n' + s[-b:]
for r in S[:n]:
    print('='*100)
    print(r['variant'], 'seed',r['seed'],'score',r['score'],'ans',r['answer'],'gold',r['gold'],'rt',r['reasoning_tokens'],'ct',r['completion_tokens'],r['finish_reason'], 'words',len(r['reasoning'].split()))
    print('Q:', exc(V[r['variant']]['text'],500,300))
    print('--- REASONING:'); print(exc(r['reasoning'], int(sys.argv[5]) if len(sys.argv)>5 else 900, int(sys.argv[6]) if len(sys.argv)>6 else 900))
    print('--- CONTENT:', exc(r['content'],200,200))
print(len(S))
