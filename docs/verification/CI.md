# CI — 전체 단위 테스트 + golden(폐루프 SIL 회귀) + 검증 산출물 대조

워크플로: `.github/workflows/ci.yml`. push·PR마다 `{ubuntu-24.04, windows-2025} × Python 3.9`로 실행한다(`fail-fast: false`).
실행 결과는 저장소의 GitHub Actions 탭에서 본다.

## 실행 내용

| 단계 | 명령 | 비고 |
|---|---|---|
| 설치 | `pip install -r lanechange/requirements-py39.txt` | 노트북 고정 조합 그대로(numpy 2.0.2, scipy 1.13.1, osqp 1.1.1, pytest 8.4.2) |
| 환경 기록 | `platform`, `pip freeze` → `ci-out/env.txt` | |
| 단위 테스트 | `pytest lanechange/tests lanechange/anomaly/tests -p time_limit_monitor` → `ci-out/junit.xml`, `ci-out/time_limit_log.json` | 수집된 테스트는 하나도 빼지 않는다 |
| golden | `python -m lanechange.tests.check_golden` → `ci-out/golden.txt` | 단위 테스트가 실패해도 실행한다(`if: always()`). golden 기준값은 읽기만 하고 `generate_golden`은 실행하지 않는다 |
| 추적 매트릭스 대조 | `python docs/verification/aspice/make_trace_matrix.py --check` | 저장된 `TRACE_MATRIX.md`·`trace_matrix.json`이 그 OS에서 다시 생성한 결과와 바이트 단위로 같은지 본다. 생성물은 `.gitattributes`로 LF 체크아웃 |
| UML 대조 | `python docs/verification/aspice/check_uml.py` | 상태도·시퀀스도·컴포넌트도 ↔ 코드 |
| 안전 수치표 대조 | `python docs/verification/safety/make_safety_tables.py --check` | 저장된 평가 CSV로 FMEA·FTTI 수치표를 다시 계산해 바이트 비교(평가 재실행 아님) |
| mutation 도구 자체 테스트 | `python -m pytest docs/verification/mutation/test_mutate.py` | 변이 생성·적용·층 실행기 자체 테스트. 전체 변이 실행은 CI에서 하지 않는다(약 1시간, 타임아웃 판정이 러너 부하에 묶임 — PREREGISTRATION §9) |
| mutation 수치표 대조 | `python docs/verification/mutation/make_mutation_tables.py --check` | 저장된 `raw/*.json`·`equivalence.json`으로 `MUTATION_TABLES.md`를 다시 만들어 바이트 비교(변이 재실행 아님) |
| mutation v3 수치표·생존 분류 대조 | `make_mutation_tables_v3.py --check`, `build_equiv_v3.py --check` | 3·4차 원자료로 `MUTATION_TABLES_V3.md`를, 현재 `qp_refine.py`·`mpc.py`로 `equivalence_v3.json`을 다시 만들어 비교(대상 코드가 바뀌면 실패해 재분류가 필요함을 알린다) |
| 로그 보관 | `ci-out/`를 OS별 artifact로 업로드 | 실패해도 업로드한다 |

- golden 이후 다섯 대조 단계는 모두 `if: always()`라 앞 단계가 실패해도 실행된다. 각 단계는 `tee`로 파이프하지만 `exit ${PIPESTATUS[0]}`로 원래 명령의 종료 코드를 돌려준다.
- 단위 테스트 단계의 환경: `PYTHONPATH=docs/verification/ci`(time_limit_monitor 위치), `TIME_LIMIT_LOG=ci-out/time_limit_log.json`, `PYTHONUTF8=1`, `PYTHONIOENCODING=utf-8`.
  `PYTHONUTF8=1`은 요구사항 파일의 한글 주석과 한글 출력 때문에 둔다(Windows 기본 코드페이지로 읽으면 실패한다).
- **결정론 테스트 fixture**: 두 실행을 비트 단위로 비교하는 테스트는 `lanechange/conftest.py`의 `i5_time_limit_off` fixture로 I5 time_limit을 1e10으로 끈 상태에서 실행된다
  (제품 설정 0.045 s는 그대로). 이유와 근거는 [ci/TIME_LIMIT.md](ci/TIME_LIMIT.md).

**대조 단계가 실패했을 때(저장소 루트에서 실행, 실패 로그 끝 줄에도 같은 명령이 출력된다)**:

