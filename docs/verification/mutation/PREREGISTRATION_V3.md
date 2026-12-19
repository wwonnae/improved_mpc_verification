# Mutation testing 3차 사전 선언 — v3 신규 코드 (실행 전 고정)

작성 2026-12-19, 클라우드 Linux(Python 3.9.25). 이 문서는 **3차 실행 전에** 커밋한다. 1·2차의 사전 선언(`PREREGISTRATION.md`)은 고치지 않는다.
도구는 1·2차와 같은 `mutate.py`(TOOL_VERSION 1)이고, 대상 표(`TARGETS`)에 아래 3개 모듈만 더했다.

## 1. 목적

1·2차(2026-10)는 FSM, baseline MPC, 탐지기, 폐루프 정책만 대상이었다. v3에서 새로 넣은 I6(KKT 인증 정밀해)와 I7(헤딩 인지 라인추종 전환)은
변이 테스트를 받지 않았다. 이 코드에서 테스트가 작은 결함을 얼마나 잡는지 측정하고, 생존 변이를 등가와 테스트 공백으로 나눈다.

## 2. 범위 (생성 변이 299개, `python docs/verification/mutation/mutate.py list`)

| 모듈 | 파일·행 | 변이 수 | L1 테스트 |
|---|---|---:|---|
| qp_refine | `lanechange/improved/qp_refine.py:1-215`(전체: 행 묶음, KKT 검사, 활성집합 정밀화, Clarabel 대체 풀이) | 251 | `test_qp_refine.py`, `test_improved_i6.py` |
| improved_mpc_i6i7 | `lanechange/improved/mpc.py:155-160`(I6·I7 설정), `:211-218`(I6 사전 계산), `:491-510`(I6 결과 사용) | 35 | `test_improved_i6.py`, `test_improved_i7.py` |
| improved_lateral_i7 | `lanechange/improved/lateral.py:35-36`(I7 전환 판정) | 13 | `test_improved_i7.py` |

- 세 모듈 모두 improved 경로라 golden(L3)은 해당 없다. L1 → L2 순서로 판정한다.
- 연산자 8종, 층, 타임아웃(층마다 max(10 s, 깨끗한 사본 시간 × 5)), 결과 분류, 바이트코드 캐시 차단은 `PREREGISTRATION.md` §3–§4와 같다.

## 3. 생존 변이 분류

- 연산자와 상관없이 생존 변이마다 둘 중 하나로 분류한다(`PREREGISTRATION.md` §5의 fsm·detector_a 규칙과 같음).
  - **등가(판단)**: 도달 가능한 입력에서 관찰 가능한 동작이 원본과 같다는 근거를 적는다.
  - **테스트 공백**: 보강 대상이다.
- qp_refine의 허용오차 상수(1e-9, 1e-6, 1e-10)처럼 바꿔도 결과가 같은 최적해로 수렴할 수 있는 변이는, 근거를 들 수 있을 때만 등가로 둔다.
  근거가 "그 경로가 결과적으로 같은 해를 낸다"뿐이면, 그 경로가 쓰였는지 확인하는 테스트가 없다는 뜻이므로 테스트 공백으로 둔다.
- 점수: 원점수 = 잡힌 수 / (전체 − 무효), 등가 제외 점수 = 잡힌 수 / (전체 − 무효 − 등가). 잡힌 수 = killed + killed_exception + timeout.

## 4. 보강 절차

`PREREGISTRATION.md` §8과 같다. 테스트 공백마다 새 테스트를 `lanechange/tests/test_mutation_gaps_v3.py`에만 추가한다. 수락 기준은 다음과 같다.

- ① 원본에서 통과한다.
- ② 대상 변이를 잡는다.
- ③ docstring에 설계 절(`DESIGN_IMPROVED_V3.md` §)이 있다.
- ④ 내부 변수가 아니라 관찰 가능한 동작을 확인한다.

보강 뒤 같은 규칙으로 4차 실행을 해 점수를 다시 잰다.

## 5. 예측 (실행 후 `RESULTS.md`에서 맞음/틀림 대조)

| # | 대상 | 예측 | 근거 |
|---|---|---|---|
| V1 | `lateral.py:35` `>`→`>=` | L1에서 잡힘 | `test_improved_i7.py`가 ψ = 20°(임계값과 같음)에서 라인추종을 기대한다 |
| V2 | `lateral.py:35-36`의 `and`·`not` 관련 변이(bool, operand_drop, not_rm) | 대부분 L1에서 잡힘 | 끔/켬, 임계값 위·아래, 라인 미감지 경우를 따로 검사한다 |
| V3 | `mpc.py:158-160` I7 assert의 `> 0`→`>= 0` | L1에서 잡힘 | 임계값 0.0을 거부하는 테스트가 있다 |
| V4 | qp_refine의 인증 허용오차 상수 → 0 | L1에서 잡힘 | 허용오차 0이면 인증이 되지 않아, 인증을 기대하는 테스트가 실패한다 |
| V5 | qp_refine 활성집합 정밀화의 갱신·반복 관련 변이 일부 | **생존, 테스트 공백** | 활성집합이 실패해도 Clarabel이 같은 최적해를 내 최종 조향이 같다. 어느 경로로 인증됐는지 확인하는 테스트가 적다(추정) |
| V6 | `mpc.py:496` `self._last_solution_deltas = deltas_rad` 대입 삭제 | 생존, 테스트 공백 | 이 값은 다음 solve가 실패할 때 I3 shift에만 쓰이고, I6 경로 뒤 실패를 만드는 테스트가 없다(추정) |
| V7 | `mpc.py:497` 계산 시간 대입·산술 변이 | 생존, 등가(판단) | 테스트가 계산 시간을 조향 판정에 쓰지 않는다(1·2차 M2와 같은 성격) |
