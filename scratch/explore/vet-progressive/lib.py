"""Shared helpers: load the compact tables, build the deepening timeline of an entry from recorded probes."""
import json, os
HERE = os.path.dirname(os.path.abspath(__file__))
CUTS = [250, 500, 1000, 2000, 4000]
def load(task):
    return json.load(open(os.path.join(HERE, f"data_{task}.json")))
def plurality(seq):
    """most frequent answer, ties -> the latest one"""
    best = None; bc = 0
    for a in seq:
        c = seq.count(a)
        if c >= bc: best, bc = a, c
    return best
def timeline(v, zero=True, rule="hold", cap=8192, seed="1"):
    """Deepening of the entry created by variant v (thinking run `seed`, probes recorded at CUTS).
    zero: the no-think answer counts as probe zero for the convergence test.
    rule: what the entry serves while probes have not converged: hold (keep no-think answer), latest (last probe), plur (plurality).
    cap : thinking budget for the entry (one of CUTS, 8192 = run to the recorded limit with a forced answer, 16384 = recorded continuation).
    Returns list of events (think_depth, cum_generated_tokens, answer, score, done, converged). The entry serves nt0 before the first event."""
    t = v["think"][seed]; pr = v["probe"][seed]; nt = v["nt0"][0]; rt = t["rt"]
    sc = {nt["ans"]: nt["score"]}
    seen = [nt["ans"]] if zero else []
    hist = [nt["ans"]]
    ev = []; prev = 0; cum = 0
    for c in CUTS:
        if c > cap or rt <= c: break
        p = pr[str(c)]; cum += (c - prev) + p["g"]; prev = c
        sc[p["ans"]] = p["score"]
        conv = bool(seen) and seen[-1] == p["ans"]
        seen.append(p["ans"]); hist.append(p["ans"])
        if conv: a = p["ans"]
        elif rule == "hold": a = nt["ans"]
        elif rule == "latest": a = p["ans"]
        else: a = plurality(hist)
        ev.append((c, cum, a, sc[a], conv, conv))
        if conv: return ev
    # the run ends (or hits the recorded limit) before the next cut, if the budget allows
    if t["fin"] != "length":
        if rt <= cap:
            cum += (rt - prev) + max(t["g"] - rt, 1)
            ev.append((rt, cum, t["ans"], t["score"], True, False))
    else:
        if cap >= 16384 and seed in v.get("contd", {}):
            c = v["contd"][seed]; cum += (rt - prev) + c["g"]
            ev.append((rt + c["g"], cum, c["ans"], c["score"], True, False))
        elif cap >= 8192:
            p = pr["full"]; cum += (rt - prev) + p["g"]
            ev.append((rt, cum, p["ans"], p["score"], True, False))
    return ev
def fg_think(v, seed="1", cap=8192):
    """plain thinking run: (generated tokens, answer, score); a run cut at the limit gets a forced answer (or the recorded continuation for cap 16384)."""
    t = v["think"][seed]
    if t["fin"] != "length": return t["g"], t["ans"], t["score"]
    if cap >= 16384 and seed in v.get("contd", {}):
        c = v["contd"][seed]; return t["rt"] + c["g"], c["ans"], c["score"]
    p = v["probe"][seed]["full"]; return t["rt"] + p["g"], p["ans"], p["score"]
def fg_early(v, seed="1", cap=8192):
    """thinking with forced-answer probes, stop when two consecutive probes agree: (generated tokens incl. probes, answer, score)."""
    ev = timeline(v, zero=False, rule="latest", cap=cap, seed=seed)
    return ev[-1][1], ev[-1][2], ev[-1][3]
def gold(v, ans):
    return 1 if ans is not None and str(ans).strip() in [str(a).strip() for a in v["answers"]] else 0
def short_first(v, start=500, cap=8192, seed="1"):
    """'Answer after a very short thought': the foreground run thinks `start` tokens and gives a forced answer; the same thinking
    stream continues in the background (not restarted) with probes at the later cuts, stop when two consecutive probes agree.
    Returns (fg_tokens, fg_answer, fg_score, fg_final, events); event token counts are relative to the end of the foreground part."""
    t = v["think"][seed]; pr = v["probe"][seed]; rt = t["rt"]
    if rt <= start and t["fin"] != "length": return t["g"], t["ans"], t["score"], True, []
    p0 = pr[str(start)]; fg = start + p0["g"]; seen = [p0["ans"]]; ev = []; prev = start; cum = 0
    for c in CUTS:
        if c <= start: continue
        if c > cap or rt <= c: break
        p = pr[str(c)]; cum += (c - prev) + p["g"]; prev = c
        conv = seen[-1] == p["ans"]; seen.append(p["ans"])
        ev.append((c, cum, p["ans"], p["score"], conv, conv))
        if conv: return fg, p0["ans"], p0["score"], False, ev
    if t["fin"] != "length":
        if rt <= cap: cum += (rt - prev) + max(t["g"] - rt, 1); ev.append((rt, cum, t["ans"], t["score"], True, False))
    elif cap >= 8192:
        p = pr["full"]; cum += (rt - prev) + p["g"]; ev.append((rt, cum, p["ans"], p["score"], True, False))
    return fg, p0["ans"], p0["score"], False, ev
def vote_timeline(v, k=5):
    """background = k independent thinking runs (seeds 1..k), the entry serves the plurality answer so far (ties: the earlier answer);
    a run cut at 8192 tokens gives no vote. Each run starts from the prompt again (context reset)."""
    nt = v["nt0"][0]; cnt = {}; sc = {nt["ans"]: nt["score"]}; order = []; ev = []; cum = 0; depth = 0
    for i, s in enumerate("12345"[:k]):
        t = v["think"][s]; cum += t["g"]; depth += t["rt"]
        if t["fin"] != "length" and t["ans"] not in (None, ""):
            cnt[t["ans"]] = cnt.get(t["ans"], 0) + 1; sc[t["ans"]] = t["score"]
            if t["ans"] not in order: order.append(t["ans"])
        a = max(order, key=lambda x: (cnt[x], -order.index(x))) if order else nt["ans"]
        ev.append((depth, cum, a, sc[a], i == k - 1, False, True))
    return ev
def extend_votes(v, ev, first_ans, first_score, k, base_cum=0):
    """after the entry's own thinking stream is finished, spend idle time on full thinking runs with seeds 2..k and serve the
    plurality answer (ties: the earlier answer). ev: events of the first stream (may be empty if it finished in the foreground)."""
    ev = [tuple(e[:4]) + (False, e[5]) for e in ev]
    a0, s0 = (ev[-1][2], ev[-1][3]) if ev else (first_ans, first_score)
    cnt = {a0: 1}; sc = {a0: s0}; order = [a0]; cum = ev[-1][1] if ev else base_cum; depth = ev[-1][0] if ev else 0
    if ev: ev[-1] = ev[-1][:6] + (True,)                     # the next run starts from the prompt
    seeds = "2345"[:max(k - 1, 0)]
    for i, s in enumerate(seeds):
        t = v["think"][s]; cum += t["g"]; depth += t["rt"]
        if t["fin"] != "length" and t["ans"] not in (None, ""):
            cnt[t["ans"]] = cnt.get(t["ans"], 0) + 1; sc[t["ans"]] = t["score"]
            if t["ans"] not in order: order.append(t["ans"])
        a = max(order, key=lambda x: (cnt[x], -order.index(x)))
        ev.append((depth, cum, a, sc[a], i == len(seeds) - 1, False, True))
    if ev and not seeds: ev[-1] = ev[-1][:4] + (True,) + ev[-1][5:]
    return ev
