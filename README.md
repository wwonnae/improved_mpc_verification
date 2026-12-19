# 차선변경 MPC 제어기 구현과 검증

RC카 규모의 차선변경(전방 정지 장애물 회피) 시뮬레이션에서 FSM과 횡방향 MPC(OSQP)로 된 제어기를 요구사항부터 다시 구현하고 검증한 개인 프로젝트다.

## 계기

학부 종합설계에서 FSM + MPC 차선변경 제어기를 만들었다. 그때 넣지 못한 기능을 추가하는 개인 프로젝트를 시작하면서, 기능을 얹기 전에 제어기를 요구사항 단위로 다시 정리하고 처음부터 구현했다. 추가한 기능은 다음과 같다.

- 조향 변화율을 아는 MPC, 위치 제약 소프트화, 장애물을 인지하는 위치 제약, 실패 시 직전 해 재사용(I1·I1b·I2'·I3)
- 반복 횟수 상한으로 MPC 계산 시간 상한 확보(I5)
- 반복 상한에서 끊긴 근사해 대신 최적성 조건(KKT)으로 인증한 정밀해 사용(I6)
- 차선 유지 상태라도 헤딩이 크면 라인추종 대신 MPC 사용(I7)
- 센서·액추에이터 고장 주입과 모델 잔차 기반 고장 탐지, 탐지 시 정지·우회 정책

기능을 하나씩 얹을 때마다 같은 기준으로 다시 검증했고, 검증 과정 자체를 산출물로 남겼다.

## 구성

```
lanechange/
  baseline/    요구사항(REQ ID)대로 구현한 기준 제어기: FSM, MPC, 센서·차량 모델, 충돌 판정
  improved/    개선 MPC(v1: I1+I1b+I2'+I3, v2: v1+I5, v3: v2+I6+I7). baseline은 import만 하고 고치지 않음
  anomaly/     고장 주입, 탐지기 A(모델 잔차 + CUSUM), 폐루프 정책(P0 / P1_A / P2_A)
  tests/       REQ ID별 단위 테스트, golden 폐루프 회귀
  results/     모든 실행 결과(타임스탬프_호스트_버전 폴더, env.json 포함)
docs/design/        요구사항(SPEC), 결정표, 측정 계획, 설계·결과 문서
docs/verification/  커버리지, MC/DC, mutation testing, 추적 매트릭스, FMEA·FTTI, CI
analysis/           사전 계산(feasibility)과 결과 분석 스크립트(읽기 전용)
```

## 주요 결과

제어기

- 기준 시나리오(`paper`, 100 에피소드): baseline은 MPC 제약 위반 0건, MPC가 속도를 건드린 step 0건. 충돌 1건(seed 85)은 구현 버그가 아니라 비용함수가 장애물을 모르는 설계 한계로 분석했다(`docs/design/RESULT_BASELINE.md` §4).
- 최종 제어기 v3 eval(새 seed 6000–6099와 새 S3 격자, 1회 실행, `docs/design/RESULT_IMPROVED_V3.md`):
  - 충돌: baseline 39/2,700 → v2·v3 0. S3 격자 실패: baseline 74/900 → v2·v3 0.
  - 원래 제약 위반(차로·헤딩·조향): v2 28 step → v3 0.
  - MPC 해 정확도(독립 풀이와 조향 차이): v2는 약 38.8만 solve 중 11,560개가 0.01° 넘게 벗어났고 최대 15.8°였다. v3는 0개, 최대 0.0004°.
- v3를 만든 과정(`docs/design/DESIGN_IMPROVED_V3.md`): 이상탐지 결과를 Linux에서 다시 계산하다가 반복 상한에서 끊긴 근사해가 최적해에서
  크게 벗어난다는 것을 찾았다(I6). I6만 넣은 후보는 dev에서 차로 위반이 v2보다 1 step 늘어 미리 정한 규칙대로 기각했고, 원인을 추적해
  라인추종 전환 규칙을 고쳤다(I7). 후보·채택 규칙은 dev 실행 전에 적고 커밋했다.
- 계산 시간(노트북 공식 조건: AC 전원 + 전원 모드 "최고 성능", MPC solve 시간, 시나리오 3개, 예산 50 ms):
  - v3(2026-12-19): p99 1.79–3.92 ms, 최댓값 7.8 ms. 같은 날 v2는 p99 1.33–1.46 ms(`docs/design/RESULT_IMPROVED_V3.md` §4-1).
  - v2(2026-09-25): p99 1.38–1.44 ms, 최댓값 3.8 ms(`docs/design/RESULT_IMPROVED.md` §12).
  - v3 판정 기준(p99 ≤ 5 ms)은 클라우드 Linux 측정으로 정해 두었다: p99 2.91 ms, 최댓값 39.8 ms.

고장 탐지(폐루프, 기준 제어기 v3, 새 seed 1,100 에피소드, `lanechange/anomaly/DESIGN.md` §31)

- 충돌: 탐지 없음(P0) 150건 → 탐지 후 정지(P1_A)·채널별 우회(P2_A) 각 1건. 남은 1건은 고장이 없는 정상 에피소드다.
- 완료: P0 788건, P1_A 226건, P2_A 526건. 즉시 정지보다 채널별 우회가 완료를 덜 잃는다.
- 기준 제어기 v2로 한 이전 평가(iteration 3, §24-3)도 그대로 남겨 두었다.

검증(`docs/verification/README.md`)

- 단위 테스트 519개 통과, golden 폐루프 회귀 6/6.
- 요구사항 54개(REQ ID). 추적 매트릭스로 요구사항·설계·코드·테스트를 양방향으로 잇는다. 54개 모두 테스트와 코드가 연결돼 있다.
- 커버리지(라이브러리 모듈 30개, Python 3.13 측정): 구문 100%, 분기 100%. FSM은 MC/DC 11/14 → 14/14.
- mutation testing(테스트가 코드의 작은 결함을 잡는지 변이로 측정, 실행 전에 범위·예측을 커밋):
  - baseline·탐지기 변이 600개(2026-10): 점수 78.5% → 보강 후 88.5%.
  - v3 신규 코드(I6·I7) 변이 299개(2026-12): 점수 71.9% → 보강 후 95.3%. 생존 84개 중 70개는 테스트 공백이었다. 그중 37개는 활성집합 단계가 틀려도
    보조 풀이(Clarabel)가 같은 최적해를 내서 결과가 같았던 경우였고, 19개는 KKT 위반 비율의 정확한 값을 보지 않은 경우였다.
    어느 단계가 몇 번 갱신해서 인증했는지와 비율 값을 확인하는 테스트를 더했다. 남은 14개는 등가로 판단했다(사용자 확인 없음, `docs/verification/mutation/RESULTS.md`).
- GitHub Actions: ubuntu·windows × Python 3.9에서 테스트, golden, 각종 수치표 대조.
- 저장된 고장 탐지 결과는 결과를 만든 스크립트의 `--check`로 다시 계산해 바이트 단위로 대조한다(CI `results-check`, ubuntu·windows 모두 19/19).
  같은 코드·같은 입력이라도 결과가 달라지는 원인 세 가지를 찾아 각각 처리했다(`docs/verification/CI.md` "결과 재현 대조").
  - 벽시계 기준 안전망(OSQP time_limit)이 느린 러너에서 발동: `--check`는 안전망을 끄고 다시 계산한다.
  - CPU마다 OpenBLAS가 다른 계산 커널을 고름(v3 정밀화): 패키지가 커널과 스레드 수를 고정한다.
  - Windows와 Linux의 수학 라이브러리 차이로 점수 끝자리가 다름: 원본은 그대로 두고 OS별 기준 재계산본(`linux_reference/`, `windows_reference/`)을 대조한다.
    결과 분류·step·탐지 여부는 OS와 관계없이 같다.
  - v2 결과에서 이 차이가 에피소드 길이까지 바꾼 원인을 추적하다가 반복 상한 근사해 문제를 찾았고, 그것이 v3의 출발점이 됐다(`lanechange/anomaly/DESIGN.md` §28-1).

## 실행

```bash
python -m venv .venv
.venv/bin/pip install -r lanechange/requirements-py39.txt   # Windows: .venv\Scripts\pip
python -m pytest lanechange/tests lanechange/anomaly/tests -q
python -m lanechange.tests.check_golden
```

확인한 환경과 버전은 `lanechange/README.md`에 있다.

## 기록 원칙

- 판정 기준과 후보 채택 규칙은 실행 전에 정한다. 후보는 dev 데이터로만 고르고, 고른 제어기는 한 번도 쓰지 않은 eval 데이터에서 한 번만 평가한다. eval 결과를 보고 기준이나 제어기를 바꾸지 않는다(`docs/design/WORK_RULES.md`).
- 문서는 "확인됨(실행·파일)"과 "추정(근거)"을 나눠 적는다. 원인을 확정하지 못한 것은 그렇게 적었다.
- v2까지의 문서와 결과 폴더에 나오는 커밋 해시(예: `4652e32`)는 개발에 쓴 작업 저장소의 커밋이다. 이 저장소는 그 작업을 정리해 새로 만든 것이라 해당 커밋이 없다. v3 작업(2026-12-18)부터는 이 저장소의 커밋이다. 이상탐지 iteration 4 결과 폴더의 `env.json`에 적힌 동결 태그 이름은 각각 커밋 `214a554`(오프라인 평가)와 `35a85db`(폐루프 평가)를 가리킨다.

## 한계

- 시뮬레이션만 했다. HIL과 실차 시험은 하지 않았다.
- ISO 26262, ASPICE와의 대응은 개념 수준이다. 표준 준수나 인증을 주장하지 않는다.
- 고장 탐지는 시뮬레이션의 모델 불일치가 거의 없는 조건에서 평가했다(`lanechange/anomaly/DESIGN.md` §13-2).
