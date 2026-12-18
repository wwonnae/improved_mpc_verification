"""
v3(docs/design/DESIGN_IMPROVED_V3.md) eval — baseline v1.1 / improved v2(I1+I1b+I2'+I3+I5) /
improved v3(v2+I6+I7, 반복 상한 486 — 같은 문서 §5-6 최종 조합)를
**새 eval 데이터**에서 한 번 비교한다. 트랙·집계 함수는 eval 2회차 스크립트(`run_eval_v2.py`)의 것을 그대로 쓴다
(같은 판정 정의). 그 스크립트는 고치지 않고, 실행 중에만 두 개선 조합을 v2·v3로 바꿔 끼운 뒤 결과 키 이름을 바꾼다
(eval 2회차의 "v1"=이번 v2, "v2"=이번 v3).

**새 eval 데이터**(DESIGN_IMPROVED_V3.md §4, 실행 전 고정 — 아래 assert로 겹침 없음 확인):
- paper/left_obstacle/S4~S7b: seed 6000~6099(이전에 쓴 0~1099, 3000~5099와 겹치지 않음)
- S3: front_gap0 0.5125~1.9625/0.05, y0 -0.1425~0.1475/0.01 (30x30=900). 이전 격자 넷(원래·dev·eval 2회차·v3 dev와 같은
  dev 격자)과 좌표가 하나도 겹치지 않는다.

정확도 측정(DESIGN_IMPROVED_V3.md §2 판정 기준 1): v2·v3의 모든 MPC solve에서 그 QP를 Clarabel(허용오차 1e-10)로 따로 풀어
제어기가 쓴 조향과의 차이를 잰다(측정 전용, 제어에는 쓰지 않음). 계산 시간(solve 안에서 잰 compute_time_ms)에는 들어가지 않는다.

사용(저장소 루트): python -m lanechange.improved.run_eval_v3 --out-root <dir>
"""
import argparse
import json
import math
import time
from pathlib import Path

import numpy as np

from lanechange.baseline.envinfo import collect_env_info
from lanechange.improved import config as improved_config
from lanechange.improved import qp_refine
from lanechange.improved import run_eval_v2 as E2
from lanechange.improved.mpc import ImprovedMPC

EVAL3_SEEDS = list(range(6000, 6100))
EVAL3_S3_FRONT_GAPS = np.round(0.5125 + 0.05 * np.arange(30), 4)    # 0.5125 ~ 1.9625
EVAL3_S3_Y0S = np.round(-0.1425 + 0.01 * np.arange(30), 4)           # -0.1425 ~ 0.1475 (REQ-SIM-03 범위 ±0.15 안)
assert len(EVAL3_S3_FRONT_GAPS) == 30 and len(EVAL3_S3_Y0S) == 30

_USED_SEEDS = set(range(0, 1100)) | set(range(3000, 5100))
assert not (set(EVAL3_SEEDS) & _USED_SEEDS), "v3 eval seed가 이전에 쓴 seed와 겹침"
_PREV_FG = (set(E2.LEGACY_S3_FRONT_GAPS) | set(E2.EVAL2_S3_FRONT_GAPS)
            | set(np.round(np.arange(0.525, 1.9751, 0.05), 4)))
_PREV_Y0 = (set(E2.LEGACY_S3_Y0S) | set(E2.EVAL2_S3_Y0S) | set(np.round(np.arange(-0.145, 0.1451, 0.01), 4)))
assert not (set(EVAL3_S3_FRONT_GAPS) & _PREV_FG), "S3 front_gap0 좌표가 이전 격자와 겹침"
assert not (set(EVAL3_S3_Y0S) & _PREV_Y0), "S3 y0 좌표가 이전 격자와 겹침"

COMBO_V2 = dict(E2.COMBO_V1, enable_i5=True, i5_max_iter=972)
COMBO_V3 = dict(improved_config.V3_FLAGS)
assert COMBO_V3 == dict(COMBO_V2, i5_max_iter=486, enable_i6=True, enable_i7=True, i7_psi_max_deg=30.0)

_ACC = {"v2": [], "v3": []}
_ORIG_SOLVE = ImprovedMPC.solve


def _measuring_solve(self, *a, **kw):
    """측정 전용: OSQP에 넘긴 QP를 잡아 두었다가 solve가 끝난 뒤 Clarabel로 따로 풀어 비교한다."""
    cap = {}
    pu = self.prob.update

    def upd(**k):
        cap.update(k)
        return pu(**k)
    self.prob.update = upd
    try:
        res = _ORIG_SOLVE(self, *a, **kw)
    finally:
        self.prob.update = pu
    A = self.A.copy()
    A.data[cap["Ax_idx"]] = cap["Ax"]
    H = getattr(self, "_H_dense", None)
    if H is None:
        H = getattr(self, "_H_dense_meas", None)
        if H is None:
            H = self._H_dense_meas = qp_refine.symmetric_from_upper(self.P)
    x_ref, _, status = qp_refine.clarabel_solve(H, cap["q"], A.toarray(), cap["l"], cap["u"])
    _ACC["v3" if self.enable_i6 else "v2"].append(dict(
        ok=res.ok, fallback=res.fallback_used, status=res.solver_status, i6=res.i6_source,
        err=abs(res.delta_deg - math.degrees(x_ref[self._idx_delta(0)])), ref_status=status, ms=res.compute_time_ms))
    return res


