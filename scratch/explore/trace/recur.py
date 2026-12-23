"""GSM only: exit on VALUE RECURRENCE (no 'answer is' keyword needed): stop when the same derived number (not in the question)
has closed k separate paragraphs. Compare with pure-2 commit exit."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
from extract import *
V,R=load('gsmsym')
T=[r for r in R if r['mode']=='think']
ntm=collections.defaultdict(list)
for r in R:
    if r['mode']=='nothink': ntm[r['variant']].append((r['score'],r['completion_tokens']))
def sim(r,k,unit):
    txt=r['reasoning']; L=max(len(txt),1); rt=r['reasoning_tokens']
    qn=set(n for _,n in numbers(V[r['variant']]['text']))
    cnt=collections.Counter()
    parts=re.finditer(r"[^\n]+" if unit=='line' else r"(?:[^\n]+\n?)+?(?:\n\s*\n|$)", txt)
    for m in parts:
        nums=numbers(m.group(0))
        if not nums: continue
        last=nums[-1][1]
        if last in qn: continue
        cnt[last]+=1
        if cnt[last]>=k:
            return gold_ok(last,r['gold'],'number'), m.end()/L*rt
    if r['finish_reason']=='length':
        nt=ntm[r['variant']]; return mean([s for s,_ in nt]), rt+mean([t for _,t in nt])
    return r['score'], rt
def commit2(r):
    txt=r['reasoning']; L=max(len(txt),1); rt=r['reasoning_tokens']; cnt=collections.Counter()
    for p,c,_ in commits(txt,'number'):
        cnt[c]+=1
        if len(cnt)>1: break
        if cnt[c]>=2: return gold_ok(c,r['gold'],'number'), p/L*rt
    if r['finish_reason']=='length':
        nt=ntm[r['variant']]; return mean([s for s,_ in nt]), rt+mean([t for _,t in nt])
    return r['score'], rt
base=[commit2(r) if False else ((r['score'],r['reasoning_tokens']) if r['finish_reason']=='stop' else (mean([s for s,_ in ntm[r['variant']]]), r['reasoning_tokens']+mean([t for _,t in ntm[r['variant']]]))) for r in T]
print('gsmsym n=%d baseline think+retry acc %.4f thinking tok %.0f' % (len(T),mean([a for a,_ in base]),mean([t for _,t in base])))
pols={'pure-2 commit exit':commit2}
for unit in ['para','line']:
    for k in [2,3,4]:
        pols['value recurrence k=%d (%s)'%(k,unit)]=(lambda r,k=k,unit=unit: sim(r,k,unit))
for nm,f in pols.items():
    res=[f(r) for r in T]
    per=collections.defaultdict(list)
    for r,x,b in zip(T,res,base): per[r['problem']].append((x[0]-b[0],x[1],b[1]))
    lo,hi=boot_ci(per, lambda it: mean([x[0] for x in it]), B=500)
    print(' %-32s acc %.4f d %+.4f [%+.4f,%+.4f] thinking tok %.0f (%.1f%% saved)' % (nm,mean([a for a,_ in res]),mean([a for a,_ in res])-mean([a for a,_ in base]),lo,hi,mean([t for _,t in res]),100*(1-sum(t for _,t in res)/sum(t for _,t in base))))
