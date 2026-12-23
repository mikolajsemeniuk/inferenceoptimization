"""Calibrate the register detector, then: leak vs restart after a forced thinking cut."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib, reg
from collections import Counter
print('== calibration: share of rows flagged leak / mean leak-char share')
for t in ['gsm8k', 'math500', 'mmlupro']:
    for run, field in [('b0', 'content'), ('think', 'content'), ('think', 'reasoning'), ('nothink', 'content')]:
        rows = [r for r in lib.full(run, t) if r.get(field) and r['finish_reason'] == 'stop']
        fl = [reg.mode(r[field]) == 'leak' for r in rows]; sh = [reg.leak_chars(r[field])[0] / reg.leak_chars(r[field])[1] for r in rows]
        op = [reg.opener_leak(r[field]) for r in rows]
        print('  %-8s %-8s %-9s n=%3d leak-flag=%5.1f%% opener-leak=%5.1f%% mean leak share=%.2f' % (t, run, field, len(rows), 100 * lib.mean(fl), 100 * lib.mean(op), lib.mean(sh)))
