# 파일 목록: 넣은 것과 빼 둔 것

초안 기준: `/workspace/exp-laya-ft`의 커밋 `b7326feca2fdfc3651e93f459712a72de05b5747` (`laya_v5: S1 router/editor for ARCH first-counterexample A/B + PRE-REGISTRATION`).
CARLA 데이터 생성 작업은 빼고, 대리 모델 반례 탐색·Laya 연구 산출은 남겼습니다.

## 넣은 것 (이 초안에 있음)

현재 작업 폴더 기준 파일 4051개, 약 126.6 MB. 개별 파일은 모두 5 MB 이하입니다.

| 경로 | 파일 수 | 대략 크기 | 이유 |
| --- | ---: | ---: | --- |
| `README.md` | 1 | 8 KB | 연구 질문, 구조, 실행 방법, 비교표(우리 방법은 pending) |
| `FILE_LIST.md` | 0 | 0 KB | 이 목록 |
| `requirements.txt` | 1 | 0 KB | 연구 스택 의존성 |
| `pytest.ini` | 1 | 0 KB | 테스트 경로 |
| `.gitignore` | 1 | 1 KB | 키, 로그, 체크포인트, 모델 바이너리 제외 |
| `.env.example` | 1 | 0 KB | 자리표시자만 있는 예시 (실제 키 없음) |
| `update_v2.sh` | 1 | 1 KB | v2 요약 재생성 헬퍼 (경로가 옛 worktree를 가리킴) |
| `experiments/` | 132 | 614 KB | ARCH/Laya 실험 코드 전체 |
| `experiments/laya_ft/` | 67 | 309 KB | 질문 생성, 인코딩, 미세조정 데이터·진단(혼합 사례, 상태 기준선, parity 등) |
| `experiments/laya_v5/` | 10 | 42 KB | S1 계열 학습/평가, ARCH 질문, 라우터, A/B 실행기 |
| `experiments/sf/` | 41 | 235 KB | GP 루프, ARCH 하네스, v1–v4 팔, 기준선(무작위/GP/ridge/TuRBO/CMA-ES/LLM-Falsifier 래퍼) |
| `experiments/matlab/` | 2 | 3 KB | Instance-1 시뮬레이터 (`arch_sim.m`, `arch_sim_i1.m`) |
| `experiments/tests/` | 9 | 21 KB | Laya FT·라벨·생성기·ARCH SUT 검사 테스트 |
| `experiments/models/` | 1 | 1 KB | 모델 파일은 넣지 않음. README만 있음 |
| `research/` | 42 | 283 KB | 프로토콜, 사전등록(S1, ARCH A/B, v3), 관련 연구, 보고서, 벤치마크 기록 |
| `diagrams/` | 5 | 약 60 KB | README 그림 4개(SVG)와 생성 스크립트. 초안 이후 추가 |
| `results/` | 3869 | 125.7 MB | 요약 CSV/JSON, 그림, 힌트·라벨·캠페인 기록(작은 파일). 로그와 5 MB 초과 파일은 제외 |
| `tests/` | 2 | 8 KB | `conftest.py`, `test_laya_v5_router_arch.py` (S1 라우터/A·B 경로) |

추가로 `experiments/__init__.py`, `experiments/llmfals_sf.patch`를 넣었습니다.

### results 안에서 빼 둔 것 (같은 폴더이지만 제외)

- 모든 `*.log` (v2/v3 레인 로그, LLM-Falsifier B4 로그, v4 prior 로그 등 93개, 약 15 MB).
- `results/laya_ft/pilot_antiwindup/traces.npz` (약 7.9 MB, 5 MB 한도 초과). 같은 폴더의 요약·그림은 남겨 두었습니다.
- 실수로 커밋되어 있던 `results/hint_functions/**/__pycache__/` (16개).

## 빼 둔 것: CARLA / SIL 데이터 생성

원본 트리의 아래 항목은 **CARLA 주행·SIL 해커톤 파이프라인**이라 넣지 않았습니다. 경계가 맞는지 확인해 주세요.

