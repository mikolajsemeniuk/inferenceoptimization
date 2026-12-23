"""(N4) lexical divergence point between seeds; phase structure (question restating, doubt markers before/after first commit);
remaining-token prediction from commit state; GSM value-recurrence exit."""
import sys, os, math; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
from extract import *
def pct(x,q): x=sorted(x); return x[min(len(x)-1,int(q*len(x)))]
WAIT=re.compile(r"\b(?:wait|hmm|alternatively|but maybe|hold on|actually)\b", re.I)
CHECK=re.compile(r"\b(?:let me (?:check|verify|confirm|double[- ]check|re-?check|make sure)|double[- ]check|check again)\b", re.I)
for task in ['gsmsym','mmlupro']:
    V,R=load(task); kind='choice' if task=='mmlupro' else 'number'
    T=[r for r in R if r['mode']=='think']
    byv=collections.defaultdict(list)
    for r in T: byv[r['variant']].append(r)
    print('='*20,task)
    # N4 divergence: common prefix in words between seed pairs
    cp=[]; rows=[]
    for v,rs in byv.items():
        W=[r['reasoning'].split() for r in rs]
        for i in range(len(rs)):
            for j in range(i+1,len(rs)):
                k=0
                while k<min(len(W[i]),len(W[j])) and W[i][k]==W[j][k]: k+=1
                # first-200-word bigram Jaccard as 'opening similarity'
                bi=lambda w: set(zip(w[:200],w[1:201]))
                a,b=bi(W[i]),bi(W[j]); jac=len(a&b)/max(len(a|b),1)
                dis=int(rs[i]['answer']!=rs[j]['answer'])
                cp.append(k); rows.append((rs[i]['problem'],k,jac,dis))
    print(' seed pairs n=%d: common word prefix median %d, p90 %d, mean %.1f words' % (len(cp),pct(cp,.5),pct(cp,.9),mean(cp)))
    per=collections.defaultdict(list)
    for p,k,j,d in rows: per[p].append((k,j,d))
    for nm,i in [('common-prefix length',0),('opening bigram Jaccard (first 200 words)',1)]:
        f=lambda it: auc([-x[i] for x in it if x[2]],[-x[i] for x in it if not x[2]])
        lo,hi=boot_ci(per,f,B=200)
        print('   AUC: short %s -> final answers disagree: %.3f [%.3f,%.3f]' % (nm,f(rows and [(k,j,d) for _,k,j,d in rows]),lo,hi))
    # phases
    rest=[]; wb=[]; wa=[]; cb=[]; ca=[]; q_overlap=[]
    posw=[0]*10; posc=[0]*10
    for r in T:
        if r['finish_reason']!='stop': continue
        txt=r['reasoning']; ev=commits(txt,kind)
        if not ev: continue
        q=V[r['variant']]['text']; qw=q.lower().split(); q4=set(zip(qw,qw[1:],qw[2:],qw[3:]))
        w=txt.lower().split(); hit=[0]*len(w)
        for i in range(len(w)-3):
            if (w[i],w[i+1],w[i+2],w[i+3]) in q4:
                for k in range(i,i+4): hit[k]=1
        q_overlap.append(sum(hit)/max(len(w),1))
        f=ev[0][0]/len(txt); pre=txt[:ev[0][0]]; post=txt[ev[0][0]:]
        ptok=f*r['reasoning_tokens']; ttok=(1-f)*r['reasoning_tokens']
        wb.append((len(WAIT.findall(pre)),ptok)); wa.append((len(WAIT.findall(post)),ttok))
        cb.append((len(CHECK.findall(pre)),ptok)); ca.append((len(CHECK.findall(post)),ttok))
        for m in WAIT.finditer(txt): posw[min(9,int(10*m.start()/len(txt)))]+=1
        for m in CHECK.finditer(txt): posc[min(9,int(10*m.start()/len(txt)))]+=1
    rate=lambda x: 1000*sum(a for a,_ in x)/max(sum(b for _,b in x),1)
    print(' share of trace words that sit in a 4-gram copied from the question: mean %.3f median %.3f' % (mean(q_overlap),pct(q_overlap,.5)))
    print(' doubt markers (wait/hmm/alternatively/actually) per 1000 tokens: before first commit %.2f, after %.2f ; "let me check" markers: before %.2f, after %.2f' % (rate(wb),rate(wa),rate(cb),rate(ca)))
    print('   doubt marker position deciles:', [round(x/sum(posw),3) for x in posw]); print('   check marker position deciles:', [round(x/sum(posc),3) for x in posc])
    # remaining tokens prediction at checkpoints (runs alive at t; >8192 counted as 8192)
    for t in [1000,2000,3000]:
        al=[]
        for r in T:
            rt=r['reasoning_tokens']
            if rt<=t: continue
            txt=r['reasoning']; pre=txt[:int(len(txt)*t/rt)]; ev=commits(pre,kind)
            al.append((r['problem'], rt-t, len(ev), len(set(e[1] for e in ev))))
        none=[x[1] for x in al if x[2]==0]; one=[x[1] for x in al if x[2]==1]; two=[x[1] for x in al if x[2]>=2 and x[3]==1]; mix=[x[1] for x in al if x[3]>=2]
        print(' t=%d alive %d: median remaining tokens | no commit %d (n=%d) | 1 commit %d (n=%d) | >=2 commits pure %d (n=%d) | mixed %d (n=%d) ; AUC(remaining>2000 | no commit vs committed) %.3f' % (
            t,len(al),pct(none,.5) if none else -1,len(none),pct(one,.5) if one else -1,len(one),pct(two,.5) if two else -1,len(two),pct(mix,.5) if mix else -1,len(mix),
            auc([-(x[2]) for x in al if x[1]>2000],[-(x[2]) for x in al if x[1]<=2000])))
