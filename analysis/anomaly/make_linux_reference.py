"""저장된 이상탐지 결과의 Linux 기준 재계산본을 만든다.

배경(`lanechange/anomaly/DESIGN.md` §28-1): 저장 결과는 Windows에서 만들었다. 몇몇 에피소드는 I5 반복 상한에서 끊긴 근사해가
계산값 끝자리에 민감해서, Linux에서 다시 계산하면 1 step 달라진다. 그래서 원본은 그대로 두고, 고정 환경(CI ubuntu와 같은
Python 3.9 + `lanechange/requirements-py39.txt`)에서 같은 코드·같은 입력으로 만든 재계산본을 따로 둔다.
재계산본은 원래 스크립트의 `--check`로 그대로 검사할 수 있다.
지원: 임계값(calibrate_a), dev 점검(dev_detect), 오프라인 평가(eval_offline), 폐루프(closed_loop) 결과 폴더.

- 입력(seed 범위, 임계값 h, 조합)은 원본 폴더의 meta.json을 그대로 쓴다. 계산 함수도 각 스크립트의 `--check`가 쓰는 것과 같다.
- 출력: lanechange/results/anomaly/linux_reference/<원본 폴더 이름>/ (파일 이름·형식은 원본과 같음, env.json은 이 실행 환경)

사용(저장소 루트):
    python analysis/anomaly/make_linux_reference.py lanechange/results/anomaly/<원본 폴더>
"""
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from lanechange.anomaly import calibrate_a as CA  # noqa: E402
from lanechange.anomaly import closed_loop as CL  # noqa: E402
from lanechange.anomaly import dev_detect as DD  # noqa: E402
from lanechange.anomaly import config as an_config  # noqa: E402
from lanechange.anomaly import eval_offline as EV  # noqa: E402
from lanechange.anomaly.common import write_csv, write_env  # noqa: E402

OUT_ROOT = ROOT / "lanechange" / "results" / "anomaly" / "linux_reference"


def _new_out(src: Path) -> Path:
    out = OUT_ROOT / src.name
    if out.exists():
        raise SystemExit(f"이미 있음: {out} (덮어쓰지 않는다)")
    out.mkdir(parents=True)
    return out


def _common(src: Path) -> "tuple[dict, Path]":
    meta = json.loads((src / "meta.json").read_text(encoding="utf-8"))
    an_config.use_iteration(meta.get("iteration"))
    out = _new_out(src)
    shutil.copyfile(src / "meta.json", out / "meta.json")
    return meta, out


def threshold(src: Path) -> Path:
    """calibrate_a --check와 같은 입력(thresholds.json의 σ·seed·시나리오)으로 다시 계산한다.
    thresholds.json은 입력 기록이라 원본을 복사하되, 다시 계산한 h가 원본과 다르면 멈춘다."""
    old = json.loads((src / "thresholds.json").read_text(encoding="utf-8"))
    an_config.use_iteration(old.get("iteration"))
    seeds = list(range(old["seeds"][0], old["seeds"][1] + 1))
    scenarios = tuple(old.get("scenarios", an_config.NORMAL_SCENARIOS_IT1))
    rows, thr = CA.compute(old["sigma_gyro_deg"], seeds, scenarios)
    if thr["h"] != old["h"]:
        raise SystemExit(f"h가 다름({old['h']!r} vs {thr['h']!r}) — 재계산본을 만들지 않는다")
    out = _new_out(src)
    shutil.copyfile(src / "thresholds.json", out / "thresholds.json")
    write_csv(out / "episodes.csv", CA.header_for(scenarios), rows)
    return out


def dev_detect(src: Path) -> Path:
    """dev_detect --check와 같은 입력(summary.json의 meta)으로 다시 계산한다. summary.json은 같은 meta로 다시 쓴다."""
    meta = json.loads((src / "summary.json").read_text(encoding="utf-8"))["meta"]
    an_config.use_iteration(meta.get("iteration"))
    seeds = list(range(meta["seeds"][0], meta["seeds"][1] + 1))
    rows = DD.compute(DD.make_det_cfg(meta.get("detector", "A"), meta["h"], meta["sigma_gyro_deg"],
                                      meta.get("model_dir")), seeds)
    out = _new_out(src)
    write_csv(out / "episodes.csv", DD.HEADER, rows)
    (out / "summary.json").write_text(json.dumps(dict(meta=meta, summary=DD.summarize(rows)), ensure_ascii=False, indent=2),
                                      encoding="utf-8")
    return out


def offline(src: Path) -> Path:
    meta, out = _common(src)
    seeds = list(range(meta["seeds"][0], meta["seeds"][1] + 1))
    sigma_variants = {"main": an_config.SIGMA_GYRO_DEG, "sg0.05": 0.05, "sg5": 5.0}  # eval_offline._check와 같음
    bundle = EV.compute(seeds, meta["h_by_detector"], meta["model_dirs"], sigma_variants)
    summary = EV.summarize(bundle, meta["h_by_detector"])
    for det in EV.DETECTORS:
        write_csv(out / f"episodes_{det}.csv", EV.HEADER, bundle["rows"][det])
    for tag, rs in list(bundle["sens_rows"].items()) + list(bundle["mismatch_rows"].items()):
        write_csv(out / f"episodes_A_{tag}.csv", EV.HEADER, rs)
    (out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    return out


def closed_loop(src: Path) -> Path:
    meta, out = _common(src)
    seeds = list(range(meta["seeds"][0], meta["seeds"][1] + 1))
    rows, diag = CL.compute(seeds, meta["h_by_detector"], meta["model_dirs"])
    summary = CL.summarize(rows)
    for name in CL.COMBO_NAMES:
        write_csv(out / f"episodes_{name}.csv", CL.HEADER, rows[name])
    write_csv(out / CL.DIAG_FILE, CL.DIAG_HEADER, diag)
    (out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    CL.print_timing(CL.summarize_timing(diag))
    return out


def main() -> None:
    src = Path(sys.argv[1]).resolve()
    if "eval_offline" in src.name:
        out = offline(src)
    elif "closed_loop" in src.name:
        out = closed_loop(src)
    elif "threshold_a" in src.name:
        out = threshold(src)
    elif "dev_detect" in src.name:
        out = dev_detect(src)
    else:
        raise SystemExit(f"지원하지 않는 결과 폴더: {src.name}")
    write_env(out, dict(purpose=f"Linux 기준 재계산본 — 원본 {src.relative_to(ROOT).as_posix()} (DESIGN.md §28-1)",
                        reference_of=src.relative_to(ROOT).as_posix()))
    print(f"재계산본: {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
