"""저장된 이상탐지 결과 폴더를 각 스크립트의 `--check`로 다시 계산해 대조한다(CI `results-check` 워크플로).

iteration 1~3 저장 결과는 Windows PC에서 만들었다. Linux에서는 계산값 끝자리 차이로 일부 값이 달라지므로
(`lanechange/anomaly/DESIGN.md` §28-1) OS마다 대조 대상을 나눈다. iteration 4(기준 제어기 v3, DESIGN.md §30)는 Linux에서 만들었고
두 OS 모두 원본을 대조한다(v3는 인증된 최적해를 써서 계산값 끝자리에 덜 민감하다 — 그것을 CI가 두 OS에서 확인한다).

- windows: 원본 폴더를 대조한다.
- linux: 원본이 Linux에서도 그대로 재현되는 폴더는 원본을, 아니면 `linux_reference/`의 재계산본을 대조한다
  (재계산본은 `analysis/anomaly/make_linux_reference.py`로 같은 코드·같은 입력에서 만든 것).

지금 코드로 재현되지 않는 것이 맞는 폴더 4개(버그 수정 전 임계값 2개, ir_miss 채널 추가 전 dev 점검 2개)는 대조하지 않는다(EXCLUDED).

사용(저장소 루트): python docs/verification/ci/check_results.py --os {windows,linux} [--only 이름 일부]
"""
import argparse
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
RES = "lanechange/results/anomaly"

# (폴더, 모듈, Linux에서 원본이 그대로 재현되는지)
TARGETS = [
    ("20261001_233358_DESKTOP-MDCKRJS_stage2_threshold_a", "calibrate_a", False),
    ("20261002_001000_DESKTOP-MDCKRJS_it2_threshold_a", "calibrate_a", False),
    ("20261002_104706_3층PC108_it3_threshold_a", "calibrate_a", False),
    ("20261002_104836_3층PC108_it3_dev_detect_a", "dev_detect", False),
    ("20261002_121655_3층PC108_it3_threshold_a_sg0.05", "calibrate_a", False),
    ("20261002_121733_3층PC108_it3_threshold_a_sg5", "calibrate_a", False),
    ("20261002_123942_3층PC108_it3_dev_detect_a", "dev_detect", False),
    ("20261002_140641_3층PC108_it3_eval_offline_dev", "eval_offline", False),
    ("20261002_145638_3층PC108_it3_eval_offline_eval", "eval_offline", False),
    ("20261002_173407_3층PC108_it3_closed_loop_dev", "closed_loop", False),
    ("20261012_142758_3층PC109_it3_closed_loop_eval", "closed_loop", True),
    # iteration 4 (Linux에서 생성, 두 OS 모두 원본 대조)
    ("20261218_122526_vm_it4_threshold_a", "calibrate_a", True),
    ("20261218_122602_vm_it4_threshold_a_sg0.05", "calibrate_a", True),
    ("20261218_122638_vm_it4_threshold_a_sg5", "calibrate_a", True),
    ("20261218_123125_vm_it4_dev_detect_a", "dev_detect", True),
    ("20261218_124450_vm_it4_eval_offline_dev", "eval_offline", True),
    ("20261218_125835_vm_it4_eval_offline_eval", "eval_offline", True),
    ("20261218_130235_vm_it4_closed_loop_dev", "closed_loop", True),
    ("20261218_130639_vm_it4_closed_loop_eval", "closed_loop", True),
]
EXCLUDED = {  # 지금 코드로 재현되지 않는 것이 맞는 폴더(이유)
    "20261002_112515_3층PC108_it3_threshold_a_sg0.05": "버그 수정 전 임계값(DESIGN.md §22)",
    "20261002_112618_3층PC108_it3_threshold_a_sg5": "버그 수정 전 임계값(DESIGN.md §22)",
    "20261001_233623_DESKTOP-MDCKRJS_stage2_dev_detect_a": "iteration 3에서 ir_miss 채널 추가 전 코드의 dev 점검(DESIGN.md §18)",
    "20261002_001154_DESKTOP-MDCKRJS_it2_dev_detect_a": "iteration 3에서 ir_miss 채널 추가 전 코드의 dev 점검(DESIGN.md §18)",
}


def folder_for(name: str, os_name: str, same_on_linux: bool) -> str:
    if os_name == "windows" or same_on_linux:  # iteration 4는 Linux 원본이라 두 OS 모두 여기
        return f"{RES}/{name}"
    return f"{RES}/linux_reference/{name}"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--os", choices=["windows", "linux"], required=True)
    ap.add_argument("--only", default=None, help="폴더 이름에 이 문자열이 든 것만")
    args = ap.parse_args()

    results = []
    for name, module, same_on_linux in TARGETS:
        if args.only and args.only not in name:
            continue
        folder = folder_for(name, args.os, same_on_linux)
        t0 = time.time()
        proc = subprocess.run([sys.executable, "-u", "-m", f"lanechange.anomaly.{module}", "--check", folder],
                              cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace")
        dt = time.time() - t0
        print(proc.stdout, end="")
        if proc.returncode != 0 and proc.stderr:
            print(proc.stderr, end="")
        keep = os.environ.get("CHECK_KEEP_DIR")  # CI: 불일치 재계산본을 아티팩트로 남겨 원본과 직접 비교할 수 있게 한다
        for leftover in (ROOT / folder).glob("_check_*"):  # 결과 폴더에는 남기지 않는다(출력에 이미 있음)
            if keep and proc.returncode != 0:
                dst = Path(keep) / name
                dst.mkdir(parents=True, exist_ok=True)
                shutil.copy2(leftover, dst / leftover.name)
            leftover.unlink()
        results.append((folder, proc.returncode == 0, dt))

    print(f"\n[check_results --os {args.os}] 요약")
    for folder, ok, dt in results:
        print(f"  {'일치' if ok else '불일치'}  {dt:6.0f}s  {folder}")
    for name, why in EXCLUDED.items():
        print(f"  대조하지 않음  {name} — {why}")
    n_ok = sum(ok for _, ok, _ in results)
    print(f"  {n_ok}/{len(results)} 일치")
    sys.exit(0 if n_ok == len(results) else 1)


if __name__ == "__main__":
    main()
