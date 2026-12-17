<!-- 자동 생성: make_coverage_tables.py, coverage 7.10.7, branch=True, 측정 시각 2026-12-18T02:16:58.378908 -->

## 패키지 × 분류 요약

| 패키지 | 분류 | 모듈 수 | 구문 (커버/전체) | 구문 % | 분기 (커버/전체) | 분기 % |
|---|---|---:|---:|---:|---:|---:|
| (기타) | 라이브러리 | 1 | 7/7 | 100.0% | 0/0 | — |
| anomaly | 라이브러리 | 6 | 534/574 | 93.0% | 148/166 | 89.2% |
| anomaly | 실행 스크립트 | 7 | 846/1293 | 65.4% | 229/370 | 61.9% |
| baseline | 라이브러리 | 15 | 864/937 | 92.2% | 187/222 | 84.2% |
| baseline | 실행 스크립트 | 1 | 43/48 | 89.6% | 5/10 | 50.0% |
| improved | 라이브러리 | 5 | 606/654 | 92.7% | 151/190 | 79.5% |
| improved | 실행 스크립트 | 4 | 0/695 | 0.0% | 0/154 | 0.0% |
| **라이브러리 합계** | | 27 | 2011/2172 | 92.6% | 486/578 | 84.1% |
| **실행 스크립트 합계** | | 12 | 889/2036 | 43.7% | 234/534 | 43.8% |
| **전체** | | 39 | 2900/4208 | 68.9% | 720/1112 | 64.7% |

## 모듈별

| 모듈 | 분류 | 구문 (커버/전체) | 구문 % | 분기 (커버/전체) | 분기 % | 미커버 분기 수 |
|---|---|---:|---:|---:|---:|---:|
| `lanechange/conftest.py` | 라이브러리 | 7/7 | 100.0% | 0/0 | — | 0 |
| `lanechange/anomaly/common.py` | 라이브러리 | 51/75 | 68.0% | 7/12 | 58.3% | 5 |
| `lanechange/anomaly/config.py` | 라이브러리 | 30/30 | 100.0% | 4/4 | 100.0% | 0 |
| `lanechange/anomaly/detector_a.py` | 라이브러리 | 142/142 | 100.0% | 48/48 | 100.0% | 0 |
| `lanechange/anomaly/faults.py` | 라이브러리 | 127/131 | 96.9% | 48/52 | 92.3% | 4 |
| `lanechange/anomaly/runner.py` | 라이브러리 | 163/175 | 93.1% | 39/48 | 81.2% | 9 |
| `lanechange/anomaly/scenarios.py` | 라이브러리 | 21/21 | 100.0% | 2/2 | 100.0% | 0 |
| `lanechange/anomaly/benchmark_detector_timing.py` | 스크립트 | 133/206 | 64.6% | 27/50 | 54.0% | 23 |
| `lanechange/anomaly/calibrate_a.py` | 스크립트 | 0/64 | 0.0% | 0/10 | 0.0% | 10 |
| `lanechange/anomaly/closed_loop.py` | 스크립트 | 378/425 | 88.9% | 117/138 | 84.8% | 21 |
| `lanechange/anomaly/dev_detect.py` | 스크립트 | 22/103 | 21.4% | 1/20 | 5.0% | 19 |
| `lanechange/anomaly/dev_detect_a.py` | 스크립트 | 0/6 | 0.0% | 0/4 | 0.0% | 4 |
| `lanechange/anomaly/eval_offline.py` | 스크립트 | 313/426 | 73.5% | 84/142 | 59.2% | 58 |
| `lanechange/anomaly/run_fault_dev.py` | 스크립트 | 0/63 | 0.0% | 0/6 | 0.0% | 6 |
| `lanechange/baseline/collision.py` | 라이브러리 | 34/35 | 97.1% | 11/12 | 91.7% | 1 |
| `lanechange/baseline/config.py` | 라이브러리 | 58/58 | 100.0% | 0/0 | — | 0 |
| `lanechange/baseline/envinfo.py` | 라이브러리 | 41/67 | 61.2% | 0/10 | 0.0% | 10 |
| `lanechange/baseline/fsm.py` | 라이브러리 | 47/47 | 100.0% | 22/22 | 100.0% | 0 |
| `lanechange/baseline/lateral.py` | 라이브러리 | 22/22 | 100.0% | 4/4 | 100.0% | 0 |
| `lanechange/baseline/logger.py` | 라이브러리 | 35/36 | 97.2% | 11/12 | 91.7% | 1 |
| `lanechange/baseline/longitudinal.py` | 라이브러리 | 6/6 | 100.0% | 2/2 | 100.0% | 0 |
| `lanechange/baseline/metrics.py` | 라이브러리 | 26/26 | 100.0% | 6/6 | 100.0% | 0 |
| `lanechange/baseline/mpc.py` | 라이브러리 | 170/170 | 100.0% | 36/36 | 100.0% | 0 |
| `lanechange/baseline/postprocess.py` | 라이브러리 | 17/17 | 100.0% | 0/0 | — | 0 |
| `lanechange/baseline/runner.py` | 라이브러리 | 148/169 | 87.6% | 36/52 | 69.2% | 16 |
| `lanechange/baseline/sensors.py` | 라이브러리 | 77/77 | 100.0% | 20/22 | 90.9% | 2 |
| `lanechange/baseline/summary.py` | 라이브러리 | 116/120 | 96.7% | 37/40 | 92.5% | 3 |
| `lanechange/baseline/vehicle.py` | 라이브러리 | 21/21 | 100.0% | 0/0 | — | 0 |
| `lanechange/baseline/world.py` | 라이브러리 | 46/66 | 69.7% | 2/4 | 50.0% | 2 |
| `lanechange/baseline/run.py` | 스크립트 | 43/48 | 89.6% | 5/10 | 50.0% | 5 |
| `lanechange/improved/config.py` | 라이브러리 | 13/13 | 100.0% | 0/0 | — | 0 |
| `lanechange/improved/lateral.py` | 라이브러리 | 23/23 | 100.0% | 4/4 | 100.0% | 0 |
| `lanechange/improved/mpc.py` | 라이브러리 | 341/341 | 100.0% | 86/88 | 97.7% | 2 |
| `lanechange/improved/runner.py` | 라이브러리 | 201/249 | 80.7% | 54/90 | 60.0% | 36 |
| `lanechange/improved/sensors.py` | 라이브러리 | 28/28 | 100.0% | 7/8 | 87.5% | 1 |
| `lanechange/improved/run_dev_ablation.py` | 스크립트 | 0/136 | 0.0% | 0/32 | 0.0% | 32 |
| `lanechange/improved/run_dev_i5_ablation.py` | 스크립트 | 0/140 | 0.0% | 0/34 | 0.0% | 34 |
| `lanechange/improved/run_eval.py` | 스크립트 | 0/170 | 0.0% | 0/34 | 0.0% | 34 |
| `lanechange/improved/run_eval_v2.py` | 스크립트 | 0/249 | 0.0% | 0/54 | 0.0% | 54 |

