"""I6(v3, docs/design/DESIGN_IMPROVED_V3.md): OSQP 해를 KKT 조건으로 검증한 정밀해로 바꾼다.

배경: v2(I5)는 OSQP를 반복 상한 972에서 끊는다. 상한에서 끊긴 근사해는 같은 QP의 최적해에서 최대 수 도
벗어났고, "solved" 해도 결합 허용오차(eps_abs + eps_rel·‖q‖, ‖q‖에 슬랙 벌점 1e4가 들어감)가 느슨해 0.1° 넘게
벗어나는 경우가 있었다(DESIGN_IMPROVED_V3.md §0). 반복을 늘려도 일부 문제는 10만 회 안에 수렴하지 않았다.

방법(순서대로, 앞 단계에서 인증되면 멈춘다):
1. 활성집합 정밀화: OSQP의 쌍대 변수(y)와 원변수(x)로 활성 제약을 추정하고, 그 제약을 등식으로 둔 KKT 연립방정식을
   푼다. 결과가 KKT 조건(원 실현가능성, 쌍대 부호)을 허용오차 안에서 만족하면 그 해는 이 볼록 QP의 최적해다(인증).
   만족하지 않으면 위반 제약을 넣고 부호가 틀린 제약을 빼서 다시 푼다(primal-dual active set, 최대 REFINE_MAX_ITER회).
2. 1이 인증되지 않으면 Clarabel(내점법, 허용오차 1e-10)로 같은 QP를 풀고, 그 해도 같은 KKT 검사를 통과해야 쓴다.
3. 둘 다 실패하면 인증 실패를 돌려준다(호출부는 v2와 같은 경로 — status 판정·I3 — 로 간다).

δ 블록의 헤시안이 양의 정부호라 최적 조향열은 유일하다. 슬랙 방향은 곡률이 0이라 KKT 행렬이 특이할 수 있는데,
그때는 활성집합 추정이 틀린 것이므로 인증하지 않는다.

문제 형식은 OSQP와 같다: minimize ½xᵀPx + qᵀx s.t. l ≤ Ax ≤ u (P는 상삼각 CSC, l == u인 행은 등식).
"""
import warnings
from dataclasses import dataclass
from typing import Optional, Tuple

import numpy as np
import scipy.linalg as la
import scipy.sparse as sp

REFINE_MAX_ITER = 10          # 활성집합 갱신 최대 횟수(dev에서 인증된 경우는 모두 10회 이내)
PRIMAL_TOL = 1e-9             # 원 실현가능성: 위반량 ≤ PRIMAL_TOL·(1 + |경계|)
DUAL_TOL = 1e-9               # 쌍대 부호: 틀린 부호 크기 ≤ DUAL_TOL·(1 + max|λ|)
STATIONARITY_TOL = 1e-9       # ‖Px + q + Aᵀλ‖∞ ≤ STATIONARITY_TOL·(1 + ‖q‖∞)
ACTIVE_PRIMAL_GAP = 1e-6      # 초기 활성집합: 경계까지 이 거리 안이고 쌍대 부호가 맞으면 활성으로 본다
CLARABEL_TOL = 1e-10


@dataclass
class RefineResult:
    x: Optional[np.ndarray]       # 인증된 해(없으면 None)
    lam: Optional[np.ndarray]     # 원래 행 기준 쌍대 변수(OSQP 부호: 상한 활성 > 0, 하한 활성 < 0)
    certified: bool
    source: str                   # "active_set" | "clarabel" | "none"
    iterations: int               # 활성집합 갱신 횟수(인증된 단계 기준, clarabel이면 활성집합 시도 횟수)
    reason: str                   # 인증 실패 사유(성공이면 "ok")


def symmetric_from_upper(P_upper) -> np.ndarray:
    """OSQP용 상삼각 P를 대칭 밀집 행렬로 바꾼다."""
    U = sp.csc_matrix(P_upper).toarray()
    return U + U.T - np.diag(np.diag(U))


