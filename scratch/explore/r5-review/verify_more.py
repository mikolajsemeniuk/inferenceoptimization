# Three read-only checks on data no earlier analysis had read. usage: python3 -I verify_more.py
import json,glob,collections,random,statistics as st,sys
sys.path.insert(0,'/home/mikolajsemeniuk/Projects/inferenceoptimizationbench/scratch/explore/r5-review')
sys.dont_write_bytecode=True
from verify_grid import load,boot
R='/home/mikolajsemeniuk/Projects/inferenceoptimizationbench/output/explore/'
print('== 1. thinking length against context (paired with the full document)')
for base,arms in (('reread',['embedding-b4500','embedding-0.50','embedding-b3000','embedding-0.25','embedding-b2000','embedding-0.10']),('held',['embedding-0.50','embedding-b3000','embedding-0.25','embedding-b2000','embedding-0.10'])):
    F=load(base,'full','think')
    for a in arms:
        A=load(base,a,'think'); ks=[k for k in F if k in A]
        d=[A[k]['reasoning_tokens']-F[k]['reasoning_tokens'] for k in ks]; lo,hi=boot(d)
        print('  %s %-16s thinking tokens vs full %+.0f [%+.0f,%+.0f]  F1 diff %+.1f'%(base,a,st.mean(d),lo,hi,100*st.mean(A[k]['score']-F[k]['score'] for k in ks)))
print('== 2. output/explore/ladder/probe-held (never analysed): no-thinking probes on the fresh HotpotQA questions')
P=collections.defaultdict(dict)
for l in open(R+'ladder/probe-held/longbench-hotpotqa.jsonl'):
    r=json.loads(l); P[r['id']][r['ratio']]=r
for q in sorted({x for v in P.values() for x in v}):
    print('  no-think ratio %-4s F1 %.3f n=%d'%(q,st.mean(v[q]['score'] for v in P.values() if q in v),sum(1 for v in P.values() if q in v)))
Fh=load('held','full','think'); B=load('held','embedding-b3000','think')
ks=[('longbench-hotpotqa',i) for i in P if ('longbench-hotpotqa',i) in Fh and 1 in P[i]]
d=[Fh[k]['score']-P[k[1]][1]['score'] for k in ks]; lo,hi=boot(d)
print('  thinking gain on the full document, fresh HotpotQA: %+.1f [%+.1f,%+.1f] n=%d'%(100*st.mean(d),100*lo,100*hi,len(ks)))
norm=lambda s:' '.join(str(s).lower().split())
pol=[];b=[];served=0
for i,v in P.items():
    k=('longbench-hotpotqa',i)
    if k not in B or 0.1 not in v or 0.25 not in v: continue
    if norm(v[0.1]['answer'])==norm(v[0.25]['answer']): pol.append(v[0.25]['score']); served+=1
    else: pol.append(B[k]['score'])
    b.append(B[k]['score'])
d=[x-y for x,y in zip(pol,b)]; lo,hi=boot(d)
print('  rule "10%% and 25%% no-think probes agree -> serve, else think on 3000 tokens": %.3f vs %.3f, %+.1f [%+.1f,%+.1f], served %d/%d'%(st.mean(pol),st.mean(b),100*st.mean(d),100*lo,100*hi,served,len(pol)))
print('== 3. output/explore/fork (stage 1, whatever arms are on disk)')
arms={}
for arm in ('separate','fork-rows','fork-dense','select-b3000','union-b3000'):
    rows=[]
    for f in sorted(glob.glob(R+f'fork/{arm}/think/*.jsonl')):
        for l in open(f):
            try: rows.append(json.loads(l))
            except Exception: pass
    if rows: arms[arm]=rows
for arm,rows in arms.items():
    docs={}
    for r in rows: docs[(r['task'],r['doc'])]=(r['doc_wall_s'],r['doc_questions'])
    print('  %-13s questions=%d docs=%d score=%.3f sum of burst wall=%.0f s  mean completion tokens=%.0f  mean latency=%.1f s'%(arm,len(rows),len(docs),st.mean(r['score'] for r in rows),sum(v[0] for v in docs.values()),st.mean(r['completion_tokens'] for r in rows),st.mean(r['latency_s'] for r in rows)))
    by=collections.defaultdict(list)
    for r in rows: by['1-3' if r['doc_questions']<=3 else '4-7' if r['doc_questions']<=7 else '8-12'].append(r)
    for g in sorted(by): print('      askers %-4s n=%3d  median tok/s per stream %.1f  mean completion %.0f  score %.3f'%(g,len(by[g]),st.median(x['tokens_per_s'] for x in by[g]),st.mean(x['completion_tokens'] for x in by[g]),st.mean(x['score'] for x in by[g])))
names=list(arms)
def docwall(rows):
    d={}
    for r in rows: d[(r['task'],r['doc'])]=(r['doc_wall_s'],r['doc_questions'])
    return d
for i in range(len(names)):
    for j in range(i+1,len(names)):
        a,b=arms[names[i]],arms[names[j]]
        da={r['id']:r for r in a}; db={r['id']:r for r in b}; ids=[x for x in da if x in db]
        if len(ids)<50: continue
        # cluster bootstrap over documents for the score difference
        cl=collections.defaultdict(list)
        for x in ids: cl[(da[x]['task'],da[x]['doc'])].append(db[x]['score']-da[x]['score'])
        keys=list(cl); rnd=random.Random(5); bs=[]
        for _ in range(4000):
            s=[v for k in rnd.choices(keys,k=len(keys)) for v in cl[k]]; bs.append(sum(s)/len(s))
        bs.sort(); allv=[v for k in keys for v in cl[k]]
        wa,wb=docwall(a),docwall(b); common=[k for k in wa if k in wb]
        ratio=lambda ks: sum(wb[k][0] for k in ks)/sum(wa[k][0] for k in ks)
        rb=sorted(ratio(rnd.choices(common,k=len(common))) for _ in range(4000))
        print('  %s vs %s: score %+.1f pts [%+.1f,%+.1f] (cluster bootstrap over %d documents, n=%d); burst wall ratio %.2f [%.2f,%.2f]'%(names[j],names[i],100*sum(allv)/len(allv),100*bs[100],100*bs[3900],len(keys),len(ids),ratio(common),rb[100],rb[3900]))
        for g,(lo_,hi_) in (('4-7',(4,7)),('8-12',(8,12))):
            ks=[k for k in common if lo_<=wa[k][1]<=hi_]
            if ks: print('      documents with %s askers (%d): burst wall ratio %.2f'%(g,len(ks),ratio(ks)))
