"""v20 R2 analysis exactly as protocol §5 + Addenda 1-2 (written after R2_DONE; reads campaign summaries only).
Confirmatory: per spec, one-sided paired sign tests P(=C) vs U and P vs P-flat(=C-flat); D = TTFF_comp - TTFF_P;
p = Pr[Binom(W+L,.5) >= W]; W+L=0 -> p=1; one Holm family of 4, alpha .05. E, LOGIT, C-BASE exploratory (unadjusted)."""
import json, glob, os, sys, statistics
from math import comb
root = sys.argv[1] if len(sys.argv) > 1 else 'results/laya_v20/R2'
rows = [json.load(open(f)) for f in sorted(glob.glob(os.path.join(root, 'campaigns', '*.camp.json')))]
T = {}
for r in rows:
    T.setdefault((r['property'], r['arm']), {})[r['seed']] = r
SPECS = ['AT6b', 'AT6c']; ARMS = ['U', 'C', 'C-flat', 'E', 'LOGIT', 'C-BASE']
def ttff(r): return r['ttff_censored101']
def signp(W, L):
    n = W + L
    return 1.0 if n == 0 else sum(comb(n, k) for k in range(W, n + 1)) / 2 ** n
def pair(spec, P, comp):
    a, b = T[(spec, P)], T[(spec, comp)]
    seeds = sorted(set(a) & set(b))
    D = [ttff(b[s]) - ttff(a[s]) for s in seeds]
    W = sum(d > 0 for d in D); L = sum(d < 0 for d in D); Ti = sum(d == 0 for d in D)
    return dict(P=P, comp=comp, n=len(seeds), W=W, L=L, T=Ti, median_D=statistics.median(D), mean_D=sum(D)/len(D), p=signp(W, L))
out = {'n_campaigns': len(rows), 'arms': {}, 'confirmatory': [], 'exploratory': []}
for s in SPECS:
    for a in ARMS:
        v = [ttff(r) for r in T[(s, a)].values()]
        out['arms'][f'{s}|{a}'] = dict(n=len(v), successes=sum(x <= 100 for x in v), censored101=sum(x == 101 for x in v),
            init_falsified=sum(r['end_reason'] == 'falsified_init' for r in T[(s, a)].values()),
            median=statistics.median(v), mean=sum(v)/len(v),
            sims=sum(r['attempted'] for r in T[(s, a)].values()),
            n_invalid=sum(r['n_invalid'] for r in T[(s, a)].values()), n_fallback=sum(r['n_fallback'] for r in T[(s, a)].values()))
fam = [pair(s, 'C', c) for s in SPECS for c in ['U', 'C-flat']]
order = sorted(range(4), key=lambda i: fam[i]['p']); m = 4; running = 0.0; stop = False
for rank, i in enumerate(order):
    adj = min(1.0, max(running, (m - rank) * fam[i]['p'])); running = adj
    rej = (not stop) and fam[i]['p'] <= 0.05 / (m - rank)
    if not rej: stop = True
    fam[i]['p_holm'] = adj; fam[i]['reject_holm'] = rej
out['confirmatory'] = [dict(spec=s, **f) for s, f in zip([s for s in SPECS for _ in range(2)], fam)]
for s in SPECS:
    for P, c in [('E', 'U'), ('LOGIT', 'U'), ('LOGIT', 'C'), ('C-BASE', 'U'), ('C-BASE', 'C-flat')]:
        out['exploratory'].append(dict(spec=s, label='exploratory, not in the Holm family', **pair(s, P, c)))
print(json.dumps(out, indent=1))
