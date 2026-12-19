<!-- 자동 생성: make_coverage_tables.py, coverage 7.18.0, branch=True, 측정 시각 2026-12-19T16:50:24.958416 -->

## 패키지 × 분류 요약

| 패키지 | 분류 | 모듈 수 | 구문 (커버/전체) | 구문 % | 분기 (커버/전체) | 분기 % |
|---|---|---:|---:|---:|---:|---:|
| (기타) | 라이브러리 | 3 | 81/81 | 100.0% | 24/24 | 100.0% |
| anomaly | 라이브러리 | 6 | 592/592 | 100.0% | 170/170 | 100.0% |
| anomaly | 실행 스크립트 | 7 | 849/1299 | 65.4% | 231/370 | 62.4% |
| baseline | 라이브러리 | 15 | 938/938 | 100.0% | 224/224 | 100.0% |
| baseline | 실행 스크립트 | 1 | 43/48 | 89.6% | 5/10 | 50.0% |
| improved | 라이브러리 | 6 | 835/835 | 100.0% | 222/222 | 100.0% |
| improved | 실행 스크립트 | 5 | 0/801 | 0.0% | 0/182 | 0.0% |
| **라이브러리 합계** | | 30 | 2446/2446 | 100.0% | 640/640 | 100.0% |
| **실행 스크립트 합계** | | 13 | 892/2148 | 41.5% | 236/562 | 42.0% |
| **전체** | | 43 | 3338/4594 | 72.7% | 876/1202 | 72.9% |

## 모듈별

