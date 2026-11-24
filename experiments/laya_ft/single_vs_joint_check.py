import json, time, numpy as np
from collections import defaultdict
from laya.router import Router
ag = Router().load("multilingual")
rows=[json.loads(l) for l in open('/workspace/laya-ft-shared/ft_b1_v2/val.jsonl')]
meta=[json.loads(l) for l in open('/workspace/laya-ft-shared/ft_b1_v2/val_meta.jsonl')]
g=defaultdict(list)
for r,m in zip(rows,meta): g[(m['system'],m['spec'])].append(r)
# pick groups where all rows share the identical state
cands=[(k,v) for k,v in g.items() if len({x['state'] for x in v})==1 and len(v)>=8]
print('groups with identical state across >=8 questions:',len(cands),'of',len(g))
out=[]
for k,v in cands[:3]:
    st=v[0]['state']; qs={}
    for x in v: qs.update(x['questions'])
    ids=list(qs)[:8]; Q={i:qs[i] for i in ids}
    t0=time.time(); a=ag.system_one(st,Q); tj=time.time()-t0
    t0=time.time(); s={i:ag.system_one(st,{i:Q[i]}) for i in ids}; ts=time.time()-t0
    d=max(abs(a['answers'][i]['probabilities'][o]-s[i]['answers'][i]['probabilities'][o]) for i in ids for o in a['answers'][i]['probabilities'])
    st_tok=len(ag.tok(st,add_special_tokens=False)['input_ids'])
    print(k,'questions',ids,'max |p_joint - p_single|',d,'joint',round(tj,2),'s single x8',round(ts,2),'s; state tokens',st_tok, 'usage',{kk:a['usage'].get(kk) for kk in ('input_tokens','state_tokens','truncated')})
    out.append(dict(group=k,ids=ids,maxdiff=d,joint_s=tj,single_s=ts,state_tokens=st_tok,usage=a['usage']))
json.dump(out,open('/tmp/sq_test.json','w'),indent=1,default=str)
