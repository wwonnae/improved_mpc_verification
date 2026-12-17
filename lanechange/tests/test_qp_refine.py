"""
I6(v3, docs/design/DESIGN_IMPROVED_V3.md) — `improved/qp_refine.py` 단위 테스트.

화이트박스: 행 묶기, 쌍대 되돌리기, KKT 위반 계산, 활성집합 갱신의 각 분기(인증, 특이, 갱신 상한, 비유한 입력),
Clarabel 보조 풀이와 그 실패 경로.
블랙박스: 무작위 볼록 QP에서 인증된 해가 독립 풀이(Clarabel 고정밀)와 같은지, 출발점이 나빠도 인증되는지.
"""
import math

import numpy as np
import pytest
import scipy.sparse as sp

from lanechange.improved import qp_refine as Q


def _random_qp(seed, n=8, m_eq=2, m_box=6, curvature_zero=2):
    """등식·양쪽 경계·한쪽 경계가 섞이고, 일부 변수는 곡률 0(선형 비용)인 볼록 QP. 원점 근처에 실현가능점이 있다."""
    rng = np.random.default_rng(seed)
    B = rng.normal(size=(n, n))
    H = B @ B.T + 0.5 * np.eye(n)
    H[-curvature_zero:, :] = 0.0
    H[:, -curvature_zero:] = 0.0
    q = rng.normal(size=n)
    q[-curvature_zero:] = np.abs(q[-curvature_zero:]) + 1.0       # 곡률 0 변수는 비용이 양수 → 하한 0으로 묶인다
    A_eq = np.hstack([rng.normal(size=(m_eq, n - curvature_zero)), np.zeros((m_eq, curvature_zero))])
    A_box = rng.normal(size=(m_box, n))
    A_lb = np.hstack([np.zeros((curvature_zero, n - curvature_zero)), np.eye(curvature_zero)])   # 곡률 0 변수 ≥ 0
    A = np.vstack([A_eq, A_box, A_lb])
    x_feas = rng.normal(size=n) * 0.1
    x_feas[-curvature_zero:] = 0.5
    b_eq = A_eq @ x_feas
    ax = A_box @ x_feas
    l = np.concatenate([b_eq, ax - rng.uniform(0.05, 0.5, m_box), np.zeros(curvature_zero)])
    u = np.concatenate([b_eq, ax + rng.uniform(0.05, 0.5, m_box), np.full(curvature_zero, np.inf)])
    u[m_eq] = np.inf          # 한쪽만 있는 행
    l[m_eq + 1] = -np.inf
    return H, q, A, l, u


def _reference(H, q, A, l, u):
    x, lam, status = Q.clarabel_solve(H, q, A, l, u)
    assert status == "Solved"
    return x


@pytest.mark.parametrize("seed", range(40))
def test_refine_matches_independent_solution_on_random_qps(seed):
    """블랙박스: 출발점이 거친 근사(참해 + 잡음)여도 인증된 해가 나오고, 독립 풀이와 1e-6 안에서 같다."""
    H, q, A, l, u = _random_qp(seed)
    x_ref = _reference(H, q, A, l, u)
    rng = np.random.default_rng(1000 + seed)
    x0 = x_ref + rng.normal(scale=1e-3, size=x_ref.size)
    y0 = rng.normal(scale=1e-3, size=len(l))
    r = Q.refine(H, q, A, l, u, x0, y0)
    assert r.certified and r.reason == "ok"
    assert np.abs(r.x - x_ref).max() < 1e-6
    assert Q.certified(Q.kkt_violation(H, q, A, l, u, r.x, r.lam))


def test_refine_from_zero_start_still_certified():
    """블랙박스: 아무 정보 없는 출발점(0)에서도 활성집합 또는 Clarabel로 인증된다."""
    H, q, A, l, u = _random_qp(7)
    r = Q.refine(H, q, A, l, u, np.zeros(H.shape[0]), np.zeros(len(l)))
    assert r.certified
    assert np.abs(r.x - _reference(H, q, A, l, u)).max() < 1e-6


def test_exact_start_certifies_without_updates():
    """화이트박스: 참해와 참 쌍대에서 시작하면 갱신 0회로 활성집합 단계가 인증한다."""
    H, q, A, l, u = _random_qp(3)
    x, lam, status = Q.clarabel_solve(H, q, A, l, u)
    x2, lam2, ok, k, reason = Q.active_set_refine(H, q, A, l, u, x, lam)
    assert ok and k == 0 and reason == "ok"


def test_nonfinite_start_goes_to_clarabel():
    """화이트박스: OSQP 해가 NaN이면 활성집합 단계를 건너뛰고 Clarabel 해가 인증된다."""
    H, q, A, l, u = _random_qp(5)
    x0 = np.full(H.shape[0], np.nan)
    assert Q.active_set_refine(H, q, A, l, u, x0, np.zeros(len(l)))[4] == "osqp_nonfinite"
    r = Q.refine(H, q, A, l, u, x0, np.zeros(len(l)))
    assert r.certified and r.source == "clarabel" and r.iterations == 0


