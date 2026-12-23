# Forced-answer trajectory: accuracy of "stop thinking after N tokens and answer" per bucket of the run's full length.
import json, sys, collections
root="/home/mikolajsemeniuk/Projects/inferenceoptimizationbench/output/"
m=lambda x: sum(x)/len(x) if x else float('nan')
for task in ["gsmsym","mmlupro"]:
    try: P=[json.loads(l) for l in open(root+f"explore/trajectory/{task}/probe.jsonl")]
    except FileNotFoundError: continue
    P=[p for p in P if not p.get("error")]
    nt=collections.defaultdict(list)
    for l in open(root+f"votedata/{task}/runs.jsonl"):
        r=json.loads(l)
        if r["mode"]=="nothink0": nt[r["variant"]].append((r["score"],r["answer"],r["completion_tokens"]))
    runs=collections.defaultdict(dict)
    for p in P: runs[(p["variant"],p["seed"])]["full" if p["full"] else p["cut"]]=p
    done={k:v for k,v in runs.items() if "full" in v}
    print(f"===== {task}: probes {len(P)}, runs with full probe {len(done)}")
    buckets=[(0,500),(500,1000),(1000,2000),(2000,4000),(4000,8000),(8000,99999)]
    cuts=[250,500,1000,2000,4000]
    print("run length   n   nothink0 | "+" ".join(f"cut{c:>5}" for c in cuts)+" | full-probe  recorded | answer tokens after cut (250/1000/full)")
    for lo,hi in buckets:
        rs=[v for v in done.values() if lo<=v["full"]["run_think_tokens"]<hi]
        if not rs: continue
        line=f"{lo:>5}-{hi:<5} {len(rs):>4}   {m([nt[v['full']['variant']][0][0] for v in rs if nt[v['full']['variant']]])*100:5.1f}   | "
        for c in cuts:
            x=[v[c]["score"] for v in rs if c in v]
            line+=f"{m(x)*100:8.1f} " if x else "       - "
        line+=f"| {m([v['full']['score'] for v in rs])*100:8.1f}   {m([v['full']['run_score'] for v in rs])*100:8.1f} | "
        line+=" / ".join(f"{m([v[c]['tokens_predicted'] for v in rs if c in v]):.0f}" for c in [250,1000,"full"])
        print(line)
    # earliest cut whose forced answer equals the final forced answer and stays equal afterwards
    stable=collections.Counter(); tok_saved=[]; 
    for v in done.values():
        seq=[(c,v[c]["answer"]) for c in cuts if c in v]+[(v["full"]["run_think_tokens"],v["full"]["answer"])]
        final=seq[-1][1]; first=seq[-1][0]
        for i in range(len(seq)-1,-1,-1):
            if seq[i][1]==final: first=seq[i][0]
            else: break
        stable[first if first in cuts else "full"]+=1; tok_saved.append(1-first/max(v["full"]["run_think_tokens"],1))
    print("answer already final (and stays) from cut:",dict(stable),f"| mean share of thinking after that point {m(tok_saved)*100:.0f}%")
    # agreement of the nothink answer with the final answer
    ag=[1 if nt[v["full"]["variant"]] and nt[v["full"]["variant"]][0][1]==v["full"]["answer"] else 0 for v in done.values()]
    print(f"greedy no-think answer == final answer after thinking: {m(ag)*100:.1f}%")
    # truncated runs: forced answer at the truncation point
    tr=[v for v in done.values() if v["full"]["run_finish"]=="length"]
    if tr: print(f"runs cut at 8192: n={len(tr)} forced answer at 8192 acc {m([v['full']['score'] for v in tr])*100:.1f} | at 4000: {m([v[4000]['score'] for v in tr if 4000 in v])*100:.1f} | at 1000: {m([v[1000]['score'] for v in tr if 1000 in v])*100:.1f} | nothink0 {m([nt[v['full']['variant']][0][0] for v in tr if nt[v['full']['variant']]])*100:.1f}")
