# Offline bracket for a fixed thinking cap on LongBench (no forced answers exist on disk).
# lower bound: a capped question gets the recorded no-thinking answer on a context of similar size (embedding-0.25, grid only)
# upper bound: a capped question keeps its final score if a gold answer string is already written in the thinking before the cap
import json,statistics as st,sys,re
sys.path.insert(0,'/home/mikolajsemeniuk/Projects/inferenceoptimizationbench/scratch/explore/r5-review')
from verify_grid import load,boot
def norm(s): return re.sub(r'\s+',' ',re.sub(r'[^a-z0-9 ]',' ',str(s).lower())).strip()
A=load('reread','embedding-b3000','think'); N=load('reread','embedding-0.25','nothink'); F=load('reread','full','think')
ks=[k for k in A if k in N]
base=st.mean(A[k]['score'] for k in ks)
print('b3000 think F1 %.3f, no-think on 25%% context F1 %.3f, mean thinking %.0f'%(base,st.mean(N[k]['score'] for k in ks),st.mean(A[k]['reasoning_tokens'] for k in ks)))
for cap in (350,500,700,1000,1500):
    lo=[];hi=[];tok=[];ncut=0
    for k in ks:
        r=A[k]; t=r['reasoning_tokens']
        if t<=cap: lo.append(r['score']);hi.append(r['score']);tok.append(t);continue
        ncut+=1; tok.append(cap)
        lo.append(N[k]['score'])
        text=r.get('reasoning') or ''
        head=norm(text[:int(len(text)*cap/max(t,1))])
        gold=[norm(a) for a in (r.get('answers') or []) if norm(a)]
        seen=any(g and g in head for g in gold)
        hi.append(r['score'] if seen else N[k]['score'])
    dl=[lo[i]-A[k]['score'] for i,k in enumerate(ks)]; dh=[hi[i]-A[k]['score'] for i,k in enumerate(ks)]
    l1,l2=boot(dl);h1,h2=boot(dh)
    print('cap %4d: cut %3d/300, thinking tokens %.0f (%.2fx), F1 lower %.3f (%+.1f [%+.1f,%+.1f]) upper %.3f (%+.1f [%+.1f,%+.1f])'%(cap,ncut,st.mean(tok),st.mean(tok)/st.mean(A[k]['reasoning_tokens'] for k in ks),st.mean(lo),100*st.mean(dl),100*l1,100*l2,st.mean(hi),100*st.mean(dh),100*h1,100*h2))
