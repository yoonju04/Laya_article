# v19 E1 report (tokenizer-only; no labels, no scoring)

Level chosen by the fixed ladder (protocol E1.4): **5C** (L4: 499/499 planned states truncate; L5: 413/499; 5C: 0).
Synthetic worst case (all 16 edit types as 'no gain', 4-digit margins, 3-digit counts): L4/L5 truncate, 5C max sequence 1013/1024, 0 truncated.

| level | states | ordered pairs (+base pairs) | max seq | mean seq | max state tok | mean state tok | truncated pairs | option collapse | cap48 |
|---|---|---|---|---|---|---|---|---|---|
| 4 | 499 | 120272 | 1024 | 1024 | 1114 | 1024.2 | 120272 | 0 | 0 |
| 5 | 499 | 120272 | 1024 | 1021.4 | 1045 | 955.2 | 54514 | 0 | 0 |
| 5C | 499 | 120272 | 929 | 834.0 | 854 | 764.2 | 0 | 0 | 0 |

5C per-state max sequence, oracle: max 875, mean 836.2 (n=299)

5C per-state max sequence, direct (placeholder t): max 929, mean 843.5 (n=200)

'No gain' list length by source (3 = 3 or more): R3-D 0: 33, R3-D 1: 17, R3-D 2: 10, R3-D 3: 13, R3-s5 0: 23, R3-s5 1: 94, R3-s5 2: 10, v9_oracle 0: 294, v9_oracle 1: 1, v9_oracle 2: 2, v9_oracle 3: 2
Oracle (OR-BEST) states almost never have a non-improving edit on their parent; the direct-search states carry most of that signal.

Direct-search states use a placeholder closest-time of 29.9 s until their parents are re-simulated in E2; they are re-audited with the real times before training (protocol E1.4).

## Example input (AT6c_s6_e33, level 5C)

```
SPEC: If RPM stays below 3000 for the first 30 s, speed must stay below 65 for the first 20 s. A counterexample keeps RPM below 3000 for 30 s AND reaches speed 65 or more within 20 s. Window [0,50]s. Violated if robustness<0. Outputs: speed, RPM. Inputs (pchip over [0,50]s): T=throttle [0,100] at 7 uniform pts; B=brake [0,325] at 3 uniform pts.
MODEL id Type name (params) < sources by input port, t=trigger
a IN throttle
b IN brake
c Lookup2D (tab=10x11 d1:inc d2:mix) < a d
d Integrator (ic=1000,sathi=6000,satlo=600) < f
e Sum (in=-+) < l c
f Gain (K=1/0.02199) < e
g Demux < h
h S-Function @ShiftLogic < D j i
i Lookup2D (tab=6x4 d1:inc d2:inc) < a h t:g
j Lookup2D (tab=6x4 d1:inc d2:inc) < a h t:g
k Lookup (tab=21 mix) < n
l Fcn (expr=u^2) < m
m Product (in=*/) < d k
n Product (in=*/) < s d
o Lookup (tab=21 mix) < n
p Product < l o
q Lookup (tab=[2.393 1.45 1 0.677]) < h
r Product < p q
s Product < q u
t Gain (K=3.23) < r
u Gain (K=3.23) < C
v Gain (K=2*pi*1) < C
w Fcn (expr=40+0.02*u^2) < D
x Signum < D
y Product < x A
z Sum (in=+-) < t y
A Sum < w b
B Gain (K=1/12.09) < z
C Integrator (ic=0/3.23) < B
D Gain (K=60/5280) < v
E OUT speed < D
F OUT RPM < d
G OUT gear < h
CHART ShiftLogic
IO in:speed,up_th,down_th out:gear
PARENT (delta=0.247): T 11.9 45.0 28.0 83.6 26.5 58.9 12.3; B 29.9 120.5 283.7
SEARCH STATE: parent rho 2.4. Check 1, RPM < 3000 on [0,30]s: closest at 27.4s, margin -1.2. Check 2, speed < 65 on [0,20]s: closest at 20.0s, margin +2.4. Best rho so far 2.4; 18 steps since last improvement. This parent: 2 edits tried; no gain from: -throttle mean [12.5,25]; -brake mean [0,12.5].

QUESTION: From this PARENT, which edit lowers the overall margin (rho) the most?
A: increase throttle mean over [0,25]s (delta=0.247)
B: decrease throttle mean over [0,25]s (delta=0.247)
```
