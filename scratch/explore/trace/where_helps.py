"""Where does thinking beat no-think? By trace state. And class-level 'dither memory' routing (sibling phrasing's state -> route to no-think)."""
import sys, os, math; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
HERE=os.path.dirname(os.path.abspath(__file__))
def st(c):
    if c['fr']=='length': return '>8192'
    nd=len(set(e[1] for e in c['ev']))
    return 'nocommit' if nd==0 else ('pure' if nd==1 else 'mixed')
ntacc=lambda c: mean([x[1] for x in c['nt']]) if c['nt'] else 0
nttok=lambda c: mean([x[2] for x in c['nt']]) if c['nt'] else 0
for task in ['gsmsym','mmlupro']:
    C=json.load(open(f'{HERE}/cache_{task}.json'))
    print('='*20,task)
    print(' state     n   share  think_acc  nothink_acc(T0.7 mean)  nothink0_acc   diff think-nothink [95% CI by problem]   think_tok  nothink_tok  share_of_all_think_tokens')
    tot=sum(c['ct'] for c in C)
    for s in ['pure','mixed','nocommit','>8192','ALL']:
        G=[c for c in C if s=='ALL' or st(c)==s]
        per=collections.defaultdict(list)
        for c in G: per[c['problem']].append((c['score'],ntacc(c)))
        lo,hi=boot_ci(per, lambda it: mean([x[0]-x[1] for x in it]), B=1000)
        print(' %-8s %5d %.3f   %.3f      %.3f                  %.3f         %+.3f [%+.3f,%+.3f]   %6.0f %6.0f   %.3f' % (s,len(G),len(G)/len(C),mean([c['score'] for c in G]),mean([ntacc(c) for c in G]),mean([c['nt0'][1] for c in G if c['nt0']]),
            mean([c['score']-ntacc(c) for c in G]),lo,hi,mean([c['ct'] for c in G]),mean([nttok(c) for c in G]),sum(c['ct'] for c in G)/tot))
    # persistence of state across phrasings (same class) and seeds (same variant)
    bycls=collections.defaultdict(list); byv=collections.defaultdict(list)
    for c in C: bycls[c['cls']].append(c); byv[c['variant']].append(c)
    bad=lambda c: st(c) in ('mixed','>8192')
    for nm,groups,cond in [('other seed, same text',byv,lambda a,b: a is not b),('other phrasing, same class',bycls,lambda a,b: a['phrasing']!=b['phrasing'])]:
        n11=n10=n01=n00=0
        for g in groups.values():
            for a in g:
                for b in g:
                    if not cond(a,b): continue
                    x,y=bad(a),bad(b)
                    n11+=x and y; n10+=x and not y; n01+=(not x) and y; n00+=(not x) and (not y)
        print(' persistence (%s): P(this dithers [mixed or >8192] | sibling dithers)=%.3f ; P(this dithers | sibling clean)=%.3f ; base %.3f' % (nm, n11/(n11+n10), n01/(n01+n00), (n11+n01)/(n11+n10+n01+n00)))
    # routing sim: a previous request = one random run of ANOTHER phrasing of the class. If it dithered -> answer this one without thinking.
    for rule_name,rule in [('sibling mixed or >8192',lambda o: bad(o)),('sibling >8192 only (cost memory, Q10)',lambda o: st(o)=='>8192'),('sibling mixed/>8192 or rt>4000',lambda o: bad(o) or o['rt']>4000),('sibling rt>3000 (length only)',lambda o: o['rt']>3000),('sibling rt>2000 (length only)',lambda o: o['rt']>2000)]:
        per=collections.defaultdict(list)
        for g in bycls.values():
            for a in g:
                for o in g:
                    if o['phrasing']==a['phrasing']: continue
                    base=(a['score'] if a['fr']=='stop' else ntacc(a), a['ct']+(0 if a['fr']=='stop' else nttok(a)))
                    if rule(o): r=(ntacc(a), nttok(a), 1)
                    else: r=base+(0,)
                    per[a['problem']].append((base[0],base[1],r[0],r[1],r[2]))
        allr=[x for v in per.values() for x in v]
        m=lambda i: mean([x[i] for x in allr])
        lo,hi=boot_ci(per, lambda it: mean([x[2]-x[0] for x in it]), B=500)
        routed=[x for x in allr if x[4]]
        print(' route-to-nothink if %-40s: routed %.3f | acc %.4f vs think+retry %.4f (d %+.4f [%+.4f,%+.4f]) | tokens %.0f vs %.0f (%.1f%% saved) | on routed: think+retry %.3f vs nothink %.3f' % (
            rule_name, m(4), m(2), m(0), m(2)-m(0), lo,hi, m(3), m(1), 100*(1-m(3)/m(1)), mean([x[0] for x in routed]), mean([x[2] for x in routed])))