def _acc_summary(recs):
    if not recs:
        return {}
    err_ok = np.array([r["err"] for r in recs if r["ok"]] or [0.0])
    ms = np.array([r["ms"] for r in recs])
    return {
        "n_solves": len(recs), "ok_solves": sum(r["ok"] for r in recs),
        "fallback_solves": sum(r["fallback"] for r in recs),
        "cap_hits": sum(r["status"] == "maximum iterations reached" for r in recs),
        "i6_sources": {k: sum(r["i6"] == k for r in recs) for k in ("active_set", "clarabel", "")},
        "reference_not_solved": sum(r["ref_status"] != "Solved" for r in recs),
        "err_ok_deg": {"max": float(err_ok.max()), "p99": float(np.percentile(err_ok, 99)),
                       "n_over_0p01": int((err_ok > 0.01).sum()), "n_over_0p1": int((err_ok > 0.1).sum()),
                       "n_over_1": int((err_ok > 1).sum())},
        "solve_ms": {"p50": float(np.percentile(ms, 50)), "p99": float(np.percentile(ms, 99)), "max": float(ms.max())},
    }


def _rename(o):
    """eval 2회차 함수의 결과 키를 이번 조합 이름으로 바꾼다: v2→v3, v1→v2 (문자열 키 안의 토큰까지)."""
    if isinstance(o, dict):
        return {_rename_key(k): _rename(v) for k, v in o.items()}
    if isinstance(o, list):
        return [_rename(v) for v in o]
    return o


def _rename_key(k):
    if not isinstance(k, str):
        return k
    return k.replace("v2", "\0").replace("v1", "v2").replace("\0", "v3")


TRACKS = (("paper", E2.run_paper), ("left_obstacle", E2.run_left_obstacle), ("S4", E2.run_s4), ("S5", E2.run_s5),
          ("S6", E2.run_s6), ("S7a", E2.run_s7a), ("S7b", E2.run_s7b))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-root", type=str, required=True)
    ap.add_argument("--no-accuracy", action="store_true", help="정확도 측정(Clarabel 대조)을 끈다(계산 시간만 볼 때)")
    args = ap.parse_args()
    out_root = Path(args.out_root)
    out_root.mkdir(parents=True, exist_ok=True)

    E2.COMBO_V1, E2.COMBO_V2 = COMBO_V2, COMBO_V3   # eval 2회차 함수의 두 개선 조합 자리에 v2·v3를 끼운다
    if not args.no_accuracy:
        ImprovedMPC.solve = _measuring_solve

    results, accuracy = {}, {}
    for name, fn in TRACKS:
        t0 = time.perf_counter()
        n2, n3 = len(_ACC["v2"]), len(_ACC["v3"])
        results[name] = _rename(fn(EVAL3_SEEDS))
        accuracy[name] = {"v2": _acc_summary(_ACC["v2"][n2:]), "v3": _acc_summary(_ACC["v3"][n3:])}
        print(f"[eval_v3/{name}] {time.perf_counter()-t0:.1f}s", flush=True)
    t0 = time.perf_counter()
    n2, n3 = len(_ACC["v2"]), len(_ACC["v3"])
    results["S3"] = _rename(E2.run_s3(EVAL3_S3_FRONT_GAPS, EVAL3_S3_Y0S, out_root, "eval3"))
    accuracy["S3"] = {"v2": _acc_summary(_ACC["v2"][n2:]), "v3": _acc_summary(_ACC["v3"][n3:])}
    print(f"[eval_v3/S3] {time.perf_counter()-t0:.1f}s", flush=True)
    for old, new in (("v2", "v3"), ("v1", "v2")):   # S3 격자 파일 이름도 같은 규칙으로
        p = out_root / f"s3_grid_eval3_{old}.json"
        if p.exists():
            p.rename(out_root / f"s3_grid_eval3_{new}.json.tmp")
    for p in out_root.glob("s3_grid_eval3_*.json.tmp"):
        p.rename(p.with_suffix(""))

    all_results = {
        "eval": results,
        "scope_summary": _rename(_scope(results)),
        "accuracy": accuracy,
        "accuracy_all": {"v2": _acc_summary(_ACC["v2"]), "v3": _acc_summary(_ACC["v3"])},
        "combos": {"v2": COMBO_V2, "v3": COMBO_V3},
        "seeds": [EVAL3_SEEDS[0], EVAL3_SEEDS[-1]],
        "s3_grid": {"front_gap0": EVAL3_S3_FRONT_GAPS.tolist(), "y0": EVAL3_S3_Y0S.tolist()},
    }
    (out_root / "all_eval_v3_summary.json").write_text(json.dumps(all_results, ensure_ascii=False, indent=2),
                                                       encoding="utf-8")
    (out_root / "env.json").write_text(json.dumps(collect_env_info(), ensure_ascii=False, indent=2, default=str),
                                       encoding="utf-8")
    print("done")


def _scope(results_renamed):
    """eval 2회차의 기준 시나리오/강건성 묶음 집계를 이번 결과에 적용한다(키는 v2/v3 이름 그대로 입력)."""
    back = {k: _unrename(v) for k, v in results_renamed.items()}
    return E2.compute_scope_summary(back)


def _unrename(o):
    if isinstance(o, dict):
        return {(k.replace("v2", "v1").replace("v3", "v2") if isinstance(k, str) else k): _unrename(v) for k, v in o.items()}
    if isinstance(o, list):
        return [_unrename(v) for v in o]
    return o


if __name__ == "__main__":
    main()
