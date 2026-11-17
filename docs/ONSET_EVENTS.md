# 고장 시작 시점 (onset_event)

고장은 `onset_event` 시각 + `onset_offset_s` 에 시작한다 (`engine/scenarios.py onset_time`). 시각은 같은 경로·속도·마찰의
**고장 없는 baseline** 로그에서 찾는다 (`detect_route_events`, 설정 `pipeline/08_carla_paired_run/paired_runs.yaml
event_detection`). baseline 에 없는 이벤트는 None → G-01 reject.

## 기존 4종 (뜻 그대로, 이전 결과·GP·J 회귀와 호환)

| 이벤트 | 정의 |
|---|---|
| `straight` | 첫 직선 구간(\|κ\| < 1/300, 3 s 이상)의 가운데 |
| `curve_entry` / `curve_apex` / `curve_exit` | **첫 번째** 커브(\|κ\| > 1/60, 1 s 이상)의 시작 / \|κ\| 최대 / 끝 (`event_index=0`) |

κ = yaw_rate / max(vx, 1), 0.5 s 이동평균, 움직이는 틱만, t_min 5 s·출발 구간 제외. 이 계산은 바꾸지 않았다
(합성 baseline 24개에서 이전 코드와 값이 같은 것 확인). 새로 `windows[이벤트] = [시작, 끝]` 만 추가된다.

## onset-risk 추가 4종 (`detect_risk_events`, PROVISIONAL 임계값 `event_detection.risk_events`)

공통: t ≥ t0(기존과 같은 t_min·출발 제외), vx ≥ 2 m/s, t ≤ 경로 끝 − `tail_s`(6 s = V-03 5 s + offset 최대 1 s).

| 이벤트 | 정의 | 창(window) |
|---|---|---|
| `peak_lateral` | 횡가속 수요 \|vx·yaw_rate\| (= v²\|κ\|, steps.jsonl) 의 0.5 s 중심 이동평균 최대 시점. 최대값이 평평하면 그 가운데. 최대값 < 0.5 m/s² 이면 없음. 가장 급한 커브와 차선 변경·회피를 같이 잡는다 | 최대값의 50% 이상인 연속 구간 |
| `vehicle_hazard` | PDM-Lite `vehicle_hazard`(agent_controls.jsonl) 가 0.5 s 이상 켜진 첫 구간의 시작 (0.1 s 이하 끊김은 이어 붙임, `hazard_pick: longest` 면 가장 긴 구간) | 켜져 있는 구간 |
| `junction_entry` | `junction` false→true 첫 전환 (0.25 s 이상 머묾). 교차로 안에서 출발하면 그 교차로는 제외 | 교차로를 나갈 때까지 |
| `lead_close` | 시간 차간 lead_distance_m / vx < 1.5 s 인 상태가 0.3 s 이상인 첫 구간에서 차간 시간이 가장 짧은 시점 (`lead_ttc_s` 임계값을 주면 TTC 기준도 같이) | 가까운 구간 |

`kappa_at` / `speed_at` 도 채워서 기존 공칭 횡가속(G-03, `route_geometry`) 계산이 그대로 동작한다.

### 앞차 거리 기록 (`av_stack/integration/monitor_logs.py LeadTracker`)

`monitor_probe.jsonl` 에 매 틱 `lead_distance_m`, `lead_rel_speed_mps`, `lead_ttc_s`, `lead_actor_id` (없으면 null).
앞차 = 다른 차량 중 중심이 **의도 경로(intended route)** 위 ego 앞 50 m 안에 투영되고, 경로 중심선에서 차선 폭/2 + 0.25 m
이내, 높이 차 4 m 이내(고가 제외)인 가장 가까운 차. 거리 = 경로 길이 차 − 양쪽 반 길이 (범퍼 간, ≥ 0).
상대 속도 = v_lead − v_ego (경로 방향 성분, 음수 = 가까워짐), TTC = 거리 / 접근 속도 (접근 > 0.1 m/s 일 때만).
CARLA API: `world.get_actors().filter('vehicle.*')` (10틱마다 갱신), `get_location`, `get_velocity`, `bounding_box`.
예외가 나면 null 을 쓰고 주행은 계속한다. 이 필드가 없는 예전 로그에서는 `lead_close` 가 항상 None.

## 창 안에 들어가는지 검사 (`fault_timing.onset_window`)

`scenario_space_av_stack.yaml`: `{policy: reject, pre_s: 0.5, apply_to: [peak_lateral, vehicle_hazard, junction_entry, lead_close]}`.
onset(= 이벤트 시각 + offset) 이 [창 시작 − 0.5 s, 창 끝] 밖이면 `G-05_onset_outside_window` 로 버린다 (04 gate,
baseline 이 막 생긴 경우 08 직전에도 검사). `clamp` 는 onset 을 가장 가까운 끝으로 옮긴다 (후보의 offset 값은 그대로,
런의 `onset_s` 에 실제 시각). 기존 4종은 `apply_to` 에 없어서 예전처럼 동작한다. 창 정보가 없는 이벤트(예전 캐시)는 검사하지 않는다.

## 연결된 곳

* 검증·GP: `fault_timing.onset_event.values` 에 8종. GP one-hot 열이 4개 늘어 `feature_schema_version` 1.1 → 1.2.
  `--gp-history` 는 현재 space 로 다시 인코딩하므로 예전 런은 새 열이 0.
* F-01/F-02 `handover_axes.onset_event` 에 `peak_lateral` 추가. 위험 고장(F-03~07)은 전역 8종을 돌아가며 쓴다 (`straight` 는 대조군으로 유지).
* `truth_points`(mock GP 정확도 시험 세트)는 기존 4종만 써서 고정 그대로.
* `route_geometry` (Nemotron A): 새 이벤트 행과 `onset_windows_by_kmh`. 프롬프트에 이벤트 뜻 추가.
* mock: `engine/fixtures/synthetic_sim.py` 가 합성 앞차·`vehicle_hazard`·`junction` 필드를 쓴다 (SYNTHETIC, 동역학에는 영향 없음).
* `route_onset_exclusions` 에는 새 이벤트 항목이 없다 (아직 측정 안 함).
* F-08 `compute_overrun` (docs/COMPUTE_OVERRUN.md) 도 전역 8종 onset 을 쓴다. 09 monitor 는 계획 onset − dt/2 보다 먼저 전환한 런을
  `switch_before_fault_onset:<trigger>` 로 무효 처리한다.
