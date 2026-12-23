import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib
d = lib.load(rebuild=True)
print('%-26s' % 'run', ''.join('%-34s' % t for t in lib.TASKS))
print('%-26s' % '', ''.join(['%-34s' % '  n   acc    ct    rt    lat trunc' for t in lib.TASKS]))
for run in d:
    line = '%-26s' % run
    for t in lib.TASKS:
        rows = list(d[run].get(t, {}).values())
        if not rows: line += '%-34s' % '-'; continue
        line += '%-34s' % ('%3d %5.1f %5.0f %5.0f %6.1f %2d' % (len(rows), 100 * lib.mean([r['score'] for r in rows]), lib.mean([r['ct'] for r in rows]),
            lib.mean([r['rt'] for r in rows]), lib.mean([r['lat'] for r in rows]), sum(r['fin'] == 'length' for r in rows)))
    print(line)
