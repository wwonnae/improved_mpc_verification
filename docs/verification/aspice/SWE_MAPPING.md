# ASPICE SWE.1–SWE.6 관점 매핑

> **이 문서는 ASPICE 준수 주장이나 ASPICE 평가(assessment)가 아니다.** 이미 있는 산출물(명세, 결정표, 코드, 테스트, 평가 결과)을
> **ASPICE SWE 프로세스 관점에서 역으로 분류·매핑**한 것이다. 프로세스를 ASPICE에 맞춰 수행한 기록이 아니며, 능력 수준(capability level)도 평가하지 않았다.

## 기준 버전과 프로세스 이름

기준은 **Automotive SPICE 4.0**이다. 프로세스 ID와 이름은 아래 UL Solutions 공개 페이지에서 확인했다.
SWE.5·SWE.6 페이지에는 "Automotive SPICE® v4.0"이 명시되어 있다. SWE.1–SWE.4 페이지에는 버전 표기가 없다.
VDA QMC가 발행한 PAM 4.0 원문은 직접 열람하지 못했으므로, 이름은 이 2차 출처 기준이다(2026-10-13 확인).

| ID | 프로세스 이름 (ASPICE 4.0) | 출처 |
|---|---|---|
| SWE.1 | Software Requirements Analysis | [UL — Process SWE.1](https://www.ul.com/sis/resources/process-swe-1) |
| SWE.2 | Software Architectural Design | [UL — Process SWE.2](https://www.ul.com/sis/resources/process-swe-2) |
| SWE.3 | Software Detailed Design and Unit Construction | [UL — Process SWE.3](https://www.ul.com/sis/resources/process-swe-3) |
| SWE.4 | Software Unit Verification | [UL — Process SWE.4](https://www.ul.com/sis/resources/process-swe-4) |
| SWE.5 | Software Component Verification and Integration Verification | [UL — Process SWE.5](https://www.ul.com/sis/resources/process-swe-5) (v4.0 명시) |
| SWE.6 | Software Verification | [UL — Process SWE.6](https://ul.com/sis/resources/process-swe-6) (v4.0 명시) |

## 매핑표

"근거"는 저장소 파일·행이다. "갭"은 ASPICE 관점에서 빠졌거나 약한 부분이다. 확인하지 못한 내용은 **추정**으로 표시했다.
추적 수치는 `TRACE_MATRIX.md`(자동 생성)에서 왔다.

| 프로세스 | 대응 산출물 | 근거 | 갭 |
|---|---|---|---|
| **SWE.1** Software Requirements Analysis | 종합설계 제어기 설계를 정리한 요구사항 53개(REQ ID, 결정표에만 정의된 REQ-FSM-03b를 더하면 54개). 정해지지 않았던 동작과 계산으로 정한 값의 결정표. 실현 가능성 사전 계산 | `docs/design/SPEC.md`(표), `docs/design/SETTINGS_DECISION.md`(§1–§19, 확정된 설정값 목록), `docs/design/FEASIBILITY_CHECK.md`, 작업 규칙 `docs/design/WORK_RULES.md` | ① **명세와 구현의 작성 순서를 이력으로 보여줄 수 없다**: 이 저장소는 정리해 새로 올린 것이라 개발 중 커밋 이력이 없다. "명세가 먼저"였다는 것은 작업 규칙으로만 뒷받침된다. ② REQ마다 검증 방법·합격 기준을 적는 열이 없다(`SPEC.md` 열 = ID·내용·결정·근거). ③ 정의 문제: REQ-SIM-07은 코드(`baseline/summary.py`)와 `MEASURE_PLAN.md`, `ROBUSTNESS_PLAN.md`에서 인용되지만 SPEC에 정의 행이 없다. REQ-FSM-03b는 SPEC 표 밖, `SETTINGS_DECISION.md` §13에만 정의되어 있다. ④ 이상탐지 확장에는 REQ ID가 없다(DESIGN의 사전 선언만 있음). ⑤ 요구사항에 대한 독립 리뷰 기록이 없다 |
| **SWE.2** Software Architectural Design | baseline 모듈 구조·스텝 실행 순서·기록 스키마. 개선판 설계(I1–I7, ablation 플래그). 이상탐지 삽입 구조. 코드에서 역으로 그린 UML 3종 | `docs/design/DESIGN_BASELINE.md`(§1 모듈 구조, §2 스텝 실행 순서, §3 기록 스키마), `docs/design/DESIGN_IMPROVED.md`(§1 개선 항목, §3 Ablation), `docs/design/DESIGN_IMPROVED_V2.md`, `docs/design/DESIGN_IMPROVED_V3.md`, `lanechange/anomaly/DESIGN.md`(§3 삽입 구조), `docs/verification/aspice/UML.md`(`check_uml.py`로 코드와 대조) | ① UML은 코드에서 **역으로** 그렸다(설계 산출물이 아님). ② 컴포넌트 간 인터페이스 명세(입출력 타입·단위·범위)가 별도 문서로 없다. 함수 시그니처와 docstring이 그 역할을 한다(**추정** — 별도 인터페이스 문서를 찾지 못함) |
| **SWE.3** Software Detailed Design and Unit Construction | `lanechange/baseline`(동결)·`improved`·`anomaly` 패키지. 코드 주석의 REQ ID. 고정 파라미터 단일 정의와 시작 시 assert | `lanechange/baseline/fsm.py`(REQ 주석 예), `lanechange/baseline/config.py`(정의·assert), 코드 → REQ 역추적 `TRACE_MATRIX.md` "역방향: 코드(함수) → REQ" | ① 상세 설계 문서가 따로 없고 코드 주석이 그 역할을 한다. ② 코딩 규칙·정적 분석 실행 기록이 없다(**추정** — 저장소에서 lint·정적 분석 설정 파일을 찾지 못함). ③ 코드 연결이 없는 REQ가 3개 있다(`TRACE_MATRIX.md` 요약) |
| **SWE.4** Software Unit Verification | REQ ID별 단위 테스트(`lanechange/tests` + `anomaly/tests` = 518 수집 항목, 그중 83개는 mutation 보강(1·2차 45, v3 38) — `docs/verification/mutation/RESULTS.md`). 구문·분기 커버리지. FSM 전이 조건 MC/DC(unique-cause, 11/14 → 14/14). 변이 테스트(baseline·탐지기 600개 78.5% → 88.5%, v3 I6·I7 299개 71.9% → 95.3%). REQ ↔ 테스트 추적표 | `lanechange/tests/TRACEABILITY.md`, `docs/verification/COVERAGE.md`(라이브러리 모듈 구문·분기 100%, Python 3.13 측정), `docs/verification/MCDC_FSM.md`, `docs/verification/mcdc/MCDC_TABLES.md`, `docs/verification/mutation/`, 자동 추적 `TRACE_MATRIX.md` | ① 커버리지 목표치를 **사전에 정하지 않았다**(`COVERAGE.md` 끝 절). ② MC/DC는 `fsm.py`만 했다. ③ 도구(coverage.py, 자체 MC/DC 플러그인) 적격성 확인이 없다. ④ 추적 고아(자동 집계, `TRACE_MATRIX.md`): 테스트 없는 REQ 0개, **REQ 없는 테스트 함수 244개**(이상탐지 91 · improved 99 · 인프라·도구 34 · 기타 20) — 억지로 연결하지 않았다. ⑤ 테스트 리뷰 기록이 없다 |
| **SWE.5** Software Component Verification and Integration Verification | 폐루프 SIL 회귀: golden(baseline v1.1, paper·left_obstacle × seed 0–2 = 6개 시나리오, 전이·결과·완료 step 완전 일치, 조향각 1e-3 rad). 통합 루프 동치 테스트(improved ↔ baseline, anomaly 런너 ↔ improved v2). CI(ubuntu-24.04·windows-2025) | `lanechange/tests/check_golden.py`(허용오차), `lanechange/tests/golden/README.md`(판정 기준), `lanechange/anomaly/tests/test_golden_equivalence.py`, `lanechange/tests/test_improved_equivalence.py`, `.github/workflows/ci.yml`, `docs/verification/CI.md` | ① 통합은 한 Python 프로세스 안 함수 호출 수준이다. 실제 ECU·RTOS·통신 인터페이스 통합은 없다(시뮬레이션 한정). ② golden 시나리오가 6개뿐이라 회귀 감지 범위가 그만큼으로 제한된다. ③ 인터페이스 단위의 통합 테스트 명세 문서가 없다 |
| **SWE.6** Software Verification | ① 제어기 평가: 실행 전 고정 기준(`MEASURE_PLAN.md`)으로 E2(seed 200–299 + 1/4칸 격자 900)·E3(seed 2000–2099 + 3/4칸 격자 900)를 확정 코드에 각 1회 실행. ② 이상탐지 오프라인 평가(seed 4000–4099). ③ 이상탐지 폐루프 평가(11 run × 100 seed, seed 5000–5099, 조합 P0·P1_A·P2_A). ②·③ 모두 동결 태그에서 1회 실행하고 `--check`로 재현 확인 | `docs/design/MEASURE_PLAN.md`("실행 전 확정"), `docs/design/RESULT_IMPROVED.md` §8(eval 2회차 판정), `lanechange/results/eval_v2/`, `lanechange/anomaly/DESIGN.md` §13(사전 선언)·§19(사전 선언 수정)·§24(폐루프 사전 선언)·§27·§28(재현 확인), 결과 폴더는 `TRACE_MATRIX.md` "이상탐지 확장" 표 | ① **이상탐지 평가는 SW 요구사항 대비 검증이 아니라 "DESIGN §13(·§19·§24) 사전 선언 대비 평가"다.** 이상탐지에는 REQ ID가 없다. ② 제어기 평가도 REQ ID 단위의 합격 판정이 아니라 `MEASURE_PLAN.md` 지표 단위의 판정이다. 추적 매트릭스의 "평가 문서" 열은 REQ ID를 인용한 행일 뿐 검증 연결이 아니다. ③ 시뮬레이션(운동학 모델, 이상화된 센서) 한정이며 실차·HIL은 없다. ④ 독립 시험 조직이 없다 |

## 공통 갭

- **독립 리뷰가 없다.** 요구사항·설계·코드·테스트를 같은 사람(과 Claude 세션)이 작성하고 확인했다.
- **프로세스 산출물을 사후에 매핑했다.** 이 문서, `TRACE_MATRIX.md`, `UML.md`는 2026-10-13에 기존 산출물로부터 역으로 만들었다.
- **변경·형상 관리**는 개발 중 git 커밋과 동결 태그(`anomaly-eval-freeze`, `anomaly-cl-freeze`)로 했다. 이 저장소는 그 결과를 정리해 새로 올린 것이라, 당시 커밋·태그는 결과 폴더의 `env.json`에만 남아 있다. 변경 요청·승인 기록은 DESIGN 문서의 절로 남아 있다(별도 변경 관리 도구 없음).
- 표준 내용(프로세스 목적, 기대 결과)은 원문과 대조하지 않았다. 이 문서는 프로세스 이름 수준의 대응만 다룬다.
