# laya v9 — 완벽한 라우터(오라클) 상한 실험 프로토콜 (초안)

상태: 초안. 실행 전 커밋한 뒤에만 실행한다. 결과를 보고 이 문서를 고치지 않는다.

## 1. 질문

> 편집할 곳을 완벽하게 고르는 라우터가 있으면, 대리 모델(GP) 없이도 GP 단독(A)보다 반례를 더 잘 찾는가?

v6–v8에서 Laya 라우터는 원본·S1·혼합·횟수 보상·비율 보상 모두 균등(U)을 넘지 못했다. 그래서 "Laya가 약해서"인지 "편집 하나씩 고르는 구조 자체가 GP보다 약해서"인지를 아직 가르지 못했다. 이 실험은 Laya를 빼고 라우팅의 상한만 잰다.

- 상한이 GP보다 높으면: 라우팅 방향은 유효하다. U와 상한 사이의 간격이 Laya가 채워야 할 몫이다.
- 상한도 GP 이하이면: 이 편집기와 후보 메뉴로는 어떤 라우터도 GP를 못 이긴다. 라우터 개선 실험을 멈춘다.

이 오라클은 실제로 쓸 수 있는 방법이 아니다. 매 단계 미래 결과를 미리 보고 고르는 진단용 상한이다.

## 2. 고정하는 것 (v6–v8과 동일)

- 사양: AT6b, AT6c (개발 사양). seed 1–10.
- 시뮬레이터, 입력 설정, 평가기, 예산: v6와 동일. 예산 100회(초기 Sobol 12 + 편집 88), 첫 반례에서 종료, 못 찾으면 TTFF = 101.
- 초기 설계, 부모 선택 규칙, 한 평가당 편집 1개: v6 라우터 팔과 동일.
- 후보 메뉴: v7 실험 2에서 쓴 부모당 미리 정한 후보 16개와 같은 생성 규칙(δ 포함).
- 사용 금지: AT6a, AT6abc, 최종 확인용 모델.
- 비교 기준선: A(GP 단독)와 U(균등) 기존 로그를 같은 seed로 재사용한다. 새로 돌리지 않는다.

## 3. 오라클 정의

매 편집 단계에서:

1. v6 규칙으로 부모를 고른다.
2. 후보 16개를 모두 시뮬레이션한다. 이 시뮬레이션은 예산에 세지 않는다(오라클 비용, 따로 기록).
3. 아래 규칙으로 하나를 고른다. 고른 후보의 결과가 그 단계의 예산 1회로 기록된다.

판정 기준은 원자 조건이 아니라 사양 전체의 ρ다. 동점은 seed로 고정한 난수로 깬다.

## 4. 팔과 단계

1단계 (항상 실행)

| 팔 | 고르는 규칙 |
|---|---|
| OR-BEST | 16개 중 전체 ρ가 가장 낮은 후보 |

2단계 (1단계에서 "상한 > GP"로 판정된 경우에만 실행)

| 팔 | 고르는 규칙 | 재는 것 |
|---|---|---|
| OR-PEDAL | 최저 ρ 후보가 속한 페달만 오라클로 고르고, 그 페달의 후보 중에서는 균등 | "어느 페달"만 완벽히 알면 충분한가 |
| OR-WITHIN | 페달은 균등(0.5/0.5)으로 고르고, 그 페달 후보 중 최저 ρ | "페달 안에서 어떻게 바꿀지"만 완벽히 알면 충분한가 |

## 5. 지표

- 반례 성공 수 /20 (사양별 /10), 초기 12회 이후 성공/기회
- TTFF 평균·중앙값 (101 포함, 성공만 따로)
- 같은 seed 비교: A 대비, U 대비 빠름/느림/동률과 부호 검정 p (동률 제외)
- 오라클 비용: 예산 밖 시뮬레이션 수, MATLAB 시간
- 진단: 선택된 페달 비율, 최선 후보가 throttle이었던 비율, 단계별 ρ 감소량
- 사례 추적: 성공 1개, 실패 1개

## 6. 판정 규칙 (미리 고정)

1단계: OR-BEST 대 A

| 판정 | 조건 | 다음 행동 |
|---|---|---|
| 상한 > GP | 같은 seed 부호 검정 p < 0.05 (BEST가 빠름) 그리고 성공 수 BEST ≥ A + 3 (≥ 17/20) | 2단계 실행 |
| 상한 ≤ GP | 성공 수 BEST ≤ A (≤ 14/20) | 라우터 개선 실험 중단. "이 편집기·메뉴에서는 완벽한 라우팅도 GP를 못 이긴다"로 보고 결론 없음 |
| 그 밖 | | 결과만 보고. 개발 사양에서 라우터 변형을 더 시험하지 않음 |

2단계 해석 (실행한 경우)

| 결과 | 해석 |
|---|---|
| OR-PEDAL ≈ OR-BEST | 페달 선택만 맞히면 충분 → Laya의 F1(신호) 개선이 우선 |
| OR-WITHIN ≈ OR-BEST, OR-PEDAL ≈ U | 페달 안에서 구간·통계량·방향을 맞히는 게 핵심 → F2–F5 개선이 우선 |
| 둘 다 BEST보다 크게 낮음 | 둘을 함께 맞혀야 함 → 질문을 조건별이 아니라 편집 단위(전체 ρ 기준)로 바꿔야 함 |

"≈"는 성공 수 차이 2 이하이면서 같은 seed 부호 검정 p ≥ 0.2인 경우로 정한다.

## 7. 비용 상한

