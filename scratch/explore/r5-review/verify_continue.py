# continue-vs-restart on ALL rows on disk, cluster bootstrap over problems (variants of one problem share a cluster)
import json,collections,statistics as st,random,re
for task in ('gsmsym','mmlupro'):
    rows=[json.loads(l) for l in open(f'/home/mikolajsemeniuk/Projects/inferenceoptimizationbench/output/explore/trajectory/{task}/continue.jsonl')]
    nt=collections.defaultdict(list)
    for l in open(f'/home/mikolajsemeniuk/Projects/inferenceoptimizationbench/output/votedata/{task}/runs.jsonl'):
        x=json.loads(l)
        if x['mode']=='nothink0': nt[x['variant']].append(x['score'])
    prob=lambda v: re.sub(r'-p\d+$','',v)
    cl=collections.defaultdict(list)
    for r in rows:
        if nt.get(r['variant']): cl[prob(r['variant'])].append((r['score'],st.mean(nt[r['variant']]),1 if r.get('closed') else 0))
    keys=list(cl); rnd=random.Random(3); bs=[]
    def stat(ks):
        a=[x for k in ks for x in cl[k]]
        return st.mean(x[0] for x in a)-st.mean(x[1] for x in a)
    for _ in range(4000): bs.append(stat(rnd.choices(keys,k=len(keys))))
    bs.sort(); a=[x for k in keys for x in cl[k]]
    print('%s rows=%d problems=%d closed=%d continue=%.3f nothink(greedy)=%.3f diff=%+.1f [%+.1f,%+.1f] (cluster bootstrap over problems)'%(task,len(a),len(keys),sum(x[2] for x in a),st.mean(x[0] for x in a),st.mean(x[1] for x in a),100*stat(keys),100*bs[100],100*bs[3900]))
