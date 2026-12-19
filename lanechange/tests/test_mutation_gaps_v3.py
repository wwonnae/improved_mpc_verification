"""변이 테스트 3차(v3 신규 코드, docs/verification/mutation/PREREGISTRATION_V3.md)에서 찾은 테스트 공백 보강.

대상: `improved/qp_refine.py`(I6), `improved/mpc.py`의 I6·I7 연결부, `improved/lateral.py`의 I7 판정.
설계 근거: docs/design/DESIGN_IMPROVED_V3.md §2(I6 KKT 인증), §5(I7).
각 테스트는 함수가 돌려주는 값(해, 쌍대, 인증 여부, 경로, 갱신 횟수, 사유, KKT 위반 비율, MPC 결과 필드)만 확인한다.
"""
import math
import time

import numpy as np
import pytest

from lanechange.baseline.world import generate_scenario
from lanechange.improved import config as improved_config
from lanechange.improved import qp_refine as Q
from lanechange.improved.mpc import ImprovedMPC
from lanechange.improved.runner import run_episode

INF = np.inf
V3 = dict(improved_config.V3_FLAGS)


def _v(x):
    return np.array(x, dtype=float)


def _kkt(H, q, A, l, u, x, lam):
    return Q.kkt_violation(_v(H), _v(q), _v(A), _v(l), _v(u), _v(x), _v(lam))


def _asr(H, q, A, l, u, x0, y0, **kw):
    return Q.active_set_refine(_v(H), _v(q), _v(A), _v(l), _v(u), _v(x0), _v(y0), **kw)


# ---------------------------------------------------------------- KKT 위반 비율의 정확한 값
def test_kkt_stationarity_ratio_exact_value():
    """DESIGN_IMPROVED_V3.md §2: 정상성 비율 = ‖Hx+q+Aᵀλ‖∞ / (1e-9·(1+‖q‖∞)). 실현가능하면 원 비율은 0이다."""
    v = _kkt([[2.0]], [-3.0], [[1.0]], [-INF], [INF], [1.0], [0.0])
    assert v["stationarity"] == pytest.approx(1.0 / (1e-9 * 4.0), rel=1e-12)
    assert v["primal"] == 0.0 and v["dual"] == 0.0 and v["complementarity"] == 0.0


@pytest.mark.parametrize("l,u,x,expected", [
    ([-INF], [2.0], [2.5], 0.5 / (1e-9 * 3.0)),      # 상한 위반 0.5, |u| = 2
    ([-2.0], [INF], [-2.5], 0.5 / (1e-9 * 3.0)),     # 하한 위반 0.5, |l| = 2
])
def test_kkt_primal_ratio_exact_value(l, u, x, expected):
    """DESIGN_IMPROVED_V3.md §2: 원 실현가능성 비율 = 위반량 / (1e-9·(1+|경계|))."""
    v = _kkt([[0.0]], [0.0], [[1.0]], l, u, x, [0.0])
    assert v["primal"] == pytest.approx(expected, rel=1e-12)


def test_kkt_dual_ratio_exact_value():
    """DESIGN_IMPROVED_V3.md §2: 상한이 없는 행의 λ>0(0<λ<1 포함)은 부호 위반이고, 비율 = |λ| / (1e-9·(1+max|λ|))."""
    v = _kkt([[0.0]], [-0.5], [[1.0]], [-1.0], [INF], [0.0], [0.5])
    assert v["dual"] == pytest.approx(0.5 / (1e-9 * 1.5), rel=1e-12)


@pytest.mark.parametrize("l,u,x,lam,expected", [
    ([-1.0], [3.0], [0.25], [0.7], 2.75 / (1e-9 * 5.0)),     # 양쪽 경계 행: λ>0인데 상한에서 2.75 떨어짐, |u|+|l| = 4
    ([-INF], [1.0], [-0.25], [0.4], 1.25 / (1e-9 * 2.0)),    # 상한만: |u| = 1
    ([-0.5], [INF], [0.5], [-0.6], 1.0 / (1e-9 * 1.5)),      # 하한만: |l| = 0.5
])
def test_kkt_complementarity_ratio_exact_value(l, u, x, lam, expected):
    """DESIGN_IMPROVED_V3.md §2: 상보성 비율 = 경계까지 거리 / (1e-9·(1+|u|+|l|)), 유한한 경계만 더한다. 등식이 아닌 행만 본다."""
    v = _kkt([[0.0]], [-lam[0]], [[1.0]], l, u, x, lam)
    assert v["complementarity"] == pytest.approx(expected, rel=1e-12)


