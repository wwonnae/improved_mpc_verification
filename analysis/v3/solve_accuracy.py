"""MPC solve 정확도 측정: 매 solve의 QP를 그대로 잡아 Clarabel(내점법, 허용오차 1e-10)로 정밀 최적해를 구하고
제어기가 쓴 조향(δ0)과 비교한다. 제어 코드·결과는 바꾸지 않는다(실행 중에만 OSQP 호출을 감싼다).

dev 데이터 전용(DESIGN_IMPROVED_V3.md). 사용:
  python analysis/v3/solve_accuracy.py --combo v2 --out <json> [--tracks paper S3 ...]
"""
import argparse
import json
import math
import sys
import time
from pathlib import Path

import clarabel
import numpy as np
import scipy.sparse as sp

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from lanechange.improved import mpc as M  # noqa: E402
from lanechange.improved import run_dev_i5_ablation as DEV  # noqa: E402

_ORIG_SOLVE = M.ImprovedMPC.solve
RECORDS = []
CUR = {"track": None}


def clarabel_delta0(m, q, l, u, A):
    """OSQP 형식(l <= Ax <= u)을 Clarabel 원뿔 형식으로 바꿔 푼다. 반환: (δ0 [rad], status 문자열)."""
    eq = np.isfinite(l) & np.isfinite(u) & (l == u)
    up = np.isfinite(u) & ~eq
    lo = np.isfinite(l) & ~eq
    A = A.tocsr()
    blocks = [A[eq], A[up], -A[lo]]
    b = np.concatenate([u[eq], u[up], -l[lo]])
    Ac = sp.vstack(blocks).tocsc()
    cones = [clarabel.ZeroConeT(int(eq.sum())), clarabel.NonnegativeConeT(int(up.sum() + lo.sum()))]
    s = clarabel.DefaultSettings()
    s.verbose = False
    s.tol_gap_abs = s.tol_gap_rel = s.tol_feas = 1e-10
    s.tol_ktratio = 1e-8
    P = (m.P + m.P.T - sp.diags(m.P.diagonal())).tocsc()  # 상삼각 → 대칭
    P = sp.triu(P, format="csc")
    sol = clarabel.DefaultSolver(P, q, Ac, b, cones, s).solve()
    return sol.x[m._idx_delta(0)], str(sol.status)


def solve_wrapper(self, *a, **kw):
    cap = {}
    pu, ps = self.prob.update, self.prob.solve

    def upd(**k):
        cap.update(k)
        return pu(**k)

    def sol(**k):
        r = ps(**k)
        cap["x"] = np.array(r.x, dtype=float)
        return r

    self.prob.update, self.prob.solve = upd, sol
    try:
        res = _ORIG_SOLVE(self, *a, **kw)
    finally:
        self.prob.update, self.prob.solve = pu, ps
    A = self.A.copy()
    A.data[cap["Ax_idx"]] = cap["Ax"]
    ref, st = clarabel_delta0(self, cap["q"], cap["l"], cap["u"], A)
    raw = float(cap["x"][self._idx_delta(0)]) if np.all(np.isfinite(cap["x"])) else float("nan")
    RECORDS.append(dict(track=CUR["track"], status=res.solver_status, iters=res.iterations, ok=res.ok,
                        i6=getattr(res, "i6_source", ""),
                        fallback=res.fallback_used, shift=res.warm_start_shift_used,
                        applied_deg=res.delta_deg, raw_deg=math.degrees(raw), ref_deg=math.degrees(ref),
                        ref_status=st, ms=res.compute_time_ms))
    return res


