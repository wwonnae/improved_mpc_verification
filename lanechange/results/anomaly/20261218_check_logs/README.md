# 2026-12-18 재확인 기록 (Linux)

저장된 이상탐지 결과(Windows PC에서 생성)를 이 저장소의 코드로 Linux에서 다시 계산해 대조한 기록이다.
해석은 `lanechange/anomaly/DESIGN.md` §27, §28, §28-1, §28-2에 있다.

## 환경

- 기본: Linux x86_64(glibc 2.39), Python 3.9.25, numpy 2.0.2, scipy 1.13.1, osqp 1.1.1(= CI 고정 조합, `lanechange/requirements-py39.txt`)
- 예외: `original_on_linux/20261012_142758_3층PC109_it3_closed_loop_eval_py313.log`만 Python 3.13.18, numpy 2.5.3, scipy 1.18.1, osqp 1.1.3
- 실행 중 같은 머신에서 다른 무거운 작업은 하지 않았다.

## 파일

- `original_on_linux/`: 원본 결과 폴더 전부(15개)를 원래 스크립트의 `--check`로 Linux에서 대조한 출력.
  `_P0_rerun`은 `--check-only P0`로 다시 돌린 것.
- `linux_reference_build/`: Linux 기준 재계산본(`../linux_reference/`)을 만든 로그(`gen_*`)와, 만든 직후 원래 스크립트의 `--check`로
  다시 대조한 로그(`check_*`).
- `offline_eval_compare.log`, `cl_dev_compare.log`: `analysis/anomaly/compare_check.py`로 원본과 재계산 결과를 열별로 나눠 비교한 결과.
- `check_results_linux.log`: `docs/verification/ci/check_results.py --os linux` 출력(11/11 일치, CI ubuntu 잡과 같은 대조).
- `ulp_sensitivity.log`: `analysis/anomaly/ulp_sensitivity.py` 출력. 1 step 달라진 에피소드 3개가 계산값 끝자리에 민감한지, 어디서 갈라지는지 본 실험.

## 요약

- 원본 15개 중 Linux에서 그대로 일치한 것은 폐루프 eval 1개다(Python 3.9와 3.13 모두).
- 나머지 중 10개는 계산값 끝자리 차이(상대 1e-14), 그리고 그 차이에 민감한 에피소드 몇 개의 1 step 차이뿐이다.
  결과 분류, 첫 경보 step, 탐지 여부, 경보 채널, 지연은 모두 같다. 이 10개는 Linux 기준 재계산본을 만들었고, 재계산본은 `--check`로 전부 일치했다.
- 4개는 지금 코드로 재현되지 않는 것이 맞는 기록이다: 버그 수정 전 임계값 2개(DESIGN.md §22),
  ir_miss 채널을 넣기 전 코드의 dev 점검 2개(DESIGN.md §18, 지금 코드는 ir_dropout을 탐지함).
- 1 step 차이의 원인: 차량 상태를 1 ulp 옮기기만 해도 저장본과 같은 길이가 나온다. 조향이 처음 갈라지는 곳은 I5 반복 상한(972)에
  걸려 근사해를 쓴 solve이고, 그 근사해가 입력 끝자리에 따라 0.2–1° 달라진다(DESIGN.md §28-1). 코드는 고치지 않았다(백로그 후보 17).