def test_kkt_complementarity_threshold_is_strict():
    """DESIGN_IMPROVED_V3.md §2: |λ|가 쌍대 허용오차(1e-9·(1+max|λ|))와 정확히 같으면 활성으로 보지 않는다(상보성 검사 안 함)."""
    s = Q.DUAL_TOL * (1 + 4.0)
    A = [[1.0, 0.0], [0.0, 1.0]]
    up = _kkt(np.zeros((2, 2)), [0.0, 0.0], A, [0.0, -INF], [0.0, 1.0], [0.0, 0.0], [4.0, s])
    lo = _kkt(np.zeros((2, 2)), [0.0, 0.0], A, [0.0, -1.0], [0.0, INF], [0.0, 0.0], [4.0, -s])
    assert up["complementarity"] == 0.0 and lo["complementarity"] == 0.0


def test_certified_accepts_ratio_exactly_one():
    """DESIGN_IMPROVED_V3.md §2: 비율이 1 이하이면 만족이다(경계 포함)."""
    assert Q.certified(dict(a=1.0, b=0.0))
    assert not Q.certified(dict(a=1.0 + 1e-12))


# ---------------------------------------------------------------- 행 묶기·쌍대 되돌리기
def test_merge_identical_rows_with_no_rows():
    """DESIGN_IMPROVED_V3.md §2: 제약 행이 없으면 빈 결과를 돌려준다."""
    Am, lm, um, g = Q.merge_identical_rows(np.zeros((0, 2)), np.zeros(0), np.zeros(0))
    assert Am.shape == (0, 2) and lm.size == 0 and um.size == 0 and g.size == 0


def test_scatter_duals_small_positive_dual_goes_to_upper_bound_row():
    """DESIGN_IMPROVED_V3.md §2: 0<λ<1이어도 부호가 양이면 상한에 가장 가까운 행에 준다."""
    lam = Q._scatter_duals(_v([0.5]), np.array([0, 0]), _v([1.0, 1.0]), _v([-5.0, -5.0]), _v([3.0, 1.0]))
    assert lam.tolist() == [0.0, 0.5]


def test_scatter_duals_uses_distance_to_bound():
    """DESIGN_IMPROVED_V3.md §2: 거리는 |Ax − 경계|다(하한 쌍대는 하한에 가장 가까운 행)."""
    lam = Q._scatter_duals(_v([-2.0]), np.array([0, 0]), _v([1.0, 1.0]), _v([0.5, -2.0]), _v([INF, INF]))
    assert lam.tolist() == [-2.0, 0.0]


# ---------------------------------------------------------------- 활성집합 정밀화: 출발 집합
def test_active_set_nonfinite_dual_start_rejected():
    """DESIGN_IMPROVED_V3.md §2: OSQP 쌍대(y)가 NaN이면 활성집합 단계를 쓰지 않는다."""
    out = _asr([[2.0]], [-1.0], [[1.0]], [-INF], [1.0], [0.0], [np.nan])
    assert out[2] is False and out[4] == "osqp_nonfinite"


@pytest.mark.parametrize("x0", [1 - 5e-7, 1 - 1e-7])
def test_active_set_start_includes_row_within_primal_gap(x0):
    """DESIGN_IMPROVED_V3.md §2: 쌍대가 0이어도 경계까지 1e-6 안이면 처음부터 활성으로 보아 갱신 없이 인증한다."""
    x, lam, ok, k, reason = _asr([[2.0]], [-10.0], [[1.0]], [-INF], [1.0], [x0], [0.0])
    assert ok and k == 0 and x[0] == pytest.approx(1.0) and lam[0] == pytest.approx(8.0)


def test_active_set_start_excludes_row_exactly_at_primal_gap():
    """DESIGN_IMPROVED_V3.md §2: 경계까지 거리가 정확히 1e-6이면 처음 집합에 넣지 않는다(갱신 1회로 인증)."""
    out = _asr([[2.0]], [-10.0], [[1.0]], [-INF], [0.0], [-Q.ACTIVE_PRIMAL_GAP], [0.0])
    assert out[2] and out[3] == 1
    out = _asr([[2.0]], [10.0], [[1.0]], [0.0], [INF], [Q.ACTIVE_PRIMAL_GAP], [0.0])
    assert out[2] and out[3] == 1


