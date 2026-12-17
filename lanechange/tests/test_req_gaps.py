"""
테스트가 없던 요구사항(추적 매트릭스의 '고아 REQ')을 직접 확인하는 블랙박스·화이트박스 테스트.
대상: REQ-VEH-01·04, REQ-MPC-06·08, REQ-SPD-05, REQ-SIM-04·07, REQ-EVAL-01·02·04.
"""
import math

import numpy as np
import pytest

from lanechange import eval_metrics as EM
from lanechange.baseline import config, longitudinal
from lanechange.baseline.fsm import FSMState
from lanechange.baseline.mpc import OSQPMPC
from lanechange.baseline.runner import Transition, run_episode
from lanechange.baseline.vehicle import VehicleState, step as vehicle_step
from lanechange.baseline.world import Obstacle, Scenario, generate_scenario


# ---------------- REQ-VEH-01·04 ----------------

def test_vehicle_step_is_euler_kinematic_bicycle():
    """REQ-VEH-01(후륜 기준 kinematic bicycle: ẋ=v cosψ, ẏ=v sinψ, ψ̇=(v/L)tanδ)와 REQ-VEH-04(Euler 적분):
    한 step 갱신이 현재 상태의 미분값 × dt를 더한 값과 정확히 같다(속도는 이 step의 v를 쓴다)."""
    s = VehicleState(x=0.3, y=-0.02, psi=math.radians(7.0), v=0.42)
    d = 12.5
    n = vehicle_step(s, d, v_cmd=0.5, dt=config.DT)
    assert n.x == s.x + s.v * math.cos(s.psi) * config.DT
    assert n.y == s.y + s.v * math.sin(s.psi) * config.DT
    assert n.psi == s.psi + (s.v / config.L) * math.tan(math.radians(d)) * config.DT
    two = vehicle_step(vehicle_step(s, d, 0.5, config.DT / 2), d, 0.5, config.DT / 2)
    assert two.x != n.x   # 적분 간격을 나누면 결과가 달라진다(해석해가 아닌 1차 Euler)


# ---------------- REQ-MPC-06·08 ----------------

def test_mpc_qp_formulation_osqp_warm_start_and_no_speed_variable():
    """REQ-MPC-06: QP는 z=[y1,ψ1,δ0,…,yN,ψN,δN−1](3N개)을 OSQP로 warm-start하며 푼다.
    REQ-MPC-08: z에 속도가 없고 비용(P)에 속도 항이 없다 — 속도를 바꿔 풀어도 변수 수와 P는 그대로다."""
    mpc = OSQPMPC()
    assert mpc.n_vars == 3 * config.N
    assert bool(mpc.prob.settings.warm_starting) is True and config.OSQP_WARM_STARTING is True
    P_before = mpc.P.copy()
    r1 = mpc.solve(y0=0.0, psi0_rad=0.0, v0=0.3, target_y=config.W, state_name="EVADE_L")
    r2 = mpc.solve(y0=0.0, psi0_rad=0.0, v0=0.5, target_y=config.W, state_name="EVADE_L")
    assert r1.ok and r2.ok
    assert (mpc.P != P_before).nnz == 0 and mpc.n_vars == 3 * config.N
    assert r1.delta_deg != r2.delta_deg   # 속도는 동역학(A)으로만 들어가 해를 바꾼다


# ---------------- REQ-SPD-05 ----------------

def test_speed_depends_only_on_fsm_state():
    """REQ-SPD-05: 속도는 FSM 상태로만 정해진다. 같은 상태면 front_gap이 달라도 v_cmd가 같다(에피소드 기록으로 확인)."""
    assert {s: longitudinal.compute_v_cmd(s) for s in FSMState} == {
        s: (0.0 if s == FSMState.SAFE_STOP else config.V_MAX) for s in FSMState}
    r = run_episode(generate_scenario(130))
    by_state = {}
    for row in r.logger.rows:
        by_state.setdefault(row["state"], set()).add(row["v_cmd"])
    assert all(len(v) == 1 for v in by_state.values())
    evade_gaps = {row["front_gap"] for row in r.logger.rows if row["state"] == "EVADE_L"}
    assert len(evade_gaps) > 1   # 한 상태 안에서 front_gap은 계속 바뀌었는데 v_cmd는 하나


# ---------------- REQ-SIM-04·07 ----------------

def test_episode_bounded_and_paper_left_clear_always_true():
    """REQ-SIM-04: 에피소드는 최대 200 step(20 Hz × 10 s) 안에서 회피·복귀 완료 또는 SAFE_STOP·충돌로 끝난다
    (완료 뒤 관찰 구간만 더해진다). REQ-SIM-07: 기준 시나리오(paper)에는 좌측 차로 장애물이 없어 left_clear가 항상 참이다."""
    assert config.MAX_STEPS == 200 and config.DT == 0.05
    for seed in range(140, 150):
        r = run_episode(generate_scenario(seed))
        assert r.finish_step is None or r.finish_step <= config.MAX_STEPS
        assert r.total_steps <= config.MAX_STEPS + config.OBSERVE_STEPS
        assert all(row["left_clear"] is True for row in r.logger.rows)


