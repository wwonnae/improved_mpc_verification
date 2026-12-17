"""1 ulp 민감도 실험: Linux 재계산에서 1 step 달라진 에피소드 3개가 부동소수점 끝자리에 얼마나 민감한지 본다.

제어·탐지 코드와 저장 결과는 바꾸지 않는다. 실행 중에만 `vehicle_step`을 감싸서, k번째 step 뒤 차량 y를
math.nextafter로 1 ulp(약 1e-17 m) 옮긴다. 그리고
  (1) k를 바꿔 가며 에피소드 길이(total_steps)가 어떻게 나오는지 세고,
  (2) 길이가 바뀐 경우 하나를 골라, 원래 실행과 조향 출력이 처음으로 0.01° 넘게 달라진 MPC solve를 찾는다.

사용(저장소 루트): python analysis/anomaly/ulp_sensitivity.py
"""
import dataclasses
import math
import sys

import osqp
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import lanechange.anomaly.closed_loop as CL  # noqa: E402
import lanechange.anomaly.runner as R  # noqa: E402
from lanechange.anomaly import eval_offline as ev  # noqa: E402
from lanechange.improved import mpc as M  # noqa: E402

CASES = [  # (경로, run, seed, 저장본 total_steps)
    ("offline", "steer_delay", 4010, 104),
    ("closed_loop_P0", "lidar_dropout", 3256, 197),
    ("closed_loop_P0", "steer_stuck", 3268, 222),
]
K_LIST = [0] + list(range(1, 200, 7))  # 0 = 섭동 없음


def run_case(path, run, seed, k_at, sign, field="y", capture_at=None, captured=None):
    """capture_at: 이 step의 solve에 넘어간 QP 데이터(q, l, u, A 값)와 OSQP 해를 captured에 담는다."""
    mod = R if path == "offline" else CL
    orig_step, orig_solve = mod.vehicle_step, M.ImprovedMPC.solve
    count, solves = [0], []

    def step(st, d, v, dt):
        out = orig_step(st, d, v, dt)
        count[0] += 1
        if count[0] == k_at:
            out = dataclasses.replace(out, **{field: math.nextafter(getattr(out, field), sign * math.inf)})
        return out

    def solve(self, *a, **k):
        if capture_at is not None and count[0] + 1 == capture_at:
            pu, ps = self.prob.update, self.prob.solve

            def upd(**kw):
                captured.update(kw)
                return pu(**kw)

            def sol(**kw):
                r = ps(**kw)
                captured.update(x=r.x.copy(), mpc=self)
                return r
            self.prob.update, self.prob.solve = upd, sol
            try:
                r = orig_solve(self, *a, **k)
            finally:
                self.prob.update, self.prob.solve = pu, ps
        else:
            r = orig_solve(self, *a, **k)
        solves.append((count[0], r.iterations, r.solver_status, r.delta_deg))
        return r

    mod.vehicle_step, M.ImprovedMPC.solve = step, solve
    try:
        if path == "offline":
            rec = ev.run_record(run, seed)
            steps, outcome = rec["total_steps"], rec["outcome"]
        else:
            res = CL.run_closed_loop_from_seed(run, seed, "P0", None)
            steps, outcome = res.total_steps, res.outcome
    finally:
        mod.vehicle_step, M.ImprovedMPC.solve = orig_step, orig_solve
    return steps, outcome, solves


def tight_optimum_deg(c):
    """같은 QP를 반복 상한 없이 아주 작은 허용오차로 다시 풀어 δ0를 돌려준다(참값에 가까운 최적해)."""
    m = c["mpc"]
    A = m.A.tocsc().copy()
    A.data[c["Ax_idx"]] = c["Ax"]
    p = osqp.OSQP()
    p.setup(P=m.P, q=c["q"], A=A, l=c["l"], u=c["u"], eps_abs=1e-12, eps_rel=1e-12,
            max_iter=2_000_000, polishing=True, verbose=False)
    r = p.solve()
    i = m._idx_delta(0)
    return math.degrees(c["x"][i]), math.degrees(r.x[i]), r.info.status


def main():
    for path, run, seed, saved in CASES:
        base_steps, base_outcome, base_solves = run_case(path, run, seed, 0, 1)
        counts, outcomes, flip = Counter(), Counter(), None
        for field in ("y", "psi"):
            for k in K_LIST[1:]:
                for sign in (1, -1):
                    steps, outcome, solves = run_case(path, run, seed, k, sign, field)
                    counts[steps] += 1
                    outcomes[outcome] += 1
                    if flip is None and steps != base_steps:
                        flip = (field, k, sign, steps, solves)
        print(f"{path} {run} seed={seed}: 저장본 {saved}, 섭동 없음 {base_steps}, "
              f"1 ulp 섭동 {sum(counts.values())}회의 total_steps 분포 {dict(sorted(counts.items()))}, "
              f"결과 분포 {dict(outcomes)} (섭동 없음: {base_outcome})")
        if flip:
            field, k, sign, steps, solves = flip
            for (sa, ia, sta, da), (_, ib, stb, db) in zip(base_solves, solves):
                if abs(da - db) > 0.01:
                    print(f"  예: step {k} 뒤 {field} {'+' if sign > 0 else '-'}1 ulp → {steps} step. "
                          f"조향이 처음 0.01° 넘게 갈라진 solve는 step {sa + 1}: {da:.3f}° vs {db:.3f}°, "
                          f"반복 {ia}({sta}) vs {ib}({stb})")
                    for label, kk in (("섭동 없음", 0), ("섭동", k)):
                        cap = {}
                        run_case(path, run, seed, kk, sign, field, capture_at=sa + 1, captured=cap)
                        got, opt, st = tight_optimum_deg(cap)
                        print(f"    {label}: 반환 δ0 {got:.3f}°, 같은 QP의 정밀 최적해 {opt:.3f}° ({st})")
                    break


if __name__ == "__main__":
    main()