| 모듈 | 분류 | 구문 (커버/전체) | 구문 % | 분기 (커버/전체) | 분기 % | 미커버 분기 수 |
|---|---|---:|---:|---:|---:|---:|
| `lanechange/__init__.py` | 라이브러리 | 5/5 | 100.0% | 2/2 | 100.0% | 0 |
| `lanechange/conftest.py` | 라이브러리 | 7/7 | 100.0% | 0/0 | — | 0 |
| `lanechange/eval_metrics.py` | 라이브러리 | 69/69 | 100.0% | 22/22 | 100.0% | 0 |
| `lanechange/anomaly/common.py` | 라이브러리 | 84/84 | 100.0% | 16/16 | 100.0% | 0 |
| `lanechange/anomaly/config.py` | 라이브러리 | 39/39 | 100.0% | 4/4 | 100.0% | 0 |
| `lanechange/anomaly/detector_a.py` | 라이브러리 | 142/142 | 100.0% | 48/48 | 100.0% | 0 |
| `lanechange/anomaly/faults.py` | 라이브러리 | 131/131 | 100.0% | 52/52 | 100.0% | 0 |
| `lanechange/anomaly/runner.py` | 라이브러리 | 175/175 | 100.0% | 48/48 | 100.0% | 0 |
| `lanechange/anomaly/scenarios.py` | 라이브러리 | 21/21 | 100.0% | 2/2 | 100.0% | 0 |
| `lanechange/anomaly/benchmark_detector_timing.py` | 스크립트 | 134/206 | 65.0% | 28/50 | 56.0% | 22 |
| `lanechange/anomaly/calibrate_a.py` | 스크립트 | 0/65 | 0.0% | 0/10 | 0.0% | 10 |
| `lanechange/anomaly/closed_loop.py` | 스크립트 | 380/426 | 89.2% | 118/138 | 85.5% | 20 |
| `lanechange/anomaly/dev_detect.py` | 스크립트 | 22/104 | 21.2% | 1/20 | 5.0% | 19 |
| `lanechange/anomaly/dev_detect_a.py` | 스크립트 | 0/6 | 0.0% | 0/4 | 0.0% | 4 |
| `lanechange/anomaly/eval_offline.py` | 스크립트 | 313/429 | 73.0% | 84/142 | 59.2% | 58 |
| `lanechange/anomaly/run_fault_dev.py` | 스크립트 | 0/63 | 0.0% | 0/6 | 0.0% | 6 |
| `lanechange/baseline/collision.py` | 라이브러리 | 35/35 | 100.0% | 12/12 | 100.0% | 0 |
| `lanechange/baseline/config.py` | 라이브러리 | 58/58 | 100.0% | 0/0 | — | 0 |
| `lanechange/baseline/envinfo.py` | 라이브러리 | 67/67 | 100.0% | 10/10 | 100.0% | 0 |
| `lanechange/baseline/fsm.py` | 라이브러리 | 48/48 | 100.0% | 24/24 | 100.0% | 0 |
| `lanechange/baseline/lateral.py` | 라이브러리 | 22/22 | 100.0% | 4/4 | 100.0% | 0 |
| `lanechange/baseline/logger.py` | 라이브러리 | 36/36 | 100.0% | 12/12 | 100.0% | 0 |
| `lanechange/baseline/longitudinal.py` | 라이브러리 | 6/6 | 100.0% | 2/2 | 100.0% | 0 |
| `lanechange/baseline/metrics.py` | 라이브러리 | 26/26 | 100.0% | 6/6 | 100.0% | 0 |
| `lanechange/baseline/mpc.py` | 라이브러리 | 170/170 | 100.0% | 36/36 | 100.0% | 0 |
| `lanechange/baseline/postprocess.py` | 라이브러리 | 17/17 | 100.0% | 0/0 | — | 0 |
| `lanechange/baseline/runner.py` | 라이브러리 | 169/169 | 100.0% | 52/52 | 100.0% | 0 |
| `lanechange/baseline/sensors.py` | 라이브러리 | 77/77 | 100.0% | 22/22 | 100.0% | 0 |
| `lanechange/baseline/summary.py` | 라이브러리 | 120/120 | 100.0% | 40/40 | 100.0% | 0 |
| `lanechange/baseline/vehicle.py` | 라이브러리 | 21/21 | 100.0% | 0/0 | — | 0 |
| `lanechange/baseline/world.py` | 라이브러리 | 66/66 | 100.0% | 4/4 | 100.0% | 0 |
| `lanechange/baseline/run.py` | 스크립트 | 43/48 | 89.6% | 5/10 | 50.0% | 5 |
| `lanechange/improved/config.py` | 라이브러리 | 18/18 | 100.0% | 0/0 | — | 0 |
| `lanechange/improved/lateral.py` | 라이브러리 | 24/24 | 100.0% | 4/4 | 100.0% | 0 |
| `lanechange/improved/mpc.py` | 라이브러리 | 363/363 | 100.0% | 96/96 | 100.0% | 0 |
| `lanechange/improved/qp_refine.py` | 라이브러리 | 154/154 | 100.0% | 26/26 | 100.0% | 0 |
| `lanechange/improved/runner.py` | 라이브러리 | 248/248 | 100.0% | 88/88 | 100.0% | 0 |
| `lanechange/improved/sensors.py` | 라이브러리 | 28/28 | 100.0% | 8/8 | 100.0% | 0 |
| `lanechange/improved/run_dev_ablation.py` | 스크립트 | 0/136 | 0.0% | 0/32 | 0.0% | 32 |
| `lanechange/improved/run_dev_i5_ablation.py` | 스크립트 | 0/140 | 0.0% | 0/34 | 0.0% | 34 |
| `lanechange/improved/run_eval.py` | 스크립트 | 0/170 | 0.0% | 0/34 | 0.0% | 34 |
| `lanechange/improved/run_eval_v2.py` | 스크립트 | 0/249 | 0.0% | 0/54 | 0.0% | 54 |
| `lanechange/improved/run_eval_v3.py` | 스크립트 | 0/106 | 0.0% | 0/28 | 0.0% | 28 |

## 미커버 분기 목록 — 라이브러리 모듈

`행A→행B`: 행A의 판단에서 행B로 가는 경로가 테스트 중 한 번도 실행되지 않음(`exit` = 함수 종료).


## 미커버 분기 수 — 실행 스크립트

행 단위 목록은 coverage.json에 있다(약 1.4 MB라 저장소에 넣지 않음 — COVERAGE.md의 재생성 명령으로 다시 만든다).

- `lanechange/anomaly/benchmark_detector_timing.py`: 22/50
- `lanechange/anomaly/calibrate_a.py`: 10/10
- `lanechange/anomaly/closed_loop.py`: 20/138
- `lanechange/anomaly/dev_detect.py`: 19/20
- `lanechange/anomaly/dev_detect_a.py`: 4/4
- `lanechange/anomaly/eval_offline.py`: 58/142
- `lanechange/anomaly/run_fault_dev.py`: 6/6
- `lanechange/baseline/run.py`: 5/10
- `lanechange/improved/run_dev_ablation.py`: 32/32
- `lanechange/improved/run_dev_i5_ablation.py`: 34/34
- `lanechange/improved/run_eval.py`: 34/34
- `lanechange/improved/run_eval_v2.py`: 54/54
- `lanechange/improved/run_eval_v3.py`: 28/28
