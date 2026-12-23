"""Build a compact per-variant table from the recorded runs (no text), for the simulator.
out: data_{task}.json = {variant: {...}}"""
import json, collections, os, sys
ROOT = "/home/mikolajsemeniuk/Projects/inferenceoptimizationbench/"
HERE = os.path.dirname(os.path.abspath(__file__))
CUTS = [250, 500, 1000, 2000, 4000]
for task in ["gsmsym", "mmlupro"]:
    V = {}
    for l in open(ROOT + f"output/votedata/{task}/variants.jsonl"):
        v = json.loads(l)
        V[v["id"]] = {"problem": v["problem"], "class": v["class"], "phrasing": v["phrasing"], "answers": v["answers"], "nt0": [], "nt": {}, "think": {}, "probe": {}, "cont": None}
    for l in open(ROOT + f"output/votedata/{task}/runs.jsonl"):
        r = json.loads(l)
        if r["variant"] not in V: continue
        e = V[r["variant"]]
        rec = {"ans": r["answer"], "score": r["score"], "p": r["prompt_tokens"], "g": r["completion_tokens"], "rt": r.get("reasoning_tokens", 0), "fin": r["finish_reason"], "lat": r["latency_s"]}
        if r["mode"] == "nothink0": e["nt0"].append(rec)
        elif r["mode"] == "nothink": e["nt"][str(r["seed"])] = rec
        elif r["mode"] == "think": e["think"][str(r["seed"])] = rec
    np_ = 0
    for l in open(ROOT + f"output/explore/trajectory/{task}/probe.jsonl"):
        p = json.loads(l)
        if p.get("error") or p["variant"] not in V: continue
        key = "full" if p["full"] else str(p["cut"])
        V[p["variant"]]["probe"].setdefault(str(p["seed"]), {})[key] = {"ans": p["answer"], "score": p["score"], "g": p["tokens_predicted"], "rt": p["run_think_tokens"], "fin": p["run_finish"]}
        np_ += 1
    nc = 0
    for l in open(ROOT + f"output/explore/trajectory/{task}/continue.jsonl"):
        c = json.loads(l)
        if c.get("error") or c["variant"] not in V or c.get("name") != "continue": continue
        V[c["variant"]].setdefault("contd", {})[str(c["seed"])] = {"ans": c["answer"], "score": c["score"], "g": c["tokens_predicted"], "closed": c["closed"], "given": c["given_tokens"]}
        nc += 1
    G = collections.defaultdict(list)
    for l in open(ROOT + f"output/votedata/{task}/gate.jsonl"):
        g = json.loads(l)
        G[g["query"]].append((g["candidate"], g["similarity"], g["same"], g["truth"], g["prompt_tokens"], g["completion_tokens"]))
    for k, v in V.items(): v["gate"] = G.get(k, [])
    json.dump(V, open(os.path.join(HERE, f"data_{task}.json"), "w"))
    # summary
    n = len(V); 
    def m(x): return sum(x) / len(x) if x else float("nan")
    print(f"== {task}: variants {n}, classes {len(set(v['class'] for v in V.values()))}, problems {len(set(v['problem'] for v in V.values()))}, probes {np_}, continues {nc}")
    print(" nt0 runs/variant:", collections.Counter(len(v["nt0"]) for v in V.values()), " think seeds:", collections.Counter(len(v["think"]) for v in V.values()), " probe seeds:", collections.Counter(tuple(sorted(v["probe"])) for v in V.values()))
    print(" nt0 acc %.1f g %.0f p %.0f | think s1 acc %.1f g %.0f rt %.0f | trunc s1 %d (score of trunc %.2f) | cont s1 %d" % (
        100 * m([v["nt0"][0]["score"] for v in V.values()]), m([v["nt0"][0]["g"] for v in V.values()]), m([v["nt0"][0]["p"] for v in V.values()]),
        100 * m([v["think"]["1"]["score"] for v in V.values()]), m([v["think"]["1"]["g"] for v in V.values()]), m([v["think"]["1"]["rt"] for v in V.values()]),
        sum(v["think"]["1"]["fin"] == "length" for v in V.values()), m([v["think"]["1"]["score"] for v in V.values() if v["think"]["1"]["fin"] == "length"]),
        sum(1 for v in V.values() if "1" in v.get("contd", {}))))
    print(" gate rows/query:", collections.Counter(len(v["gate"]) for v in V.values()))
    # accuracy of entry at depth d (seed 1): probe at cut if cut < rt else final run answer; truncated: full probe
    for c in CUTS + ["end"]:
        sc = []; miss = 0
        for v in V.values():
            t = v["think"]["1"]; pr = v["probe"].get("1", {})
            if c != "end" and t["rt"] > c:
                if str(c) in pr: sc.append(pr[str(c)]["score"])
                else: miss += 1
            else:
                if t["fin"] == "length":
                    if "full" in pr: sc.append(pr["full"]["score"])
                    else: miss += 1
                else: sc.append(t["score"])
        print(f"  depth {c}: acc {100*m(sc):.1f} n={len(sc)} missing={miss}")
    ag = m([1 if v["nt0"][0]["ans"] == v["probe"].get("1", {}).get("250", {"ans": v["think"]["1"]["ans"]})["ans"] else 0 for v in V.values()])
    print(f"  nt0 == probe250 (or final): {100*ag:.1f}%")
