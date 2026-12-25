# Candidates 3 and 4: learned routers, cross-validated.
#  pre  : features known before any generation (question form, document size, retrieval scores) choose ONE arm
#  post : run the small arm, read features of its thinking and answer, accept or redo on the big arm (both paid)
# Logistic regression (ridge), out-of-fold predictions from repeated 5-fold cross-validation stratified by task;
# the threshold is then chosen on one half and scored on the other (lib.report). usage: python3 -I s6_router.py
import sys; sys.path.insert(0, "/home/mikolajsemeniuk/Projects/inferenceoptimizationbench/scratch/explore/mine")
from lib import *
Q = questions()
P = {}
for f in glob.glob(ROOT + "ladder/probe-seen/*.jsonl"):
    for l in open(f):
        r = json.loads(l); P[(r["id"], r["ratio"])] = r
MISS = re.compile(r"not mention|no mention|doesn't mention|does not mention|not provided|no information|not stated|isn't mention|not explicitly|don't see|do not see|not enough|insufficient|doesn't say|does not say|doesn't specify|does not specify|no direct|not given")
HEDGE = re.compile(r"\bmaybe\b|\bperhaps\b|\bpossibly\b|\bmight\b|\bassum|\blikely\b|\bseems?\b|\bunclear\b|not sure|\bconfus|\bambiguous|\bguess")
REDO = re.compile(r"check again|re-read|reread|recheck|re-check|double-check|go back|look again|let me check|let me re")
ANS = re.compile(r"answer (?:is|should be|would be|must be)[: ]+([^.\n]{2,40})")
ABST = re.compile(r"\bnot (explicitly |directly |specifically |clearly )?(mentioned|provided|specified|stated|given|available|identified|included|found|listed|indicated|named)|\b(does|do|did)(n't| not) (explicitly |directly |specifically )?(provide|mention|contain|specify|include|state|identify|indicate|name|give|list)|\bno (information|mention|data|details|reference|record)|cannot be determined|unable to determine|not enough information|insufficient|\bunknown\b|there is no |cannot determine")

def pre_feats(i):
    q = Q[i]["input"]; w = q.split(); ql = q.lower(); first = w[0].lower() if w else ""
    top = P[(i, 0.1)]["top"] if (i, 0.1) in P else [0.0] * 20
    return {
        "q_words": len(w), "q_who": first == "who", "q_when": first == "when" or "what year" in ql or "what date" in ql, "q_where": first == "where",
        "q_which": first == "which", "q_what": first == "what", "q_how": first == "how",
        "q_yesno": first in ("is", "are", "was", "were", "did", "do", "does", "has", "have", "can"),
        "q_compare": bool(re.search(r"\bor\b|\bboth\b|\bsame\b|earlier|later|older|younger|\bfirst\b|\bmore\b", ql)),
        "q_caps": sum(1 for x in w[1:] if x[:1].isupper()), "q_poss": ql.count("'s"), "q_of": ql.count(" of "), "q_the": ql.count(" the "),
        "q_digit": bool(re.search(r"\d", q)), "q_film": "film" in ql, "q_rel": bool(re.search(r"father|mother|spouse|wife|husband|child|son|daughter|sibling|brother|sister|grand", ql)),
        "doc_ktok": T["full"][i]["prompt_tokens"] / 1000, "log_doc": math.log(T["full"][i]["prompt_tokens"]),
        "top1": top[0], "top5": mean(top[:5]), "gap": top[0] - top[min(9, len(top) - 1)], "top20": top[-1],
    }
def post_feats(i, s):
    r = T[s][i]; txt = r["reasoning"].lower(); R = max(1, r["reasoning_tokens"]); cands = [norm(x)[:20] for x in ANS.findall(txt)]
    a = norm(r["content"])
    return {
        "logR": math.log(R), "R_k": R / 1000, "miss": len(MISS.findall(txt)), "miss_any": bool(MISS.search(txt)), "hedge": len(HEDGE.findall(txt)),
        "wait": txt.count("wait"), "but": len(re.findall(r"\bbut\b|\bhowever\b", txt)), "redo": len(REDO.findall(txt)), "qmarks": txt.count("?"),
        "passages": len(set(re.findall(r"passage (\d+)", txt))), "n_ans": len(cands), "n_ans_distinct": len(set(cands)),
        "abstain": bool(ABST.search(r["content"].lower())), "ans_words": len(a.split()), "len_stop": r["finish_reason"] == "length",
        "ans_in_tail": bool(a) and a in norm(r["reasoning"][-600:]), "miss_density": 1000 * len(MISS.findall(txt)) / R, "hedge_density": 1000 * len(HEDGE.findall(txt)) / R,
        "kept_share": r["prompt_tokens"] / T["full"][i]["prompt_tokens"],
    }

def logreg(X, y, l2=1.0, iters=300):
    n, d = len(X), len(X[0]); w = [0.0] * (d + 1)
    for _ in range(iters):                      # plain gradient descent on standardized features
        g = [0.0] * (d + 1)
        for x, t in zip(X, y):
            z = w[d] + sum(a * b for a, b in zip(w, x)); p = 1 / (1 + math.exp(-max(-30, min(30, z)))); e = p - t
            for j in range(d): g[j] += e * x[j]
            g[d] += e
        for j in range(d): w[j] -= 0.5 * (g[j] + l2 * w[j]) / n
        w[d] -= 0.5 * g[d] / n
    return w
