# Independent re-fit of the step law and read-out of the shared-cell rows (no server contact).
import json,collections
R='/home/mikolajsemeniuk/Projects/inferenceoptimizationbench/output/explore/'
def solve(A,y):
    n=len(A[0]);M=[[sum(r[i]*r[j] for r in A) for j in range(n)]+[sum(r[i]*v for r,v in zip(A,y))] for i in range(n)]
    for i in range(n):
        p=max(range(i,n),key=lambda r:abs(M[r][i]));M[i],M[p]=M[p],M[i]
        for r in range(n):
            if r!=i:
                f=M[r][i]/M[i][i];M[r]=[a-f*b for a,b in zip(M[r],M[i])]
    return [M[i][n]/M[i][i] for i in range(n)]
def fit(rows,gen=175):
    A=[[1,r['slots_busy'],r['slots_busy']*(r['prompt_tokens']+gen)/1000] for r in rows];y=[r['step_ms'] for r in rows]
    w=solve(A,y);err=[abs(sum(a*b for a,b in zip(x,w))-t)/t for x,t in zip(A,y)]
    return w,sum(err)/len(err),max(err)
g=collections.defaultdict(list)
for l in open(R+'reread-smoke2.jsonl'):
    r=json.loads(l)
    if r.get('step_ms'): g['smoke2:'+r['label']].append(r)
for l in open(R+'kvprec.jsonl'):
    r=json.loads(l).get('row')
    if r and r.get('step_ms'): g['kvprec:'+r['label']].append(r)
for k,v in g.items():
    if len(v)>=6:
        w,m,mx=fit(v); print('%-24s rows=%2d slots=%s  step = %.1f + %.2f k + %.3f k C   mean err %.1f%% max %.1f%%'%(k,len(v),sorted(set(r['slots_busy'] for r in v)),w[0],w[1],w[2],100*m,100*mx))
    else: print('%-24s rows=%d (too few to fit)'%(k,len(v)), [(r['slots_busy'],r['prompt_tokens'],r['step_ms']) for r in v])
for f in ('fork-smoke.jsonl','fork-patched.jsonl'):
    print('==',f)
    for l in open(R+f):
        r=json.loads(l); ev=r.get('tokens_evaluated') or r.get('prompt_n') or []
        print('  %-14s %-9s k=%2d step=%6.1f ms  first_token=%6.1f s  evaluated(min..max)=%s..%s'%(r.get('label'),r.get('arm'),r.get('slots_busy'),r.get('step_ms') or -1,r.get('first_token_s') or -1,min(ev) if ev else '-',max(ev) if ev else '-'))
