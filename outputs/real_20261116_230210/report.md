# 파이프라인 실행 보고서 (X-5 full_code_aware, 영상 해설 on)

- 데이터: **실측 (CARLA + Token Factory)**
- 출력 폴더: `C:\Users\omen\SIL_HACKATHON\outputs\real_20261116_230210`
- 런 72개 (유효 71, 전환 61), final_safe_recovery 25개, 실패 36개
- 경계 양쪽 관측: 예; |safety_margin| < 0.2 런 11개 (GP 타깃 < 0: 36개)
- 첫 실패까지 런 수: 2, 고유 실패 조건: 21
- GP 경계 부호 정확도: {'n': 61, 'accuracy': 0.7049180327868853, 'truth': 'leave-one-out on observed runs', 'truth_safe_fraction': 0.4098360655737705, 'majority_baseline': 0.5901639344262295, 'balanced_accuracy': 0.7011111111111111, 'predicted_safe_fraction': 0.4426229508196721, 'vs_final_safe': {'n': 61, 'accuracy': 0.7049180327868853, 'truth_safe_fraction': 0.4098360655737705, 'majority_baseline': 0.5901639344262295, 'balanced_accuracy': 0.7011111111111111, 'predicted_safe_fraction': 0.4426229508196721}}
- GP 부호 vs final_safe_recovery (#9): {'n': 61, 'accuracy': 0.7049180327868853, 'truth_safe_fraction': 0.4098360655737705, 'majority_baseline': 0.5901639344262295, 'balanced_accuracy': 0.7011111111111111, 'predicted_safe_fraction': 0.4426229508196721}
- 영상 해설: 22건, 검증 통과 17건 (환각률 0.2272727272727273)
- 05b 판정자: Laya ×25 + 질문별 회귀 (laya in-process model=multilingual); 요청 422회, 입력 14076180 tok, $0.0; 코드 일치 0.5014177693761814, 저신뢰 0.678193769648471, 확신 오답 0.24102079395085066; GP B열 17개
- recovery_outcome 분포: {'safe_recovery': 35, 'no_switch': 10, 'unsettled': 9, 'recovered_after_departure': 10, 'unrecovered': 3, 'truncated_window_failure': 4, 'simulation_invalid': 1}
- trigger_source 분포: {'steer_rate_exceeded': 26, 'tracking_divergence': 23, 'None': 11, 'deadline_miss': 9, 'solver_failure': 2, 'stale_sequence': 1}
- SR 검사 (engine/sr_checks.py, 참고) sr_outcome 분포: {'pass': 41, 'F1_no_or_late_switch': 21, 'F3_not_recovered': 9, 'invalid': 1}; 화면: `screen/campaign.html`
- 고장과 무관한 전환/계산 초과 (onset-risk): 고장 시작 전 전환 0개 (-, 무효 처리), 계획 외 deadline_miss 전환 0개 (-), 계획 외 deadline 초과 틱이 있던 런 0개 (-), compute_overrun 으로 계획된 deadline_miss 전환 9개

## 경계 지표 (integration3)
- GP 타깃 safety_margin: |값| < 0.2 14개, < 0.5 43개, < 0 (불안전) 36개 (타깃이 있는 런 71개); 제한 기준 (binding): {'lane': 27, 'lat_jerk': 22, 'settle': 9, 'lat_acc': 13}; 참고 |lane_recovery_robustness| < 0.2: 21개 / 61개
- 같은 고장 안에서 안전·불안전이 둘 다 나온 고장: ['bias', 'compute_overrun', 'intermittent_bias', 'output_delay', 'saturate']
- Nemotron A 후보 비율 (실행된 런): 0.2222222222222222; 출처: {'nemotron_a': 16, 'space_filling': 21, 'counterfactual': 8, 'rare_seed': 4, 'perturbation': 23}
  - bias: 3/9 final_safe, {'safe_recovery': 6, 'no_switch': 1, 'unsettled': 1, 'recovered_after_departure': 1}
  - compute_overrun: 4/9 final_safe, {'safe_recovery': 4, 'recovered_after_departure': 5}
  - drift: 0/12 final_safe, {'safe_recovery': 7, 'unsettled': 4, 'no_switch': 1}
  - intermittent_bias: 1/7 final_safe, {'safe_recovery': 1, 'unsettled': 3, 'recovered_after_departure': 3}
  - output_delay: 2/15 final_safe, {'no_switch': 7, 'safe_recovery': 2, 'recovered_after_departure': 1, 'truncated_window_failure': 4, 'unrecovered': 1}
  - saturate: 12/16 final_safe, {'safe_recovery': 12, 'no_switch': 1, 'unsettled': 1, 'unrecovered': 2}
  - solver_fail: 2/2 final_safe, {'safe_recovery': 2}
  - stale: 1/1 final_safe, {'safe_recovery': 1}
- GP 예측 다양성 recovery_success: 런 60개 중 서로 다른 값 58개, 범위 [-19.987448, 3.914783]
- GP 예측 다양성 switched_indicator: 런 60개 중 서로 다른 값 51개, 범위 [0.39133, 0.954776]

## 주의
- 판정 임계값(0.3 m, 0.1 rad, 1.0 s 유지, 3.0 s 창, 4.41 m/s², 15.0 m/s³, 충돌 -2.0; 09 safety_spec.yaml)은 PROVISIONAL 이다. 인증 기준이 아니다.
- 측정된 복구 성공 영역은 수학적 안전 보증이 아니다.
- 영상 해설은 판정을 바꾸지 않는다. 검증을 통과한 해설만 피드백에 쓴다.
- monitor_rule_candidates.yaml 은 사람 검토용 제안이다 (자동 적용 안 함).

## 캠페인 인사이트 (09 monitor explain.py, Cosmos 텍스트 분석)
- 상태: complete, 인사이트 5개, 모델 호출 13회
- 결과: `insights/insights.json`, 화면: `insights/campaign.html` (SR 모니터 기준 판정, 참고용)

## 크리티컬 고장과 경계값

- 데이터: 런 71개 (이번 캠페인 71, 이전 결과 0); 판정은 지금 기준으로 다시 계산
- 위험 = 안전 여유 < 0, 감지 실패 = 늦은/못한 전환 (SR F1)

### 코드 계산 (결정론적)
1. drift: 12런, 위험 11 (92%), 늦은/못한 감지 11 (92%), 최악 여유 -1.65
   - rate_rad_s: 위험 경계 0.005~0.0056 rad/s에서 결과가 갈림 (다른 조건 영향); 감지 경계 0.005~0.0056 rad/s에서 결과가 갈림 (다른 조건 영향)
2. intermittent_bias: 7런, 위험 6 (86%), 늦은/못한 감지 1 (14%), 최악 여유 -0.65
   - magnitude_rad: 위험 경계 0.0865~0.1162 rad에서 결과가 갈림 (다른 조건 영향); 감지 경계 0.1146~0.1438 rad에서 결과가 갈림 (다른 조건 영향)
   - on_s: 위험 경계 0.2781~0.9308 s에서 결과가 갈림 (다른 조건 영향); 감지 경계 0.636~0.9308 s에서 결과가 갈림 (다른 조건 영향)
   - off_s: 위험 경계 0.2021~0.5636 s에서 결과가 갈림 (다른 조건 영향); 감지 경계 0.2021~0.8329 s에서 결과가 갈림 (다른 조건 영향)
3. bias: 9런, 위험 5 (56%), 늦은/못한 감지 6 (67%), 최악 여유 -1.288
   - magnitude_rad: 위험 경계 0.0557~0.06 rad에서 결과가 갈림 (다른 조건 영향); 감지 경계 0.046~0.06 rad에서 결과가 갈림 (다른 조건 영향)
4. compute_overrun: 9런, 위험 5 (56%), 늦은/못한 감지 0 (0%), 최악 여유 -0.731
   - overrun_ms: 위험 경계 95.0~147.6423 ms에서 결과가 갈림 (다른 조건 영향); 감지 경계 147.6423 ms까지 모두 안전, 그 위는 미시험
   - duration_s: 위험 경계 1.5~1.7858 s에서 결과가 갈림 (다른 조건 영향); 감지 경계 1.7858 s까지 모두 안전, 그 위는 미시험
5. output_delay: 15런, 위험 6 (40%), 늦은/못한 감지 1 (7%), 최악 여유 -1.2
   - delay_ticks: 위험 경계 2.0~6.0에서 결과가 갈림 (다른 조건 영향); 감지 경계 4.0~6.0에서 결과가 갈림 (다른 조건 영향)
6. saturate: 16런, 위험 3 (19%), 늦은/못한 감지 2 (12%), 최악 여유 -2.0
   - duration_s: 위험 경계 0.1093~0.9382 s에서 결과가 갈림 (다른 조건 영향); 감지 경계 0.5873~0.9382 s에서 결과가 갈림 (다른 조건 영향)
   - magnitude: 위험 경계 0.2~0.8167 fraction_of_max_steer에서 결과가 갈림 (다른 조건 영향); 감지 경계 0.2~0.8167 fraction_of_max_steer에서 결과가 갈림 (다른 조건 영향)
   - ramp_s: 위험 경계 0.0~0.238 s에서 결과가 갈림 (다른 조건 영향); 감지 경계 0.238~0.238 s에서 결과가 갈림 (다른 조건 영향)
7. solver_fail: 2런, 위험 0 (0%), 늦은/못한 감지 0 (0%), 최악 여유 0.3
8. stale: 1런, 위험 0 (0%), 늦은/못한 감지 0 (0%), 최악 여유 0.506

### Cosmos 해석: error (코드 계산만 사용)