def test_active_set_start_dual_threshold_is_strict_and_relative():
    """DESIGN_IMPROVED_V3.md §2: 쌍대로 활성 판단하는 문턱은 1e-7·max(1, max|y|)이고, 같으면 활성이 아니다."""
    for y in (1e-7, 5e-8):            # 문턱과 같음 / 문턱 아래(작은 y에서도 문턱은 1e-7)
        out = _asr([[2.0]], [-1.0], [[1.0]], [-INF], [1.0], [0.0], [y])
        assert out[2] and out[3] == 0 and out[0][0] == pytest.approx(0.5)
        out = _asr([[2.0]], [1.0], [[1.0]], [-1.0], [INF], [0.0], [-y])
        assert out[2] and out[3] == 0 and out[0][0] == pytest.approx(-0.5)


def test_active_set_start_ignores_wrong_sign_dual_near_lower_bound():
    """DESIGN_IMPROVED_V3.md §2: 하한 근처라도 쌍대가 양(상한 쪽 부호)이면 하한 활성으로 보지 않는다."""
    out = _asr([[2.0]], [1.0], [[1.0]], [0.0], [INF], [5e-7], [0.5])
    assert out[2] and out[3] == 1 and out[0][0] == pytest.approx(0.0)


def test_active_set_start_near_both_bounds_keeps_lower_only():
    """DESIGN_IMPROVED_V3.md §2: 두 경계가 모두 가까우면 하한만 활성으로 둔다(한 행이 두 경계에 동시에 걸리지 않음)."""
    x, lam, ok, k, reason = _asr([[1.0]], [0.0], [[1.0]], [1.0], [1.0 + 5e-7], [1.0], [0.0])
    assert ok and k == 0 and x[0] == 1.0


# ---------------------------------------------------------------- 활성집합 정밀화: 갱신
@pytest.mark.parametrize("q,l,u,x_star", [(-10.0, -INF, 1.0, 1.0), (10.0, -1.0, INF, -1.0)])
def test_active_set_adds_violated_bound(q, l, u, x_star):
    """DESIGN_IMPROVED_V3.md §2: 위반한 경계를 넣어 다시 푼다(기본 상한·갱신 상한 1에서 갱신 1회로 인증)."""
    for kw in (dict(), dict(max_iter=1)):
        x, lam, ok, k, reason = _asr([[2.0]], [q], [[1.0]], [l], [u], [0.0], [0.0], **kw)
        assert ok and k == 1 and reason == "ok" and x[0] == pytest.approx(x_star)


@pytest.mark.parametrize("q,l,u,x0,y0,x_star", [(-1.0, -INF, 1.0, 1.0, 0.5, 0.5), (1.0, -1.0, INF, -1.0, -0.5, -0.5)])
def test_active_set_drops_wrong_sign_bound(q, l, u, x0, y0, x_star):
    """DESIGN_IMPROVED_V3.md §2: 쌍대 부호가 틀린 활성 경계를 빼고 다시 푼다(갱신 1회로 인증)."""
    x, lam, ok, k, reason = _asr([[2.0]], [q], [[1.0]], [l], [u], [x0], [y0])
    assert ok and k == 1 and x[0] == pytest.approx(x_star) and lam[0] == 0.0


@pytest.mark.parametrize("upper", [True, False])
def test_active_set_primal_tolerance_is_relative_to_bound(upper):
    """DESIGN_IMPROVED_V3.md §2: 경계 위반 판정은 1e-9·(1+|경계|)보다 클 때만이다(같거나 작으면 위반 아님)."""
    s = 1.0 if upper else -1.0
    for bound, gap in ((0.0, 1e-9), (1.0, 1e-9)):     # 문턱과 같음 / 문턱(2e-9)의 절반
        b = s * bound
        lu = ([-INF], [b]) if upper else ([b], [INF])
        x, lam, ok, k, reason = _asr([[1.0]], [-(b + s * gap)], [[1.0]], *lu, [-s * 5.0], [0.0])   # 출발점은 경계에서 멀다
        assert ok and k == 0 and x[0] == b + s * gap


@pytest.mark.parametrize("delta", [1.0005e-6])
def test_active_set_dual_tolerance_scales_with_largest_dual(delta):
    """DESIGN_IMPROVED_V3.md §2: 활성 경계의 틀린 부호는 1e-9·(1+max|λ|) 안이면 그대로 둔다(큰 등식 쌍대가 문턱을 키운다)."""
    H = np.eye(2)
    A = [[1.0, 0.0], [0.0, 1.0]]
    x, lam, ok, k, reason = _asr(H, [delta, -1000.0], A, [-INF, 0.0], [0.0, 0.0], [0.0, 0.0], [1.0, 0.0])
    assert ok and k == 0 and x.tolist() == [0.0, 0.0]


