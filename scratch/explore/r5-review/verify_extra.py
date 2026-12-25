import json,glob,random,statistics as st,sys
sys.path.insert(0,'/home/mikolajsemeniuk/Projects/inferenceoptimizationbench/scratch/explore/r5-review')
from verify_grid import load,boot
# 1. interaction: is thinking more sensitive to shortening than no-thinking? (grid only; no held no-think arms exist)
Tf=load('reread','full','think');Nf=load('reread','full','nothink')
for arm in ('embedding-0.50','embedding-0.25','embedding-0.10','embedding-0.05','bm25-0.25'):
    T=load('reread',arm,'think');N=load('reread',arm,'nothink')
    ks=[k for k in Tf if k in T and k in N and k in Nf]
    d=[(T[k]['score']-Tf[k]['score'])-(N[k]['score']-Nf[k]['score']) for k in ks]
    lo,hi=boot(d); print('interaction (think loss - nothink loss) %-15s %+.1f [%+.1f,%+.1f] n=%d'%(arm,100*st.mean(d),100*lo,100*hi,len(ks)))
    g=[T[k]['score']-N[k]['score'] for k in ks]; lo,hi=boot(g); print('   thinking gain at %-15s %+.1f [%+.1f,%+.1f]'%(arm,100*st.mean(g),100*lo,100*hi))
g=[Tf[k]['score']-Nf[k]['score'] for k in Tf if k in Nf]; lo,hi=boot(g); print('   thinking gain at full %+.1f [%+.1f,%+.1f]'%(100*st.mean(g),100*lo,100*hi))
for t in ('longbench-hotpotqa','longbench-2wikimqa','longbench-musique'):
    g=[Tf[k]['score']-Nf[k]['score'] for k in Tf if k in Nf and k[0]==t]; lo,hi=boot(g); print('   thinking gain full doc %s %+.1f [%+.1f,%+.1f] n=%d'%(t,100*st.mean(g),100*lo,100*hi,len(g)))
# 2. the tail: questions with thinking > 700 tokens, grid and held, b3000 and full
for base in ('reread','held'):
    for arm in ('embedding-b3000','full'):
        A=load(base,arm,'think'); rows=list(A.values())
        L=[r for r in rows if r['reasoning_tokens']>700]; S=[r for r in rows if r['reasoning_tokens']<=700]
        tok=sum(r['reasoning_tokens'] for r in rows)
        print('%s %-16s long n=%d F1=%.3f share_of_thinking_tokens=%.2f | short n=%d F1=%.3f | capped(length)=%d'%(base,arm,len(L),st.mean(r['score'] for r in L),sum(r['reasoning_tokens'] for r in L)/tok,len(S),st.mean(r['score'] for r in S),sum(1 for r in rows if r.get('finish_reason')=='length')))
# 3. agreement of two arms as a confidence signal, grid and held (b3000 vs 25% exists on both)
def norm(s): return ' '.join(str(s).lower().split())
for base in ('reread','held'):
    A=load(base,'embedding-b3000','think');B=load(base,'embedding-0.25','think');F=load(base,'full','think')
    ag=[k for k in A if k in B and norm(A[k].get('content'))==norm(B[k].get('content'))]
    dg=[k for k in A if k in B and k not in set(ag)]
    print('%s exact-string agreement b3000 & 25%%: agree n=%d F1(b3000)=%.3f full=%.3f | disagree n=%d F1(b3000)=%.3f full=%.3f'%(base,len(ag),st.mean(A[k]['score'] for k in ag),st.mean(F[k]['score'] for k in ag),len(dg),st.mean(A[k]['score'] for k in dg),st.mean(F[k]['score'] for k in dg)))
# 4. thinking-length as error predictor AUC (b3000), grid vs held
def auc(pos,neg):
    w=0
    for p in pos:
        for n in neg: w+= 1 if p>n else .5 if p==n else 0
    return w/(len(pos)*len(neg))
for base in ('reread','held'):
    A=load(base,'embedding-b3000','think'); rows=list(A.values())
    pos=[r['reasoning_tokens'] for r in rows if r['score']<0.5]; neg=[r['reasoning_tokens'] for r in rows if r['score']>=0.5]
    print('%s AUC thinking length -> F1<0.5 (b3000): %.3f (wrong n=%d)'%(base,auc(pos,neg),len(pos)))
