# Linux 기준 재계산본

위 폴더(`lanechange/results/anomaly/<이름>/`)의 원본 결과는 Windows PC에서 만들었다. 같은 코드·같은 입력을 Linux에서 다시 계산하면
계산값 끝자리가 달라지고, I5 반복 상한에서 끊긴 근사해가 그 차이에 민감해서 몇몇 에피소드는 1 step 달라진다
(`lanechange/anomaly/DESIGN.md` §28-1). 그래서 원본은 그대로 두고, 고정 환경에서 만든 재계산본을 여기에 따로 둔다.

- **만든 방법**: `python analysis/anomaly/make_linux_reference.py lanechange/results/anomaly/<이름>`.
  입력(seed 범위, 임계값 h, 시나리오, 조합)은 원본의 `meta.json`·`thresholds.json`·`summary.json`의 meta를 그대로 쓰고,
  계산 함수도 각 스크립트의 `--check`와 같다. 원본 폴더와 파일 이름·형식이 같아서 원래 스크립트의 `--check`로 그대로 검사한다.
- **환경**(각 폴더 `env.json`): Linux x86_64(glibc 2.39), Python 3.9.25, numpy 2.0.2, scipy 1.13.1, osqp 1.1.1
  = CI ubuntu 잡과 같은 고정 조합(`lanechange/requirements-py39.txt`). 이 저장소의 첫 커밋 전에 만들어 `env.json`의 git 항목은 비어 있다.
- **확인**: 만든 직후 각 폴더를 원래 스크립트의 `--check`로 다시 계산해 전부 일치했다. 오프라인 eval과 폐루프 dev는 앞서 따로 돌린 재계산과도
  바이트 단위로 같았다(같은 환경에서 결정론적).
- **원본과의 차이**(`analysis/anomaly/compare_check.py`, 결과 분류·첫 경보 step·탐지 여부·경보 채널·지연은 모든 행에서 같음):

| 폴더 | 원본과 다른 값 |
|---|---|
| `*_threshold_a*`(5개) | 점수 끝자리(상대차 1e-14)만. 임계값 h는 원본과 같음 |
| `20261002_104836_…_it3_dev_detect_a`, `20261002_123942_…_it3_dev_detect_a` | 점수 끝자리 + lidar_dropout 3256, steer_stuck 3268이 1 step 짧음 |
| `20261002_140641_…_it3_eval_offline_dev` | 점수 끝자리 + 같은 2개 에피소드가 1 step 짧음(6개 파일 모두) + σ 불일치 0.5·5 파일의 steer_delay 3215 최대 점수가 상대 2e-7 수준 다름 → `summary.json`의 step 단위 지표(FP 1개 차이 등) 몇 개가 다름 |
| `20261002_145638_…_it3_eval_offline_eval` | 점수 끝자리 + steer_delay 4010이 1 step 짧음 → `summary.json`의 step 단위 지표 몇 개가 소수 다섯째 자리에서 다름 |
| `20261002_173407_…_it3_closed_loop_dev` | P0의 lidar_dropout 3256, steer_stuck 3268이 1 step 짧음 |

- **재계산본이 없는 폴더**:
  - `20261012_142758_3층PC109_it3_closed_loop_eval`: 원본이 Linux에서도 그대로 재현된다(재계산본 불필요).
  - `20261002_112515_…_threshold_a_sg0.05`, `20261002_112618_…_threshold_a_sg5`: 버그 수정 전 임계값(DESIGN.md §22). 지금 코드로 재현되지 않는 것이 맞다.
  - `20261001_233623_…_stage2_dev_detect_a`, `20261002_001154_…_it2_dev_detect_a`: iteration 3에서 ir_miss 채널을 넣기 전 코드의 dev 점검(DESIGN.md §18).
    지금 코드로 다시 계산하면 ir_dropout이 탐지되어 달라지는 것이 맞다.
- **보고서 수치는 원본 기준이다.** 재계산본은 Linux에서 재현 검사를 하기 위한 기준값이다.
- CI `results-check` 워크플로가 ubuntu에서는 이 재계산본을, windows에서는 원본(또는 `windows_reference/`)을 대조한다(`docs/verification/ci/check_results.py`).
- 2026-12-18부터 `--check`는 time_limit 안전망을 끄고 다시 계산하고, 패키지가 OpenBLAS 커널을 고정한다. 이 재계산본은 그 조건에서도 그대로 일치한다(CI ubuntu 확인).
