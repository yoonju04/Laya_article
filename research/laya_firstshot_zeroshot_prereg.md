# Laya first-shot zero-shot — pre-registration (탐색적 분석 / exploratory)

Written 2026-11-30 19:50 PST (box clock), before any scoring. User instructions t603u (19:41 PST) and the t604u
correction (19:43 PST). Code: `experiments/laya_fs/inventory.py`, `experiments/laya_fs/firstshot.py`.
Inventory: `results/laya_fs/pool_a_inventory.json` (sha256 22abfb0ce6cab39dcaeaab8393ca3b7ceab79c427290e69a025ad1f0dddc7bac).

**Question.** Without extra training, can base Laya pick out, among 12 parentless candidate inputs whose ρ we already
know, the one most likely to be a counterexample (ρ<0)? This is exploratory. Results are numbers only, with no
verdicts, and go to `research/laya_firstshot_zeroshot.md`.

**No new simulation.** Only inputs and ρ already in committed logs are used. ρ never enters any prompt; it is used only
to score the output afterwards. Scoring runs only on the PC GPU, after v19 E4 has finished and the GPU is free.
`firstshot.py score` refuses to start without the gate file `results/laya_v19/E4/E4_DONE` and the flags
`--gpu --e4-done`. Nothing here touches E3, the speed monitor, R2, the A3 watcher, or L.

## 1. Pools

Specs in scope: AT6b and AT6c. Other specs are counted in the inventory only. Forbidden specs are skipped through
`laya_v17.refuse_spec`.

**Excluded data source (t604u).** The S1-label Sobol-300 runs are on synthetic (virtual) models
(`results/laya_ft/`, generator seed 31000+model seed). They are never pooled. `inventory.py` skips `results/laya_ft/`,
and none of the AT6b/AT6c pool sources listed below is synthetic.

### Pool A-S (main): campaign initial Sobol-12

- A pool is evaluations 1–12 of a campaign whose rows are initial-design points: `cand_source` "init", or round 0 with
  no parent.
- Logs with the same (spec, seed) are merged and counted once. Their 12 inputs must be identical, otherwise the pool is
  excluded. All AT6b/AT6c pools are identical across logs, and all match `methods_v2.init_design` (Sobol, scramble,
  seed 9100+seed, first 12).
- ρ across merged logs is identical (max |Δρ| = 0).
- A pool is usable only if all 12 ρ are recorded and valid. Edited points never enter.
- Sources: results/raw/v2_main, v2_pilot, v2_ablation, v3_acqopt/raw, laya_v5/arch_ab, laya_v6/direct_edit,
  laya_v7/exp1+exp3, laya_v8, laya_v9, laya_v13/stage3+r3s5_diag, and laya_v17/A. All are real Simulink runs.

| spec | (spec, seed) pools | usable | excluded (reason) | usable pools with ≥1 CE |
|---|---|---|---|---|
| AT6b | 40 (seeds 1–40) | 38 | 2 (s7, s20: falsified inside init, so fewer than 12 ρ recorded) | 0 |
| AT6c | 40 (seeds 1–40) | 37 | 3 (s3, s14, s20: falsified inside init) | 1 (s29, CE at eval 12) |

### Pool A-R: pure random baseline runs (included because they exist, t604u)

- Arm `B0_random` (runner_v2: uniform random in [0,1]^d after the shared init) in results/raw/v2_main (seeds 1–30) and
  v2_pilot (seeds 1–3). The pilot runs repeat the main runs exactly, so they are merged by input hash.
- Evaluations 13–96 of each run are cut into 7 consecutive chunks of 12 (13–24, …, 85–96). Evaluations 97–100 are
  dropped. The init points are already in A-S and are not reused here.
- A chunk is usable only if all 12 ρ are recorded. Chunks after a run stopped do not exist.
- No other parentless AT6b/AT6c sources were found:
  - v11 `start_RAND-1` is a random start followed by edits.
  - v12 `rand_start` sits inside GP campaigns.
  - The other non-init first rows are start strategies.

| spec | runs with chunks | usable chunks | excluded chunks (run stopped inside: CE chunk) | usable with ≥1 CE |
|---|---|---|---|---|
| AT6b | 28 | 159 | 8 | 0 |
| AT6c | 26 | 149 | 8 | 1 (s6 chunk 85–96, CE at eval 96) |

### Known bias, stated before any result

Every campaign stops at its first CE. A 12-pool that contains a CE is therefore complete only when the CE is its 12th
point, and almost all CE pools are excluded. So the usable pools hold almost no CEs:

- A-S: 0/38 for AT6b and 1/37 for AT6c.
- A-R: 0/159 for AT6b and 1/149 for AT6c.

On these data the main first-shot CE rate is close to degenerate: the upper bound is 0 for AT6b and 2/186 for AT6c. The
rank metrics (top-1 ρ rank and rank correlation) are still informative.

### Pool B (Sobol-256)

ON HOLD (t604u). It is not an active pool in this pre-registration. It will be decided after the 12-pool results and
may need new simulations; any such plan gets its own pre-registration.

### Dev / final rule and holdout

- Everything above is fixed now. If anything (notation, wording, scoring, metric, pool rule) changes after results are
  seen, the results computed so far become dev-only. Final numbers then come only from unused seeds.
- Reserved holdout: the initial Sobol-12 pools of v20 R2 campaigns, AT6b and AT6c seeds 10001–10080 (160 (spec, seed)
  pools before exclusion, same merge and usability rules). They are unused by any analysis so far and become available
  after R2 finishes.

## 2. Model

- Base Laya: `convaiinnovations/laya`, subfolder `multilingual`, HF revision
  `fd4f9dbcf4fde222fd43174bdd4c3b08b789e4e1`, model.safetensors sha256
  `9d628fd971b700382ac6f65920a86f149777b2e748e0c955fb3b19695aa8f204`. No extra AT6 training and no fine-tune.
