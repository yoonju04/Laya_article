import json, math, numpy as np, collections
R=[json.loads(l) for l in open("results/laya_v15/B/b1_lane0.jsonl",encoding="utf-8") if l.strip()]
print("n",len(R), "status",collections.Counter(r["status"] for r in R), "errors",sum(r["error"] is not None for r in R))
ent=[r for r in R if r["feat"] and r["feat"]["n_entries"]>0 and r["feat"]["d_min"] is not None]
noe=[r for r in R if r not in ent]
print("entry frac", len(ent), len(ent)/len(R))
d=np.array([r["feat"]["d_min"] for r in ent]); cen=np.array([r["feat"]["d_min_censored"] for r in ent])
print("d_min min %.3f p1 %.3f p5 %.3f med %.3f p95 %.3f"%(d.min(),*np.percentile(d,[1,5,50,95])))
unc=d[~cen]; print("censored",cen.sum(),"uncensored",len(unc))
bins=[0,2.5,3,4,6,10,20,1e9]; h=np.histogram(unc,bins=bins)[0]; print("hist uncensored",dict(zip(["0-2.5","2.5-3","3-4","4-6","6-10","10-20",">=20"],h.tolist())))
print("d<3.0",(d<3.0).sum(),"d<=2.5",(d<=2.5).sum())
rho=np.array([r["robustness"] for r in R]); print("rho<0",(rho<0).sum(),"rho dist",collections.Counter(np.round(rho,3).tolist()).most_common(8))
print("gmax",collections.Counter(r["feat"]["gmax_win"] for r in R))
print("sim_s mean %.3f"%np.mean([r["sim_s"] for r in R]))
# rule params
p95=np.percentile(d,95); DCAP=10 if len(ent)<20 else min(max(math.ceil(p95),5),20)
neg=[-r["feat"]["upm"][str(r["feat"]["gmax_win"])] for r in noe if r["feat"] and str(r["feat"]["gmax_win"]) in r["feat"]["upm"]]
pos=[v for v in neg if v>0]
MS=20 if not pos else min(max(math.ceil(np.percentile(pos,95)),5),50)
bad=sum(1 for r in ent if r["feat"]["upm"].get("3") is not None and r["feat"]["upm"]["3"]<-1)
BR="black" if bad/len(ent)>0.02 else "gray"
sp=[s for r in ent for s in r["feat"]["speed_at_entries"]]
VREF=50 if not sp else math.floor(np.percentile(sp,5))
print("noentry",len(noe),"pos -upm",len(pos), "p95 pos", np.percentile(pos,95) if pos else None)
print("bad upm3<-1",bad, bad/len(ent))
print("PARAMS D_CAP",DCAP,"M_SCALE",MS,"BRANCH",BR,"V_REF",VREF, "p95 d",p95)
