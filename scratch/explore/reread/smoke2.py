# Prompt re-read tax, clean measurement: tokens/s of thinking requests inside the window in which ALL busy slots
# are generating (after the last slot produced its first token, before the first slot finished), so prompt
# processing of other slots cannot leak into the number. usage: python3 -I smoke2.py <base url> <label> <slots,...>
import json, sys, threading, time, urllib.request
U, LABEL = sys.argv[1], sys.argv[2]
KS=[int(x) for x in sys.argv[3].split(",")]
root="/home/mikolajsemeniuk/Projects/inferenceoptimizationbench/datasets/zai-org/LongBench/data/"
Q="Answer the question based on the passages above. Only give me the answer and do not output any other words.\n\nQuestion: %s\nAnswer:"
def post(path, body):
    req=urllib.request.Request(U+path, json.dumps(body).encode(), {"Content-Type":"application/json"})
    return json.loads(urllib.request.urlopen(req, timeout=3600).read())
rows=[json.loads(l) for l in open(root+"hotpotqa.jsonl")]
rows=[r for r in rows if 40_000<=len(r["context"])<=70_000][:12]
def prompt(r, ratio):
    w=r["context"].split(); ctx=" ".join(w[:max(1,int(len(w)*ratio))])
    return post("/apply-template", {"messages":[{"role":"user","content":ctx+"\n\n"+Q%r["input"]}]})["prompt"]+"<think>\n"
def stream(p, n, slot, out):
    body={"prompt":p,"n_predict":n,"temperature":0.6,"top_p":0.95,"top_k":20,"seed":slot,"stream":True,"cache_prompt":True,"id_slot":slot}
    req=urllib.request.Request(U+"/completion", json.dumps(body).encode(), {"Content-Type":"application/json"})
    times=[]; last=None
    with urllib.request.urlopen(req, timeout=3600) as res:
        for line in res:
            if not line.startswith(b"data: "): continue
            d=json.loads(line[6:])
            if d.get("content"): times.append(time.time())
            if d.get("stop"): last=d
    out[slot]=(times,last)
N=350
for k in KS:
    for ratio in (1.0, 0.5, 0.25, 0.1, 0.02):
        ps=[prompt(r, ratio) for r in rows[:k]]
        out={}; ts=[threading.Thread(target=stream,args=(p,N,i,out)) for i,p in enumerate(ps)]
        t0=time.time(); [t.start() for t in ts]; [t.join() for t in ts]
        a=max(t[0][0] for t in out.values()); b=min(t[0][-1] for t in out.values())
        rates=[sum(1 for x in t[0] if a<=x<=b)/(b-a) for t in out.values()] if b>a+3 else []
        row={"label":LABEL,"slots_busy":k,"ratio":ratio,
             "prompt_tokens":round(sum(t[1]["tokens_evaluated"] for t in out.values())/k),
             "window_s":round(b-a,1),"stream_tok_s":round(sum(rates)/k,2) if rates else None,
             "step_ms":round(1000*k/sum(rates),1) if rates else None,"sum_tok_s":round(sum(rates),1) if rates else None,
             "server_stream_tok_s":round(sum(t[1]["timings"]["predicted_per_second"] for t in out.values())/k,2),
             "first_token_s":round(a-t0,1),"wall_s":round(time.time()-t0,1)}
        print(json.dumps(row), flush=True)
