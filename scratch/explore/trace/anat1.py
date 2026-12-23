import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
from extract import *
for task in ['gsmsym','mmlupro']:
    V,R = load(task)
    T=[r for r in R if r['mode']=='think']
    kind = 'choice' if task=='mmlupro' else 'number'
    n=0; agree=0; ncom=collections.Counter(); nocom=0; lastmatch=0; stop=0
    kinds=collections.Counter()
    for r in T:
        ev = commits(r['reasoning'], kind)
        ncom[min(len(ev),10)]+=1
        for e in ev: kinds[e[2]]+=1
        # sanity: my gold scoring vs recorded
        n+=1; agree += (gold_ok(r['answer'], r['gold'], kind)==r['score'])
        if r['finish_reason']=='stop':
            stop+=1
            if not ev: nocom+=1
            else:
                last=ev[-1][1]
                fa = r['answer'] if kind=='choice' else normnum(r['answer'] or '')
                lastmatch += (last==fa)
    print(task,'n',n,'score-replication',agree/n,'stop',stop,'no-commit(stop)',nocom,'last commit == final answer', lastmatch, '/', stop-nocom)
    print(' commits per trace hist', sorted(ncom.items())); print(' kinds',kinds)
