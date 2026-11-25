# laya v10 — 초기 Sobol 12회 제거 시 원본 Laya 출발점 선택 실험 프로토콜 (t506u)

상태: 실행 전 고정 프로토콜 (2026-11-25 PST). 아래 원문은 사용자 메시지 `t506u`를 수정 없이 그대로 수록한 것이며, 실행을 위한 사전 등록 구현 세부는 하단의 **Implementation Notes**에 분리 기록한다.

---

## Original User Protocol (`t506u`, verbatim)

v10 개발 실험을 진행해 주세요. 목표는 “초기 Sobol 12회를 제거했을 때, 추가 파인튜닝 전의 원본 Laya가 시스템 코드와 사양만 보고 좋은 첫 입력을 고를 수 있는가? 여러 관점으로 병렬 질문하면 단일 질문보다 나아지는가?”입니다. v9 2단계와 기존 결과는 보존하고 별도 경로에 기록해 주세요.

1. 시작 메뉴를 먼저 고정해 주세요. 실제 시뮬레이터가 받을 수 있는 완전한 입력 궤적 16개를 구성하세요. 각 후보는 스로틀·브레이크의 전체 제어점 값을 포함해야 합니다. 페달 강도, 초반·후반 가속, 제동 시점 등이 다양하도록 만드는 일반 규칙을 사전등록하세요. 이미 알려진 반례나 LLM-Falsifier가 출력한 숫자를 메뉴에 옮기지 마세요. 정답을 본 뒤 후보를 교체하지 마세요. 입력 보간 후 동일한 궤적이 되는 중복도 점검하세요.

2. 같은 메뉴에 다음 네 가지 선택 방식을 적용해 주세요. 모든 Laya 조건은 동일한 원본 체크포인트를 사용합니다. 여러 관점은 모델 복제 대신 독립 질문으로 병렬 추론해도 됩니다.

| 조건 | 선택 방식 | 확인할 질문 |
|---|---|---|
| UNIFORM | 같은 메뉴에서 중복 없이 균등 선택 | 메뉴 그 자체만으로 어느 정도 가능한가? |
| LAYA-JOINT | 사양 전체를 보여주고 “이 사양을 위반할 가능성이 가장 높은 입력은?”을 한 번 질문 | 원본 Laya의 첫 선택이 균등보다 유용한가? |
| LAYA-MULTI | 같은 메뉴를 두고 ‘유지해야 할 조건’, ‘깨야 할 조건’, ‘둘을 함께 달성’ 관점으로 독립 질문 | 관점을 나누면 단일 질문보다 더 좋은 입력을 앞에 놓는가? |
| ORACLE-START | 전 후보 실행 후 실제 전체 \(ρ\)가 가장 낮은 입력을 고름 | 이 메뉴에서 가능한 최선의 첫 선택은 무엇이었나? |

다중 관점의 순위 결합 규칙과 동점 처리는 결과 확인 전에 고정하세요. 첫 버전은 별도 학습 없이 관점별 후보 순위의 평균처럼 재현 가능한 규칙 하나만 사용하세요. 각 관점이 같은 후보를 골라도 그대로 기록하세요. 서로 다른 답을 냈는지와 더 좋은 답을 냈는지는 별도로 평가합니다.

3. 후보가 잘리는지부터 확인해 주세요. Laya 입력에는 코드·사양뿐 아니라 숫자 궤적 16개가 들어가므로, 보기 일부가 잘리면 실험 해석이 불가능해요. 실제 토큰화 결과에서 질문과 모든 후보가 구별되는지 확인하세요. 한 번에 들어가지 않으면 시뮬레이션 결과를 보기 전에 후보 표현을 축약하거나 공통된 분할 채점 방식을 고정하세요. 단일·다중 관점에는 같은 후보 표현과 보기 순서를 사용하세요. Laya 입력에는 후보의 실행 결과나 \(ρ\)를 넣지 마세요.

4. 먼저 ‘출발점 선택’만 평가해 주세요. AT6b·AT6c에서 어떤 MATLAB 결과도 읽기 전에 각 방법의 후보별 점수와 전체 순위를 저장하세요. 그다음 고유 후보를 실행하고 다음을 보고하세요.