# ---------------- REQ-EVAL-01·02·04 ----------------

def _rows(ys, psis_deg, deltas, states, xs=None):
    xs = xs or [0.1 * i for i in range(len(ys))]
    return [dict(x=x, y=y, psi=math.radians(p), v=0.5, delta_final=d, state=s)
            for x, y, p, d, s in zip(xs, ys, psis_deg, deltas, states)]


def test_control_performance_metrics():
    """REQ-EVAL-01: 횡방향 오차(가까운 차로 중심까지), 헤딩각 오차, 조향 변화율(Δδ/dt), 목표 추종 오차(SAFE_STOP 제외)의
    평균·표준편차·RMS·최대 절댓값."""
    rows = _rows(ys=[0.02, 0.28, -0.01], psis_deg=[1.0, -3.0, 2.0], deltas=[1.0, 3.0, 3.0],
                 states=["KEEP_L2", "EVADE_L", "SAFE_STOP"])
    m = EM.control_performance(rows)
    assert m["lateral_error_m"]["max_abs"] == pytest.approx(0.02)                  # 0.28은 L1 중심(0.30)에서 −0.02
    assert m["lateral_error_m"]["mean"] == pytest.approx((0.02 - 0.02 - 0.01) / 3)
    assert m["heading_error_deg"]["rms"] == pytest.approx(math.sqrt((1 + 9 + 4) / 3))
    assert m["steering_rate_deg_s"]["max_abs"] == pytest.approx(2.0 / config.DT)
    assert m["tracking_error_m"]["n"] == 2                                         # SAFE_STOP step 제외
    assert m["tracking_error_m"]["max_abs"] == pytest.approx(0.02)
    empty = EM.control_performance([])
    assert empty["lateral_error_m"] == dict(n=0, mean=None, std=None, rms=None, max_abs=None)


def test_polygon_and_min_obstacle_distance():
    """REQ-EVAL-02 최소 장애물 거리: 차체 사각형과 장애물 사각형 사이 최단 거리(겹치면 0)."""
    sq = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
    assert EM.polygon_distance(sq, [(2.0, 0.0), (3.0, 0.0), (3.0, 1.0), (2.0, 1.0)]) == pytest.approx(1.0)
    assert EM.polygon_distance(sq, [(0.5, 0.5), (1.5, 0.5), (1.5, 1.5), (0.5, 1.5)]) == 0.0
    assert EM._point_segment_distance((1.0, 1.0), (0.0, 0.0), (0.0, 0.0)) == pytest.approx(math.sqrt(2))
    ob = Obstacle(x_near=1.0, x_far=1.2, y_lo=-0.075, y_hi=0.075)
    rows = _rows(ys=[0.0, 0.0], psis_deg=[0.0, 0.0], deltas=[0.0, 0.0], states=["KEEP_L2"] * 2, xs=[0.0, 0.5])
    assert EM.min_obstacle_distance(rows, [ob]) == pytest.approx(1.0 - (0.5 + config.L))
    assert EM.min_obstacle_distance(rows, []) is None
    assert EM.min_obstacle_distance([], [ob]) is None


class _R:
    def __init__(self, outcome, finish, transitions=()):
        self.outcome, self.finish_step, self.transitions = outcome, finish, list(transitions)


def test_avoidance_success_definition():
    """REQ-EVAL-04(SETTINGS_DECISION.md §10): SAFE_STOP 미발생 AND 충돌 미발생 AND 완료(REQ-SIM-05) — 셋 다일 때만 성공."""
    stop = Transition(5, 0.25, "EVADE_L", "SAFE_STOP")
    assert EM.avoidance_success(_R("성공", 60))
    assert EM.avoidance_success(_R("미정착", 60))                 # 완료는 했다(관찰 구간 판정은 별도)
    assert not EM.avoidance_success(_R("충돌", 30))
    assert not EM.avoidance_success(_R("SAFE_STOP", 30))
    assert not EM.avoidance_success(_R("관찰 중 상태 이탈", 60, [stop]))   # 관찰 중 SAFE_STOP으로 갔다
    assert not EM.avoidance_success(_R("타임아웃", None))


def test_safety_summary_on_real_episodes():
    """REQ-EVAL-02·04: 실제 에피소드 묶음에서 제약 만족률·충돌 수·최소 장애물 거리·회피 성공률을 낸다."""
    scs = [generate_scenario(s) for s in range(160, 165)]
    res = [run_episode(sc) for sc in scs]
    s = EM.safety_summary(res, scs)
    assert s["n_episodes"] == 5 and s["collision_count"] == sum(r.outcome == "충돌" for r in res)
    assert 0.0 <= s["min_obstacle_distance_m"] < 2.0
    assert s["avoidance_success_rate"] == s["avoidance_success_count"] / 5
    assert 0.0 <= s["delta_within_tolerance_rate"] <= 1.0 and 0.0 <= s["y_within_tolerance_rate"] <= 1.0
    empty = EM.safety_summary([], [])
    assert empty["avoidance_success_rate"] is None and empty["min_obstacle_distance_m"] is None
    assert empty["delta_within_tolerance_rate"] is None
