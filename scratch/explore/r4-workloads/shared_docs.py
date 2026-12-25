# Which LongBench tasks on disk have several questions about one document?
# Usage: python3 -I shared_docs.py
import json, glob, os, hashlib, collections
D = "/home/mikolajsemeniuk/Projects/inferenceoptimizationbench/datasets/zai-org/LongBench/data/"
print(f"{'task':28s} {'rows':>5s} {'docs':>5s} {'docs>=4q':>8s} {'rows in docs>=4q':>16s} {'max q/doc':>9s} {'median words':>12s}")
for f in sorted(glob.glob(D + "*.jsonl")):
    name = os.path.basename(f)[:-6]
    cnt = collections.Counter(); words = {}
    n = 0
    for l in open(f):
        r = json.loads(l); n += 1
        h = hashlib.md5(r["context"].encode()).hexdigest()
        cnt[h] += 1; words[h] = len(r["context"].split())
    big = [h for h, c in cnt.items() if c >= 4]
    ws = sorted(words[h] for h in (big or cnt))
    print(f"{name:28s} {n:5d} {len(cnt):5d} {len(big):8d} {sum(cnt[h] for h in big):16d} {max(cnt.values()):9d} {ws[len(ws)//2]:12d}")