def summarize(recs):
    out = {"n_solves": len(recs)}
    out["i6_sources"] = {k: sum(r.get("i6") == k for r in recs) for k in ("active_set", "clarabel", "")}
    err_ok = [abs(r["applied_deg"] - r["ref_deg"]) for r in recs if r["ok"]]
    out["ok_solves"] = len(err_ok)
    out["fallback_solves"] = sum(r["fallback"] for r in recs)
    out["cap_hits"] = sum(r["status"] == "maximum iterations reached" for r in recs)
    out["ref_not_solved"] = sum(r["ref_status"] != "Solved" for r in recs)
    e = np.array(err_ok) if err_ok else np.zeros(1)
    out["err_ok_deg"] = dict(max=float(e.max()), p99=float(np.percentile(e, 99)), p999=float(np.percentile(e, 99.9)),
                             n_over_0p01=int((e > 0.01).sum()), n_over_0p1=int((e > 0.1).sum()), n_over_1=int((e > 1).sum()))
    cap = [abs(r["applied_deg"] - r["ref_deg"]) for r in recs if r["ok"] and r["status"] == "maximum iterations reached"]
    out["err_cap_ok_deg"] = dict(n=len(cap), max=float(max(cap)) if cap else 0.0,
                                 n_over_0p01=int(sum(c > 0.01 for c in cap)))
    noncap = [abs(r["applied_deg"] - r["ref_deg"]) for r in recs if r["ok"] and r["status"] != "maximum iterations reached"]
    out["err_noncap_ok_deg"] = dict(n=len(noncap), max=float(max(noncap)) if noncap else 0.0,
                                    n_over_0p01=int(sum(c > 0.01 for c in noncap)))
    fb = [abs(r["applied_deg"] - r["ref_deg"]) for r in recs if r["fallback"]]
    out["err_fallback_deg"] = dict(n=len(fb), max=float(max(fb)) if fb else 0.0)
    ms = np.array([r["ms"] for r in recs])
    out["ms"] = dict(p50=float(np.percentile(ms, 50)), p99=float(np.percentile(ms, 99)), max=float(ms.max()))
    it = np.array([r["iters"] for r in recs])
    out["iters"] = dict(p50=float(np.percentile(it, 50)), p99=float(np.percentile(it, 99)), max=int(it.max()))
    return out


COMBOS = {"v2": dict(DEV.FINAL_COMBO_V1, enable_i5=True, i5_max_iter=972),
          "v3": dict(DEV.FINAL_COMBO_V1, enable_i5=True, i5_max_iter=972, enable_i6=True),
          "v3_cap486": dict(DEV.FINAL_COMBO_V1, enable_i5=True, i5_max_iter=486, enable_i6=True),
          "v3_cap243": dict(DEV.FINAL_COMBO_V1, enable_i5=True, i5_max_iter=243, enable_i6=True)}
# I7 후보(DESIGN_IMPROVED_V3.md §5-3): I6 + 반복 상한 972 + 헤딩 임계값
for _th in (15, 20, 25, 30):
    COMBOS[f"v3_i7_{_th}"] = dict(COMBOS["v3"], enable_i7=True, i7_psi_max_deg=float(_th))
# 고른 임계값(30도, §5-4)에서 반복 상한 후보(§3)
for _cap in (486, 243):
    COMBOS[f"v3_i7_30_cap{_cap}"] = dict(COMBOS["v3_i7_30"], i5_max_iter=_cap)


def _strip(o):
    """트랙 집계에서 큰 원시 배열(solve 시간 전체 목록)은 빼고 저장한다(정확도 기록에 시간이 따로 있음)."""
    if isinstance(o, dict):
        return {k: _strip(v) for k, v in o.items() if k not in ("mpc_solve_ms_all", "notable_step_sample")}
    return o


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--combo", default="v2")
    ap.add_argument("--out", required=True)
    ap.add_argument("--tracks", nargs="*", default=None)
    args = ap.parse_args()
    flags = COMBOS[args.combo]
    M.ImprovedMPC.solve = solve_wrapper
    result = {"combo": args.combo, "flags": flags, "tracks": {}}
    for name, fn in DEV.TRACKS:
        if args.tracks and name not in args.tracks:
            continue
        CUR["track"] = name
        start = len(RECORDS)
        t0 = time.time()
        dev = fn(flags)
        result["tracks"][name] = summarize(RECORDS[start:])
        result["tracks"][name]["dev"] = _strip(dev)
        print(name, f"{time.time()-t0:.0f}s", json.dumps(result["tracks"][name]["err_ok_deg"]), flush=True)
    result["all"] = summarize(RECORDS)
    Path(args.out).write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(result["all"], ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
