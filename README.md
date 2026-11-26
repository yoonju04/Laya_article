# Laya + 가벼운 대리 모델로 더 적은 시뮬레이션에서 반례를 찾기

**연구 질문.** 시스템 코드를 읽은 LLM 힌트(Laya)를 가벼운 대리 모델(surrogate)에 붙이면, 사양 위반이나 고장을 **더 적은 시뮬레이션**으로 찾을 수 있는가?

이 저장소는 그 질문에 맞춰 지금까지 진행한 **대리 모델 반례 탐색(ARCH, AT/CC)과 Laya 미세조정** 코드·사전등록·결과 요약을 담습니다. 비교의 기본 틀은 ARCH 벤치마크에서 우리 방법이 LLM-Falsifier, FReaK, 무작위 탐색, Part-X와 어떤 성능을 내는가입니다. 셀 값은 **10회 중 반례를 찾은 횟수 · 첫 반례까지 걸린 평균 시뮬레이션 수**입니다.

우리 방법의 숫자는 아직 이 표의 설정으로 측정하지 않았기 때문에 **pending**으로 비워 두었습니다. 아래 외부 숫자는 해당 논문/보고서가 보고한 값이며, 예산과 하네스가 서로 다릅니다. 여기서 새로 만들어 넣은 값이 아닙니다.

## 실험 인덱스 (v5–v11)

모든 실험은 **개발 사양 AT6b·AT6c**(v5는 CC4·CC5 포함)에서 돌린 탐색 결과입니다. 사전등록·판정 규칙은 결과보다 먼저 커밋했고, 결과를 본 뒤 바꾸지 않았습니다. 확인용 사양 AT6a·AT6abc와 최종 확인 모델은 실행하지 않았습니다. TTFF는 첫 반례까지 쓴 시뮬레이션 수이고, 못 찾으면 101로 계산합니다. 부호검정은 같은 seed끼리 비교하고 동률은 뺀 양측 검정입니다.

