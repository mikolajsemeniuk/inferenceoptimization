"""Side check (stage-B data, read-only): no-think at T=0.7 (mode 'nothink', 3 seeds) vs greedy no-think (mode 'nothink0'), paired by question variant.
Used to interpret (a) why 'think-128 + restart' beats greedy no-think and (b) where no-think runaways come from."""
import json, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib, sim
from collections import defaultdict
for name in ['gsmsym', 'mmlupro']:
    p = lib.ROOT + '/votedata/%s/runs.jsonl' % name
    G = defaultdict(lambda: defaultdict(list))
    with open(p) as f:
        for l in f:
            r = json.loads(l); G[r['mode']][r['variant']].append((r.get('score', 0), r.get('completion_tokens', 0), r.get('finish_reason') == 'length', r.get('prompt_tokens', 0)))
    print('==', name)
    for m in sorted(G):
        v = [x for xs in G[m].values() for x in xs]
        print('   %-9s n=%4d acc %5.1f mean tokens %5.0f truncated %3d (%.1f%% of requests, %.1f%% of tokens, %.1f%% of GPU time)' % (m, len(v), 100 * lib.mean([x[0] for x in v]), lib.mean([x[1] for x in v]), sum(x[2] for x in v),
              100 * lib.mean([x[2] for x in v]), 100 * sum(x[1] for x in v if x[2]) / sum(x[1] for x in v), 100 * sum(sim.gpu_cost(x[3], x[1]) for x in v if x[2]) / sum(sim.gpu_cost(x[3], x[1]) for x in v)))
    ids = [i for i in G['nothink0'] if i in G['nothink']]
    da = [lib.mean([x[0] for x in G['nothink'][i]]) - lib.mean([x[0] for x in G['nothink0'][i]]) for i in ids]
    dt = [lib.mean([x[1] for x in G['nothink'][i]]) - lib.mean([x[1] for x in G['nothink0'][i]]) for i in ids]
    dg = [lib.mean([sim.gpu_cost(x[3], x[1]) for x in G['nothink'][i]]) - lib.mean([sim.gpu_cost(x[3], x[1]) for x in G['nothink0'][i]]) for i in ids]
    print('   paired by variant (n=%d): sampled no-think minus greedy no-think: accuracy %s | tokens %+.0f [%+.0f,%+.0f] | GPU-s %+.2f [%+.2f,%+.2f]' % ((len(ids), lib.fmt_ci(lib.boot_ci(da))) + lib.boot_ci(dt) + lib.boot_ci(dg)))
    tr = [i for i in ids if any(x[2] for x in G['nothink0'][i])]
    if tr: print('   variants where greedy ran away (n=%d): sampled runs there: truncated %.1f%%, accuracy %.1f%% (greedy: %.1f%%)' % (len(tr), 100 * lib.mean([x[2] for i in tr for x in G['nothink'][i]]), 100 * lib.mean([x[0] for i in tr for x in G['nothink'][i]]),
                  100 * lib.mean([x[0] for i in tr for x in G['nothink0'][i]])))