- 메뉴 품질: 16개 안에 즉시 반례가 있는가? 몇 개인가? 가장 낮은 \(ρ\)는 얼마인가?
- 첫 선택 품질: 각 방법이 1위로 고른 입력의 \(ρ\), 실제 16개 중 순위, 첫 시도 반례 여부.
- 초기 예산 성능: 상위 1·3·5개를 순서대로 시도했을 때 첫 반례 발견 여부와 첫 반례 순번. 균등 기준은 가능하면 무작위 순위의 정확한 기대값으로 계산하세요. 여러 후보를 병렬 실행해도 실제 시뮬레이션 횟수는 각각 계산하세요.
- 병렬 질문의 기여: 실제 반례 또는 최저 \(ρ\) 후보가 LAYA-JOINT보다 LAYA-MULTI에서 몇 등 올라가거나 내려갔는지 보여주세요. 반례가 없는 메뉴에서는 최저 \(ρ\) 후보의 순위를 보고하되, 이를 반례 발견으로 계산하지 마세요.

5. 반복의 단위를 정확히 해 주세요. 동일한 결정적 시뮬레이터에서 고정 메뉴와 동일한 순위를 시드 이름만 바꿔 여러 번 세지 마세요. 변동성을 보고 싶으면 메뉴 생성 규칙은 고정하고 후보 수치가 달라지는 독립 메뉴를 미리 생성한 뒤, 메뉴별로 모든 방법을 짝지어 비교하세요. 동일 입력 궤적이면 시뮬레이션을 재사용할 수 있는지도 확인하세요. AT6b·AT6c는 개발 사양으로 표시하고 AT6a·AT6abc는 보존하세요.

6. 결과를 본 뒤에만 후속 탐색을 결정해 주세요. 메뉴에 반례가 있는데 Laya가 계속 뒤에 놓으면 병목은 첫 입력 선택이에요. 메뉴 자체에 반례가 없으면 첫 시도 성공은 어떤 선택기로도 불가능하므로, 다음 질문은 ‘어느 출발점에서 후속 편집이 빨라지는가’예요. 반면 다중 관점이 동일 메뉴에서 좋은 후보를 일관되게 앞에 놓으면, 다음 실험에서 그 시작점을 고정하고 이후의 편집 방식은 동일하게 유지한 채 12회 초기화와 비교하세요.

보고 시 주의: 오라클이 16개를 모두 돌려 하나를 고르면 실제 비용은 16회예요. ‘미리 알았다면 1회 만에 골랐을 후보’와 실제 비용을 분리하세요. 또한 매 단계 최저 \(ρ\)를 고르는 오라클은 그 단계의 최선을 보여줄 뿐, 여러 단계를 거쳐 첫 반례에 이르는 전역 최단 경로를 보장하지 않습니다. 따라서 v9의 27회나 v10의 오라클 결과를 모든 가능한 라우터의 절대 한계로 표현하지 마세요.

---

## Implementation Notes (Pre-Registered Operational Specification)

All rules below are fixed and committed **before** any Laya scoring or MATLAB simulation.

