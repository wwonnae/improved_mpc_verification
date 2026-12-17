"""dev 계산 시간 비교(DESIGN_IMPROVED_V3.md §3): 정확도 대조 없이 dev 트랙을 돌려 MPC solve 시간(solve 안에서 잰 값)만 모은다.
후보를 한 프로세스에서 차례로, 다른 무거운 작업 없이 돌린다. 사용: python analysis/v3/timing_bench.py --out <json> v2 v3 ...
"""
import argparse
import json
import platform
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "analysis" / "v3"))

import solve_accuracy as SA  # noqa: E402  (조합 정의만 쓴다)
from lanechange.improved import run_dev_i5_ablation as DEV  # noqa: E402


def _collect(o, acc):
    """트랙 집계(하위 묶음이 중첩될 수 있음)에서 solve 시간 목록을 모두 모은다."""
    if isinstance(o, dict):
        for k, v in o.items():
            if k == "mpc_solve_ms_all":
                acc.extend(v)
            else:
                _collect(v, acc)
    elif isinstance(o, list):
        for v in o:
            if isinstance(v, (dict, list)):
                _collect(v, acc)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("combos", nargs="+")
    args = ap.parse_args()
    out = {"host": platform.node(), "python": sys.version.split()[0], "combos": {}}
    for c in args.combos:
        flags = SA.COMBOS[c]
        ms = []
        t0 = time.time()
        for name, fn in DEV.TRACKS:
            _collect(fn(flags), ms)
        a = np.array(ms)
        out["combos"][c] = dict(n=len(a), p50=float(np.percentile(a, 50)), p99=float(np.percentile(a, 99)),
                                p999=float(np.percentile(a, 99.9)), max=float(a.max()), wall_s=time.time() - t0)
        print(c, json.dumps(out["combos"][c]), flush=True)
    Path(args.out).write_text(json.dumps(out, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