def row_groups(A: np.ndarray) -> np.ndarray:
    """계수가 완전히 같은 행끼리 같은 번호를 준다(처음 나온 순서대로 0, 1, …)."""
    keys = {}
    group = np.empty(A.shape[0], dtype=int)
    for i in range(A.shape[0]):
        group[i] = keys.setdefault(A[i].tobytes(), len(keys))
    return group


def merge_identical_rows(A: np.ndarray, l: np.ndarray, u: np.ndarray, group: Optional[np.ndarray] = None):
    """계수가 완전히 같은 행을 하나로 합친다(l = 최댓값, u = 최솟값). 반환: (A', l', u', group).
    group[i]는 원래 행 i가 합쳐진 새 행 번호. 같은 행 두 개가 동시에 활성이면 KKT 행렬이 특이해지므로 미리 합친다
    (예: δ0 경계 행과 첫 rate 행은 둘 다 δ0 하나만 가진다). group을 주면(행 구조가 매번 같을 때) 다시 계산하지 않는다."""
    if group is None:
        group = row_groups(A)
    n_new = int(group.max()) + 1 if len(group) else 0
    keep = np.full(n_new, -1)
    for i in range(len(group) - 1, -1, -1):
        keep[group[i]] = i
    lo = np.full(n_new, -np.inf)
    hi = np.full(n_new, np.inf)
    np.maximum.at(lo, group, l)
    np.minimum.at(hi, group, u)
    return A[keep], lo, hi, group


def _scatter_duals(lam_m: np.ndarray, group: np.ndarray, Ax: np.ndarray, l: np.ndarray, u: np.ndarray) -> np.ndarray:
    """합친 행의 쌍대 변수를 원래 행에 돌려준다: 같은 묶음에서 그 부호에 맞는 경계에 가장 가까운 원래 행 하나에 전부 준다
    (거리가 같으면 앞 행)."""
    lg = lam_m[group]
    bound = np.where(lg > 0, u, l)
    dist = np.where(np.isfinite(bound), np.abs(Ax - bound), np.inf)
    order = np.lexsort((np.arange(len(group)), dist, group))   # 묶음별로 거리·행 번호 순
    first = np.ones(len(order), dtype=bool)
    first[1:] = group[order][1:] != group[order][:-1]
    chosen = order[first]
    lam = np.zeros(len(group))
    lam[chosen] = lam_m[group[chosen]]
    return lam


def kkt_violation(H: np.ndarray, q: np.ndarray, A: np.ndarray, l: np.ndarray, u: np.ndarray,
                  x: np.ndarray, lam: np.ndarray) -> dict:
    """KKT 조건 위반량(각 항목은 허용오차로 나눈 비율 — 1 이하면 만족).
    stationarity: Hx + q + Aᵀλ = 0, primal: l ≤ Ax ≤ u, dual: 상한 행 λ ≥ 0·하한 행 λ ≤ 0,
    complementarity: λ ≠ 0인 행은 해당 경계에 걸려 있어야 한다."""
    Ax = A @ x
    r_stat = np.abs(H @ x + q + A.T @ lam).max() / (STATIONARITY_TOL * (1 + np.abs(q).max()))
    up = np.where(np.isfinite(u), Ax - u, -np.inf) / (PRIMAL_TOL * (1 + np.abs(np.where(np.isfinite(u), u, 0))))
    lo = np.where(np.isfinite(l), l - Ax, -np.inf) / (PRIMAL_TOL * (1 + np.abs(np.where(np.isfinite(l), l, 0))))
    r_primal = max(float(up.max(initial=-np.inf)), float(lo.max(initial=-np.inf)), 0.0)
    scale = DUAL_TOL * (1 + np.abs(lam).max(initial=0.0))
    eq = np.isfinite(l) & np.isfinite(u) & (l == u)
    wrong = np.where(eq, 0.0, np.where(lam > 0, np.where(np.isfinite(u), 0.0, lam),
                                       np.where(lam < 0, np.where(np.isfinite(l), 0.0, -lam), 0.0)))
    # 상한이 있는데 λ>0이면 상한에, 하한이 있는데 λ<0이면 하한에 걸려 있어야 한다(상보성)
    gap_u = np.where((lam > scale) & ~eq & np.isfinite(u), np.abs(Ax - u), 0.0)
    gap_l = np.where((lam < -scale) & ~eq & np.isfinite(l), np.abs(Ax - l), 0.0)
    r_dual = float(np.abs(wrong).max(initial=0.0)) / scale
    bnd = np.where(np.isfinite(u), np.abs(u), 0) + np.where(np.isfinite(l), np.abs(l), 0)
    r_comp = float((np.maximum(gap_u, gap_l) / (PRIMAL_TOL * (1 + bnd))).max(initial=0.0))
    return dict(stationarity=float(r_stat), primal=r_primal, dual=r_dual, complementarity=r_comp)


