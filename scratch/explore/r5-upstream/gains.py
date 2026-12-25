# Expected gains of the primitives from the measured step law. CPU only, no server contact.
# step_ms = A + B*k + C*(K/V traffic in thousands of cells); law re-measured in round 4 (f16, --kv-unified).
import json
A, B, C = 36.1, 0.37, 0.611
PREFILL = {1: 2700.0, 4: 2200.0, 12: 1500.0}     # cold prefill, tokens/s for the whole server
KS = (1, 4, 12)

def step(k, traffic_k):          # traffic in thousands of cells read per step
    return A + B * k + C * traffic_k

# --- effective reads of shared cells, from the recorded smoke rows (one run per cell) ---
rows = []
for f in ('../../../output/explore/fork-smoke.jsonl', '../../../output/explore/fork-patched.jsonl'):
    try:
        rows += [json.loads(l) for l in open(f)]
    except OSError:
        pass
S = 11.52                         # shared prefix, thousands of tokens
def own_k(r):                     # own (unshared) cells per slot during the window, thousands
    return (sum(r['tokens_cached']) / len(r['tokens_cached']) - 11520) / 2 / 1000.0
print('effective reads of the shared 11.5k prefix per step (rho), residual method')
base = {}
for r in rows:
    if r['arm'] == 'separate' and r['slots_busy'] == 1:
        base[r['label'].replace('patched-', '')] = r['step_ms'] - A - B - C * own_k(r)
for r in rows:
    if r['arm'] in ('ncmpl', 'fork', 'fork-again'):
        lab = r['label'].replace('patched-', '')
        k = r['slots_busy']
        resid = r['step_ms'] - A - B * k - C * k * own_k(r)
        print('  %-13s %-10s k=%2d step=%6.1f ms  shared part=%5.1f ms  rho=%.2f (vs k=1 residual %.1f ms)  rho_law=%.2f' % (
            r['label'], r['arm'], k, r['step_ms'], resid, resid / base[lab], base[lab], resid / (C * S)))
RHO_ROWS = {1: 1.0, 4: 1.26, 12: 3.07}   # fork arm, patched server, default path
RHO_DENSE = {1: 1.0, 4: 1.0, 12: 1.13}

print('\nS1 many askers, one 11.5k document, own tail 0.4k (question + thinking so far)')
print('   k | separate | shared rows (stock master) | shared read-once (dense/union) | private 3.2k retrieval')
for k in KS:
    sep = step(k, k * (S + 0.4)); sr = step(k, RHO_ROWS[k] * S + k * 0.4); sd = step(k, RHO_DENSE[k] * S + k * 0.4); ret = step(k, k * 3.6)
    print('  %2d | %6.1f | %6.1f (%.2fx) | %6.1f (%.2fx) | %6.1f (%.2fx)' % (k, sep, sr, sep / sr, sd, sep / sd, ret, sep / ret))
print('   time to first token of the burst, s: separate / shared / retrieval(3.2k each)')
for k in KS:
    print('  %2d | %5.1f | %5.1f | %5.1f' % (k, k * 11520 / PREFILL[k], 11520 / PREFILL[1] + 0.2, k * 3200 / PREFILL[k]))
print('   wall time of a burst with 700 thinking+answer tokens per asker, s')
for k in KS:
    sep = k * 11520 / PREFILL[k] + 0.7 * step(k, k * (S + 0.4)); sr = 4.5 + 0.7 * step(k, RHO_ROWS[k] * S + k * 0.4)
    sd = 4.5 + 0.7 * step(k, RHO_DENSE[k] * S + k * 0.4); ret = k * 3200 / PREFILL[k] + 0.7 * step(k, k * 3.6)
    print('  %2d | separate %6.1f | shared rows %5.1f (%.2fx) | read-once %5.1f (%.2fx) | retrieval %5.1f (%.2fx)' % (k, sep, sr, sep / sr, sd, sep / sd, ret, sep / ret))

print('\nS2 forced-answer probe forked from a live thinking stream (context 3.6k + 1.0k of thinking, probe 20 tokens)')
for k in KS:
    old = 4600 / PREFILL[k] + 20 * (B + C * 4.6) / 1000.0
    new = 30 / PREFILL[k] + 20 * (B + C * (0.09 * 4.6 + 0.02)) / 1000.0
    print('  %2d busy | own copy on another slot %.2f s | forked on shared cells %.3f s' % (k, old, new))

print('\nS3 race of 2 seeds on shared cells (steps 0.89x, r3-idle), context 3.6k / 12.6k, c questions in service')
for ctx in (3.6, 12.6):
    for c in KS:
        one = step(c, c * (ctx + 0.4))
        if 2 * c > 12:
            print('  ctx %.1fk c=%2d: needs %d slots, not available' % (ctx, c, 2 * c)); continue
        race = step(2 * c, c * (1.09 * ctx) + 2 * c * 0.4)       # rho(2) ~ 1.09 per pair
        print('  ctx %.1fk c=%2d: server time ratio race/one = %.2f' % (ctx, c, 0.89 * race / one))

print('\nS6 quantised K/V read in place (vec kernel, one read per query head, GQA 4), independent requests')
print('   context coefficient = 0.611 * bytes ratio * effective reads of the 4 head blocks')
for name, br in (('q8_0', 78.3 / 147.5), ('q4_0', 41.5 / 147.5)):
    for rho in (1.26, 1.65, 4.0):
        cq = C * br * rho
        out = []
        for ctx in (3.6, 12.6):
            out.append('ctx %.1fk: ' % ctx + ' / '.join('%.2fx' % (step(k, k * ctx) / (A + B * k + cq * k * ctx)) for k in KS))
        print('  %s rho=%.2f c=%.3f | %s' % (name, rho, cq, ' | '.join(out)))
print('   fused dequantisation in the tensor-core kernel (open draft PR #31802), one read: ')
for name, br in (('q8_0', 78.3 / 147.5), ('q4_0', 41.5 / 147.5)):
    cq = C * br
    print('  %s c=%.3f | ' % (name, cq) + ' | '.join('ctx %.1fk: ' % ctx + ' / '.join('%.2fx' % (step(k, k * ctx) / (A + B * k + cq * k * ctx)) for k in KS) for ctx in (3.6, 12.6)))

print('\nS7 n-gram drafts make the runs unequal -> one slice over the union of cells (shared cells listed once)')
for k in KS:
    base_ = step(k, RHO_ROWS[k] * S + k * 0.4)
    for tiles, rho in ((1, 1.0), (2, 1.09), (4, 1.26)):
        d = {1: 0, 2: 12, 4: 40}[tiles]              # drafted tokens in the step
        u = A + B * (k + d) + C * (rho * (S + k * 0.4))
        print('  k=%2d sharers, %2d draft tokens in the step: %.1f ms against %.1f ms without drafts (%.2fx per step, before any accepted token)' % (k, d, u, base_, base_ / u))
print('   strangers (own copies), 12 x 3.6k and 12 x 12.6k, 12 draft tokens in the step (2 tiles):')
for ctx in (3.6, 12.6):
    print('   ctx %.1fk: %.1f ms -> %.1f ms' % (ctx, step(12, 12 * ctx), A + B * 24 + C * 1.09 * 12 * ctx))

print('\nbreak-even acceptance of one extra draft token (cost 0.37 ms) against the value of one slot-token (step / k)')
for ctx in (0.5, 3.6, 12.6):
    print('  ctx %.1fk: ' % ctx + ' / '.join('%.1f%%' % (100 * B / (step(k, k * ctx) / k)) for k in KS))
