# OSQP time_limit과 결정론 테스트

개선 MPC(I5)의 벽시계 안전망 때문에 CI에서 결정론 테스트가 가끔 실패했던 문제와 그 대응을 정리한다.

## 1. 증상

GitHub windows 러너에서 `test_i5_golden_determinism_three_runs`가 간헐적으로 실패했다.
같은 입력으로 세 번 돌린 조향 시계열이 중간부터 약 3e-4° 달라졌다. ubuntu 러너와 로컬 PC에서는 재현되지 않았다.

## 2. 원인

I5는 OSQP `time_limit=0.045 s`를 실시간 마감용 안전망으로 쓴다(`lanechange/improved/config.py`).
실행 환경이 한 solve 도중 45 ms 넘게 멈추면 그 solve가 시간으로 끊긴다.
그러면 해가 달라지고, warm start를 거쳐 이후 조향 시계열이 갈라진다.

근거:

- 불일치가 난 회차는 모두 첫 불일치 solve의 입력이 같았고, 그 solve에 시간 제한 흔적이 있었다. 흔적 없는 불일치는 0건이었다.
- time_limit을 사실상 끈 조건(1e10 s)에서는 45 ms 넘는 정지가 있었는데도 불일치가 0건이었다.
- GitHub windows 러너, 부하 없음, I5 결정론 테스트 반복:

  | 실행 | 반복 | 기본 설정(0.045 s) 불일치 | time_limit off 불일치 | Fisher p |
  |---|---|---|---|---|
  | 1차 | 500 | 3 | 0 | 0.25 |
  | 2차 | 1500 | 5 | 0 | 0.062 |

  두 실행을 사후에 합치면 8 대 0, p=0.0078이다(보조 지표).
- ubuntu 러너는 최대 solve가 5 ms라 정지도 불일치도 없었다.

한계: I5 하나만 놓고 보면 각 실행의 비교가 p<0.05에 이르지 못했다.
원인 판단은 회차 단위의 기전 증거(같은 입력 + 시간 절단, time_limit off에서 0건)에 기댄다.

## 3. 감시 정정

OSQP는 시간으로 끊긴 solve를 `"run time limit reached"`만이 아니라 `"solved inaccurate"`나 `"solved"`(반복 0회)로도 보고한다.
그래서 status 문자열만 보던 기존 감시는 절단의 일부를 놓쳤다.
지금은 `lanechange/improved/mpc.py`의 `time_limit_fingerprint`(지문 규칙)로 절단을 판정하고,
`time_limit_hit` 집계와 CI 플러그인 `time_limit_monitor.py`도 같은 판정을 쓴다.

## 4. 대응

결정론 검증과 실시간 마감 보장은 별개 요구사항이라고 보고 둘을 분리했다.

- 제품 설정의 time_limit(0.045 s)은 그대로 둔다.
- 두 실행을 비트 단위로 비교하는 결정론 테스트는 `lanechange/conftest.py`의 `i5_time_limit_off` fixture(1e10 s)를 붙여 실행한다.
- 안전망 경로 자체는 `test_i5_time_limit_safety_net_reachable`이 계속 검증한다.
- fixture가 실제 OSQP 설정에 적용되는지, 제품 인스턴스가 0.045 s를 유지하는지를 보호 테스트로 확인한다.

채택하지 않은 방법:

- CI에서 실패한 테스트 재시도: 비결정성을 가리고, 진짜 회귀도 가릴 수 있다.
- 제품에서 time_limit 제거: 테스트 편의를 위해 안전망을 없애는 셈이다.
- time_limit 값을 크게: 빈도를 줄일 뿐 없애지 못하고 마감 근거도 약해진다.

## 5. 저장된 평가 결과에 주는 영향

측정 구간이 OSQP 실행 시간을 포함하므로 최대 solve 시간이 45 ms 미만이면 (인스턴스 첫 solve를 빼고) 절단은 일어날 수 없다.

- 개선 MPC v2 평가: solve 576,224회, 최대 34.96 ms
- 이상탐지 폐루프 평가(`lanechange/results/anomaly/*_closed_loop_eval`): 3,300 에피소드, 최대 6.375 ms, 지문 판정 절단 0건

두 결과 모두 영향이 없다.