def certified(viol: dict) -> bool:
    return all(v <= 1.0 for v in viol.values())


def active_set_refine(H: np.ndarray, q: np.ndarray, A: np.ndarray, l: np.ndarray, u: np.ndarray,
                      x0: np.ndarray, y0: np.ndarray, max_iter: int = REFINE_MAX_ITER,
                      group: Optional[np.ndarray] = None):
    """OSQP 해(x0, y0)에서 출발하는 primal-dual active set. 반환: (x, λ(원래 행), 인증 여부, 갱신 횟수, 사유)."""
    n = H.shape[0]
    if not (np.all(np.isfinite(x0)) and np.all(np.isfinite(y0))):
        return None, None, False, 0, "osqp_nonfinite"
    Am, lm, um, group = merge_identical_rows(A, l, u, group)
    ym = np.zeros(len(lm))
    np.add.at(ym, group, y0)
    eq = np.isfinite(lm) & np.isfinite(um) & (lm == um)
    tau = 1e-7 * max(1.0, float(np.abs(ym).max(initial=0.0)))
    Ax0 = Am @ x0
    U = ~eq & np.isfinite(um) & ((ym > tau) | ((um - Ax0 < ACTIVE_PRIMAL_GAP) & (ym >= 0)))
    L = ~eq & np.isfinite(lm) & ((ym < -tau) | ((Ax0 - lm < ACTIVE_PRIMAL_GAP) & (ym <= 0)))
    U &= ~L
    for k in range(max_iter + 1):
        W = np.where(eq | U | L)[0]
        b = np.where(U[W] | eq[W], um[W], lm[W])
        AW = Am[W]
        m = len(W)
        K = np.block([[H, AW.T], [AW, np.zeros((m, m))]])
        rhs = np.concatenate([-q, b])
        try:
            with np.errstate(all="ignore"), warnings.catch_warnings():
                warnings.simplefilter("ignore")  # 특이 행렬 경고(LinAlgWarning)는 아래 KKT 검사로 처리한다
                lu = la.lu_factor(K, check_finite=False)
                if np.any(np.diag(lu[0]) == 0.0):
                    return None, None, False, k, "singular"
                z = la.lu_solve(lu, rhs, check_finite=False)
                z = z + la.lu_solve(lu, rhs - K @ z, check_finite=False)  # 반복 정밀화 1회
        except (np.linalg.LinAlgError, ValueError):
            return None, None, False, k, "singular"
        if not np.all(np.isfinite(z)):
            return None, None, False, k, "nonfinite"
        x = z[:n]
        lam_m = np.zeros(len(lm))
        lam_m[W] = z[n:]
        Ax = Am @ x
        vu = ~(U | eq) & np.isfinite(um) & (Ax - um > PRIMAL_TOL * (1 + np.abs(um)))
        vl = ~(L | eq) & np.isfinite(lm) & (lm - Ax > PRIMAL_TOL * (1 + np.abs(lm)))
        dscale = DUAL_TOL * (1 + np.abs(lam_m).max(initial=0.0))
        bu = U & (lam_m < -dscale)
        bl = L & (lam_m > dscale)
        if not (vu.any() or vl.any() or bu.any() or bl.any()):
            lam = _scatter_duals(lam_m, group, A @ x, l, u)
            ok = certified(kkt_violation(H, q, A, l, u, x, lam))
            return (x, lam, True, k, "ok") if ok else (None, None, False, k, "kkt_check")
        if k < max_iter:   # 마지막 시도 뒤에는 갱신하지 않는다
            U = (U & ~bu) | vu
            L = (L & ~bl) | vl
            U &= ~L
    return None, None, False, max_iter, "max_iter"


