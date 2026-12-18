"""저장된 이상탐지 결과 폴더를 각 스크립트의 `--check`로 다시 계산해 대조한다(CI `results-check` 워크플로).

같은 코드·같은 입력이라도 OS(수학 라이브러리)와 BLAS 커널에 따라 탐지 점수 같은 실수값의 끝자리가 달라질 수 있다
(`lanechange/anomaly/DESIGN.md` §28-1, `docs/design/DESIGN_IMPROVED_V3.md` §6). 그래서 원본은 그대로 두고, 원본을 만든 것과
다른 환경에서는 그 환경에서 같은 코드·같은 입력으로 만든 기준 재계산본을 대조한다.

- 대조 대상: `<os>_reference/<폴더>`가 있으면 그것, 없으면 원본 폴더.
  - `linux_reference/`: `analysis/anomaly/make_linux_reference.py`로 Linux에서 만든 재계산본(iteration 1~3, Windows 원본).
  - `windows_reference/`: `analysis/anomaly/make_windows_reference.py`가 Windows CI 로그에 남은 재계산본으로 만든 것.
- 불일치하면 어느 열·값이 다른지 요약을 출력한다. `CHECK_DUMP_B64=1`이면 재계산본 전체를 로그에 남긴다(기준본 작성용).

지금 코드로 재현되지 않는 것이 맞는 폴더 4개(버그 수정 전 임계값 2개, ir_miss 채널 추가 전 dev 점검 2개)는 대조하지 않는다(EXCLUDED).

사용(저장소 루트): python docs/verification/ci/check_results.py --os {windows,linux} [--only 이름 일부]
"""
import argparse
import base64
import gzip
import hashlib
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
RES = "lanechange/results/anomaly"

# (폴더, 모듈). 마지막 값(옛 형식: Linux에서 원본이 재현되는지)은 이제 쓰지 않고 *_reference/ 폴더가 있는지로 정한다.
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


def describe_diff(orig: Path, recomputed: Path, limit: int = 5) -> list:
    """불일치 원인 진단용: 원본과 재계산본이 어디서 다른지 몇 줄로 요약한다(판정에는 쓰지 않음)."""
    out = []
    if orig.suffix == ".csv":
        a = orig.read_text(encoding="utf-8").splitlines()
        b = recomputed.read_text(encoding="utf-8").splitlines()
        if len(a) != len(b):
            out.append(f"    행 수 다름: {len(a)} vs {len(b)}")
        head = a[0].split(",") if a else []
        rows = [(i, x, y) for i, (x, y) in enumerate(zip(a, b)) if x != y]
        cols = {}
        for i, x, y in rows:
            for h, u, v in zip(head, x.split(","), y.split(",")):
                if u != v:
                    cols.setdefault(h, []).append((i, u, v))
        out.append(f"    다른 행 {len(rows)}/{max(len(a) - 1, 0)}, 다른 열: " +
                   ", ".join(f"{h}({len(v)})" for h, v in cols.items()))
        for h, v in cols.items():
            for i, u, w in v[:2]:
                rel = ""
                try:
                    fu, fw = float(u), float(w)
                    rel = f" 상대차 {abs(fu - fw) / max(abs(fu), 1e-300):.2e}"
                except ValueError:
                    pass
                out.append(f"      {h} 행{i}: {u!r} vs {w!r}{rel}")
    elif orig.suffix == ".json":
        import json
        def walk(x, y, path):
            if isinstance(x, dict) and isinstance(y, dict):
                for k in sorted(set(x) | set(y)):
                    yield from walk(x.get(k), y.get(k), f"{path}/{k}")
            elif isinstance(x, list) and isinstance(y, list) and len(x) == len(y):
                for i, (u, v) in enumerate(zip(x, y)):
                    yield from walk(u, v, f"{path}[{i}]")
            elif x != y:
                yield path, x, y
        diffs = list(walk(json.loads(orig.read_text(encoding="utf-8")), json.loads(recomputed.read_text(encoding="utf-8")), ""))
        out.append(f"    다른 값 {len(diffs)}개")
        for p, x, y in diffs[:limit]:
            out.append(f"      {p}: {str(x)[:60]} vs {str(y)[:60]}")
    return out


def folder_for(name: str, os_name: str) -> str:
    ref = f"{RES}/{os_name}_reference/{name}"
    return ref if (ROOT / ref).is_dir() else f"{RES}/{name}"


def dump(name: str, path: Path) -> None:
    """재계산본을 로그에 남긴다(아티팩트를 받을 수 없는 환경에서 기준본을 만들기 위함). gzip + base64, 4000자씩."""
    raw = path.read_bytes()
    blob = base64.b64encode(gzip.compress(raw, mtime=0)).decode("ascii")
    print(f"[DUMP-BEGIN] {name}/{path.name} sha256={hashlib.sha256(raw).hexdigest()} len={len(blob)}")
    for i in range(0, len(blob), 4000):
        print(f"[DUMP] {blob[i:i + 4000]}")
    print(f"[DUMP-END] {name}/{path.name}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--os", choices=["windows", "linux"], required=True)
    ap.add_argument("--only", default=None, help="폴더 이름에 이 문자열이 든 것만")
    args = ap.parse_args()

    results = []
    env = dict(os.environ, ANOMALY_CHECK_KEEP="1")  # 불일치한 재계산본을 남기게 한다(아래에서 진단 후 지운다)
    for name, module, *_ in TARGETS:
        if args.only and args.only not in name:
            continue
        folder = folder_for(name, args.os)
        t0 = time.time()
        proc = subprocess.run([sys.executable, "-u", "-m", f"lanechange.anomaly.{module}", "--check", folder],
                              cwd=ROOT, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace")
        dt = time.time() - t0
        print(proc.stdout, end="")
        if proc.returncode != 0 and proc.stderr:
            print(proc.stderr, end="")
        if proc.returncode != 0:  # 불일치 진단 요약(어느 열이 얼마나 다른지)
            for leftover in sorted((ROOT / folder).glob("_check_*")):
                orig = leftover.with_name(leftover.name[len("_check_"):])
                if orig.exists():
                    print(f"  [진단] {folder}/{orig.name}")
                    print("\n".join(describe_diff(orig, leftover)))
        for leftover in sorted((ROOT / folder).glob("_check_*")):  # 결과 폴더에는 남기지 않는다
            # diag_timing은 벽시계 시간이라 대조 대상이 아니다(closed_loop.py) — 기준본에도 넣지 않는다
            if proc.returncode != 0 and os.environ.get("CHECK_DUMP_B64") == "1" and "diag_timing" not in leftover.name:
                dump(name, leftover)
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
