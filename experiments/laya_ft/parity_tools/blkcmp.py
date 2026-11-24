import sys, numpy as np
sys.path.insert(0, '/workspace/exp-laya-ft')
from experiments.laya_ft.generator import generate
d = '/workspace/laya-sim-parity/v2/first3'
for m in sys.argv[1:]:
    g = generate(int(m[4:])).graph
    U = np.loadtxt(f'{d}/{m}_U.csv', delimiter=',')
    _, P = g.simulate(U[:, 1:].T[None], probe=list(g.nodes))
    SL = {}
    for line in open(f'{d}/{m}_BLK.csv'):
        p = line.rstrip().split(','); SL[p[0]] = np.array(p[1:], float)
    order = [n for n in g.nodes]
    first = []
    for n in order:
        if n not in SL: continue
        a = P[n][0, :len(SL[n])]; b = SL[n]
        dif = np.abs(a - b)
        if dif.max() > 1e-6 * max(1, np.abs(a).max()):
            k = int(np.argmax(dif > 1e-6 * max(1, np.abs(a).max())))
            first.append((k, n, g.nodes[n].type, a[k], b[k], g.src[n]))
    first.sort()
    print(m, 'mismatching blocks', len(first))
    for f in first[:8]:
        print('  step', f[0], f[1], f[2], 'py', f[3], 'sl', f[4], 'src', f[5])
