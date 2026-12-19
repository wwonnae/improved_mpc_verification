# ASPICE V-모델 관점 추적성 + UML

> **ASPICE 준수·평가가 아니다.** 기존 산출물(명세, 결정표, 코드, 테스트, 평가 결과)을 **Automotive SPICE 4.0의 SWE 프로세스 관점으로
> 매핑**한 것이다. 모두 코드와 테스트에서 **역으로** 문서화했다. 기준 버전과 프로세스 이름의 출처는 `SWE_MAPPING.md` 첫 절에 있다.

제어·탐지 코드, 기존 테스트, `lanechange/tests/TRACEABILITY.md`는 읽기만 하고 매트릭스·그림을 만들었다.

| 파일 | 내용 | 자동 대조 |
|---|---|---|
| [SWE_MAPPING.md](SWE_MAPPING.md) | SWE.1–6 프로세스별 대응 산출물, 근거 파일:행, 갭 | — (손으로 쓴 문서) |
| [TRACE_MATRIX.md](TRACE_MATRIX.md), [trace_matrix.json](trace_matrix.json) | 양방향 추적: REQ → 설계 → 코드 → 테스트 → 평가 문서, 그리고 테스트 → REQ, 코드 → REQ. 고아 집계·범주. 이상탐지 별도 표 | `make_trace_matrix.py --check` |
| [UML.md](UML.md) | Mermaid 상태도(FSM), 시퀀스도(폐루프 1스텝), 컴포넌트도(패키지 import 그래프) | `check_uml.py` |
| `make_trace_matrix.py` | 매트릭스 생성기(연결 규칙은 머리말) | — |
| `check_uml.py` | 그림 ↔ 코드 대조 | — |

## 핵심 수치 (자동 생성 결과, `TRACE_MATRIX.md` 요약)

- REQ 대상 **54개**: SPEC 정의 53, SETTINGS_DECISION에만 정의 1(REQ-FSM-03b).
- **테스트 없는 REQ 0개**, 코드 연결 없는 REQ 0개(요구사항 커버리지 100%).
- 테스트 함수 335개(파라미터 변형 포함 518개 수집 항목) 중 REQ가 연결된 것은 91개, **REQ 없는 것은 244개**.
  - 범주: 이상탐지(REQ 체계 밖) 91(mutation 보강 테스트 포함 — DESIGN 절을 근거로 들고 REQ는 없음), improved(SPEC에 REQ 없음) 99(v3 mutation 보강 테스트 30 포함), 인프라·도구 34, 기타 20
  - 0으로 만들려고 연결을 만들지 않았다.
- `TRACEABILITY.md`에서 해석하지 못한 표기 0건, 비-REQ 행 8개(스텝 순서, 로거 스키마, golden 등).

## 이전 측정에서 비어 있던 REQ (2026-12-18 정리)

- 이전 측정은 테스트 없는 REQ 13개, 코드 연결 없는 REQ 3개, 정의 없는 REQ 1개(REQ-SIM-07)였다.
- REQ-SIM-07은 코드·계획 문서에서 인용되던 동작을 `SPEC.md` 표에 정의 행으로 올렸다. 나머지는 해당 REQ를 직접 확인하는 테스트
  (`lanechange/tests/test_req_gaps.py` 등)와, 평가 지표 계산을 모은 `lanechange/eval_metrics.py`(REQ-EVAL-01·02·04)로 채웠다.
- REQ 없는 테스트(214개)는 0으로 만들려고 연결을 만들지 않았다. improved·이상탐지는 SPEC 체계 밖이라 설계 문서 절을 근거로 든다.

## 실행 (저장소 루트, 테스트 의존성 설치 환경)

```
python docs/verification/aspice/make_trace_matrix.py           # 생성(내부에서 pytest --collect-only 호출)
python docs/verification/aspice/make_trace_matrix.py --check   # 저장본과 바이트 비교, 다르면 exit 1
python docs/verification/aspice/check_uml.py                   # 그림 ↔ 코드 대조, 다르면 exit 1
```

- 생성물은 POSIX 경로·LF 줄바꿈·정렬 순서가 고정이다. 그래서 OS가 달라도 같은 바이트가 나와야 한다. CI(ubuntu·windows)에서 두 검사를 모두 돌린다(`.github/workflows/ci.yml`).
- 테스트를 추가하거나 `TRACEABILITY.md`·SPEC·코드 주석의 REQ 인용을 바꾸면 `--check`가 실패한다. 이것은 의도된 동작이다. 생성기를 다시 돌려 차이를 확인한 뒤 함께 커밋한다.

## 검증 확인 (확인됨, 실행, 2026-10-13, 3층PC109)

- `check_uml.py`가 불일치를 잡는지, 그림을 일부러 틀린 사본 5종(스크래치)으로 확인했다. 5종 모두 exit 1이었다.
  - 전이 행 번호 변경
  - D3 가드 토큰 삭제
  - 시퀀스 순서 뒤바꿈
  - 내부 의존 화살표 추가
  - 외부 의존 삭제
- `make_trace_matrix.py --check`는 저장본 끝에 한 줄을 덧붙이자 exit 1이었고, 원래대로 되돌리자 exit 0이었다.
