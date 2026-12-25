import json, sys, glob
ps = {}
for f in glob.glob('api/*.jsonl'):
    for l in open(f):
        p = json.loads(l); ps[p['id']] = p
for i in sys.argv[1:]:
    p = ps.get(i)
    print(f"## {i} {p['date']} {p['title']}\n{p['abstract']}\n" if p else f"## {i} missing\n")