| 버전 | 질문 | 판정 · 핵심 숫자 | 문서 | 코드 · 원시 결과 |
| --- | --- | --- | --- | --- |
| **v5 S1** | 계열별 미세조정 6개(F1–F6)가 계열 질문을 더 잘 맞히는가? | S0(통합 미세조정) 대비 개선은 F6뿐(+0.05). F3·F4는 최빈값 기준선 아래(F4 clear top-1 0.24 vs 0.64) | `research/laya_v5_s1_prereg.md`, `research/laya_v5_s1_results.md` | `experiments/laya_v5/`, `results/laya_v5/s1_eval/` |
| **v5 A/B** | GP 후보의 약 25%를 S1 편집 후보로 바꾸면(B) 기존 GP(A)보다 빠른가? (AT6b·AT6c·CC4·CC5, seed 1–30) | **S1 도움 없음.** B 26승 / A 34승, p=0.366. AT6c 성공 22/30 vs 25/30 | `research/laya_v5_arch_ab_prereg.md`, `research/laya_v5_arch_ab_results.md` | `results/laya_v5/arch_ab/` |
| **v6** | GP 없이 편집기만: 균등(U) vs 원본 Laya(L0) vs S1(L1) | L0가 U보다 낫지 않음(6/20 vs 11/20, p=0.51). L1도 L0보다 낫지 않음(4/20). GP A가 14/20으로 가장 좋음 | `research/laya_v6_direct_edit_prereg.md`, `research/laya_v6_direct_edit_results.md`, `research/laya_v6_log_analysis.md` | `experiments/laya_v6/`, `results/laya_v6/direct_edit/` |
| **v7** | S1 편집기가 왜 실패했나? (제동 편향 완화, 후보 진단, F1 갱신) | MIX-F1 8/20(L1 4/20 대비 개선, p=0.69)이나 U 11/20 아래. 좋은 후보는 20/20 부모에 있었음 → 문제는 **선택** | `research/laya_v7_protocol.md`, `research/laya_v7_results.md` | `experiments/laya_v7/`, `results/laya_v7/` |
| **v8** | F1 보상을 상대 마진 감소로 바꾸면 나아지나? | 아니오. REL-U 8/20 vs ADAPT-U 9/20(p=0.50), REL-S1 8/20. 모두 U·A 아래 | `research/laya_v8_protocol.md`, `research/laya_v8_results.md` | `experiments/laya_v8/`, `results/laya_v8/` |
| **v9 1단계** | 같은 16개 편집 메뉴에서 매 단계 최선을 고르는 오라클(OR-BEST)의 상한은? | **상한 > GP.** OR-BEST 20/20, 중앙값 27 vs A 14/20 (16승 1패, p=0.0003). 오라클 시뮬레이션 4,732회는 예산 밖. 2단계는 보류 | `research/laya_v9_protocol.md`, `research/laya_v9_results.md` | `experiments/laya_v9/`, `results/laya_v9/` |
| **v10** | Sobol 초기점 없이, 원본 Laya가 16개 시작 메뉴에서 좋은 첫 입력을 고르나? 다관점(MULTI)이 단일 질문(JOINT)보다 낫나? | JOINT가 균등보다 나음(9/10 메뉴, p=0.022, 1위 실제 순위 3.2 vs 8.5). MULTI는 균등 수준으로 돌아감 | `research/laya_v10_protocol.md`, `research/laya_v10_results.md` | `experiments/laya_v10/`, `results/laya_v10/` |
| **v11 1부** | v9 오라클 기록의 부모마다 JOINT 질문으로 편집 후보 16개를 채점하면 1위가 좋은가? (MATLAB 없음) | **JOINT 편집 선택 쓸모없음.** 1위 평균 순위 7.57 vs 균등 8.41, p=0.95 | `research/laya_v11_protocol.md`, `research/laya_v11_results.md` | `experiments/laya_v11/`, `results/laya_v11/part_a_*` |
| **v11 2부** | 메뉴의 최선 시작점 + v9 오라클 편집의 상한 | **횟수 경쟁 가능.** 중앙값 TTFF 3.0 (기준 ≤5). 상한 진단임 | 같은 문서 | `results/laya_v11/part_b/` |
| **v11 3부** | 시작점 선택만 바꾸고 균등 편집기로 진행: SOBOL-12 / RAND-1 / JOINT-1 / JOINT-3 | 세 비교 모두 차이 확인 못 함. 성공 11/7/11/13 (/20), 평균 TTFF 76.9/88.4/73.9/59.8. JOINT-1 vs SOBOL-12 p=0.61, vs RAND-1 p=0.77, JOINT-3 vs JOINT-1 p=0.79 | 같은 문서 | `results/laya_v11/part_c/` |

이전 단계(v1–v4: GP 하네스, v2 Laya 힌트 팔, v3 획득 최적화, v4 prior)와 Laya 미세조정 준비 작업은 `research/experiment_protocol*.md`, `research/final_experiment_report.md`, `research/v3_acqopt_*.md`, `research/v4_phase0.md`, `research/laya_ft_*.md`에 있습니다.

**한 줄 요약(v5–v11).** Laya가 편집을 하나씩 고르는 방식(S1, L0, JOINT)은 균등 선택이나 GP보다 낫지 않았습니다. 반면 같은 메뉴 안에 좋은 후보는 늘 있었고(v9 상한, v11 2부 중앙값 3), 원본 Laya의 JOINT 질문은 **시작점 고르기**에서만 균등보다 나은 신호를 보였습니다(v10). 이 신호가 실제 예산 절감으로 이어지는지는 v11 3부에서 확인되지 않았습니다. seed 10개·사양 2개라 검정력이 낮습니다.

## ARCH 벤치마크 비교표 (초안)

벤치마크: ARCH-COMP FALS, Automatic Transmission 사양. 각 칸은 `반례 성공/10 · 평균 시뮬레이션 수`입니다.

| 사양 | 우리 방법 | LLM-Falsifier | FReaK | 무작위 탐색 (UR) | Part-X |
| --- | --- | --- | --- | --- | --- |
| **AT1** | pending | 10/10 · **1.0회** | 10/10 · 4.8회 | 0/10 · 평균 없음 | 10/10 · 34.9회 |
| **AT2** | pending | 10/10 · **1.0회** | 10/10 · 2.1회 | 10/10 · 7.6회 | 10/10 · 6.7회 |
| **AT52** | pending | 10/10 · **1.3회** | 10/10 · **1.3회** | 10/10 · 4.1회 | 10/10 · 5.6회 |
| **AT53** | pending | 10/10 · 2.3회 | 10/10 · **1.1회** | 10/10 · 18.6회 | 10/10 · 15.7회 |

