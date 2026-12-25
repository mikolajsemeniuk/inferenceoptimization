# Numbers the ledger rows and counts them by cause class. usage: python3 -I build_ledger.py > ledger.md
import collections,sys
rows=[l.rstrip('\n').split(' ;; ') for l in open('/home/mikolajsemeniuk/Projects/inferenceoptimizationbench/scratch/explore/r5-review/ledger_rows.txt') if l.strip()]
bad=[r for r in rows if len(r)!=6]
assert not bad,bad[:2]
print('| # | area | idea | verdict | cause class | decisive number or citation | where |')
print('|---|---|---|---|---|---|---|')
for i,r in enumerate(rows,1): print('| %d | %s |'%(i,' | '.join(c.replace('|','/') for c in r)))
c=collections.Counter(r[3] for r in rows); a=collections.Counter(r[0] for r in rows)
print()
print('| cause class | rows |'); print('|---|---|')
for k,v in c.most_common(): print('| %s | %d |'%(k,v))
print('| **total** | **%d** |'%len(rows))
print()
print('| area | rows |'); print('|---|---|')
for k,v in a.most_common(): print('| %s | %d |'%(k,v))
