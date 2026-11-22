"""Phase-0 Z6 diagnostics + Z7 budget estimate (reads only results/v4/laya_prior and v3 campaign timings)."""
import json, math
from pathlib import Path
import numpy as np
from scipy.stats import spearmanr

D = Path("results/v4/laya_prior")
out = {}
for mode in ["names", "v2ctx"]:
    M = {}
    for s in ["AT6b", "AT6c", "AT6b_thr", "AT6c_thr", "AT6b_ren", "AT6c_ren"]:
        f = D / f"{s}.{mode}.prior.json"
        if f.exists():
            M[s] = json.loads(f.read_text())
    rows = {}
    for s, r in M.items():
        u = np.array(r["u_raw"]); W = r["windows"]
        lat = [json.loads(l)["latency_s"] for l in open(D / f"{s}.{mode}.calls.jsonl") if "latency_s" in l]
        # window-question sharpness: max prob vs uniform 1/15, and mean perm SD
        wq = [k for k in r["probs_mean"] if k.endswith(".window")]
        wmax = [max(r["probs_mean"][k].values()) for k in wq]
        wsd = [np.mean(list(r["probs_sd_over_perms"][k].values())) for k in wq]
        # mass of u inside windows overlapping the perspective's own STL window (union over perspectives)
        rows[s] = dict(max_over_mean=round(float(u.max() / u.mean()), 3),
                       max_over_mean_minmax=round(float(1.0 / ((u - u.min()) / (u.max() - u.min())).mean()), 3),
                       signal_share_input1=round(float(u[0].sum() / u.sum()), 3),
                       window_maxprob=[round(x, 3) for x in wmax], window_perm_sd=[round(float(x), 3) for x in wsd],
                       calls=r["laya_calls"], wall_s=r["laya_wall_s"], sec_per_call=round(float(np.mean(lat)), 2))
    for b in ["AT6b", "AT6c"]:
        for v in ["_thr", "_ren"]:
            if b in M and b + v in M:
                rows[f"spearman({b},{b}{v})"] = round(float(spearmanr(np.ravel(M[b]["u_raw"]), np.ravel(M[b + v]["u_raw"]))[0]), 3)
    out[mode] = rows

# ---- Z7
v3 = [json.loads(l) for l in open("/workspace/exp-acqopt/results/v3_acqopt/raw/campaigns.jsonl")]
wall_sim = sum(r["wall_s"] for r in v3) / sum(r["attempted"] for r in v3)
mean_att = float(np.mean([r["attempted"] for r in v3]))
arms_A = 10; specs = 2; seeds = 30; budget = 100
camp_A = arms_A * specs * seeds
sims_A_max = camp_A * budget
fb_camp = 3 * specs * seeds
def recalls(interval, n_init=12, b=budget, att=None):
    att = b if att is None else att
    return len(range(n_init + interval, int(att) + 1 - 0, interval)) if att > n_init + interval - 1 else 0
z7 = dict(wall_s_per_sim_v3=round(wall_sim, 2), mean_attempted_v3=round(mean_att, 1),
          trackA_campaigns=camp_A, trackA_sims_max=sims_A_max, trackA_lane_h_est=round(camp_A * mean_att * wall_sim / 3600, 1),
          trackB_extra_campaigns_if_gate=2 * specs * seeds, trackC_sims_max_per_candidate=10 * budget, fb_campaigns=fb_camp)
for mode in out:
    spc = np.mean([v["sec_per_call"] for k, v in out[mode].items() if isinstance(v, dict)])
    calls_per_ask = np.mean([v["calls"] / 5 for k, v in out[mode].items() if isinstance(v, dict)])
    steps = []
    for name, iv, nperm in [("as briefed (every 10 sims, 5 perms)", 10, 5), ("fallback 1 (every 20)", 20, 5),
                            ("fallback 1+2 (every 20, 2 perms)", 20, 2)]:
        rc_max = recalls(iv); rc_exp = recalls(iv, att=mean_att)
        calls_max = fb_camp * rc_max * nperm * calls_per_ask
        steps.append(dict(rule=name, recalls_per_campaign_max=rc_max, laya_calls_max=int(calls_max),
                          laya_h_max=round(calls_max * spc / 3600, 1),
                          laya_h_at_v3_mean_length=round(fb_camp * rc_exp * nperm * calls_per_ask * spc / 3600, 1)))
    trackB_calls = 20 * (1 + 2 * calls_per_ask if mode == "names" else 3 * calls_per_ask)
    z7[mode] = dict(sec_per_call=round(float(spc), 2), calls_per_ask=round(float(calls_per_ask), 1),
                    prior_maps_h=round(sum(v["wall_s"] for v in out[mode].values() if isinstance(v, dict)) / 3600, 2), fb=steps)
out["z7"] = z7
Path("results/v4/z6_z7_phase0.json").write_text(json.dumps(out, indent=1))
print(json.dumps(out, indent=1))
