"""Build per-run cache: commit events with token positions. -> cache_{task}.json"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
from extract import *
for task in ['gsmsym','mmlupro']:
    V,R = load(task)
    kind = 'choice' if task=='mmlupro' else 'number'
    # no-think answers per variant
    NT = collections.defaultdict(list); NT0 = {}
    for r in R:
        if r['mode']=='nothink': NT[r['variant']].append((r['answer'], r['score'], r['completion_tokens']))
        elif r['mode']=='nothink0' and r['variant'] not in NT0: NT0[r['variant']] = (r['answer'], r['score'], r['completion_tokens'], r['finish_reason'])
    out = []
    for r in R:
        if r['mode']!='think': continue
        txt = r['reasoning']; L = max(len(txt),1); rt = r['reasoning_tokens']
        ev = commits(txt, kind)
        fa = r['answer'] if kind=='choice' else (normnum(r['answer']) if r['answer'] else '')
        qtext = V[r['variant']]['text']
        first_app = None; in_q = None
        if kind=='number' and fa:
            qn = set(n for _,n in numbers(qtext))
            in_q = fa in qn
            for p,nv in numbers(txt):
                if nv == fa: first_app = p/L; break
        out.append(dict(variant=r['variant'], problem=r['problem'], cls=r['cls'], phrasing=r['phrasing'], seed=r['seed'],
            score=r['score'], answer=fa, gold=r['gold'], fr=r['finish_reason'], rt=rt, ct=r['completion_tokens'], lat=r['latency_s'],
            chars=len(txt), ev=[(p/L, c, k) for p,c,k in ev], evok=[gold_ok(c, r['gold'], kind) for _,c,_ in ev],
            first_app=first_app, ans_in_q=in_q,
            nt=NT.get(r['variant'],[]), nt0=NT0.get(r['variant'])))
    json.dump(out, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), f'cache_{task}.json'),'w'))
    print(task, len(out))
