# 검증 산출물

`lanechange/` 제어기와 고장 탐지 확장의 테스트·평가를 현업 검증 산출물 형태로 정리한 것이다.

| 문서 | 내용 | 상태 |
|---|---|---|
| [COVERAGE.md](COVERAGE.md) | 구문·분기 커버리지(모듈별), 미커버 분기 분류. 표 원본: [coverage/COVERAGE_TABLES.md](coverage/COVERAGE_TABLES.md) | 확인됨(실행). 미커버 분기 분류는 추정 |
| [MCDC_FSM.md](MCDC_FSM.md) | `baseline/fsm.py` 전이 결정 5개·조건 14개의 unique-cause MC/DC. 표: [mcdc/MCDC_TABLES.md](mcdc/MCDC_TABLES.md) | 확인됨(실행): 기존 11/14 → 보강 후 14/14 |
| [aspice/README.md](aspice/README.md) | ASPICE 4.0 SWE.1–6 관점 매핑(준수·평가 아님), 양방향 추적 매트릭스(자동 생성, `--check`), Mermaid UML 3종(코드 대조) | 확인됨(실행): `--check`·`check_uml.py` 일치. REQ 54개 중 테스트 없는 REQ 0개, REQ 없는 테스트 함수 245개 |
| [safety/README.md](safety/README.md) | FMEA(주입 고장 9종 + 비주입 2, O·RPN 미적용)와 FTTI·FDTI·FRTI 근사 — 저장된 평가 결과만 분석, 표준 준수·안전 인증 아님 | 확인됨(실행): `make_safety_tables.py --check` 일치, summary.json 교차 대조 통과 |
| [mutation/README.md](mutation/README.md) | 직접 만든 AST 변이기로 mutation testing(fsm·detector_a·closed_loop 경보/정책·baseline MPC 변이 600개, v3 I6·I7 변이 299개), LLM 보조 테스트 보강 | 확인됨(실행·파일): 1·2차 원점수 78.5% → 88.5%, 등가 제외 83.1% → 93.7%, 보강 대상 60개 모두 잡음. v3(3·4차) 원점수 71.9% → 95.3%, 보강 대상 70개 모두 잡음, 남은 생존 14개는 등가 판단(사용자 확인 없음). 결과: [mutation/RESULTS.md](mutation/RESULTS.md) |
| [CI.md](CI.md) | GitHub Actions(ubuntu·windows × Python 3.9), time_limit 기록, 대조 단계 실패 시 절차 | 워크플로: `.github/workflows/ci.yml` |
| [ci/TIME_LIMIT.md](ci/TIME_LIMIT.md) | OSQP time_limit 절단으로 결정론 테스트가 가끔 실패했던 문제의 원인·대응 | 확인됨(실행) |
| [CI.md](CI.md) "결과 재현 대조" | 저장된 이상탐지 결과 폴더를 `--check`로 다시 계산해 바이트 대조(각 OS에서 기준 재계산본(`linux_reference/`·`windows_reference/`)이 있으면 그것, 없으면 원본). 워크플로: `.github/workflows/results-check.yml` | 확인됨(실행, Linux 로컬 19/19 일치) |

## 숫자 요약 (확인됨, 실행 — Linux, Python 3.9.25, CI와 같은 고정 패키지)

- 테스트 **519 passed**, 0 skipped. golden **6/6 PASS**(조향각 최대 차이 0 rad).
- 커버리지(라이브러리 모듈 30개, Python 3.13 측정): 구문 **100%**(2446/2446), 분기 **100%**(640/640). Python 3.9에서는 루프 끝 `continue` 3줄이
  측정되지 않는다(`COVERAGE.md`).
- 요구사항 54개 전부 테스트·코드와 연결(추적 매트릭스, 테스트 없는 REQ 0).
- MC/DC(`fsm.py`): `fsm.py`는 이미 분기 100%였지만 MC/DC 쌍은 11/14였다. 테스트 3개를 추가해 14/14가 됐다.
  D3의 `cooldown_ok`는 도달 가능한 상태에서 다른 조건과 결합되어 있어(관찰), 독립 영향을 보일 수 없다.
