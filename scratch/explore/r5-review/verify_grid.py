# Re-compute headline LongBench numbers directly from the per-question rows (no server contact).
import json,glob,random,statistics as st,sys,os
ROOT='/home/mikolajsemeniuk/Projects/inferenceoptimizationbench/output/explore'
def load(base,arm,mode):
    d={}
    for f in sorted(glob.glob(f'{ROOT}/{base}/{arm}/{mode}/longbench-*.jsonl')):
        for l in open(f):
            r=json.loads(l); d[(r['task'],r['id'])]=r
    return d
def boot(diff,n=2000,seed=7):
    rnd=random.Random(seed); m=len(diff)
    bs=sorted(sum(rnd.choices(diff,k=m))/m for _ in range(n))
    return bs[int(.025*n)],bs[int(.975*n)]
def table(base,mode,arms,ref='full'):
    F=load(base,ref,mode)
    print(f'== {base} {mode}: n(ref)={len(F)}')
    for a in arms:
        A=load(base,a,mode)
        if not A: print('  ',a,'MISSING'); continue
        ks=[k for k in F if k in A]
        d=[A[k]['score']-F[k]['score'] for k in ks]
        lo,hi=boot(d) if a!=ref else (0,0)
        pt=st.mean(A[k].get('prompt_tokens',0) for k in ks)
        rt=st.mean(A[k].get('reasoning_tokens',0) for k in ks)
        lat=sum(A[k].get('latency_s',0) for k in ks)
        bt={}
        for t in sorted(set(k[0] for k in ks)):
            bt[t.replace('longbench-','')]=round(st.mean(A[k]['score'] for k in ks if k[0]==t),3)
        print('  %-16s n=%d F1=%.3f diff=%+.1f [%+.1f,%+.1f] prompt=%.0f think=%.0f sum_latency/12=%.0f s  %s'%(a,len(ks),st.mean(A[k]['score'] for k in ks),100*st.mean(d),100*lo,100*hi,pt,rt,lat/12,bt))
if __name__=='__main__':
    table('reread','think',['full','embedding-0.50','embedding-0.25','embedding-0.10','embedding-0.05','bm25-0.25','embedding-b4500','embedding-b3000','embedding-b2000','embedding-b1000','self-w150','selft-w150','self-w300','kv-b3000','kv-b2000','kv-b1000','kv-b0'])
    table('reread','nothink',['full','embedding-0.50','embedding-0.25','embedding-0.10','embedding-0.05','bm25-0.25'])
    table('held','think',['full','embedding-0.50','embedding-0.25','embedding-0.10','embedding-b3000','embedding-b2000'])
    # direct paired comparisons
    for base,a,b in (('reread','embedding-b3000','embedding-0.25'),('held','embedding-b3000','embedding-0.25'),('reread','kv-b3000','embedding-b3000'),('held','embedding-b2000','embedding-b3000')):
        A=load(base,a,'think');B=load(base,b,'think'); ks=[k for k in A if k in B]
        d=[A[k]['score']-B[k]['score'] for k in ks]; lo,hi=boot(d)
        print('pair %s: %s - %s = %+.1f [%+.1f,%+.1f] n=%d'%(base,a,b,100*st.mean(d),100*lo,100*hi,len(ks)))
    # pooled 600 questions: b3000 vs full
    d=[]
    for base in ('reread','held'):
        A=load(base,'embedding-b3000','think');B=load(base,'full','think'); d+=[A[k]['score']-B[k]['score'] for k in A if k in B]
    lo,hi=boot(d); print('pooled grid+held b3000-full = %+.1f [%+.1f,%+.1f] n=%d'%(100*st.mean(d),100*lo,100*hi,len(d)))
    d=[]
    for base in ('reread','held'):
        A=load(base,'embedding-b3000','think');B=load(base,'embedding-0.25','think'); d+=[A[k]['score']-B[k]['score'] for k in A if k in B]
    lo,hi=boot(d); print('pooled grid+held b3000-ratio25 = %+.1f [%+.1f,%+.1f] n=%d'%(100*st.mean(d),100*lo,100*hi,len(d)))
    d=[]
    for base in ('reread','held'):
        A=load(base,'embedding-b2000','think');B=load(base,'full','think'); d+=[A[k]['score']-B[k]['score'] for k in A if k in B]
    lo,hi=boot(d); print('pooled grid+held b2000-full = %+.1f [%+.1f,%+.1f] n=%d'%(100*st.mean(d),100*lo,100*hi,len(d)))