**출처 (논문이 보고한 값, 동일 하네스 재실행이 아님).**

- **LLM-Falsifier** — ArjomandBigdeli, Zhou, Bak, *Large Language Models as Falsifiers for Cyber-Physical Systems*, arXiv:2609.20752v1 (2026-09-17), Table 1 (gpt-5-mini, reasoning high). 시뮬레이션 예산 **100회**.
- **FReaK, 무작위 탐색(UR), Part-X** — Khandait et al., *ARCH-COMP 2025 Category Report: Falsification*, EPiC Series in Computing vol. 108, pp. 169–189, [easychair.org/publications/paper/xX5W](https://easychair.org/publications/paper/xX5W). Instance 1, 시뮬레이션 예산 **1500회**. UR/FReaK는 Table 5, Part-X는 확률 보증을 함께 보고하는 별도 표. 도구 논문: FReaK는 Bak et al., HSCC 2024, *Falsification using reachability of surrogate Koopman models*; Part-X는 Pedrielli et al., IEEE T-ASE 2023, *Part-X: A family of stochastic algorithms for search-based test generation with probabilistic guarantees*.

예산이 100회와 1500회로 다르므로, 이 숫자를 그대로 “누가 더 낫다”고 한 줄에 비교하면 안 됩니다. 우리 방법의 칸은 측정 후에만 채웁니다.

## 수정된 모델 구조 (현재 기본안)

1. **기본 Laya (mmBERT / multilingual router).** 시스템 코드(Simulink 텍스트 등)와 사양을 읽고, 질문 가족별로 답을 냅니다.
2. **S1: 계열별 미세조정 6개 (F1–F6).** 기존 계획 B 학습 행을 질문 가족으로 나눠 각각 따로 학습합니다.
   - F1 = Q1 (신호), F2 = Q2 (구간 크기), F3 = Q3/Q4/Q5 (구간 위치), F4 = Q6 (통계량), F5 = Q7 (방향), F6 = 상태(제동 등).
   - **첫 실험에서 F6는 꺼 둡니다.** 예측은 기록할 수 있습니다.
3. **라우터 (`experiments/laya_v5/router_arch.py`).** 계열 답을 이어 붙여 입력 수정 하나를 정합니다. 가장 높은 답만 고르지 않고 **확률대로 뽑습니다** (신호 → 구간 크기 → 구간 위치 → 통계량 → 방향). 그래야 후보가 한쪽으로 몰리지 않습니다.
4. **대리 모델은 그대로 두고, 후보 풀만 바꿉니다.**
   - **A** = 기존 GP만 (v2의 B1_gp와 같은 경로).
   - **B** = 같은 GP, 매 라운드 후보 중 약 25%를 S1이 만든 수정 후보로 교체.
   - S1은 GP의 사전값이나 입력 특징에 들어가지 않습니다. (그와 다르게, v2의 Laya 힌트 팔은 힌트를 GP 특징/사전값에 넣습니다. 둘은 따로 비교합니다.)

사전등록: `research/laya_v5_s1_prereg.md`, `research/laya_v5_arch_ab_prereg.md`.

**확인용 사양 AT6a, AT6abc는 실행하지 마세요.** 관련 코드(`arch_questions.py`, `runner_ab.py`)가 이 사양을 거부합니다.

## 코드에 있는 기준선 vs 인용만 하는 기준선

**이 저장소에서 다시 돌릴 수 있는 방법** (`experiments/sf/methods.py`, `methods_v2.py`, `methods_s1.py`, `import_llmfals.py`):

| 이름 | 역할 |
| --- | --- |
| B0 / 무작위 | 풀 또는 Sobol 후보를 무작위로 고름 |
| B1 GP | Matern GP + LCB, 우리 하네스의 기본 대리 모델 (비교표의 A) |
| B2 BayesianRidge | 선형 대리 모델 |
| B3a TuRBO-1 | 공식 TuRBO 코드, 연속 영역 |
| B3b CMA-ES | pycma |
| B4 LLM-Falsifier | 공식 저장소 + `experiments/llmfals_sf.patch` 래퍼 (별도 환경·API 키 필요) |
| v2 Laya 힌트 팔 | 코드 힌트를 GP 특징/사전값에 넣는 경로 (O1/O2 등) |
| S1 A/B | A = GP, B = GP + S1 수정 후보 |

**여기서 구현하지 않고, 위 표에는 논문 숫자만 인용하는 방법:** FReaK, Part-X. ARCH-COMP의 다른 참가 도구(ARIsTEO, ATheNA, ForeSee, Ψ-TaLiRo 등)도 인용만 합니다.

## 실행 방법

Python 의존성은 `requirements.txt`, 실험 당시 환경은 `research/environment.md`를 보세요. ARCH 시뮬레이션에는 MATLAB/Simulink와 `experiments/models/`의 모델 파일이 필요합니다 (모델 파일은 이 저장소에 넣지 않았습니다. `experiments/models/README.md`). Laya 패키지(0.4.17)와 GPU 체크포인트는 학습 머신에 따로 둡니다. API 키는 환경 변수로만 넣고, 파일이나 채팅에 남기지 마세요.

저장소 루트에서:

```bash
python -m pytest
```

질문·행 만들기, 계열 학습, ARCH 연결의 대표적인 진입점입니다.

```bash
# 계열별 학습 데이터 나누기 (기존 plan-B 분할을 그대로 씀)
python -m experiments.laya_v5.s1_prepare <SRC_DIR> <OUT_DIR>

# 계열별 평가 (라우팅은 평가하지 않음)
python -m experiments.laya_v5.family_eval PRED.jsonl --out OUT.json

# ARCH 사양용 Laya 질문 생성 (AT6a/AT6abc 거부)
python -m experiments.laya_v5.arch_questions OUT_DIR --specs AT6b,AT6c,CC4,CC5

# 사전등록한 A/B 실험. 실수로 돌지 않게 --i-am-launching 이 필요합니다.
python -m experiments.laya_v5.runner_ab --spec AT6b --seeds 1-30 --arms A,B \
  --table TABLE.jsonl --out DIR --i-am-launching
```

S1 학습 스크립트는 PC용 PowerShell `experiments/laya_v5/run_s1.ps1`과 `pc_s1_train.py`입니다. 이전 단계(v1/v2/v3-acqopt/v4)의 실행기·프로토콜·결과 요약은 `experiments/sf/`와 `research/`, `results/`에 있습니다.

## 저장소 안내

| 경로 | 내용 |
| --- | --- |
| `experiments/laya_ft/` | Laya 질문 생성, 인코딩, 미세조정 데이터·진단(혼합 사례, 상태 기준선 등) |
| `experiments/laya_v5/` | S1 계열 학습/평가, ARCH 질문, 라우터, A/B 실행기 |
| `experiments/laya_v6/` … `experiments/laya_v11/` | v6–v11 실행기·채점기·PC 실행 스크립트 (버전별 폴더) |
| `experiments/sf/` | GP 대리 모델 반례 루프, ARCH(AT/CC) 하네스, v2/v3/v4 팔, 기준선 |
| `experiments/matlab/` | Instance-1 시뮬레이터 |
| `research/` | 프로토콜, 사전등록, 관련 연구, 보고서 |
| `results/laya_v5/` … `results/laya_v11/` | 버전별 캠페인 기록(JSONL), 궤적(npz, 각 5MB 이하), 채점 JSON |
| `results/` | 요약·작은 결과 파일 (로그와 5MB 초과 파일은 제외) |
| `FILE_LIST.md` | 넣은 파일과 빼 둔 파일, 그 이유 |

원본 작업 트리는 `exp-laya-ft`의 커밋 `b7326fe`(첫 공개본)와 `ceb8acc`(v6–v11 추가, v12 작업 전)입니다. 두 번째 반영에서는 레인 로그(`*.log`)와 빈 완료 표시 파일(`*.done`)을 뺐습니다. CARLA/SIL 데이터 생성 코드와 주행 결과, 체크포인트, 로그, 비밀 값은 넣지 않았습니다.
