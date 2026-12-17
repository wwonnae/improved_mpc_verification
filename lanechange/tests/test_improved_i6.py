"""
I6(v3, docs/design/DESIGN_IMPROVED_V3.md) — ImprovedMPC 통합 테스트. dev 시나리오(seed 100~)만 쓴다.

- 끄면(기본) v2와 같다: 플래그 기본값, OSQP 설정, 같은 시나리오의 조향열.
- 켜면 모든 solve가 KKT 인증 정밀해를 쓰고, 그 조향이 독립 풀이(Clarabel 고정밀)와 같다.
- 결정론: 두 번 실행하면 비트 단위로 같다. 시간 제한으로 OSQP가 끊겨도 같은 최적해로 간다.
- 인증 실패 시에는 v2 경로(status 판정 → I3)로 간다.
"""
import math

import numpy as np
import pytest

from lanechange.baseline.world import generate_scenario
from lanechange.improved import config as improved_config
from lanechange.improved import qp_refine
from lanechange.improved.mpc import ImprovedMPC
from lanechange.improved.runner import run_episode

V2 = dict(enable_i1=True, enable_i1b=True, enable_i2=True, enable_i3=True, i2_variant="narrow",
          enable_i5=True, i5_max_iter=972)
V3 = dict(V2, enable_i6=True)


def _collect(mpc, seed, **kw):
    results = []
    orig = mpc.solve

    def solve(*a, **k):
        r = orig(*a, **k)
        results.append(r)
        return r
    mpc.solve = solve
    ep = run_episode(generate_scenario(seed), mpc=mpc, **kw)
    return ep, results


def test_i6_default_off_and_v2_path_unchanged():
    assert improved_config.ENABLE_I6_CERTIFIED_REFINE is False
    m2 = ImprovedMPC(**V2)
    assert m2.enable_i6 is False and not hasattr(m2, "_H_dense")
    ep_a, res_a = _collect(ImprovedMPC(**V2), 101)
    ep_b, res_b = _collect(ImprovedMPC(**V2, enable_i6=False), 101)
    assert [r.delta_deg for r in res_a] == [r.delta_deg for r in res_b]
    assert ep_a.outcome == ep_b.outcome and ep_a.total_steps == ep_b.total_steps
    assert all(not r.i6_certified and r.i6_source == "" for r in res_a)


@pytest.mark.parametrize("seed", [100, 105, 117])
def test_i6_every_solve_certified_and_matches_reference(seed):
    """블랙박스(dev): 켜면 모든 solve가 인증되고, 그 조향이 같은 QP의 독립 고정밀 해와 1e-6° 안에서 같다."""
    mpc = ImprovedMPC(**V3)
    captured = []
    orig_update = mpc.prob.update

    def upd(**k):
        captured.append(k)
        return orig_update(**k)
    mpc.prob.update = upd
    ep, results = _collect(mpc, seed)
    assert results and all(r.ok and r.i6_certified for r in results)
    assert {r.i6_source for r in results} <= {"active_set", "clarabel"}
    for k, r in zip(captured, results):
        A = mpc.A.copy()
        A.data[k["Ax_idx"]] = k["Ax"]
        x_ref, _, status = qp_refine.clarabel_solve(mpc._H_dense, k["q"], A.toarray(), k["l"], k["u"])
        assert status == "Solved"
        assert abs(r.delta_deg - math.degrees(x_ref[mpc._idx_delta(0)])) < 1e-6


def test_i6_deterministic_bitwise():
    _, r1 = _collect(ImprovedMPC(**V3), 110)
    _, r2 = _collect(ImprovedMPC(**V3), 110)
    assert [r.delta_deg for r in r1] == [r.delta_deg for r in r2]


def test_i6_same_optimum_when_osqp_cut_by_time_limit(monkeypatch):
    """time_limit을 아주 작게 해서 OSQP가 시간으로 끊겨도, 인증 정밀해는 끊기지 않은 실행과 같은 최적해다(1e-9° 안)."""
    _, ref = _collect(ImprovedMPC(**V3), 112)
    monkeypatch.setattr(improved_config, "I5_TIME_LIMIT_SEC", 1e-7)
    mpc = ImprovedMPC(**V3)
    _, cut = _collect(mpc, 112)
    assert any(r.time_limit_hit for r in cut)
    assert len(cut) == len(ref)
    assert max(abs(a.delta_deg - b.delta_deg) for a, b in zip(ref, cut)) < 1e-9


def test_i6_uncertified_falls_back_to_v2_path(monkeypatch):
    """화이트박스: 인증에 실패하면 v2와 같은 경로로 간다(조향이 v2 실행과 같다)."""
    fail = qp_refine.RefineResult(None, None, False, "none", 0, "forced")
    monkeypatch.setattr(qp_refine, "refine", lambda *a, **k: fail)
    _, r3 = _collect(ImprovedMPC(**V3), 103)
    _, r2 = _collect(ImprovedMPC(**V2), 103)
    assert [r.delta_deg for r in r3] == [r.delta_deg for r in r2]
    assert all(not r.i6_certified for r in r3)


def test_i6_row_groups_merge_only_constant_rows():
    """화이트박스: 미리 만든 행 묶음에서 속도에 따라 값이 바뀌는 동역학 행은 혼자다(합쳐지지 않는다)."""
    mpc = ImprovedMPC(**V3)
    counts = np.bincount(mpc._row_group)
    dyn = range(mpc._row_dyn0, mpc._row_dyn0 + 2 * (mpc.N - 1))
    assert all(counts[mpc._row_group[r]] == 1 for r in dyn)
    assert counts.max() >= 2   # δ0 경계 행과 첫 rate 행은 합쳐진다


def test_i2_wide_variant_and_cap_hit_without_i1():
    """화이트박스(improved/mpc.py): I2 'wide'(ψ 하한 없음)가 step 1에서 활성이면 y 하한만 기록하고,
    I1이 꺼진 채 반복 상한에 걸리면 조향 경계만으로 근사해 채택 여부를 정한다(rate 검사 없음)."""
    from lanechange.improved.sensors import FrontObstacleInfo
    mpc = ImprovedMPC(enable_i1=False, enable_i1b=True, enable_i2=True, enable_i3=False, i2_variant="wide",
                      enable_i5=True, i5_max_iter=1)
    info = FrontObstacleInfo(gap_near=0.0, gap_far=0.3, y_lo=-0.075, y_hi=0.075)
    r = mpc.solve(y0=0.0, psi0_rad=0.0, v0=0.5, target_y=0.30, state_name="EVADE_L", delta_prev_deg=0.0,
                  obstacle_info=info)
    assert r.i2_active and r.i2_y_lower_bound is not None and r.i2_psi_lower_bound is None
    assert r.solver_status == "maximum iterations reached"
    assert r.ok != r.approx_rejected
