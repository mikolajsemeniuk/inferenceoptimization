import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
from extract import *
for task in ['gsmsym','mmlupro']:
    V,R=load(task); kind='choice' if task=='mmlupro' else 'number'
    T=[r for r in R if r['mode']=='think']
    random.Random(7).shuffle(T)
    print('='*10,task); k=0
    for r in T[:200]:
        ev=commits(r['reasoning'],kind)
        if not ev: continue
        p,c,kd=random.Random(k).choice(ev); k+=1
        t=r['reasoning']
        print('[%s|%s] ...%s>>%s<<%s' % (c,kd,t[max(0,p-90):p].replace('\n',' '),t[p:p+len(c)+1].replace('\n',' '),t[p+len(c)+1:p+40].replace('\n',' ')))
        if k>=22: break
