"""Predict truncation (hit the 8192 cap) / failure from the trace prefix at fixed token checkpoints.
Features: commit state, doubt markers, 'problem-doubt' lexicon, question restating."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
from extract import *
LEX = {
 'wait': re.compile(r"\bwait\b", re.I),
 'altern': re.compile(r"\balternatively\b", re.I),
 'check': re.compile(r"\b(?:let me (?:check|verify|confirm|double[- ]check|re-?check|make sure)|double[- ]check|check again)\b", re.I),
 'hmm': re.compile(r"\bhmm\b", re.I),
 'maybe': re.compile(r"\b(?:maybe|perhaps)\b", re.I),
 'probdoubt': re.compile(r"\b(?:typo|mistake in the (?:problem|question|options)|error in the (?:problem|question|options)|problem (?:is|might be|may be|seems) (?:wrong|flawed|incorrect|ill-posed|missing)|ambiguous|ambiguity|unclear|not (?:clear|specified|given|mentioned|stated)|doesn't (?:specify|say|mention|state)|does not (?:specify|say|mention|state)|trick question|there's a trick|missing (?:information|something)|none of the options|not (?:among|one of|in) the options|doesn't make sense|does not make sense|contradict\w*|confus\w+|conflicting)\b", re.I),
 'unsure': re.compile(r"\b(?:not (?:sure|certain|100%)|i'm unsure|i don't (?:know|remember|recall)|can't recall|cannot recall|not entirely sure)\b", re.I),
 'interp': re.compile(r"\b(?:interpret\w*|another way|different (?:approach|way|interpretation)|or (?:is it|does it|maybe it)|which one is (?:it|correct)|depends on)\b", re.I),
}
for task in ['gsmsym','mmlupro']:
    V,R = load(task); kind='choice' if task=='mmlupro' else 'number'
    T=[r for r in R if r['mode']=='think']
    print('='*20, task)
    for t in [500,1000,2000,3000,4000]:
        rows=[]
        for r in T:
            rt=r['reasoning_tokens']
            if rt<=t: continue
            txt=r['reasoning']; pre=txt[:int(len(txt)*t/rt)]
            ev=commits(pre,kind)
            f=dict(problem=r['problem'], trunc=int(r['finish_reason']=='length'), bad=1-r['score'],
                   nocommit=int(len(ev)==0), neg_ncommit=-len(ev), ndist=len(set(e[1] for e in ev)))
            for k,rx in LEX.items(): f[k]=len(rx.findall(pre))
            # late-window versions (last 40% of the prefix) for doubt markers
            late=pre[int(len(pre)*0.6):]
            f['probdoubt_late']=len(LEX['probdoubt'].findall(late)); f['wait_late']=len(LEX['wait'].findall(late))
            # numbers novelty (gsm): share of numeric literals in last 40% that were not seen before
            nums=numbers(pre); cut=int(len(pre)*0.6)
            seen=set(n for p,n in nums if p<cut)|set(n for _,n in numbers(V[r['variant']]['text']))
            lt=[n for p,n in nums if p>=cut]
            f['newnum_late']=len(set(lt)-seen)
            f['combo']=f['nocommit']*3+min(f['probdoubt'],6)/2+min(f['wait'],10)/5
            rows.append(f)
        npos=sum(x['trunc'] for x in rows)
        print(' t=%d alive n=%d truncated=%d (%.1f%%) bad=%d' % (t,len(rows),npos,100*npos/len(rows),sum(x['bad'] for x in rows)))
        if npos<10: continue
        per=collections.defaultdict(list)
        for x in rows: per[x['problem']].append(x)
        for feat in ['nocommit','neg_ncommit','wait','altern','check','hmm','maybe','probdoubt','unsure','interp','probdoubt_late','wait_late','newnum_late','combo']:
            out=[]
            for tgt in ['trunc','bad']:
                a=auc([x[feat] for x in rows if x[tgt]],[x[feat] for x in rows if not x[tgt]])
                lo,hi=boot_ci(per, lambda it: auc([x[feat] for x in it if x[tgt]],[x[feat] for x in it if not x[tgt]]), B=200)
                out.append('%s %.3f [%.3f,%.3f]' % (tgt,a,lo,hi))
            print('    %-15s AUC ' % feat + ' | '.join(out))
        a=[x for x in rows if x['nocommit']]; b=[x for x in rows if not x['nocommit']]
        print('    P(trunc | no commit yet)=%.3f (n=%d)  vs P(trunc | >=1 commit)=%.3f (n=%d); recall of truncated by nocommit: %.3f' % (mean([x['trunc'] for x in a]),len(a),mean([x['trunc'] for x in b]),len(b), sum(x['trunc'] for x in a)/npos))