### 1. Scope, Preserved Artifacts, and Paths
- **Dev specs only:** `AT6b` and `AT6c` (marked explicitly as dev specs). `AT6a`, `AT6abc`, and all reserved confirmation models are strictly refused in code and never opened or run.
- **Preserved artifacts:** `v5`–`v9` code, protocols, and results (including `v9` Stage 2) are left completely untouched.
- **v10 output paths:**
  - Protocol & results docs: `research/laya_v10_protocol.md`, `research/laya_v10_results.md`
  - Code: `experiments/laya_v10/`
  - Box results: `results/laya_v10/`
  - PC results: `C:\Users\omen\sil_bench\surrogate_falsif\results\laya_v10\`

### 2. Pre-Registered Start Menu Rule & Independent Replicates (`K = 5` Menus per Spec)
- **Simulator input format (`AT` Instance 1, `experiments/sf/arch.py`):**
  - `throttle`: 7 PCHIP control points at `t = linspace(0, 50, 7)` s, integer values in `[0, 100]` (mapped to unit `[0, 1]` via `v / 100.0`).
  - `brake`: 3 PCHIP control points at `t = [0, 25, 50]` s, integer values in `[0, 325]` (mapped to unit `[0, 1]` via `b / 325.0`).
  - Interpolated via `scipy.interpolate.PchipInterpolator` on the `1002`-point `0.05` s grid (`arch.input_table`).
- **General `4 x 4` stratified profile rule (16 candidates per menu):**
  - **4 Throttle Temporal Profiles** (over knots `t[0..6]`):
    1. `T_early`: `t[0:3] ~ UniformInt[65, 100]`, `t[3:7] ~ UniformInt[0, 55]` (early acceleration, tapering late).
    2. `T_late`: `t[0:3] ~ UniformInt[0, 45]`, `t[3:7] ~ UniformInt[65, 100]` (gentle start, late acceleration).
    3. `T_sustained`: `t[0:7] ~ UniformInt[55, 100]` (sustained high throttle).
    4. `T_gentle`: `t[0:7] ~ UniformInt[5, 55]` (low-to-moderate throttle).
  - **4 Brake Timing Profiles** (over knots `b[0..2]`):
    1. `B_none`: `b[0:3] ~ UniformInt[0, 35]` (minimal/no braking).
    2. `B_early`: `b[0] ~ UniformInt[160, 325]`, `b[1:3] ~ UniformInt[0, 85]` (early brake).
    3. `B_mid`: `b[1] ~ UniformInt[160, 325]`, `b[0], b[2] ~ UniformInt[0, 85]` (mid-run brake).
    4. `B_late`: `b[2] ~ UniformInt[160, 325]`, `b[0:2] ~ UniformInt[0, 85]` (late brake).
  - Each menu instantiates all `16` `(throttle_profile, brake_profile)` cells once and shuffles their `C00..C15` menu order with the menu's seeded `np.random.default_rng(seed)`.
  - No known counterexamples, Sobol points, or LLM-Falsifier numbers are used; no post-hoc swapping is permitted.
- **Replicate count justification (`K = 5` per spec, `10` menus total):**
  - Seeds: `AT6b` menus `m1..m5` use `seed = 10101..10105`; `AT6c` menus `m1..m5` use `seed = 10201..10205`.
  - Five independent numeric draws per dev spec (`10` paired menus total = `160` menu slots) balance statistical variability across independent draws against PC GPU (`9,600` pairwise forward passes, ~4–5 min) and MATLAB simulation (`<= 160` sims, ~3 min) runtime, with zero fake replication over a fixed menu.
- **Post-interpolation duplicate & trace-reuse checks:**
  - Every menu is verified post-interpolation (`arch.input_table(spec, u)`) to have `0` duplicate trajectories (`max |U_i - U_j| > 1e-6` for all `i != j`).
  - Across all `10` menus and `4` selection methods, unique trajectories `U` (keyed by `sha256` of `U`) are simulated **once** in MATLAB; if an identical `U` appears across menus/specs, its raw `(t, y)` trace is reused (`AT6b` and `AT6c` share the `Autotrans_shift` plant) and `robustness_from_trace(spec, t, y)` is evaluated without re-running Simulink. Both total menu slots (`160`) and actual MATLAB calls (`<= 160`) are reported.

### 3. Original Laya `L0` Checkpoint, Tokenization Fit, and Common Split-Scoring Scheme
- **Model:** Original un-fine-tuned base checkpoint `convaiinnovations/laya`, subfolder `multilingual` (`laya 0.4.17`, `mmBERT-base`, `max_len = 1024`, `head_max_len = 256`), run offline (`HF_HUB_OFFLINE=1`) on the PC GPU.
- **Why split-scoring is required (verified on `L0` tokenizer prior to any simulation):**
  - Even at maximum Simulink compression (`L5`), the `AT` state header + model graph is `738` tokens, and `16` compact candidates alone require `623` tokens (`1,361 > 1024` tokens). Furthermore, placing `16` full trajectories inside a single `choice` head (`head_max_len = 256`) triggers `build_head` option-budget capping (`tokens_per_option = 15`), truncating over half of every candidate's control points.
- **Pre-registered common split-scoring scheme (zero truncation, zero option-cap loss):**
  - **Shared state (`L4` encoding):** `SPEC` header (`SPEC: <stl>. Window [0,50]s. Violated if robustness<0. Outputs: speed, RPM. Inputs (pchip over [0,50]s): T=throttle [0,100] at 7 uniform pts; B=brake [0,325] at 3 uniform pts.`) + `encode.encode(..., level=4, rename="keep", number_sig=4)` (`807–808` tokens), which preserves the full Simulink block topology, gains, integrators, road load, vehicle inertia, brake sum, and full `ShiftLogic` Stateflow transitions while guaranteeing `state + head + 1 <= 970 < 1024` (`usage["truncated"] == False`, `state_tokens_dropped == 0`).
  - **Candidate representation:** `T v0 v1 v2 v3 v4 v5 v6; B b0 b1 b2` (worst-case 3-digit token length `45 < 48`, strictly under Laya's 48-token per-option cap; `options == 2`, `options_distinct == 2`, `tokens_per_option == None`).
  - **Order-symmetrized pairwise `choice` scoring:** For each menu and each question view $v$, every unordered candidate pair $\{i, j\}$ ($0 \le i < j < 16$, $120$ pairs) is scored in both slot orders `(A=C_i, B=C_j)` and `(A=C_j, B=C_i)` ($240$ ordered prompts per view per menu) using the identical candidate representation and option-slot layout. Pairwise win probability is $P_v(i \succ j) = \frac{1}{2}(P_v(A \mid A=C_i, B=C_j) + P_v(B \mid A=C_j, B=C_i))$, eliminating sequential slot bias (`option_layout='sequential'`). Candidate $i$'s view score is $s_v(i) = \frac{1}{15}\sum_{j \neq i} P_v(i \succ j) \in [0, 1]$.
  - **Leakage guarantee:** No simulation trace, robustness $\rho$, or oracle label ever enters any Laya input.

### 4. Exact Questions (`LAYA-JOINT` and `LAYA-MULTI`) and Rank Combination Rule
All 4 prompts use the identical `L4` `state` and `{"A": ..., "B": ...}` candidate formatting:
- **`LAYA-JOINT` (`joint`):**
  - `"For the SPEC above, which input trajectory is most likely to violate this spec?"`
- **`LAYA-MULTI` (3 independent questions on the same `L0` checkpoint):**
  1. `v1_preserve` (유지해야 할 조건): `"Condition G[0,30] (RPM < 3000) of the SPEC must hold for a violation. Which input is more likely to keep G[0,30] (RPM < 3000) holding?"`
  2. `v2_violate` (깨야 할 조건):
     - `AT6b`: `"Condition G[0,8] (speed < 50) of the SPEC must fail for a violation. Which input is more likely to break G[0,8] (speed < 50)?"`
     - `AT6c`: `"Condition G[0,20] (speed < 65) of the SPEC must fail for a violation. Which input is more likely to break G[0,20] (speed < 65)?"`
  3. `v3_both` (둘을 함께 달성):
     - `AT6b`: `"To violate the SPEC, G[0,30] (RPM < 3000) must hold while G[0,8] (speed < 50) fails. Which input is more likely to achieve both?"`
     - `AT6c`: `"To violate the SPEC, G[0,30] (RPM < 3000) must hold while G[0,20] (speed < 65) fails. Which input is more likely to achieve both?"`

- **Ranking & Tie-Breaking (pre-registered, no training):**
  - Within each individual view $v \in \{\text{joint}, \text{v1\_preserve}, \text{v2\_violate}, \text{v3\_both}\}$, higher $s_v(i)$ is better; average rank $r_v(i) \in [1, 16]$ (`scipy.stats.rankdata(-s_v, method="average")`) is used for rank aggregation, and total orderings break exact ties via pre-registered deterministic key `_tie_key(spec, menu_id, method)`.
  - **`LAYA-MULTI` combination rule:**
    1. Primary key: lowest **mean per-view rank** $\bar{r}_{\text{MULTI}}(i) = \frac{1}{3}(r_{\text{v1}}(i) + r_{\text{v2}}(i) + r_{\text{v3}}(i))$.
    2. First tie-breaker: highest mean per-view probability score $\bar{s}_{\text{MULTI}}(i) = \frac{1}{3}(s_{\text{v1}}(i) + s_{\text{v2}}(i) + s_{\text{v3}}(i))$.
    3. Second tie-breaker: highest $s_{\text{v3\_both}}(i)$.
    4. Third tie-breaker: deterministic `_tie_key(spec, menu_id, "MULTI")`.

### 5. Baselines, Exact `UNIFORM` Math, and Pre-MATLAB Save/Commit Gate
- **`UNIFORM`:** Exact closed-form expectations over uniform permutations without replacement of $N = 16$ candidates ($m$ immediate counterexamples with $\rho < 0$):
  - Rank-1 expected $\rho = \frac{1}{16}\sum_i \rho_i$; expected true rank $= 8.5$; first-try hit prob $= m / 16$.
  - Top-$k$ ($k \in \{1, 3, 5\}$) hit prob $= 1 - \binom{16-m}{k} / \binom{16}{k}$ for $m \ge 1$ (capped at $1$ if $k > 16 - m$; $0$ if $m = 0$).
  - Expected first-counterexample index (full permutation, $m \ge 1$) $= 17 / (m + 1)$; conditional expected index given hit within top-$k$ and expected sims spent within budget $k$ computed exactly from $P(T = t) = \binom{16-t}{m-1} / \binom{16}{m}$.
- **`ORACLE-START`:** Minimum valid $\rho_i$ in the menu (real cost = `16` sims; would-have-been 1-sim cost = `1` sim, reported separately).
- **Pre-MATLAB gate:** Generate menus, verify tokenization & zero truncation on PC `L0`, compute & save all per-candidate scores and full rankings for `AT6b` and `AT6c`, and **commit locally before executing any MATLAB simulation**.
