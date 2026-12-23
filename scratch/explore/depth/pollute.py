# Does one deep slot slow the shallow slots of the same batch more than its own context explains?
import json, sys, threading, time, urllib.request
U="http://localhost:8101"
root="/home/mikolajsemeniuk/Projects/inferenceoptimizationbench/output/votedata/mmlupro/"
def post(path, body):
    req=urllib.request.Request(U+path, json.dumps(body).encode(), {"Content-Type":"application/json"})
    return json.loads(urllib.request.urlopen(req, timeout=3600).read())
var={json.loads(l)["id"]:json.loads(l) for l in open(root+"variants.jsonl")}
deep=[]; shallow=[]
for l in open(root+"runs.jsonl"):
    r=json.loads(l)
    if r["mode"]=="think" and r["finish_reason"]=="length" and len(deep)<3: deep.append(r)
    if r["mode"]=="nothink0" and len(shallow)<24: shallow.append(r)
def head(text): return post("/apply-template", {"messages":[{"role":"user","content":text}]})["prompt"]
def run(prompt, n, slot, out, key):
    r=post("/completion", {"prompt":prompt,"n_predict":n,"temperature":0.6,"top_p":0.95,"top_k":20,"seed":1,"stream":False,"cache_prompt":True,"id_slot":slot})
    out[key]=(r["timings"]["predicted_per_second"], r["tokens_predicted"], r["tokens_evaluated"])
def sh(i): return head(var[shallow[i]["variant"]]["text"])+"<think>\n\n</think>\n\n"
def dp(i): return head(var[deep[i]["variant"]]["text"])+"<think>\n"+deep[i]["reasoning"]
def phase(name, jobs, delay_after_first=0):
    out={}; ts=[]
    for j,(prompt,n,slot,key) in enumerate(jobs):
        t=threading.Thread(target=run,args=(prompt,n,slot,out,key)); t.start(); ts.append(t)
        if j==0 and delay_after_first: time.sleep(delay_after_first)
    for t in ts: t.join()
    s=[v[0] for k,v in out.items() if k.startswith("s")]; d=[v[0] for k,v in out.items() if k.startswith("d")]
    print(f"{name:58s} shallow streams {len(s):2d}: {sum(s)/len(s) if s else 0:6.1f} tok/s each | deep streams {len(d)}: {sum(d)/len(d) if d else 0:5.1f} tok/s", flush=True)
N=250
phase("A  11 shallow (slots 1-11), fresh server", [(sh(i),N,i,f"s{i}") for i in range(1,12)])
phase("A2 2 shallow (slots 1,2)", [(sh(i),N,i,f"s{i}") for i in (1,2)])
phase("A3 2 shallow (slots 1,11)", [(sh(i),N,i,f"s{i}") for i in (1,11)])
phase("C  1 deep alone (slot 0, 8k context)", [(dp(0),200,0,"d0")])
phase("B  1 deep (slot 0) + 11 shallow (slots 1-11)", [(dp(0),900,0,"d0")]+[(sh(i),N,i,f"s{i}") for i in range(1,12)], delay_after_first=12)
phase("D  11 shallow again, slot 0 idle but holding 8k", [(sh(i),N,i,f"s{i}") for i in range(1,12)])
phase("D2 2 shallow (slots 1,2), slot 0 idle deep", [(sh(i),N,i,f"s{i}") for i in (1,2)])
phase("E  1 deep on slot 6 alone", [(dp(1),200,6,"d6")])
phase("E2 2 shallow (slots 1,2), idle deep on 0 and 6", [(sh(i),N,i,f"s{i}") for i in (1,2)])
phase("E3 2 shallow (slots 5,7), idle deep slot 6 between", [(sh(i),N,i,f"s{i}") for i in (5,7)])
phase("E4 2 shallow (slots 10,11)", [(sh(i),N,i,f"s{i}") for i in (10,11)])
phase("F  3 deep (slots 0,6,3) + 9 shallow", [(dp(0),700,0,"d0"),(dp(1),700,6,"d6"),(dp(2),700,3,"d3")]+[(sh(i),N,i,f"s{i}") for i in (1,2,4,5,7,8,9,10,11)], delay_after_first=0)