def clarabel_solve(H: np.ndarray, q: np.ndarray, A: np.ndarray, l: np.ndarray, u: np.ndarray):
    """같은 QP를 Clarabel로 푼다. 반환: (x, λ(OSQP 부호), status 문자열). 등식 행은 영원뿔, 부등식은 비음원뿔."""
    import clarabel  # I6를 켠 경우에만 필요

    eq = np.isfinite(l) & np.isfinite(u) & (l == u)
    up = np.isfinite(u) & ~eq
    lo = np.isfinite(l) & ~eq
    Ac = sp.csc_matrix(np.vstack([A[eq], A[up], -A[lo]]))
    b = np.concatenate([u[eq], u[up], -l[lo]])
    cones = [clarabel.ZeroConeT(int(eq.sum())), clarabel.NonnegativeConeT(int(up.sum() + lo.sum()))]
    s = clarabel.DefaultSettings()
    s.verbose = False
    s.tol_gap_abs = s.tol_gap_rel = s.tol_feas = CLARABEL_TOL
    s.tol_ktratio = 1e-8
    s.max_iter = 100
    sol = clarabel.DefaultSolver(sp.triu(sp.csc_matrix(H), format="csc"), q, Ac, b, cones, s).solve()
    x = np.array(sol.x, dtype=float)
    z = np.array(sol.z, dtype=float)
    lam = np.zeros(len(l))
    ne, nu = int(eq.sum()), int(up.sum())
    lam[eq] = z[:ne]
    lam[up] += z[ne:ne + nu]
    lam[lo] -= z[ne + nu:]   # 상·하한이 모두 있는 행은 두 쌍대를 합친다
    return x, lam, str(sol.status)


def refine(H: np.ndarray, q: np.ndarray, A: np.ndarray, l: np.ndarray, u: np.ndarray,
           x0: np.ndarray, y0: np.ndarray, group: Optional[np.ndarray] = None) -> RefineResult:
    """1(활성집합) → 2(Clarabel) 순서로 인증된 최적해를 찾는다. group: row_groups(A) 결과(행 구조가 같으면 재사용)."""
    x, lam, ok, k, reason = active_set_refine(H, q, A, l, u, x0, y0, group=group)
    if ok:
        return RefineResult(x, lam, True, "active_set", k, "ok")
    xc, lamc, status = clarabel_solve(H, q, A, l, u)
    if status == "Solved" and np.all(np.isfinite(xc)):
        # Clarabel 해에서 다시 활성집합을 한 번 맞춰 정확한 KKT 해로 만든다(내점법 해는 경계에서 1e-10 안쪽).
        x2, lam2, ok2, k2, _ = active_set_refine(H, q, A, l, u, xc, lamc, group=group)
        if ok2:
            return RefineResult(x2, lam2, True, "clarabel", k, "ok")
        if certified(kkt_violation(H, q, A, l, u, xc, lamc)):
            return RefineResult(xc, lamc, True, "clarabel", k, "ok")
        return RefineResult(None, None, False, "none", k, f"{reason}+clarabel_kkt")
    return RefineResult(None, None, False, "none", k, f"{reason}+clarabel_{status}")