| 원본 경로 | 이유 |
| --- | --- |
| `pipeline/` 전체 (00–10, `08_carla_paired_run/av_stack` 포함) | CARLA 시나리오 제안·페어 주행·모니터·영상 설명 파이프라인 |
| `engine/` 전체 (`carla_runner.py`, dashboard, judges, video, insights 등) | SIL/CARLA 실행 엔진 |
| `run.py`, `run_quick.ps1` | CARLA 파이프라인 진입점 |
| `result/result_1` … `result_12` | CARLA 주행 산출(클립 mp4, agent_controls, 모니터 로그) |
| `outputs/real_*` | CARLA 파이프라인 출력(라운드 답변, 클립, 화면 폰트) |
| `docs/` (`ARCHITECTURE.md`, `INTEGRATION3/4.md`, `COMPUTE_OVERRUN.md`, `ONSET_EVENTS.md` 등) | SIL/CARLA 시스템 문서. 연구 문서는 `research/`에 있음 |
| `configs/scenario.example.yaml`, `examples/` | CARLA 시나리오 예시 |
| `tools/check_sil_routes.py` | CARLA 라우트 검사 |
| `tools/failure_types_offline_eval.py`, `tools/j_regression_offline_eval.py`, `tools/judges_offline_eval.py` | SIL 판정/고장유형 오프라인 평가 (`engine`/`pipeline` 의존) |
| `tools/laya_finetune_data.py`, `tools/laya_calibration_eval.py` | 이름에 Laya가 있으나 `engine.judges`와 `pipeline/05b_judges`에 의존하는 SIL쪽 도구. ARCH Laya FT는 `experiments/laya_ft/`에 있음 |
| `tests/test_engine_*`, `tests/test_integration3_*`, `tests/test_judges.py`, `tests/test_pipeline_mock_e2e.py`, `tests/test_proposer.py`, `tests/test_rare_seeds.py`, `tests/test_live_*.py`, `tests/test_onset_risk_events.py`, `tests/test_compute_overrun.py`, `tests/test_code_facts.py`, `tests/test_failure_types.py`, `tests/test_hypothesis_tools.py`, `tests/test_b_info.py`, `tests/test_baseline_exit_code.py`, `tests/test_bayes_logistic.py`, `tests/test_prior_tools.py` | SIL/CARLA 엔진·통합 테스트. 남긴 테스트는 `tests/test_laya_v5_router_arch.py`와 `experiments/tests/`뿐 |
| `requirements-pipeline.txt` | CARLA 루프용 의존성. 연구용은 `requirements.txt` |
| 원본 `README.md` | NVIDIA×Nebius 해커톤 / CARLA 실행 안내. 추적 카메라(chase view) 설정 안내가 있어 새 README로 교체 |
| 원본 `.env.example` | CARLA·Nebius·av_stack 변수. 연구용 자리표시자만 다시 작성 |
| `.github/ISSUE_TEMPLATE.md` | SIL 이슈 템플릿 |

## 빼 둔 것: 그 밖의 제외 규칙

- **체크포인트:** 원본 커밋에 Laya `*.safetensors` / `*.pt`는 없었고, `.gitignore`로도 막았습니다. S1 학습 산출은 이 작업 트리에 없습니다 (학습은 PC에서 수행).
- **5 MB 초과 파일, 로그, `__pycache__`:** 위 results 절 참고.
- **비밀 값:** `.env`는 넣지 않았습니다. 커밋 전 `sk-`, `NEBIUS_API_KEY`, `OPENAI_API_KEY` 값을 검사했습니다.
- **추적 카메라(chase view) 개인 설정:** 이 초안에는 활성화된 설정이 없습니다. 해당 항목은 원본 CARLA 설정/README에만 있었습니다.
- **ARCH 모델 바이너리** (`Autotrans_shift.mdl`, `cars.mdl`, `sldemo_autotrans_data.mat`): 원본도 gitignore였고, 서드파티 MATLAB/ARCH 파일이라 넣지 않았습니다. 로컬에 두면 됩니다.
- **확인 사양 AT6a / AT6abc 실행:** 이 초안을 만드는 동안 실행하지 않았습니다. 원본 추적 파일 경로에도 AT6a/AT6abc 결과 디렉터리는 없었습니다.

## 모호해서 사용자가 정하면 좋은 점

1. `tools/laya_finetune_data.py`와 `tools/laya_calibration_eval.py`를 SIL 의존 때문에 빼 두었습니다. ARCH Laya와 별개로 남기고 싶다면 알려 주세요.
2. `results/raw/`의 캠페인 json/jsonl(수백–수천 개, 합계 약 120 MB대)은 ‘작은 결과 파일’로 넣었습니다. 요약만 남기길 원하시면 줄일 수 있습니다.
3. `update_v2.sh`는 `/workspace/exp-sf` 경로가 하드코딩되어 있습니다. 역사 기록으로 넣었고, 이 저장소 기준으로 고치지는 않았습니다.
4. push와 `laya-lite-2` 삭제는 하지 않았습니다.

## 추가 반영: v5 결과 ~ v11 (`exp-laya-ft` 커밋 `ceb8acc`)

`b7326fe` 이후 `ceb8acc`까지 추가된 파일 2,042개 중 1,457개를 넣었습니다(약 155 MB, 개별 파일 모두 5 MB 이하). 이 구간에서 삭제·수정된 기존 파일은 없습니다(모두 추가). v12 진행 중 파일은 넣지 않았습니다.

| 경로 | 내용 |
| --- | --- |
| `research/laya_v5_*_results.md`, `research/laya_v6_*` … `research/laya_v11_*` | 버전별 프로토콜·결과 문서 |
| `experiments/laya_v6/` … `experiments/laya_v11/` | 실행기, 채점기, PC 실행 스크립트(`.ps1`/`pc_*.py`) |
| `experiments/tests/`, `tests/test_laya_v6_direct_edit.py`, `tests/test_laya_v7.py`, `tests/test_laya_v8.py`, `tests/test_laya_v9.py` | 단위 테스트 |
| `results/laya_v5/` … `results/laya_v11/` | 캠페인 JSONL, 궤적 `*.traces.npz`(203개, 약 52 MB), 채점·요약 JSON, `*.out` |

빼 둔 것:
- `*.log` 28개 (레인 로그, 합계 약 30 KB; `.gitignore` 규칙과 같음)
- `*.done` 557개 (빈 완료 표시 파일)
- 체크포인트, venv, MATLAB 캐시, Simulink 모델은 원래 원본 커밋에도 없거나 `.gitignore`로 제외됩니다. S1 체크포인트는 학습 PC에만 있습니다.