def test_active_set_dual_tolerance_with_small_duals():
    """DESIGN_IMPROVED_V3.md §2: 쌍대가 모두 1보다 작으면 문턱은 1e-9·(1+max|λ|)로 1e-9 근처다(1.5e-9 틀린 부호는 뺀다)."""
    x, lam, ok, k, reason = _asr([[1.0]], [1.5e-9], [[1.0]], [-INF], [0.0], [0.0], [1.0])
    assert ok and k == 1 and x[0] == pytest.approx(-1.5e-9, rel=1e-9)


@pytest.mark.parametrize("upper", [True, False])
def test_active_set_dual_sign_threshold_is_strict(upper):
    """DESIGN_IMPROVED_V3.md §2: 틀린 부호의 크기가 문턱과 정확히 같으면 빼지 않는다(그대로 인증)."""
    D = Q.DUAL_TOL * (1 + 1000.0)
    H = np.eye(2)
    A = [[1.0, 0.0], [0.0, 1.0]]
    if upper:
        out = _asr(H, [D, -1000.0], A, [-INF, 0.0], [0.0, 0.0], [0.0, 0.0], [1.0, 0.0])
    else:
        out = _asr(H, [-D, -1000.0], A, [0.0, 0.0], [INF, 0.0], [0.0, 0.0], [-1.0, 0.0])
    assert out[2] and out[3] == 0


def _row_scaled_qps():
    from lanechange.tests.test_qp_refine import _random_qp
    for seed in range(60):
        H, q, A, l, u = _random_qp(seed, n=10, m_eq=3, m_box=8)
        s = np.logspace(0, 8, A.shape[0])
        np.random.default_rng(seed).shuffle(s)
        yield H, q, A * s[:, None], l * s, u * s


def test_active_set_iterative_refinement_reduces_kkt_residual():
    """DESIGN_IMPROVED_V3.md §2: KKT 연립방정식을 반복 정밀화 1회로 다시 맞추므로, 행 크기가 1e8배까지 차이 나는 문제에서도
    정상성 잔차가 허용오차의 1e-6배 이하다(정밀화가 없으면 이 문제들에서 1e-5배 이상이 나온다 — 변이 탐색 기록)."""
    worst, n = 0.0, 0
    for H, q, A, l, u in _row_scaled_qps():
        x, lam, status = Q.clarabel_solve(H, q, A, l, u)
        out = Q.active_set_refine(H, q, A, l, u, x, lam)
        if out[2]:
            n += 1
            worst = max(worst, Q.kkt_violation(H, q, A, l, u, out[0], out[1])["stationarity"])
    assert n >= 40
    assert worst <= 1e-6


# ---------------------------------------------------------------- Clarabel 보조 풀이
def test_clarabel_solve_prints_nothing(capfd):
    """DESIGN_IMPROVED_V3.md §2: 보조 풀이는 제어 루프 안에서 불리므로 표준 출력에 아무것도 쓰지 않는다."""
    from lanechange.tests.test_qp_refine import _random_qp
    Q.clarabel_solve(*_random_qp(1))
    out, err = capfd.readouterr()
    assert out == "" and err == ""


def test_clarabel_duals_satisfy_kkt_including_equalities():
    """DESIGN_IMPROVED_V3.md §2: Clarabel이 돌려준 (x, λ) 자체가 KKT 검사를 통과한다(등식 행의 쌍대 포함)."""
    from lanechange.tests.test_qp_refine import _random_qp
    for seed in range(10):
        H, q, A, l, u = _random_qp(seed)
        x, lam, status = Q.clarabel_solve(H, q, A, l, u)
        assert status == "Solved"
        v = Q.kkt_violation(H, q, A, l, u, x, lam)
        assert v["stationarity"] <= 1.0


def test_refine_rejects_nonfinite_clarabel_solution(monkeypatch):
    """DESIGN_IMPROVED_V3.md §2: Clarabel이 'Solved'라고 해도 해가 유한하지 않으면 쓰지 않고 그 상태를 사유로 남긴다."""
    monkeypatch.setattr(Q, "clarabel_solve", lambda *a: (np.full(1, np.nan), np.zeros(1), "Solved"))
    r = Q.refine(_v([[2.0]]), _v([-1.0]), _v([[1.0]]), _v([-INF]), _v([1.0]), _v([np.nan]), _v([0.0]))
    assert not r.certified and r.reason == "osqp_nonfinite+clarabel_Solved"