- 추적 매트릭스: `python docs/verification/aspice/make_trace_matrix.py && git diff -- docs/verification/aspice/TRACE_MATRIX.md docs/verification/aspice/trace_matrix.json`
  — 재생성한 뒤 차이가 의도한 변경(테스트 추가, REQ 인용 변경 등)인지 확인하고, 생성물을 함께 커밋한다.
- 안전 수치표: `python docs/verification/safety/make_safety_tables.py && git diff -- docs/verification/safety/SAFETY_TABLES.md docs/verification/safety/safety_numbers.json`
  — 입력 결과 CSV나 FMEA.md의 time_limit 표기가 바뀌었는지 먼저 확인한다(결과 폴더는 원래 바뀌면 안 된다).
- UML: 그림은 손으로 쓴 문서라 자동 재생성이 없다. 실패 목록대로 `docs/verification/aspice/UML.md`를 코드에 맞게 고친 뒤 `python docs/verification/aspice/check_uml.py`로 다시 확인한다.
- mutation 수치표: `python docs/verification/mutation/make_mutation_tables.py && git diff -- docs/verification/mutation/MUTATION_TABLES.md`
  — 원자료(`raw/*.json`)나 `equivalence.json`이 바뀌었는지 먼저 확인한다. 원자료는 실행 기록이라 원래 바뀌면 안 된다.
- mutation 도구 자체 테스트: 실패한 테스트를 로컬에서 `python -m pytest docs/verification/mutation/test_mutate.py -q`로 재현한다.

## 제외 판단

- **제외한 pytest 테스트: 0개.** 계산 시간의 **절대값**을 판정하는 테스트가 없다. 시간 관련 단언은 모두 환경과 무관한 형태다
  (자기 일관성: step 시간 ≥ MPC 시간, 기록값끼리 일치 / 상수: 예산 50 ms / 0보다 큼 / 기록 길이).
- `test_envinfo.py`는 Windows 전원 API(`powercfg`, 레지스트리, `GetSystemPowerStatus`)를 쓴다. 하지만 `envinfo.py`가 실패 시 `"unknown"`/`"감지 불가"`를 돌려주게 되어 있고,
  테스트는 형식과 논리 관계만 본다. 그래서 Linux에서도 통과한다.
- **CI에서 실행하지 않는 것**: 계산 시간 측정 스크립트(`anomaly/benchmark_detector_timing.py` 등). 공식 계산 시간은 노트북(DESKTOP-MDCKRJS) + AC 전원 + 최고 성능 조건에서만 유효하고,
  공유 vCPU 러너의 시간은 그 조건이 아니다. 이 파일들은 pytest 테스트가 아니라 스크립트라서 원래 수집되지 않는다. 100 에피소드 단위 평가 스크립트도 CI에 넣지 않았다.

## OSQP time_limit 기록 (`docs/verification/ci/time_limit_monitor.py`)

improved v2 MPC는 반복 상한(972)과 함께 OSQP `time_limit = 0.045 s`(벽시계)를 안전망으로 둔다(`improved/config.py`). 느린 러너에서는 이 안전망이 발동해 해가 달라질 수 있다.

- 플러그인은 `ImprovedMPC.solve`를 감싸 반환값의 `time_limit_hit`만 읽는다. **테스트 결과를 바꾸지 않는다.** 실패는 실패로 남고, 어느 테스트에서 몇 번 발동했는지를
  `ci-out/time_limit_log.json`, 콘솔, GitHub 주석에 남긴다. 실패한 테스트에서 발동했으면 `::error`, 통과한 테스트에서 발동했으면 `::warning`이다.
- `time_limit_hit`는 status 문자열이 아니라 지문 규칙(`improved/mpc.py` `time_limit_fingerprint`)으로 판정한다. 시간으로 끊긴 solve가 `"solved"`·`"solved inaccurate"`로도
  보고되기 때문이다([ci/TIME_LIMIT.md](ci/TIME_LIMIT.md) §3).
- 테스트가 설정값을 일부러 바꿔 발동시키는 경우(`test_i5_time_limit_safety_net_reachable` 등)는 인스턴스 생성 시점의 설정값이 기본값과 다르다. 이런 발동은 "의도적"으로 따로 센다.
- baseline MPC(golden 대상)에는 time_limit이 없다. 따라서 golden은 이 요인의 영향을 받지 않는다.

