"""Exit policies per quantization level (same 100 questions)."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
from extract import *
def pol(r, kind, mode):
    txt=r['reasoning']; rt=r['reasoning_tokens']; L=max(len(txt),1); ev=commits(txt,kind)
    cnt=collections.Counter()
    for p,c,_ in ev:
        cnt[c]+=1
        if mode=='first' or (mode=='pure2' and len(cnt)==1 and cnt[c]>=2) or (mode=='kth2' and cnt[c]>=2):
            return gold_ok(c,r['answers'],kind), p/L*rt
    return r['score'], rt
for task,kind in [('gsm8k','number'),('mmlupro','choice')]:
    print(task)
    ids=set(r['id'] for r in loadj(f'{ROOT}/output/quantization/Q2_K/think/{task}.jsonl'))
    for q in ['Q8_0','Q6_K','Q4_K_M','Q3_K_M','Q2_K']:
        rows = [r for r in loadj(f'{ROOT}/output/baseline/Q8_0/think/{task}.jsonl') if r['id'] in ids] if q=='Q8_0' else loadj(f'{ROOT}/output/quantization/{q}/think/{task}.jsonl')
        s='  %-7s n=%d full acc %.3f tok %5.0f' % (q,len(rows),mean([r['score'] for r in rows]),mean([r['reasoning_tokens'] for r in rows]))
        for m in ['first','kth2','pure2']:
            x=[pol(r,kind,m) for r in rows]
            s+=' | %s acc %.3f tok %5.0f' % (m,mean([a for a,_ in x]),mean([t for _,t in x]))
        print(s)