# ---------------------------------------------------------------- ImprovedMPC의 I6·I7 연결부
def test_i7_accepts_threshold_below_one_degree():
    """DESIGN_IMPROVED_V3.md §5: I7 임계값은 양수이기만 하면 된다(1° 미만도 허용)."""
    mpc = ImprovedMPC(**dict(V3, i7_psi_max_deg=0.5))
    assert mpc.i7_psi_max_deg == 0.5


def _patched_groups(monkeypatch, rows_to_merge):
    ref = ImprovedMPC(**V3)
    orig = Q.row_groups

    def groups(A):
        g = orig(A).copy()
        a, b = rows_to_merge(ref)
        g[b] = g[a]
        return g
    monkeypatch.setattr(Q, "row_groups", groups)
    return ref


def test_i6_guard_rejects_merged_dynamics_row(monkeypatch):
    """DESIGN_IMPROVED_V3.md §2: 속도에 따라 값이 바뀌는 동역학 행(마지막 행 포함)이 다른 행과 합쳐지면 생성 단계에서 막는다."""
    _patched_groups(monkeypatch, lambda m: (m._row_y_lo0, m._row_dyn0 + 2 * (m.N - 1) - 1))
    with pytest.raises(AssertionError):
        ImprovedMPC(**V3)


def test_i6_guard_checks_only_dynamics_rows(monkeypatch):
    """DESIGN_IMPROVED_V3.md §2: 동역학 행 바로 뒤의 행끼리 합쳐지는 것은 막지 않는다(검사 범위는 동역학 행 2·(N−1)개)."""
    end = None

    def pick(m):
        nonlocal end
        end = m._row_dyn0 + 2 * (m.N - 1)
        return end, end + 1
    _patched_groups(monkeypatch, pick)
    mpc = ImprovedMPC(**V3)
    assert mpc._row_group[end] == mpc._row_group[end + 1]


def test_i6_certified_solution_feeds_i3_shift(monkeypatch):
    """DESIGN_IMPROVED_V3.md §2·DESIGN_IMPROVED.md I3: I6로 인증된 조향열은 다음 solve가 실패할 때 I3 shift의 출발점이 된다."""
    mpc = ImprovedMPC(**V3)
    seen = []
    orig = Q.refine

    def spy(*a, **k):
        r = orig(*a, **k)
        seen.append(r)
        return r
    monkeypatch.setattr(Q, "refine", spy)
    r1 = mpc.solve(y0=0.0, psi0_rad=0.0, v0=0.5, target_y=0.3, state_name="EVADE_L", delta_prev_deg=0.0)
    assert r1.i6_certified
    second = [mpc._idx_delta(k) for k in range(mpc.N)][1]
    expected = math.degrees(seen[-1].x[second])
    monkeypatch.setattr(Q, "refine", lambda *a, **k: Q.RefineResult(None, None, False, "none", 0, "forced"))
    orig_solve = mpc.prob.solve

    def failing(**k):
        res = orig_solve(**k)
        res.info.status = "primal infeasible"
        return res
    monkeypatch.setattr(mpc.prob, "solve", failing)
    r2 = mpc.solve(y0=0.0, psi0_rad=0.0, v0=0.5, target_y=0.3, state_name="EVADE_L", delta_prev_deg=r1.delta_deg)
    assert r2.warm_start_shift_used and r2.delta_deg == pytest.approx(expected, rel=1e-12)


def test_i6_compute_time_is_elapsed_milliseconds():
    """DESIGN_IMPROVED_V3.md §2: I6 경로의 compute_time_ms는 solve 호출 안에서 흐른 시간(ms)이다."""
    mpc = ImprovedMPC(**V3)
    mpc.solve(y0=0.0, psi0_rad=0.0, v0=0.5, target_y=0.3, state_name="EVADE_L")   # 첫 호출(준비) 제외
    t0 = time.perf_counter()
    r = mpc.solve(y0=0.01, psi0_rad=0.0, v0=0.5, target_y=0.3, state_name="EVADE_L")
    wall_ms = (time.perf_counter() - t0) * 1000.0
    assert r.i6_certified
    assert 0.01 < r.compute_time_ms <= wall_ms