- 1단계 최악의 경우: 20캠페인 × 88단계 × 16 = 28,160회. 시뮬레이션 1회 ≈ 1초면 직렬 약 7.8시간, 4레인 약 2시간.
- 오라클이 반례를 일찍 찾으면 캠페인이 바로 끝나므로 실제로는 훨씬 적을 것으로 본다.
- 캠페인당 오라클 시뮬레이션이 1,500회를 넘으면 그 캠페인을 멈추고 "상한 초과"로 기록한다(판정에서는 실패로 센다).
- 2단계는 1단계 결과가 나온 뒤 비용을 다시 추정해 보고한 다음 실행한다.

## 8. 주의

- 사양당 seed 10개, 이미 결과를 본 개발 사양이므로 탐색적 결과다. 1단계 판정이 "상한 > GP"여도, 논문 주장에 쓰려면 보지 않은 사양에서 다시 확인해야 한다.
- 오라클은 16개 메뉴 안에서만 최선이다. "이보다 좋은 편집은 없다"는 뜻은 아니다.
- 이 실험으로 v6–v8 결과를 다시 해석하지 않는다. 각 문서는 그대로 둔다.

---

## Implementation Notes (added pre-run for Stage 1 execution)

The section above reproduces the authoritative protocol text verbatim; the operational specifications below fix all engineering details before any MATLAB run.

1. **Stage 1 scope only:** Run only Stage 1 (`OR-BEST`: `AT6b`, `AT6c`, seeds `1–10` = 20 campaigns). Stage 2 (`OR-PEDAL`, `OR-WITHIN`) is **not** run here; if Stage 1 yields `"upper bound > GP"`, only a re-estimated Stage-2 cost is reported.
2. **PC MATLAB concurrency (3 lanes):** Use **3 parallel MATLAB lanes** on the PC (not 4) because of RAM constraints (~2.3 GB per MATLAB instance alongside existing host processes; identical to v6/v7/v8).
   - Lane 1: `AT6b` seeds `1–7`
   - Lane 2: `AT6b` seeds `8–10` + `AT6c` seeds `1–4`
   - Lane 3: `AT6c` seeds `5–10`
3. **1,500 per-campaign oracle cap:** Kept implemented in code (`ORACLE_CAP = 1500`; stops and records `"cap_exceeded"` counted as failure if exceeded), though it cannot bind in Stage 1 because at most `88` post-init edit steps × `16` candidates = `1,408 < 1,500`.
4. **Exact v6 parent rule and v7 EXP2 16-candidate generator:**
   - Init: 12 Sobol points (`methods_v2.init_design(d, seed)`, seed `9100 + seed`) evaluated through `Evaluator` (consuming budget `1..12`, 0 oracle sims).
   - Round & parent selection: rounds `rnd = 1, 2, ...` of `12` slots (`slot = 0..11`). At the start of each round, `order = np.argsort(ytr)[:4]` over valid points so far, and `perm = _rng(9630, seed, rnd).permutation(len(Xb))`. At `(rnd, slot)`, parent index is `bi = int(perm[slot % len(Xb)])` (`parent_eval_idx = base_ids[bi]`, `base = Xb[bi]`), identical to v6 `build_round`.
   - 16-candidate menu at `(rnd, slot)`: exact `exp2_candidates.candidates(spec)` = `2 signals {throttle, brake} × 4 cells {(scale=2, loc=1, mean), (scale=4, loc=1, mean), (scale=4, loc=2, mean), (scale=1, loc=1, slope)} × 2 directions {+1, -1}` (`16` ordered candidates).
   - Edit magnitude `δ`: `float(_rng(9620, seed, rnd, slot, 0).uniform(0.1, 0.3))`, shared by all 16 candidates of that step. Applied with `apply_edit(spec, base, c, delta)` and checked with `check_edit(spec, base, u1, c)`.
5. **Saturated, duplicate, invalid candidates and short slots (same as EXP2):**
   - *Uneditable / saturated:* if `not chk["effective"]` (e.g., saturated at `[0, 1]` bound), marked `"uneditable"`, not simulated, no replacement.
   - *Duplicate:* if `key = np.round(np.clip(u1, 0, 1), 12).tobytes()` matches an earlier candidate in the 16-set **or** an input already in `ev.cache`, marked `"duplicate"` (or `"duplicate_cached"`), not simulated in MATLAB, no replacement.
   - *Invalid simulation:* if MATLAB/trace evaluation returns `status == "invalid"` (`robustness is None`), the candidate still counts as `1` oracle simulation, is marked `"invalid"`, and cannot be selected by `OR-BEST`.
   - *Short slots:* if `< 16` valid distinct candidates remain (including `0`), there is no refill; if `0` valid simulated candidates exist at a step, `FallbackStream(d, seed)` (`9640 + seed`) provides a Sobol fallback input simulated once through `Evaluator` (1 budget unit, 0 oracle sims).
6. **Budget accounting & seeded tie-break:**
   - Each valid distinct candidate in the step's menu is simulated once via `sut`, incrementing `oracle_sims`. The winning candidate `c*` is then passed to `Evaluator` via an already-computed result stub (no duplicate MATLAB call), consuming `1` budget evaluation (`ev.n`) and triggering `Falsified` (`rho < 0`) or `BudgetExhausted` (`ev.n == 100`).
   - Ties at the minimum `robustness` among valid simulated candidates are broken uniformly using `_rng(9810, seed, rnd, slot)` (a deterministic RNG seeded by `(9810, seed, rnd, slot)`).