## 러너 이미지 고정

`ubuntu-latest`·`windows-latest`는 가리키는 이미지가 바뀌고, 새 이미지의 Python 3.9 제공 여부를 미리 확인할 수 없다. 그래서 `ubuntu-24.04`·`windows-2025`로 고정했다.
이미지가 바뀌어 실패하면 같은 커밋을 다른 OS 결과와 비교해 원인(OS·수치 라이브러리 차이 vs 코드 변경)을 먼저 가린다:
ubuntu만 실패하면 OS·수치 라이브러리 차이, 두 OS 모두 실패하면 코드 변경을 먼저 의심한다.

## 결과 재현 대조 (`results-check` 워크플로)

저장된 이상탐지 결과 폴더를 그 결과를 만든 스크립트의 `--check`로 다시 계산해 바이트 단위로 대조한다(허용오차 없음).
실행 시간이 길어 `tests-and-golden`과 분리했다. 대상 목록과 실행은 `docs/verification/ci/check_results.py`.

같은 코드·같은 입력이라도 실수값 끝자리가 실행 환경에 따라 달라지는 원인이 셋 있었고, 각각 다음처럼 다룬다.

| 원인 | 영향 | 처리 |
|---|---|---|
| 벽시계 기준 안전망(OSQP `time_limit`, 45 ms)이 느린 러너에서 발동 | 같은 러너에서도 실행마다 결과가 바뀜(windows 러너에서 최대 solve 127 ms, 발동 수십 회 관찰) | `--check` 재계산은 안전망을 끄고 한다(`lanechange/anomaly/config.py` `use_iteration`). 일치하면 원본에서도 발동이 없었다는 뜻이다 |
| OpenBLAS가 CPU마다 다른 계산 커널을 고름(v3 I6의 LU 분해·행렬 곱) | 같은 OS라도 CPU가 다르면 v3 결과 끝자리가 다름 | 패키지가 커널(Haswell)·스레드 수(1)를 고정(`lanechange/__init__.py`, `docs/design/DESIGN_IMPROVED_V3.md` §6) |
| OS 수학 라이브러리(cos·sin·tan 등) 차이 | Windows와 Linux의 탐지 점수 끝자리가 다름 | 원본은 그대로 두고 OS별 기준 재계산본을 대조: `linux_reference/`(Linux에서 만듦), `windows_reference/`(Windows CI 로그에서 만듦, `analysis/anomaly/make_windows_reference.py`) |

- 대조 대상: `<os>_reference/<폴더>`가 있으면 그것, 없으면 원본.
- 재계산본과 원본의 차이는 어느 열이 다른지까지 기록한다(각 reference 폴더의 README). 결과 분류·경보 step 같은 판정 값이 다른지 따로 확인한다.
- 지금 코드로 재현되지 않는 것이 맞는 4개(버그 수정 전 임계값, ir_miss 채널 추가 전 dev 점검)는 대조하지 않는다.
- 보고 수치는 원본 기준이다.
- **CI 확인(2026-12-18, 커밋 `ebc6927`, 실행 50288847697)**: ubuntu-24.04 19/19, windows-2025 19/19 일치.

## 로컬 확인 (확인됨, 실행, 2026-12-18 · 테스트 수와 time_limit 집계는 2026-12-19 다시 실행)

Linux, Python 3.9.25, numpy 2.0.2 / scipy 1.13.1 / osqp 1.1.1 / pytest 8.4.2(CI와 같은 고정 조합), CI와 같은 명령:
- 단위 테스트 **519 passed**, 0 skipped. improved MPC solve 12,653회 중 기본 설정의 time_limit 발동 **0회**, 의도적 발동 103회(설정을 바꾼 테스트 3개, 모두 통과).
- golden **6/6 PASS**(조향각 최대 차이 0.000000 rad).
- 추적 매트릭스·UML·안전 수치표·mutation 수치표 대조 모두 일치, mutation 도구 자체 테스트 35 passed(2026-12-19, v3 대상 3개 추가 뒤).
- 결과 재현 대조(`check_results.py --os linux`): 19/19 일치(iteration 3: 재계산본 10개 + 원본 폐루프 eval, iteration 4: 원본 8개). iteration 3 11개는 앞서 확인했고 iteration 4 8개는 `--only it4`로 확인했다.