def test_active_set_max_iter_reported():
    """화이트박스: 갱신 상한 0으로 나쁜 출발점을 주면 'max_iter'를 돌려준다."""
    H, q, A, l, u = _random_qp(11)
    out = Q.active_set_refine(H, q, A, l, u, np.zeros(H.shape[0]), -np.ones(len(l)) * 1e3, max_iter=0)
    assert out[2] is False and out[4] in ("max_iter", "singular")


def test_singular_working_set_reported():
    """화이트박스: 곡률 0 변수가 어떤 활성 제약에도 묶이지 않으면 KKT 행렬이 특이하다 → 'singular'."""
    H = np.diag([2.0, 0.0])
    q = np.array([0.0, 1.0])
    A = np.array([[1.0, 0.0], [0.0, 1.0]])
    l = np.array([-1.0, 0.0])
    u = np.array([1.0, np.inf])
    # y0 = 0, x0의 둘째 변수가 하한에서 멀다 → 활성집합이 비어 둘째 변수 방향이 특이
    out = Q.active_set_refine(H, q, A, l, u, np.array([0.0, 5.0]), np.zeros(2))
    assert out[2] is False and out[4] == "singular"
    r = Q.refine(H, q, A, l, u, np.array([0.0, 5.0]), np.zeros(2))
    assert r.certified and r.source == "clarabel"
    assert np.allclose(r.x, [0.0, 0.0], atol=1e-9)


def test_merge_identical_rows_tightens_bounds_and_keeps_order():
    A = np.array([[1.0, 0.0], [0.0, 1.0], [1.0, 0.0]])
    l = np.array([-2.0, -1.0, -0.5])
    u = np.array([2.0, 1.0, 3.0])
    Am, lm, um, g = Q.merge_identical_rows(A, l, u)
    assert g.tolist() == [0, 1, 0]
    assert np.array_equal(Am, A[:2])
    assert lm.tolist() == [-0.5, -1.0] and um.tolist() == [2.0, 1.0]
    Am2, lm2, um2, g2 = Q.merge_identical_rows(A, l, u, group=g)   # 묶음 재사용 경로
    assert np.array_equal(Am2, Am) and np.array_equal(lm2, lm) and np.array_equal(um2, um)


def test_duplicate_active_rows_do_not_make_kkt_singular():
    """화이트박스: 같은 행 두 개(δ0 경계와 첫 rate 행 같은 경우)가 같은 값에서 동시에 걸려도 인증된다."""
    H = np.array([[2.0]])
    q = np.array([-10.0])          # 제약이 없으면 x = 5
    A = np.array([[1.0], [1.0]])
    l = np.array([-1.0, -3.0])
    u = np.array([1.0, 1.0])       # 두 행 모두 상한 1에서 활성
    r = Q.refine(H, q, A, l, u, np.array([0.9]), np.array([1.0, 1.0]))
    assert r.certified and r.source == "active_set"
    assert r.x[0] == pytest.approx(1.0)
    assert r.lam.sum() == pytest.approx(8.0) and np.count_nonzero(r.lam) == 1   # 쌍대는 한 행에만


def test_scatter_duals_prefers_row_at_bound():
    group = np.array([0, 0, 1])
    lam_m = np.array([2.0, -1.0])
    Ax = np.array([1.0, 1.0, -1.0])
    l = np.array([-5.0, -5.0, -1.0])
    u = np.array([3.0, 1.0, 1.0])
    lam = Q._scatter_duals(lam_m, group, Ax, l, u)
    assert lam.tolist() == [0.0, 2.0, -1.0]


def test_kkt_violation_detects_each_condition():
    H = np.array([[2.0]])
    q = np.array([-4.0])
    A = np.array([[1.0]])
    l = np.array([-np.inf])
    u = np.array([1.0])
    good = Q.kkt_violation(H, q, A, l, u, np.array([1.0]), np.array([2.0]))
    assert Q.certified(good)
    assert Q.kkt_violation(H, q, A, l, u, np.array([1.0]), np.array([1.0]))["stationarity"] > 1      # 정상성
    assert Q.kkt_violation(H, q, A, l, u, np.array([1.1]), np.array([1.8]))["primal"] > 1            # 원 실현가능성
    bad_sign = Q.kkt_violation(H, np.array([0.0]), A, l, u, np.array([0.0]), np.array([-1.0]))
    assert bad_sign["dual"] > 1                                                                       # 하한 없는 행에 λ<0
    comp = Q.kkt_violation(np.array([[0.0]]), np.array([-1.0]), A, l, u, np.array([0.5]), np.array([1.0]))
    assert comp["complementarity"] > 1                                                                # λ>0인데 경계에서 떨어짐


