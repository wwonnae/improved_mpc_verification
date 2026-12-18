# 구문·분기 커버리지 (lanechange baseline / improved / anomaly)

측정 2026-12-18, Linux. 공식 측정은 **Python 3.13.18**(numpy 2.5.3 / scipy 1.18.1 / osqp 1.1.3 / clarabel 0.11.1, coverage 7.18.0 branch 모드,
pytest 9.1.1)로 했다. CI 고정 조합(Python 3.9.25, coverage 7.10.7)으로도 같이 측정해 차이를 아래에 적었다.
표의 모든 수치는 `coverage/COVERAGE_TABLES.md`(자동 생성, Python 3.13 측정)에서 왔다.

## 핵심

| 범위 | 구문 | 분기 |
|---|---|---|
| 라이브러리 모듈 합계(30개 — 제어기·시뮬레이터·탐지기 본체) | 2442/2442 = **100%** | 638/638 = **100%** |
| 실행 스크립트 합계(13개 — 평가·벤치마크 CLI) | 892/2148 = 41.5% | 236/562 = 42.0% |
| 전체(43개) | 3334/4590 = 72.6% | 874/1200 = 72.8% |
| `baseline/fsm.py` | 48/48 = 100% | 24/24 = 100% |
| `baseline/mpc.py` | 170/170 = 100% | 36/36 = 100% |
| `improved/mpc.py` | 363/363 = 100% | 96/96 = 100% |
| `improved/qp_refine.py` (I6) | 154/154 = 100% | 26/26 = 100% |
| `improved/lateral.py` (I7) | 24/24 = 100% | 4/4 = 100% |
| `anomaly/detector_a.py` | 142/142 = 100% | 48/48 = 100% |

- 테스트: `lanechange/tests` + `lanechange/anomaly/tests` = **480 passed**, 0 skipped(두 Python 모두). 저장소 전체(`docs/verification`
  아래 도구 테스트 포함)는 509 passed.
- 라이브러리 100%는 이번에 목표로 정하고 맞춘 값이다. 이전 측정(구문 92.6%, 분기 84.1%)에서 비어 있던 경로는 대부분 정상 주행에서 일어나지 않는
  이상·방어 경로와 환경 의존 경로였고, 이를 결함 주입·가짜 객체 테스트로 채웠다(`test_runner_paths.py`, `test_improved_runner_paths.py`,
  `test_baseline_paths.py`, `test_req_gaps.py`, `anomaly/tests/test_paths_coverage.py`). 이 과정에서 제어 동작을 바꾸지 않는 정리 2곳을 고쳤다
  (`improved/runner.py`의 중복 조건, `qp_refine.py` 루프 끝 갱신).
- `fsm.py`는 구문·분기 100%였을 때도 MC/DC 쌍 3개가 비어 있었다(`MCDC_FSM.md`). 분기 100%라고 해서 복합 조건의 각 조건이 결과에 독립적으로
  영향을 준다는 것까지 확인되지는 않는다.
- 실행 스크립트는 단위 테스트 대상이 아니다. 직접 실행해 결과 폴더를 만든다(이상탐지 평가 스크립트는 `--check`로 저장 결과를 다시 계산해
  대조한다). 그래서 라이브러리와 분리해서 보고한다. 분류 기준은 `if __name__ == "__main__"`이 있는지 여부다(`make_coverage_tables.py`).

## Python 3.9 측정과의 차이 (확인됨)

CI 고정 조합(Python 3.9)에서는 라이브러리가 구문 2438/2441, 분기 633/636으로 나온다(버전마다 구문 수를 세는 방식이 조금 달라 전체 수도 다르다). 빠진 3줄은 모두 루프 끝의 `continue` 한 줄이다
(`anomaly/runner.py:253`, `baseline/runner.py:221`, `improved/runner.py:341`). 같은 테스트가 그 줄을 지나는 것은 Python 3.13 측정으로
확인된다. Python 3.9는 바이트코드 최적화로 이런 `continue`를 앞 줄의 점프로 합쳐 줄 번호 이벤트를 내지 않고, Python 3.10부터는
줄 번호 추적 규칙(PEP 626)이 바뀌어 실행된 줄을 정확히 보고한다. 그래서 공식 수치는 Python 3.13 측정으로 한다.

## 측정 범위와 방법

- 대상(`coverage/.coveragerc`): `lanechange/` 전체. 제외: `lanechange/tests/*`, `lanechange/anomaly/tests/*`, `lanechange/results/*`.
- 커버리지 수치는 `lanechange/` 안의 코드만 센다. 테스트가 임포트하는 외부 라이브러리(OSQP 등)는 세지 않는다.
- 재생성(저장소 루트):
  ```bash
  export COVERAGE_FILE=/tmp/.coverage
  python -m coverage run --rcfile=docs/verification/coverage/.coveragerc -m pytest lanechange/tests lanechange/anomaly/tests -q
  python -m coverage json --rcfile=docs/verification/coverage/.coveragerc -o /tmp/coverage.json
  python docs/verification/coverage/make_coverage_tables.py /tmp/coverage.json docs/verification/coverage/COVERAGE_TABLES.md
  ```
  `coverage.json`(행 단위 기록)은 저장소에 넣지 않았다.

## ISO 26262-6과의 개념 대응 (준수 주장 아님)

ISO 26262-6은 소프트웨어 단위 수준의 구조적 커버리지 지표로 구문(statement)·분기(branch)·MC/DC를 두고, ASIL에 따라 권장 정도를 다르게 둔다
(일반적으로 알려진 내용이다. 이 저장소에서 표준 원문의 표·권장 등급과 대조하지는 않았다). 이 문서는 같은 **개념**의 지표를 Python 코드에 적용해
측정한 기록일 뿐이다. 이 저장소는 안전 목표, ASIL 할당, 도구 적격성 확인(coverage.py), 커버리지 목표치 사전 설정 같은 표준 절차를 수행하지 않았으므로
ISO 26262 준수를 주장하지 않는다. 라이브러리 100%는 이 저장소가 스스로 정한 목표(요구사항 100% 연결과 함께 원격 저장소에 올리는 조건)이고, 표준이 정한 목표치가 아니다.
