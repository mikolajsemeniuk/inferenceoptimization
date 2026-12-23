# Prompt re-read tax, smoke test: decoding speed of thinking requests as a function of prompt length and busy slots.
# The prompt KV is warmed first (n_predict=1, pinned slot), then all streams generate at once, so the measured
# tokens/s is pure decoding with a warm prefix cache. usage: python3 -I smoke.py <base url> <label> <slots>
import json, sys, threading, time, urllib.request
U, LABEL, NP = sys.argv[1], sys.argv[2], int(sys.argv[3])
root="/home/mikolajsemeniuk/Projects/inferenceoptimizationbench/datasets/zai-org/LongBench/data/"
Q="Answer the question based on the passages above. Only give me the answer and do not output any other words.\n\nQuestion: %s\nAnswer:"
def post(path, body):
    req=urllib.request.Request(U+path, json.dumps(body).encode(), {"Content-Type":"application/json"})
    return json.loads(urllib.request.urlopen(req, timeout=3600).read())
rows=[json.loads(l) for l in open(root+"hotpotqa.jsonl")]
rows=[r for r in rows if 40_000<=len(r["context"])<=70_000][:12]   # ~10-16k tokens each
def prompt(r, ratio):
    w=r["context"].split(); ctx=" ".join(w[:max(1,int(len(w)*ratio))])
    p=post("/apply-template", {"messages":[{"role":"user","content":ctx+"\n\n"+Q%r["input"]}]})["prompt"]
    return p+"<think>\n"
def call(p, n, slot, out):
    r=post("/completion", {"prompt":p,"n_predict":n,"temperature":0.6,"top_p":0.95,"top_k":20,"seed":slot,"stream":False,"cache_prompt":True,"id_slot":slot})
    out[slot]=r
def wave(ps, n):
    out={}; ts=[threading.Thread(target=call,args=(p,n,i,out)) for i,p in enumerate(ps)]
    t0=time.time(); [t.start() for t in ts]; [t.join() for t in ts]
    return out, time.time()-t0
N=300
for k in ([NP] if NP==1 else sorted({NP, 4, 1}, reverse=True)):
    for ratio in (1.0, 0.5, 0.25, 0.1, 0.02):
        ps=[prompt(r, ratio) for r in rows[:k]]
        warm,_=wave(ps, 1)                       # prefill only
        out,wall=wave(ps, N)                     # decode with warm prefix cache
        tps=[o["timings"]["predicted_per_second"] for o in out.values()]
        row={"label":LABEL,"slots_busy":k,"ratio":ratio,"prompt_tokens":round(sum(o["tokens_evaluated"] for o in warm.values())/k),
             "reprocessed_tokens":round(sum(o["timings"]["prompt_n"] for o in out.values())/k),
             "stream_tok_s":round(sum(tps)/k,2),"step_ms":round(1000*k/sum(tps),1),"sum_tok_s":round(sum(tps),1),
             "generated":round(sum(o["tokens_predicted"] for o in out.values())/k),"wall_s":round(wall,1)}
        print(json.dumps(row), flush=True)