def test_refine_reports_failure_when_clarabel_fails(monkeypatch):
    """화이트박스: 활성집합도 Clarabel도 실패하면 인증 실패와 사유를 돌려준다(호출부는 v2 경로로 간다)."""
    H, q, A, l, u = _random_qp(9)
    monkeypatch.setattr(Q, "active_set_refine", lambda *a, **k: (None, None, False, 3, "max_iter"))
    monkeypatch.setattr(Q, "clarabel_solve", lambda *a, **k: (np.zeros(H.shape[0]), np.zeros(len(l)), "MaxIterations"))
    r = Q.refine(H, q, A, l, u, np.zeros(H.shape[0]), np.zeros(len(l)))
    assert not r.certified and r.source == "none" and r.reason == "max_iter+clarabel_MaxIterations"


def test_refine_rejects_uncertifiable_clarabel_solution(monkeypatch):
    """화이트박스: Clarabel이 Solved라도 KKT 검사를 못 통과하면 쓰지 않는다."""
    H, q, A, l, u = _random_qp(10)
    calls = {"n": 0}

    def fake_refine(*a, **k):
        calls["n"] += 1
        return None, None, False, 2, "singular"
    monkeypatch.setattr(Q, "active_set_refine", fake_refine)
    monkeypatch.setattr(Q, "clarabel_solve", lambda *a, **k: (np.full(H.shape[0], 9.0), np.zeros(len(l)), "Solved"))
    r = Q.refine(H, q, A, l, u, np.zeros(H.shape[0]), np.zeros(len(l)))
    assert not r.certified and r.reason == "singular+clarabel_kkt" and calls["n"] == 2


def test_refine_accepts_certified_clarabel_without_second_refine(monkeypatch):
    """화이트박스: Clarabel 해에서 활성집합 재정렬이 실패해도 Clarabel 해 자체가 KKT를 통과하면 쓴다."""
    H, q, A, l, u = _random_qp(12)
    x, lam, st = Q.clarabel_solve(H, q, A, l, u)
    monkeypatch.setattr(Q, "active_set_refine", lambda *a, **k: (None, None, False, 1, "singular"))
    monkeypatch.setattr(Q, "kkt_violation", lambda *a, **k: dict(stationarity=0.0, primal=0.0, dual=0.0, complementarity=0.0))
    r = Q.refine(H, q, A, l, u, x, lam)
    assert r.certified and r.source == "clarabel" and np.array_equal(r.x, x)


def test_symmetric_from_upper():
    P = sp.csc_matrix(np.array([[2.0, 1.0], [0.0, 3.0]]))
    assert np.array_equal(Q.symmetric_from_upper(P), np.array([[2.0, 1.0], [1.0, 3.0]]))


def test_refine_is_deterministic():
    """같은 입력이면 비트 단위로 같은 해(활성집합·LU 분해는 결정론적)."""
    H, q, A, l, u = _random_qp(21)
    x0 = _reference(H, q, A, l, u) + 1e-4
    r1 = Q.refine(H, q, A, l, u, x0, np.zeros(len(l)))
    r2 = Q.refine(H, q, A, l, u, x0, np.zeros(len(l)))
    assert np.array_equal(r1.x, r2.x) and np.array_equal(r1.lam, r2.lam)


def test_linear_algebra_failure_reported_as_singular(monkeypatch):
    """화이트박스: LU 분해가 예외를 내면 'singular'로 돌려준다(인증하지 않는다)."""
    H, q, A, l, u = _random_qp(13)

    def boom(*a, **k):
        raise np.linalg.LinAlgError("forced")
    monkeypatch.setattr(Q.la, "lu_factor", boom)
    out = Q.active_set_refine(H, q, A, l, u, np.zeros(H.shape[0]), np.zeros(len(l)))
    assert out[2] is False and out[4] == "singular"


def test_nonfinite_kkt_solution_reported(monkeypatch):
    """화이트박스: KKT 해에 NaN이 나오면 'nonfinite'로 돌려준다."""
    H, q, A, l, u = _random_qp(14)
    monkeypatch.setattr(Q.la, "lu_solve", lambda lu, rhs, check_finite=False: np.full(rhs.shape, np.nan))
    out = Q.active_set_refine(H, q, A, l, u, np.zeros(H.shape[0]), np.zeros(len(l)))
    assert out[2] is False and out[4] == "nonfinite"


def test_kkt_check_failure_after_converged_active_set(monkeypatch):
    """화이트박스: 활성집합이 수렴해도 최종 KKT 검사를 못 통과하면 인증하지 않는다('kkt_check')."""
    H, q, A, l, u = _random_qp(15)
    x, lam, st = Q.clarabel_solve(H, q, A, l, u)
    monkeypatch.setattr(Q, "certified", lambda viol: False)
    out = Q.active_set_refine(H, q, A, l, u, x, lam)
    assert out[2] is False and out[4] == "kkt_check"
