# Slot adjacency test: tokens/s per request for busy slots that are neighbours vs scattered.
# usage: python3 -I slots.py <base url> <label>
import json, sys, threading, time, urllib.request
U, LABEL = sys.argv[1], sys.argv[2]
root="/home/mikolajsemeniuk/Projects/inferenceoptimizationbench/output/votedata/mmlupro/"
def post(path, body):
    req=urllib.request.Request(U+path, json.dumps(body).encode(), {"Content-Type":"application/json"})
    return json.loads(urllib.request.urlopen(req, timeout=3600).read())
var={json.loads(l)["id"]:json.loads(l) for l in open(root+"variants.jsonl")}
deep=[]; shallow=[]
for l in open(root+"runs.jsonl"):
    r=json.loads(l)
    if r["mode"]=="think" and r["finish_reason"]=="length" and len(deep)<2: deep.append(r)
    if r["mode"]=="nothink0" and len(shallow)<24: shallow.append(r)
def head(text): return post("/apply-template", {"messages":[{"role":"user","content":text}]})["prompt"]
def run(prompt, n, slot, out, key):
    r=post("/completion", {"prompt":prompt,"n_predict":n,"temperature":0.6,"top_p":0.95,"top_k":20,"seed":1,"stream":False,"cache_prompt":True,"id_slot":slot})
    out[key]=r["timings"]["predicted_per_second"]
def sh(i): return head(var[shallow[i]["variant"]]["text"])+"<think>\n\n</think>\n\n"
def dp(i): return head(var[deep[i]["variant"]]["text"])+"<think>\n"+deep[i]["reasoning"]
def phase(name, jobs, delay=0):
    out={}; ts=[]
    for j,(prompt,n,slot,key) in enumerate(jobs):
        t=threading.Thread(target=run,args=(prompt,n,slot,out,key)); t.start(); ts.append(t)
        if j==0 and delay: time.sleep(delay)
    for t in ts: t.join()
    s=[v for k,v in out.items() if k.startswith("s")]; d=[v for k,v in out.items() if k.startswith("d")]
    row={"label":LABEL,"phase":name,"shallow_n":len(s),"shallow_tok_s":round(sum(s)/len(s),1) if s else None,"deep_tok_s":round(sum(d)/len(d),1) if d else None}
    print(json.dumps(row), flush=True)
N=250
for rep in range(2):
    phase("2 adjacent (1,2)", [(sh(i),N,i,f"s{i}") for i in (1,2)])
    phase("2 scattered (1,11)", [(sh(i),N,i,f"s{i}") for i in (1,11)])
    phase("2 scattered (5,7)", [(sh(i),N,i,f"s{i}") for i in (5,7)])
    phase("4 adjacent (0-3)", [(sh(i),N,i,f"s{i}") for i in (0,1,2,3)])
    phase("4 scattered (0,3,6,9)", [(sh(i),N,i,f"s{i}") for i in (0,3,6,9)])
    phase("6 scattered (0,2,4,6,8,10)", [(sh(i),N,i,f"s{i}") for i in (0,2,4,6,8,10)])
    phase("6 adjacent (0-5)", [(sh(i),N,i,f"s{i}") for i in range(6)])
    phase("12 all", [(sh(i),N,i,f"s{i}") for i in range(12)])
phase("1 deep 8k alone (slot 0)", [(dp(0),200,0,"d0")])
phase("1 deep 8k (slot 0) + 11 shallow", [(dp(0),900,0,"d0")]+[(sh(i),N,i,f"s{i}") for i in range(1,12)], delay=12)
phase("12 all, slot 0 idle holding 8k", [(sh(i),N,i,f"s{i}") for i in range(1,12)])