def oof(F, y, seeds=(1, 2, 3), folds=5, l2=3.0):
    """mean out-of-fold probability per question over repeated stratified k-fold"""
    names = sorted(next(iter(F.values()))); pred = {i: [] for i in IDS}
    for seed in seeds:
        rnd = random.Random(seed); fold = {}
        for task in sorted(set(TASK.values())):
            s = [i for i in IDS if TASK[i] == task]; rnd.shuffle(s)
            for j, i in enumerate(s): fold[i] = j % folds
        for f in range(folds):
            tr = [i for i in IDS if fold[i] != f]; te = [i for i in IDS if fold[i] == f]
            mu = [mean([float(F[i][n]) for i in tr]) for n in names]
            sd = [max(1e-9, math.sqrt(mean([(float(F[i][n]) - m) ** 2 for i in tr]))) for n, m in zip(names, mu)]
            z = lambda i: [(float(F[i][n]) - m) / s for n, m, s in zip(names, mu, sd)]
            w = logreg([z(i) for i in tr], [y[i] for i in tr], l2)
            for i in te:
                x = z(i); pred[i].append(1 / (1 + math.exp(-max(-30, min(30, w[-1] + sum(a * b for a, b in zip(w, x)))))))
    return {i: mean(v) for i, v in pred.items()}
def single_auc(F, y):
    names = sorted(next(iter(F.values()))); out = []
    for n in names:
        a = auc([float(F[i][n]) for i in IDS if y[i]], [float(F[i][n]) for i in IDS if not y[i]])
        out.append((abs(a - 0.5), a, n))
    return sorted(out, reverse=True)

PRE = {i: pre_feats(i) for i in IDS}
TAUS = [0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9]
PAIRS = [("embedding-b1000", "embedding-b3000"), ("embedding-0.10", "embedding-b3000"), ("embedding-0.05", "embedding-b3000"), ("embedding-b2000", "embedding-b3000"),
         ("embedding-b2000", "embedding-b4500"), ("embedding-b3000", "embedding-b4500"), ("embedding-b3000", "full"), ("embedding-b4500", "full")]
pre_cfg, post_cfg, both_cfg = [], [], []
print("target: the small arm is good enough (its F1 is within 0.1 of the big arm's). AUC of out-of-fold predictions, and the strongest single features (in-sample AUC):")
for s, b in PAIRS:
    y = {i: 1.0 * (T[s][i]["score"] >= T[b][i]["score"] - 0.1) for i in IDS}
    POST = {i: post_feats(i, s) for i in IDS}; BOTH = {i: {**PRE[i], **POST[i]} for i in IDS}
    row = f"  {SHORT(s):6}->{SHORT(b):6} good enough {100*mean(list(y.values())):3.0f}% |"
    for label, F, store in (("pre", PRE, pre_cfg), ("post", POST, post_cfg), ("pre+post", BOTH, both_cfg)):
        p = oof(F, y); a = auc([p[i] for i in IDS if y[i]], [p[i] for i in IDS if not y[i]])
        row += f" {label} AUC {a:.3f} |"
        for tau in TAUS:
            pol = {}
            for k in KS:
                if label == "pre": pol[k] = {i: ((run_cost(s, i, k), T[s][i]["score"]) if p[i] >= tau else (run_cost(b, i, k), T[b][i]["score"])) for i in IDS}
                else: pol[k] = {i: ((run_cost(s, i, k), T[s][i]["score"]) if p[i] >= tau else (run_cost(s, i, k) + run_cost(b, i, k, embed=False), T[b][i]["score"])) for i in IDS}
            store.append((f"{label} {SHORT(s)}->{SHORT(b)} tau={tau}", pol))
    print(row)
    if (s, b) in (("embedding-b1000", "embedding-b3000"), ("embedding-b3000", "full")):
        print("      top pre features: " + ", ".join(f"{n} {a:.2f}" for _, a, n in single_auc(PRE, y)[:6]))
        print("      top post features: " + ", ".join(f"{n} {a:.2f}" for _, a, n in single_auc(POST, y)[:8]))
print("\nsecond target for the post-run cascade: the small arm's own answer is right (F1 >= 0.5); out-of-fold AUC:")
for s in ("embedding-b1000", "embedding-b2000", "embedding-b3000", "full"):
    y = {i: 1.0 * (T[s][i]["score"] >= 0.5) for i in IDS}; POST = {i: post_feats(i, s) for i in IDS}
    p = oof(POST, y); p2 = oof({i: {"logR": POST[i]["logR"]} for i in IDS}, y)
    print(f"  {SHORT(s):6} right {100*mean(list(y.values())):3.0f}% | all thinking features AUC {auc([p[i] for i in IDS if y[i]], [p[i] for i in IDS if not y[i]]):.3f} | thinking length alone {auc([p2[i] for i in IDS if y[i]], [p2[i] for i in IDS if not y[i]]):.3f}")

report("candidate 3: pre-run router (one arm per question, chosen from question / document / retrieval features)", pre_cfg, top=4)
report("candidate 4: post-run cascade on thinking features of the small arm (both runs paid when redone)", post_cfg, top=4)
report("candidates 3+4: post-run cascade on question + thinking features", both_cfg, top=4)
small = ("b1000->", "0.10->", "0.05->", "b2000->")
report("candidate 4 restricted to a SMALL first rung (b1000 / 0.10 / 0.05 / b2000), thinking features", [c for c in post_cfg if any(s in c[0] for s in small)], top=3)
report("candidate 3 restricted to a SMALL first choice, pre-run features", [c for c in pre_cfg if any(s in c[0] for s in small)], top=3)
