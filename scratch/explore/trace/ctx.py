import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
# what phrases precede a standalone option letter in mmlupro traces? and what phrases surround numbers after 'answer' in gsm
V,R = load('mmlupro')
T=[r for r in R if r['mode']=='think']
c=collections.Counter(); c2=collections.Counter()
for r in T:
    for m in re.finditer(r"((?:\S+\s+){3})\(?\b([A-J])\b\)?([.,:;)]?\s+\S+\s+\S+)", r['reasoning']):
        pre=m.group(1).lower().strip(); post=m.group(3).lower().strip()
        c[' '.join(pre.split()[-2:])]+=1; c2[post]+=1
print(c.most_common(70)); print(c2.most_common(70))