- improved MPC의 time_limit: 기본 설정에서 발동 0회 / solve 12,653회.

## 현업 검증 개념과의 대응 (개념 대응만 — 표준 준수 주장 아님)

| 개념 | 이 저장소에서 대응하는 것 | 하지 않은 것 |
|---|---|---|
| ISO 26262-6 단위 검증 — 구조적 커버리지(구문·분기·MC/DC) | `COVERAGE.md`, `MCDC_FSM.md` | ASIL 할당, 커버리지 목표치 사전 설정, 도구 적격성 확인(coverage.py, 자체 MC/DC 플러그인) |
| ISO 26262-6 / ASPICE SWE.4 — 요구사항 기반 단위 테스트, 양방향 추적성 | REQ ID별 테스트 + `lanechange/tests/TRACEABILITY.md` + `aspice/TRACE_MATRIX.md` | 독립 검증자에 의한 리뷰, 프로세스 평가 |
| ASPICE SWE.5·SWE.6 성격의 회귀 시험 / SIL 회귀 | golden 폐루프 비교(`check_golden`, 시나리오 6개, 1e-3 rad) | HIL, 실차 |
| 지속적 통합 | `.github/workflows/ci.yml` | 브랜치 보호 규칙 등 저장소 설정 |

"ISO 26262", "ASPICE"는 개념 설명을 위한 대응일 뿐이다. 이 저장소는 어떤 표준의 준수나 평가도 주장하지 않는다.
표준 내용 설명은 일반적으로 알려진 수준이며, 표준 원문과 대조하지 않았다.

## 파일

```
.github/workflows/ci.yml                    CI 워크플로
docs/verification/
  README.md  COVERAGE.md  MCDC_FSM.md  CI.md
  coverage/.coveragerc                      커버리지 설정(branch=True, 대상·제외)
  coverage/make_coverage_tables.py          coverage.json → COVERAGE_TABLES.md
  coverage/COVERAGE_TABLES.md               자동 생성 표
  mcdc/mcdc_trace.py                        MC/DC 기록 pytest 플러그인
  mcdc/make_mcdc_tables.py                  JSON → MCDC_TABLES.md
  mcdc/mcdc_before_existing_tests.json      측정 원자료(기존 테스트만)
  mcdc/mcdc_after_added_tests.json          측정 원자료(보강 후)
  mcdc/MCDC_TABLES.md                       자동 생성 표
  ci/time_limit_monitor.py                  time_limit 발동 기록 pytest 플러그인
  ci/TIME_LIMIT.md                          time_limit 절단과 결정론 테스트
  aspice/README.md  SWE_MAPPING.md  UML.md  추적성·UML 문서
  aspice/make_trace_matrix.py               추적 매트릭스 생성기(--check)
  aspice/TRACE_MATRIX.md, trace_matrix.json 자동 생성 매트릭스
  aspice/check_uml.py                       UML ↔ 코드 대조
  safety/README.md  FMEA.md  FTTI.md        안전 분석 문서
  safety/make_safety_tables.py              FMEA·FTTI 수치 생성기(--check)
  safety/SAFETY_TABLES.md, safety_numbers.json  자동 생성 수치표
  mutation/                                 mutation testing 도구·원자료·결과
lanechange/tests/test_fsm_mcdc.py            MC/DC 보강 테스트 3개
lanechange/tests/TRACEABILITY.md             REQ ↔ 코드 ↔ 테스트 추적표
```

환경 구성: Python 3.9 가상환경에서 `pip install -r lanechange/requirements-py39.txt`, 커버리지를 다시 잴 때는 `pip install coverage==7.10.7`
(coverage 7.10.x가 Python 3.9를 지원하는 마지막 계열이다).
