# F-08 `compute_overrun`: MPC 계산 시간 초과 (onset-risk 브랜치)

일부러 넣는 고장. MPC 풀이가 제어 주기(50 ms)보다 오래 걸린 것처럼 만든다. 두 가지가 바뀐다.

1. **차가 받는 조향**: 늦게 나온 답, 그리고 그 답이 나오기 전까지 유지되는 이전 명령.
2. **보고되는 계산 시간**: `primary_elapsed_ms` (`MPCOutput.elapsed_ms`) = `overrun_ms`. Supervisor 의
   `deadline_miss` 검사가 이 값을 본다.

## 왜 모델로 만드나

CARLA 는 동기 모드로 돈다. 서버는 클라이언트가 tick 할 때까지 기다리므로, 실제로 `sleep` 을 넣어도 차 입장에서는
시간이 흐르지 않는다. 그래서 실시간 계산 기계에서 생겼을 지연을 **틱 단위로 흉내 낸다**.
구현: `av_stack/integration/fault_injection.py` `MPCFaultInjector._overrun`. mock 은 `engine/fixtures/synthetic_sim.py`
에 같은 규칙이 들어 있다.

## 지연 모델 (정확한 규칙)

* `dt` = 제어 주기 = 0.05 s, deadline = `dt × 1000` = 50 ms (`supervised_lateral.py` 의 `deadline_ms`,
  scenario_space 의 `supervisor.period_s`).
* `n = overrun_periods(overrun_ms, dt) = max(1, ceil(overrun_ms / (dt·1000)))`: 풀이 한 번에 걸리는 주기 수.
  10/49/50 ms → 1, 51/100 ms → 2, 101/150 ms → 3. 경계값은 1e-9 단위로 반올림한 뒤 올림하므로 정확히 50 ms 는 1.
* 고장이 켜진 틱마다 `elapsed_override_ms = overrun_ms`. 보고값은
  `elapsed_ms = max(실측 시간, overrun_ms)` (`supervised_lateral.py step()`).
* **n = 1 (overrun_ms ≤ 50 ms, 주기보다 짧음)**: 명령은 그대로. 보고되는 계산 시간만 바뀐다.
  `solve_time_s = overrun_ms / 1000`. deadline 검사는 `elapsed_ms > deadline_ms` (strict) 라서 걸리지 않는다.
  차에 미치는 영향이 없는 조용한 구간이다.
* **n ≥ 2 (overrun_ms > 50 ms)**: 고장 시작 후 k 번째 틱 (k = 0, 1, ...) 에서
  * `k % n == n − 1` 이면 `history[−n]`, 즉 n − 1 틱 전에 계산된 MPC 답을 보낸다. 그 답의 원래 stamp 와
    현재 seq 를 붙인다. 이 출력을 기억해 둔다 (`delivered`).
  * 그 밖의 틱에서는 마지막으로 보낸 출력을 그대로 반복한다 (같은 seq, 같은 stamp). 첫 전달 전에는 고장 직전의
    정상 출력을 반복한다.
  * 결과: n 틱 동안의 zero-order hold 에 n − 1 틱 지연이 더해진다. 실시간 기계에서 풀이 하나에 n 주기가 걸리고,
    그동안 액추에이터가 마지막 명령을 유지하는 상황과 같다.
* **seq/stamp**: 실시간 기계에서는 새 답이 나오지 않으면 새 메시지도 없다. 그래서 반복되는 틱은 seq 와 stamp 가
  같다. 늦게 도착한 답은 계산을 시작한 시점의 stamp 를 갖고 seq 는 하나 늘어난다. 이 값들은 stale 검사가 볼 수 있지만,
  `MPCSupervisor.inspect` 는 `deadline_miss` 를 stale_output/stale_sequence 보다 **먼저** 검사한다.
  따라서 tight·legacy 모두 n ≥ 2 이면 고장 첫 틱에 `deadline_miss` 로 전환된다. hold·지연이 실제로 차에 닿는 것은
  `mpc_unprotected` 런뿐이다.
* 고장이 꺼지면 `overrun_tick`/`delivered` 가 초기화되고 MPC 의 최신 출력이 바로 다시 나간다.

## scenario_space (F-08)

* `group: risk`, `layer: mpc_timing`, `injector_mode: compute_overrun`, `implemented: true`, `orchestrator.yaml fault_pool` 에 추가했다.
* `overrun_ms: range [30, 150] ms`. 이 범위가 deadline 50 ms 를 가운데 둔다. 30–50 은 조용하고(전환 없음), 50 초과는
  `deadline_miss` 다. 균일 표본이면 약 17 % 가 조용한 쪽이다. 상한 150 ms 는 n = 3, 즉 hold 3틱이다.
  주입기 자체는 최대 750 ms 까지 받는다.
