# 안전 분석: FMEA · FTTI 근사

> **ISO 26262·AIAG-VDA FMEA의 용어와 틀을 빌려 시뮬레이션 결과를 정리한 것이며, 표준 준수나 안전 인증이 아니다.**
> **대상은 시뮬레이션에서 주입한 고장 9종이다**(`lanechange/anomaly/faults.py:30-40`). 여기에 비주입 이상 2가지(가설 고장 모드 MPC time_limit, 정상 좌측 장애물 충돌)를 더했다.

작업 2026-10-13, 3층PC109(이상탐지 iteration 3 결과 기준). 2026-12-18에 입력을 iteration 4 결과(기준 제어기 v3, 오프라인 seed 8000–8099,
폐루프 seed 9000–9099, `lanechange/anomaly/DESIGN.md` §31)로 바꿔 수치표를 다시 만들었다. 이 분석을 위해 평가를 다시 실행하지 않았고 저장된 결과 CSV만 읽었다.
iteration 3 기준 수치표는 git 이력에 남아 있다.

| 파일 | 내용 |
|---|---|
| [FMEA.md](FMEA.md) | 척도 정의(결과 심각도(시뮬레이션), O 해당 없음, D는 탐지율과 폐루프 결과, RPN·AP 미계산 이유), FMEA 표 11행, 권고 조치(backlog 후보 13) |
| [FTTI.md](FTTI.md) | 필요한 스텝이 결과 파일에 있는지 확인, FTTI·FDTI·FRTI 근사 정의, 데이터 없음 항목, 한계 |
| [SAFETY_TABLES.md](SAFETY_TABLES.md), [safety_numbers.json](safety_numbers.json) | 모든 수치(T0–T10). 자동 생성이며 손으로 고치지 않는다 |
| `make_safety_tables.py` | 결과 CSV → 수치표. `--check`로 다시 계산해 바이트 비교한다. summary.json과도 교차 대조한다 |

## 실행 (저장소 루트)

```
python docs/verification/safety/make_safety_tables.py          # 생성
python docs/verification/safety/make_safety_tables.py --check  # 재계산 대조, 다르면 exit 1 + 재생성 명령 출력
```

- 입력(폐루프 `episodes_P0·P1_A·P2_A.csv`·`diag_timing.csv`·`meta.json`·`summary.json`, 오프라인 `episodes_A.csv`·`summary.json`)은 모두 git 추적 파일이다. 그래서 CI(ubuntu·windows)에서도 같은 입력으로 `--check`를 돌린다.
- 생성물은 LF 줄바꿈·정렬 고정이다. `.gitattributes`로 LF 체크아웃을 지정했다.
- 생성기는 pytest나 lanechange import 없이 CSV·JSON과 코드 상수(ast로 읽음)만 읽는다.
