# Laya + 가벼운 대리 모델로 더 적은 시뮬레이션에서 반례를 찾기

**연구 질문.** 시스템 코드를 읽은 LLM 힌트(Laya)를 가벼운 대리 모델(surrogate)에 붙이면, 사양 위반이나 고장을 **더 적은 시뮬레이션**으로 찾을 수 있는가?

이 저장소는 그 질문에 맞춰 지금까지 진행한 **대리 모델 반례 탐색(ARCH, AT/CC)과 Laya 미세조정** 코드·사전등록·결과 요약을 담습니다. 비교의 기본 틀은 ARCH 벤치마크에서 우리 방법이 LLM-Falsifier, FReaK, 무작위 탐색, Part-X와 어떤 성능을 내는가입니다. 셀 값은 **10회 중 반례를 찾은 횟수 · 첫 반례까지 걸린 평균 시뮬레이션 수**입니다.

우리 방법의 숫자는 아직 이 표의 설정으로 측정하지 않았기 때문에 **pending**으로 비워 두었습니다. 아래 외부 숫자는 해당 논문/보고서가 보고한 값이며, 예산과 하네스가 서로 다릅니다. 여기서 새로 만들어 넣은 값이 아닙니다.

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
| `experiments/sf/` | GP 대리 모델 반례 루프, ARCH(AT/CC) 하네스, v2/v3/v4 팔, 기준선 |
| `experiments/matlab/` | Instance-1 시뮬레이터 |
| `research/` | 프로토콜, 사전등록, 관련 연구, 보고서 |
| `results/` | 요약·작은 결과 파일 (로그와 5MB 초과 파일은 제외) |
| `FILE_LIST.md` | 넣은 파일과 빼 둔 파일, 그 이유 |

원본 작업 트리는 `exp-laya-ft`의 커밋 `b7326fe`입니다. CARLA/SIL 데이터 생성 코드와 주행 결과, 체크포인트, 로그, 비밀 값은 넣지 않았습니다.
