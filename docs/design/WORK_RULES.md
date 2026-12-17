# 작업 규칙

이 저장소의 구현·측정·개선 전 과정에 적용한 규칙이다. 다른 문서가 "작업 규칙"이라고 인용하는 기준이 이 문서다.

## 흐름
1. baseline: 요구사항(`SPEC.md`)과 결정표(`SETTINGS_DECISION.md`)대로 구현한다.
2. 측정: 실행 전에 고정한 기준(`MEASURE_PLAN.md`)으로 측정한다.
3. 개선: `lanechange/improved/`에서 개선하고, 같은 기준·같은 seed로 비교한다.
4. 확장: 센서 고장 탐지(`lanechange/anomaly/`)는 제어 모듈을 고치지 않고 입력을 덮어쓰는 방식으로만 개입한다.

## 핵심 주장(검증 대상)
1. MPC(OSQP, 2-state)로 제약을 만족하는 조향각을 계산한다.
2. 종방향은 규칙 기반 속도 제어다. MPC에 속도를 넣지 않는다.

## 기준 문서
- `docs/design/SPEC.md`: 요구사항(REQ ID)
- `docs/design/SETTINGS_DECISION.md`: 정해지지 않았던 동작과 계산으로 정한 값의 결정
- `docs/design/MEASURE_PLAN.md`: 측정 항목·판정 기준·seed 정책
- `docs/design/FEASIBILITY_CHECK.md`: 사전 계산 근거
- `docs/design/IMPROVEMENT_BACKLOG.md`: 개선 후보와 발견 사항
- SPEC·결정표에 없는 동작이 구현에 필요하면 임의로 정하지 않고, 결정을 먼저 기록한 뒤 구현한다.

## 파일·폴더
- `lanechange/baseline/`: 요구사항대로 구현한 기준 제어기
- `lanechange/improved/`: 개선 버전(baseline 모듈은 import만 하고 고치지 않음)
- `lanechange/anomaly/`: 센서 고장 주입·탐지 확장
- `lanechange/tests/`: REQ ID별 테스트
- `lanechange/results/<타임스탬프>_<호스트>_<버전·트랙>/`: 모든 측정 결과

## baseline 원칙
- 기준 시나리오에서 KEEP_L2→EVADE_L→KEEP_L1→RETURN_TO_L2→KEEP_L2 흐름이 동작해야 한다.
- 실행 결과를 보고 baseline을 수정하지 않는다(개선은 improved/에서).
- 제어기(FSM·MPC·속도 제어)는 센서 모델 출력(front_gap, left_clear, right_clear, ey_line, 차량 상태)만 입력으로 받는다. 시뮬레이터 내부 좌표 직접 참조 금지.
- 충돌 판정은 매 스텝 차량 상태 갱신 직후, FSM 갱신보다 먼저 한다(회전 사각형 겹침).
- MPC 원출력, 후처리 후 출력, solver 상태, fallback 사용 여부를 매 스텝 기록한다.

## 개선 단계 원칙
- 개발용(dev)·평가용(eval) 데이터를 분리한다. 파라미터·margin은 해석적으로 정하거나(가능한 경우 우선) dev에서만 결정한다. eval 데이터로는 어떤 파라미터도 정하지 않는다.
- eval은 확정된 코드에 1회만 실행한다. eval 실행 후 결과를 보고 그 코드를 다시 고치지 않는다(고치면 새 반복으로 사유와 함께 기록하고 이전 eval 결과도 남긴다).
- 각 개선 항목은 config 플래그로 독립 on/off 가능해야 한다(ablation 필수).
- `lanechange/baseline/`는 개선 단계 동안 동결한다.

## 고정 파라미터 (변경 금지)
N=15, dt=0.05, qy=100, qpsi=25, rdelta=2, rddelta=5, δ±25°, 200deg/s,
G_TRIG=1.2, G_SAFE_MIN=0.20, COOLDOWN=0.3, W=0.30, L=0.20, B=0.15
- `lanechange/baseline/config.py` 한 곳에서만 정의하고, 시작 시 이 값과 일치하는지 assert한다.

## 검증 트랙 (섞지 않는다)
- P 물리 폐루프(주 트랙): 기준 시나리오 + 추가 검증 시나리오(좌측 차로 장애물 → SAFE_STOP)를 분리 실행
- 강건성(S3~S7): 기준 시나리오 결과와 합산하지 않는 별도 트랙(`ROBUSTNESS_PLAN.md`)

## 금지
- 결과를 보고 판정 기준·설정 변경, seed 골라내기, 에피소드 선별
- 결과 상수 하드코딩
- baseline을 결과에 맞춰 수정
- 개선 버전에만 유리한 측정 기준

## 기록 규칙
- "확인됨(실행/파일)"과 "추정(근거)"을 구분하고, 근거에 경로:행 또는 REQ ID를 붙인다.