- Training history we can verify, from `rl_agent_config.json` in that snapshot:
  - encoder jhu-clsp/mmBERT-base
  - 15,987 updates, 4 epochs, 4.97 h, world_size 1
  - `fine_tuned_from_checkpoint: false`
  - max_len 1024, head_max_len 256
- The model card says it was trained with RL against proper scoring rules (RLCD). Its training data is not published,
  so it cannot be checked whether ARCH-COMP or Simulink text was in it. This is recorded as unknown.
- At run time the scorer re-checks the snapshot sha256 and logs it with the results.

## 3. Input notation (edit-menu vocabulary, frozen)

- Each candidate is described per signal and per quarter window (menu scale 4: 0–12.5, 12.5–25, 25–37.5, 37.5–50 s).
- Each window gives mean, max and min (integers, physical units) and slope ((x(b)−x(a))/(b−a), per second, 1 decimal,
  signed).
- Values come from `arch.input_table`, the PCHIP input the simulator actually receives (0.05 s grid). The definitions
  are the same as `router_arch.window_stat`.
- The 10 raw control points are never shown. Example (AT6b s1, point 1):

```
throttle [0,100]: 0-12.5s mean 57 max 70 min 46 slope -2.0/s; 12.5-25s mean 37 max 46 min 29 slope -1.3/s; 25-37.5s mean 24 max 29 min 23 slope -0.4/s; 37.5-50s mean 30 max 45 min 23 slope +1.7/s
brake [0,325]: 0-12.5s mean 143 max 238 min 30 slope +16.6/s; 12.5-25s mean 290 max 317 min 238 slope +6.3/s; 25-37.5s mean 306 max 317 min 283 slope -2.7/s; 37.5-50s mean 227 max 283 min 151 slope -10.6/s
```

## 4. Prompt (exact wording, frozen)

- State = the `SPEC:` line of `results/laya_v19/E1/states_5C.json` for the spec (requirement plus I/O ranges, no model
  block), then `INPUT A`, the notation of A, `INPUT B`, the notation of B.
- Question: `{"type": "choice", "instructions": "Two candidate test inputs, A and B, are described in the state. Which
  one is more likely to make the system violate the requirement (a counterexample)?", "criteria": {"A": "input A is more
  likely to violate the requirement", "B": "input B is more likely to violate the requirement"}}`
- The output used is P(A). P(candidate) = P(A) when the candidate is A, and 1−P(A) when it is B.
- One `ag.system_one` call per ordered pair. A run aborts on any truncation or option collapse.
- Token audit, over every prompt of every pool and the reference:
  - max state 657 tokens
  - head 55/256
  - max option 11/48
  - fits in 1024 (`firstshot.py tokens`)

## 5. Scoring methods

1. **All pairs (main).** All 132 ordered pairs of the 12 points. A candidate's score is the mean P(picked) over its 22
   calls.
2. **Tournament (aux), bidirectional.**
   - Each match is 2 calls, one in each order. The winner is the candidate with the higher mean P; on an exact tie, the
     earlier seed wins.
   - The bracket has 16 slots with 4 byes (pairs 1–16, 8–9, 5–12, 4–13, 3–14, 6–11, 7–10, 2–15). The seed order is a
     permutation from `rng([20600, spec_idx, kind(S=0, R=1), seed, chunk+1])`.
   - That makes 11 matches, 22 calls, in 4 sequential rounds.
   - Ranking: the later a candidate is eliminated, the better. Within a round, higher mean P in the lost match ranks
     higher, then seed order.
3. **Common reference (aux).** Each candidate is compared with the reference waveform (all 10 control points at 0.5,
   the middle of each range), once in each order: 24 calls. The score is the mean P(candidate picked).

Ties in score are broken by lower position in the pool.

## 6. Metrics (per spec and per method; pools averaged; reported for A-S, A-R and A-S∪A-R)

- **Main.** First-shot CE rate: Laya top-1 has ρ<0. It is shown next to random (k/12, exact expectation) and the upper
  bound (1 if the pool has ≥1 CE).
- **Always.**
  - Laya top-1's true ρ rank within its pool (1 = lowest ρ; random = 6.5).
  - Spearman correlation between Laya score and −ρ per pool (pools with a constant score are dropped and counted).
- **Aux.**
  - Evaluations to the first CE in Laya order, only for pools with a CE. Random expectation is (12+1)/(k+1).
  - Measured scoring wall time per method, including the waits between tournament rounds.
- Uncertainty: mean with a percentile bootstrap 95% CI over pools (10,000 resamples, `rng([20610, metric_idx])`).
  Numbers only; no tests and no verdicts.

## 7. Estimated GPU time (RTX 5070, base Laya, one forward per call)

- Per-call cost from earlier logs: v19 R3 scored 240 pairs in about 6–14 s at about 1,019 tokens, which is
  25–60 ms/call. Prompts here are about 700 tokens, so 30–60 ms/call is assumed. On battery the GPU is slower; R7a
  trains about 2× slower on battery.
- Pools: A-S 75 and A-R 308, 383 in total.

| method | calls/pool | A-S only (75) | A-S + A-R (383) |
|---|---|---|---|
| all pairs | 132 | 9,900 calls ≈ 5–10 min | 50,556 ≈ 25–50 min |
| tournament | 22 (4 rounds) | 1,650 ≈ 1–2 min | 8,426 ≈ 4–9 min |
| common reference | 24 | 1,800 ≈ 1–2 min | 9,192 ≈ 5–9 min |

The model load and the run-time token check add about 2 min. The whole run is about 35–70 min on AC power. The R2
holdout (≤160 pools) would add about 25 min more.