* `duration_s: [0.2, 2.0] s`.
* onset 은 다른 위험 고장과 같다. `handover_axes` 가 없으므로 전역 8개 이벤트 (기존 4종 + `peak_lateral`,
  `vehicle_hazard`, `junction_entry`, `lead_close`) 와 offset ±1 s 를 쓴다.
* CLI: `--mpc-fault compute_overrun --fault-magnitude <overrun_ms> --fault-duration <duration_s>`
  (`engine/fault_args.py`, `engine/scenarios.py fault_cli_local`).
* GP: `overrun_ms`, `duration_s` 는 다른 파라미터처럼 u 열로 정규화된다 (`param_names`). F-08 one-hot 이 하나 는다.
* DF-03 (`df03_fault_delay_over_deadline_ms`) = `overrun_ms − configured_time_limit_ms (50)`.
  `delay_ticks × 50` 이 없으면 `overrun_ms` 를 쓴다 (`run.py`). DF-07..09 는 이 모드에서 정의하지 않는다 (None).

## 판단 입력 (code facts)

`engine/code_facts.py`. short 판은 `solve time X ms (n = ceil(X / 50) = N ticks per solve)` 줄과
`_overrun` 규칙 요약을 보여준다. digest 판은 `apply` 의 compute_overrun 분기, `_overrun` 규칙 요약, `overrun_periods`,
`step()` 의 `elapsed_ms = max(...)` 줄을 보여준다. 05b judges.yaml (laya compact) 은 `apply` 의
`self._overrun(output)` 줄, `_overrun` 함수, `elapsed_ms = max` 줄을 보여준다.
런 결과는 들어가지 않는다 (독립성 규칙).

## 09 monitor: 계획 외 전환·계산 초과

* **`switch_before_fault_onset`**: 전환했고 `t_sw < 계획 onset − dt/2` 이면
  `invalid_reason = "switch_before_fault_onset:<trigger_source>"`, `sim_status = invalid` 다. 고장과 무관한 전환
  (예: PC 가 바빠서 생긴 실제 deadline miss) 은 고장의 결과로 채점하지 않는다. route_ended 등 다른 무효 사유보다 먼저 검사한다.
* **`record["deadline_miss"]`** = `{deadline_ms, planned_ticks, incidental_ticks, first_incidental_t, switch_origin}`.
  * **planned**: compute_overrun 이 deadline 을 넘는 시간을 보고한 틱이다 (`agent_controls.overrun_injected_ms`). 이 필드가
    없는 예전 로그는 fault mode compute_overrun + fault_injected + magnitude > deadline 으로 판단한다.
  * **incidental**: 그 밖의 MPC 틱에서 `primary_elapsed_ms > deadline` 인 경우다 (실제 벽시계 시간). 전환 뒤
    av_stack 은 마지막 elapsed 를 반복하므로, MPC 틱과 전환 틱만 센다.
  * `switch_origin`: `deadline_miss` 전환이 planned 인지 incidental 인지. 다른 사유의 전환이면 None.
* **캠페인 집계**: `engine.monitor.incidental_summary` → `loop_stats.json["incidental_timing"]`
  (`switch_before_fault_onset`, `incidental_deadline_miss_switch`, `runs_with_incidental_deadline_miss_ticks` 각각
  count + run id, 그리고 `planned_deadline_miss_switch`). `report.md` 에 한 줄로 나온다.

## 검증 범위

* 시험: av_stack `tests/test_supervisor.py` (주기 수, 120 ms 의 정확한 출력 순서, 주기 이하 = 시간만 변경,
  45/50 ms 전환 없음 · 51/120 ms 는 onset 에 deadline_miss). `tests/test_compute_overrun.py` (mock 문턱 위/아래,
  unprotected hold, pre-onset 무효, incidental 분리·집계, scenario 검증·CLI, code facts).
* **CARLA 실주행으로는 확인하지 않았다.** `pdm_agent` 레코드의 새 필드 (`primary_elapsed_measured_ms`,
  `overrun_injected_ms`) 는 `lateral.record()` 를 거쳐 자동으로 들어가야 하지만 실제 런으로 보지 않았다.
* quiet seed (05c failure_types) 에는 넣지 않았다. 주기 이하 overrun 은 차에 아무 영향이 없고 전환도 일어나지 않아서
  "늦은 전환 → 나빠진 상태" 를 만들지 못하기 때문이다.