## 미커버 분기 목록 — 라이브러리 모듈

`행A→행B`: 행A의 판단에서 행B로 가는 경로가 테스트 중 한 번도 실행되지 않음(`exit` = 함수 종료).

- `lanechange/anomaly/common.py` (5): 81→82, 81→86, 89→90, 89→91, 98→99
- `lanechange/anomaly/faults.py` (4): 86→87, 133→135, 148→153, 205→208
- `lanechange/anomaly/runner.py` (9): 95→98, 132→279, 185→186, 242→243, 244→245, 247→248, 250→253, 274→275, 279→280
- `lanechange/baseline/collision.py` (1): 38→39
- `lanechange/baseline/envinfo.py` (10): 31→32, 31→36, 34→35, 34→36, 59→63, 59→69, 69→71, 69→72, 94→95, 94→96
- `lanechange/baseline/logger.py` (1): 28→29
- `lanechange/baseline/runner.py` (16): 111→244, 117→124, 140→141, 151→152, 153→154, 166→168, 168→169, 168→170, 174→175, 189→190, 194→195, 213→214, 215→216, 218→221, 239→240, 244→245
- `lanechange/baseline/sensors.py` (2): 74→76, 87→79
- `lanechange/baseline/summary.py` (3): 193→194, 197→198, 200→201
- `lanechange/baseline/world.py` (2): 51→55, 53→51
- `lanechange/improved/mpc.py` (2): 413→418, 480→484
- `lanechange/improved/runner.py` (36): 88→89, 88→90, 94→exit, 94→95, 148→363, 175→176, 188→189, 190→191, 192→193, 196→197, 198→205, 206→207, 206→212, 213→214, 222→223, 226→233, 228→229, 230→231, 241→243, 243→244, 243→245, 248→249, 261→262, 267→268, 273→274, 283→284, 284→285, 284→287, 287→288, 287→294, 333→334, 335→336, 338→341, 343→344, 358→359, 363→364
- `lanechange/improved/sensors.py` (1): 47→41

## 미커버 분기 수 — 실행 스크립트

행 단위 목록은 coverage.json에 있다(약 1.4 MB라 저장소에 넣지 않음 — COVERAGE.md의 재생성 명령으로 다시 만든다).

- `lanechange/anomaly/benchmark_detector_timing.py`: 23/50
- `lanechange/anomaly/calibrate_a.py`: 10/10
- `lanechange/anomaly/closed_loop.py`: 21/138
- `lanechange/anomaly/dev_detect.py`: 19/20
- `lanechange/anomaly/dev_detect_a.py`: 4/4
- `lanechange/anomaly/eval_offline.py`: 58/142
- `lanechange/anomaly/run_fault_dev.py`: 6/6
- `lanechange/baseline/run.py`: 5/10
- `lanechange/improved/run_dev_ablation.py`: 32/32
- `lanechange/improved/run_dev_i5_ablation.py`: 34/34
- `lanechange/improved/run_eval.py`: 34/34
- `lanechange/improved/run_eval_v2.py`: 54/54
