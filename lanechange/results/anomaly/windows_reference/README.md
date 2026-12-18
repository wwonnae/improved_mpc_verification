# Windows 기준 재계산본

원본 폴더(`lanechange/results/anomaly/<이름>/`)를 같은 코드·같은 입력으로 Windows에서 다시 계산한 결과다. 원본은 그대로 두고,
CI `results-check`의 windows 잡이 이 재계산본을 대조한다(`docs/verification/ci/check_results.py`). **보고서 수치는 원본 기준이다.**

- **왜 필요한가**: 같은 코드·같은 입력이라도 Windows와 Linux는 수학 라이브러리(cos·sin·tan 등)가 달라 실수값 끝자리가 다르다.
  iteration 4 결과는 Linux에서 만들었고, iteration 1·2 임계값은 그 뒤 탐지기에 채널(`max_ir_miss`)이 추가되어 지금 코드로는 열이 하나 더 나온다.
- **만든 방법**: 이 저장소의 작업 환경은 Linux라 Windows 재계산을 직접 할 수 없고, CI 아티팩트 저장소에도 접근할 수 없다. 그래서 windows 잡이
  `CHECK_DUMP_B64=1`로 불일치한 폴더의 재계산 파일(각 스크립트 `--check`가 만든 것)을 gzip·base64로 로그에 남기게 했고,
  `analysis/anomaly/make_windows_reference.py`가 그 로그에서 파일을 복원해(파일마다 sha256 확인) 원본 폴더 사본의 같은 이름 파일을 바꿨다.
  출처(워크플로 실행 번호, 잡 번호, 커밋, 러너 환경)는 각 폴더 `env.json`에 있다. 입력 기록(`meta.json`, `thresholds.json`)은 원본 그대로다.
- **재계산 조건**: `--check`는 time_limit 안전망을 끄고(`lanechange/anomaly/config.py` `use_iteration`), OpenBLAS 커널·스레드 수를 고정한다
  (`lanechange/__init__.py`). 두 조건이 없으면 같은 Windows 러너에서도 실행마다 결과가 달라지거나 CPU에 따라 달라졌다(`docs/verification/CI.md`).
- **결정론 확인**: 서로 다른 CPU의 windows 러너(AMD Family 25, Intel Family 6 Model 207)에서 두 번 만든 재계산 파일의 sha256이 모두 같았다
  (iteration 4 폴더 기준, 2026-12-18).
- **원본과의 차이**(결과 분류·총 step·탐지 여부·첫 경보·경보 채널은 모든 행에서 같다. 임계값 h도 원본과 같다):

| 폴더 | 원본과 다른 값 |
|---|---|
| `20261001_233358_…_stage2_threshold_a`, `20261002_001000_…_it2_threshold_a` | `max_ir_miss` 열이 추가됨(iteration 3에서 탐지기에 채널 추가, 값은 모두 0.0). 나머지 열은 같음 |
| `20261218_…_it4_threshold_a`(σ 1.0·0.05·5.0) | 400행 중 16–17행의 최대 점수·최대 ψ·최대 fg 끝자리 |
| `20261218_123125_…_it4_dev_detect_a` | 1,100행 중 10행의 최대 점수 끝자리 |
| `20261218_124450_…_it4_eval_offline_dev`, `20261218_125835_…_it4_eval_offline_eval` | 파일마다 1,100행 중 9–31행의 최대 점수 끝자리, `summary.json`의 step 단위 AP와 그 신뢰구간(상대 1e-9 수준) |

- **재계산본이 없는 폴더**: Windows에서 원본이 그대로 재현되는 폴더(iteration 3 전부, iteration 4 폐루프 2개)와 대조하지 않는 4개 폴더(`linux_reference/README.md` 참고).
