# Finding (v20, offline, exploratory): the S1 F1 label skew flipped base Laya's signal preference

Status: **offline and exploratory** (added after seeing R1; `research/laya_v20_deviations.md` [18]–[21], [23]). Not part of
the v20 R2 decision family; no online (TTFF) evidence yet. The exploratory R2 arm C-BASE (protocol Addendum 2) will
give the first online look.

## Statement
In the S1 fine-tuning data, the F1 question ("which input signal most influences this condition?") had the brake-role
input as the correct answer in **161 of 165** training rows (throttle 4; 0 ties). The base Laya model (no fine-tune)
answers F1 for AT6b/AT6c with a strong **throttle** preference; the S1 F1 checkpoint — trained from the same base model
on only these 165 F1 rows (protocol `research/laya_v5_s1_prereg.md`, one checkpoint per family) — answers with a strong
**brake** preference. On the v9 oracle states, about **73 %** of the best edits are throttle edits. Routers using the S1
table are pushed toward brake edits, against the oracle's throttle majority. In offline replay the S1-table router C has
the best mean rank of the pure routers but captures less improvement than uniform choice (consistent with, but not a
direct measurement of, brake edits being mid-ranked low-impact choices).

What is *not* claimed: that the 161:4 labels are wrong for the synthetic systems they came from; that the F1 shift alone
explains every S1 difference (other families also changed); or any online TTFF effect.

## Evidence files
| item | path | sha256 |
|---|---|---|
| S1 F1 training rows (165) | `/workspace/laya-ft-shared/s1/F1_Q1/train.jsonl` (box; outside the repo) | `2545ae6d8609c0a1c4a1bb5ec1cb2d557d2be770586cd1aa79acab2a04ba5467` |
| row metadata (signal-role names) | `/workspace/laya-ft-shared/ft_b1_v2/train_meta.jsonl` (box) | `d9ebbf508243c2d607ec27660f6036fdc6612196a4ad3e5f3d3b6a2471acbc42` |
| plan-B v2 train rows (source of the split) | `/workspace/laya-ft-shared/ft_b1_v2/train.jsonl` (box) | `1704bef92c66a6c007a646aab5ff819a0fdc88ed7e9be70df4ec141e33a9ced1` |
| S1 probability table | `results/laya_v6/direct_edit/tables/s1_arch_table.jsonl` (= `results/laya_v5/arch_ab/s1_arch_table.jsonl`) | `496c225c63ae7a0e98ec256bbb12336f694972149745dafe9618930381bd3a43` |
| S1 table manifest (checkpoints, preds) | `results/laya_v5/arch_ab/s1_arch_table_manifest.json` | `ef19d524133b1dbb4186f8a6ee548d74fbc62eab041701f5a55dc20834b597f0` |
| base-Laya table | `results/laya_v6/direct_edit/tables/l0_base_table.jsonl` | `a51f1500ee328019dded3bfc87b8f02826c5cfffa68e8be2d4c2475e36fa63fb` |
| base table manifest (model, same questions/script, 0 truncated) | `results/laya_v6/direct_edit/tables/tables_manifest.json` | `1be0e64f35fac08e181199b36a600de8e7b396bad70286a8243b895e3cd174a9` |
| label counts | `results/laya_v20/R1x/s1_train_label_dist.json` | (this commit) |
| table comparison | `results/laya_v20/R1x/basetable_compare.json` | (this commit) |
| oracle-best signal shares | `results/laya_v20/R1x/r1x_results.json` → `signal_share` | committed 31a96659 |
| offline router metrics | `results/laya_v20/R1x/r1x2_results.json`, `r1x3_capture.json` | committed 4f6a4790 / this commit |

## 1. Training labels (S1 F1)
165 rows, argmax of the gold probability vector: **brake 161, throttle 4**, 0 ties; mean gold P(brake) = 0.912.
(Other families are much less skewed: F2 1/2/4/8 = 103/60/34/113; F4 mean 197 of 313; F5 higher/lower 612/569.)

## 2. Base Laya vs S1 on AT6b/AT6c (F1 answer, P(brake)/P(throttle))
| spec | condition | base Laya | S1 |
|---|---|---:|---:|
| AT6b | p0 (RPM, preserve) | 0.054 | 9.24 |
| AT6b | p1 (speed, violate) | 0.216 | 6.97 |
| AT6c | p0 (RPM, preserve) | 0.058 | 9.82 |
| AT6c | p1 (speed, violate) | 0.166 | 7.35 |

Router support L_F1 (protocol §3), throttle / brake: base 1.49 / 0.51 (AT6b), 1.52 / 0.48 (AT6c); S1 0.52 / 1.48, 0.51 / 1.49.

## 3. What the oracle says (v9 OR-BEST states; best child per state, ties split)
| seeds | AT6b throttle | AT6c throttle | pooled throttle |
|---|---:|---:|---:|
| 1–5 | 79.4% (n=107) | 65.3% (n=72) | 73.7% |
| 6–10 | 86.2% (n=65) | 58.2% (n=55) | 73.3% |

## 4. Offline consequence (replay on seeds 6–10, 100 router RNGs; rank / mean improvement / capture)
| router | AT6b | AT6c | macro |
|---|---|---|---|
| oracle-best | 1 / 201.0 / 1 | 1 / 145.5 / 1 | — / 173.3 / 1 |
| uniform | 8.428 / 27.8 / 0.143 | 8.335 / 21.0 / 0.140 | 8.381 / 24.4 / 0.142 |
| C (S1 table; frozen R2 arm P) | 7.128 / 11.0 / 0.114 | 6.955 / 12.0 / 0.142 | 7.041 / 11.5 / 0.128 |
| C-BASE (base-Laya table) | 8.293 / 55.3 / 0.235 | 7.767 / 32.2 / 0.190 | 8.030 / 43.8 / 0.213 |
| C-flat (no table information) | 7.775 / 24.5 / 0.151 | 7.744 / 18.0 / 0.147 | 7.760 / 21.3 / 0.149 |

Mean improvement = mean over states of max(0, ρ_parent − ρ_chosen) (ρ units); capture = that improvement divided by the
best available improvement, states with none excluded (deviation [21]). With the S1 table, C has the best mean rank of
the pure routers but captures less improvement than uniform choice; with the base table the same router ranks worse but
captures about 1.7× as much.

## Methods lesson (for the paper)
1. Check the label distribution of every fine-tuning family before training; a 161:4 answer skew is enough for a
   small per-family fine-tune to override the base model's prior on a new system.
2. Do not select routers on mean rank alone: it rewards low-impact "safe" choices. Report an improvement-based metric
   (mean improvement, capture) next to it.
3. These are offline replay results on recorded oracle states (seeds 6–10, 120 states, AT6c seeds 7/9/10 with 1–2
   states each). Online confirmation would need TTFF on new seeds (the exploratory C-BASE arm in R2 is the planned look).
