import json, statistics as st
from scipy.stats import binomtest
rows=[json.loads(l) for l in open('campaigns.jsonl') if l.strip()]
b3={}
for r in rows:
    if r['seed'] in range(1,11): b3[(r['property'],r['arm'],r['seed'])]=r
assert len(b3)==100, len(b3)
arms=["R0","U-rho","U-J","GP-rho","GP-J"]
out=[]
def P(*a): out.append(" ".join(str(x) for x in a))
P("v15 B3 (protocol §6), seeds 1-10, budget 100, TTFF censored at 101. J freeze 01c80fe51acd")
for sp in ("AT51","AT54"):
    P(f"\n[{sp}] arm  FR  median_TTFF(cens101)  best_d_min  TTFF by seed")
    for a in arms:
        rs=[b3[(sp,a,s)] for s in range(1,11)]
        fr=sum(r['outcome']=='falsified' for r in rs)
        t=[r['ttff_censored101'] for r in rs]
        dm=[r['best_d_min'] for r in rs if r['best_d_min'] is not None]
        P(f"  {a:7s} {fr}/10  {st.median(t)}  {min(dm) if dm else None}  {t}  inv={sum(r['n_invalid'] for r in rs)}")
def sign(sp,x,y):
    w=l=t=0
    for s in range(1,11):
        a=b3[(sp,x,s)]['ttff_censored101']; b=b3[(sp,y,s)]['ttff_censored101']
        if a<b: w+=1
        elif a>b: l+=1
        else: t+=1
    n=w+l
    p=binomtest(w,n,0.5).pvalue if n else None
    return w,l,t,p
w,l,t,p=sign("AT51","U-J","U-rho")
if w+l==0: v="판정 불가(모든 시드 동률)"
elif p<0.05 and w>l: v="AT51에서 J 부모 순위가 ρ 부모 순위보다 첫 반례를 빨리 찾는다"
elif p<0.05 and l>w: v="J 부모 순위가 오히려 느리다"
else: v="차이 미확인"
P(f"\nMAIN AT51 U-J vs U-rho: U-J faster {w}, U-rho faster {l}, ties {t}, p={p} -> {v}")
for sp,x,y in (("AT51","GP-J","GP-rho"),("AT54","U-J","U-rho"),("AT54","GP-J","GP-rho")):
    w,l,t,p=sign(sp,x,y); P(f"secondary {sp} {x} vs {y}: {x} faster {w}, {y} faster {l}, ties {t}, unadjusted p={p}")
s="\n".join(out); open('b3_summary.txt','w').write(s+"\n"); print(s)
