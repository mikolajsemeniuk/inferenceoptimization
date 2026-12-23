import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib
task = sys.argv[1]; idxs = [int(x) for x in sys.argv[2].split(',')]
runs = ['b0', 'b128', 'b256', 'b512', 'b1024', 'b2048', 'estimate', 'think']
R = {r: lib.full(r, task) for r in runs}
for k in idxs:
    print('\n########', R['b0'][k]['id'], 'gold', R['b0'][k]['answers'])
    for r in runs:
        x = R[r][k]
        c = x['content'].replace('\n', '\\n'); z = x['reasoning'].replace('\n', '\\n')
        print('--- %-8s score=%d ct=%5d rt=%5d fin=%s note=%s' % (r, x['score'], x['completion_tokens'], x['reasoning_tokens'], x['finish_reason'], x.get('note', '')))
        print('    think END : ...%s' % z[-160:])
        print('    ans START : %s' % c[:260])
        print('    ans END   : ...%s' % c[-100:])
