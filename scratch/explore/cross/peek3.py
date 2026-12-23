import sys, os, json, random; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib, reg
rnd = random.Random(1)
for t, b in [('mmlupro', 'b512'), ('gsm8k', 'b256'), ('math500', 'b1024')]:
    rows = lib.full(b, t); rnd.shuffle(rows)
    for m in ['restart', 'leak']:
        k = 0
        for r in rows:
            if r['reasoning_tokens'] >= int(b[1:]) - 2 and reg.mode(r['content']) == m:
                l, tot = reg.leak_chars(r['content'])
                print('%s %s %-7s at=%5d leakshare=%.2f | %s' % (t, b, m, r['completion_tokens'] - r['reasoning_tokens'], l / tot, r['content'][:150].replace('\n', '\\n'))); k += 1
                if k == 5: break
