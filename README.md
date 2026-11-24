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
- **FReaK, 무작위 탐색(UR), Part-X** — Khandait et al., *ARCH-COMP 2025 Category Report: Falsification*, EPiC Series in Computing vol. 108, pp. 169–189, [easychair.org/publications/paper/xX5W](https://easychair.org/publications/paper/xX5W). Instance 1. Part-X는 §5 Table 7에 위반 영역 크기의 신뢰 구간과 함께 수록되며, 도구 설정의 최대 예산은 2,000회입니다. 도구 논문: FReaK는 Bak et al., HSCC 2024, *Falsification using reachability of surrogate Koopman models*; Part-X는 Pedrielli et al., IEEE T-ASE 2023, *Part-X: A family of stochastic algorithms for search-based test generation with probabilistic guarantees*.

방법별 실행 예산과 하네스가 다르므로, 이 숫자를 그대로 “누가 더 낫다”고 한 줄에 비교하면 안 됩니다. 우리 방법의 칸은 측정 후에만 채웁니다.

## ARCH에서 실행하는 두 탐색 경로

주평가는 **ARCH-COMP FALS Instance 1에서 정해진 예산 안에 첫 반례를 찾는 실험**입니다. 합성 자동차의 질문 정답률은 Laya가 학습한 힌트를 진단하는 개발 지표입니다. 위 표의 AT1·AT2·AT52·AT53은 문헌 비교용이고, 아래 사전등록 A/B는 AT6b·AT6c·CC4·CC5에서 수행합니다.

**기존 v2.** 원본 Laya는 사양별로 시스템 코드와 요구사항을 읽습니다. 힌트는 GP의 입력 특징과 커널 사전값에 들어갑니다. 시뮬레이션 결과는 GP의 다음 선택에 반영됩니다.

```mermaid
flowchart TD
    I["시스템 코드와 사양"] --> L["원본 Laya"]
    L --> H["템플릿 특징과 중요도"]
    H --> G["GP · 특징과 길이척도 사전값"]
    C["기존 입력 후보"] --> G
    G --> S["선택한 입력으로 Simulink 실행"]
    S --> R["사양 여유값 계산"]
    R -->|계속 탐색| G
    R -->|여유값 음수| V["첫 반례 기록"]
```

**S1의 독립 추론.** 여섯 체크포인트는 같은 원본에서 출발합니다. 각각 시스템 코드·사양과 자기 계열의 질문·보기를 받아 보기별 확률을 출력합니다. 이 병렬 구조에는 계열 사이의 실행 순서가 없습니다. 계열별 검증에서는 각 출력표를 별도로 채점합니다.

```mermaid
flowchart LR
    I["코드와 사양 + 계열별 질문"] --> F1["F1 · 입력 신호"]
    I --> F2["F2 · 시간 척도"]
    I --> F3["F3 · 척도 안의 위치"]
    I --> F4["F4 · 신호별 통계량"]
    I --> F5["F5 · 특징과 조건 여유값의 방향"]
    I --> F6["F6 · 제동 상태별 효과와 페달 순위"]
    F1 --> P["사양·원자 조건·질문별 확률표"]
    F2 --> P
    F3 --> P
    F4 --> P
    F5 --> P
    F6 --> P
```

**S1의 ARCH 연결.** 저장소에는 라우터와 입력 편집기가 구현돼 있습니다. F1~F5 확률로 실제 입력을 편집하고, GP가 일반 후보와 편집 후보를 같은 획득함수로 평가합니다. 사전등록 문서 작성 시점에는 예시 확률표로 편집기를 점검한 단계였습니다.

```mermaid
flowchart TD
    T["F1~F5 확률표"] --> E["신호·구간·통계량·편집 방향 표본 추출"]
    E --> X["입력 편집 후 실제 특징 변화 검사"]
    X --> B["B 후보 풀 · 약 25%를 편집 후보로 교체"]
    C["기존 후보 풀"] --> B
    C --> A["A 후보 풀 · 기존 후보 사용"]
    A --> G["각 실험에서 같은 GP 선택 규칙 적용"]
    B --> G
    G --> S["Simulink 실행 및 첫 반례 판정"]
    F["F6 상태 확률"] --> D["로그에 기록"]
```

예를 들어 F2가 ‘절반’을 선택하면 F3의 절반 위치 분포만 사용합니다. F5는 특징을 높일 때 원자 조건의 여유값이 어느 방향으로 움직이는지를 예측합니다. 라우터는 그 조건을 유지해야 하는지 위반해야 하는지까지 반영해 편집 방향을 정합니다. [라우터 구현](experiments/laya_v5/router_arch.py)

## 앞으로 진행할 실험

| 순서 | 실험 | 확인할 결과 |
| --- | --- | --- |
| 1 | 합성 개발셋에서 S1 여섯 계열을 S0·질문 유형별 최빈 답과 비교합니다. F6는 상태 기준 A/B/C와도 비교합니다. | 모델별 동일 가중 정답률, 정답 분포와의 거리, 상태 쌍 정답률. [계열별 평가 사전등록](research/laya_v5_s1_prereg.md) |
| 2 | 실제 S1 체크포인트로 ARCH 질문 938행의 확률표를 만들고, AT6b·CC5에서 시드 31~33 파일럿과 기존 GP 재현 검사를 합니다. | 예측 출처와 행 대응, 유효 편집률, 대체 후보 비율, 동일 입력 재생 여부 |
| 3 | AT6b·AT6c·CC4·CC5에서 GP 단독(A)과 GP + S1 편집 후보(B)를 비교합니다. 사양별 30개 시드, 실행당 최대 100회로 총 4 × 30 × 2 = 240개 캠페인입니다. | 성공 횟수/30과 Wilson 95% 구간, 시드별 첫 반례까지 횟수. 실패는 사전등록대로 101에서 우측 검열합니다. 주 분석과 판정 기준은 [A/B 사전등록](research/laya_v5_arch_ab_prereg.md)을 따릅니다. |
| 4 | **후속 제안.** 같은 편집기에서 균등 선택·원본 Laya·S0·S1을 비교합니다. 시간이나 방향 질문의 기여는 한 번에 한 계열만 균등 선택으로 바꿔 측정합니다. | 편집 규칙, Laya 가중치, 파인튜닝의 효과를 구분합니다. 실행 전 별도 프로토콜을 고정합니다. |
| 5 | 같은 사양·인스턴스끼리 LLM-Falsifier, FReaK, Part-X와 비교합니다. 자체 재실행과 문헌 인용은 별도 열로 보고합니다. | 예산 내 성공률, 성공 시 첫 반례까지 평균·중앙값, 실패 횟수. Part-X의 위반 영역 크기는 별도 지표로 기록합니다. |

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
