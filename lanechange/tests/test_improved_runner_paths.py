"""
improved `runner.run_episode`와 보조 함수의 경로별 화이트박스 테스트(분기 커버리지 보강, docs/verification/COVERAGE.md).

가짜 MPC(정해 둔 MPCResult를 돌려줌)·가짜 FSM·가짜 차량 갱신으로 정상 시나리오에서 드문 기록 경로를 만든다.
판정 대상은 집계 규칙이다: 실패·fallback·I3·반복 상한·time_limit 카운터, 제약 위반 분해(DESIGN_IMPROVED.md §5 판정 기준),
§19 엄밀 위반 카운터, I2 여유 미달, 주목 step 기록, 관찰 구간·타임아웃 종료(REQ-SIM-04·05).
"""
import dataclasses

import numpy as np

from lanechange.baseline import config, metrics
from lanechange.baseline.fsm import FSM, FSMState
from lanechange.baseline.world import Obstacle, Scenario, generate_scenario
from lanechange.baseline import sensors as base_sensors
from lanechange.improved import runner
from lanechange.improved import sensors as improved_sensors
from lanechange.improved.mpc import MPCResult


def _empty_road(y0=0.0):
    return Scenario(obstacles=[], v0=0.4, y0=y0, psi0_deg=0.0, seed=0, name="empty_road")


def _res(delta=0.0, **kw):
    base = dict(delta_deg=delta, solver_status="solved", ok=True, fallback_used=False, warm_start_shift_used=False,
                compute_time_ms=0.1)
    base.update(kw)
    return MPCResult(**base)


class _FakeMPC:
    enable_i1 = True
    enable_i7 = False  # I7 꺼짐(REQ-LAT 그대로)

    def __init__(self, script):
        self.script = list(script)
        self.calls = 0

    def solve(self, **kw):
        r = self.script[min(self.calls, len(self.script) - 1)]
        self.calls += 1
        return r


def _scripted_fsm(monkeypatch, states):
    calls = {"n": 0}

    def step(fsm, sensors_, y, psi_deg, t):
        s = states[min(calls["n"], len(states) - 1)]
        calls["n"] += 1
        return fsm if s == fsm.state else FSM(state=s, last_change_t=t, state_enter_t=t)
    monkeypatch.setattr(runner, "fsm_step", step)


def test_record_ignores_non_positive_and_keeps_states_unique():
    b = runner._new_breakdown()
    runner._record(b, "lane", 0.0, "KEEP_L2")
    runner._record(b, "lane", -1.0, "KEEP_L2")
    assert b["lane"]["count"] == 0
    runner._record(b, "lane", 0.2, "KEEP_L2")
    runner._record(b, "lane", 0.1, "KEEP_L2")
    runner._record(b, "lane", 0.3, "EVADE_L")
    assert b["lane"]["count"] == 3 and b["lane"]["max"] == 0.3
    assert abs(b["lane"]["cum"] - 0.6) < 1e-12 and b["lane"]["states"] == ["KEEP_L2", "EVADE_L"]


def test_noise_profile_path_reproducible():
    prof = base_sensors.NOISE_PROFILES["medium"]
    a = runner.run_episode(generate_scenario(101), noise_profile=prof, noise_rng=np.random.default_rng(3))
    b = runner.run_episode(generate_scenario(101), noise_profile=prof, noise_rng=np.random.default_rng(3))
    assert (a.outcome, a.total_steps) == (b.outcome, b.total_steps)


def test_solver_counters_and_breakdown(monkeypatch):
    """실패·fallback·I3·반복 상한(+폐기)·time_limit(+폐기) 카운터와 조향각·변화율 위반 분해, §19 엄밀 카운터."""
    _scripted_fsm(monkeypatch, [FSMState.EVADE_L])
    script = [
        _res(40.0, ok=False, fallback_used=True, warm_start_shift_used=True,
             solver_status="maximum iterations reached", approx_rejected=True, time_limit_hit=True),
        _res(40.0, solver_status="maximum iterations reached", time_limit_hit=True),
    ]
    r = runner.run_episode(_empty_road(), mpc=_FakeMPC(script))
    n = r.total_steps
    assert r.solver_fail_count == 1 and r.fallback_count == 1 and r.warm_start_shift_count == 1
    assert r.max_iter_count == n and r.max_iter_rejected_count == 1
    assert r.time_limit_count == n and r.time_limit_rejected_count == 1
    bd = r.violation_breakdown
    assert bd["steering_angle"]["count"] == n and bd["steering_rate"]["count"] == n
    assert r.steering_angle_violation_rigorous_count == n and r.steering_rate_violation_rigorous_count == n
    assert r.delta_violation_count == n and r.clip_violation_count > 0
    assert r.notable_step_log and r.notable_step_log[0]["approx_rejected"] is True


def test_rate_check_skipped_when_i1_off(monkeypatch):
    """I1이 꺼진 MPC에는 rate 제약이 없으므로 변화율 위반을 세지 않는다."""
    _scripted_fsm(monkeypatch, [FSMState.EVADE_L])
    mpc = _FakeMPC([_res(40.0)])
    mpc.enable_i1 = False
    r = runner.run_episode(_empty_road(), mpc=mpc)
    assert r.violation_breakdown["steering_rate"]["count"] == 0
    assert r.steering_rate_violation_rigorous_count == 0


def test_clip_kinds(monkeypatch):
    _scripted_fsm(monkeypatch, [FSMState.EVADE_L])
    over = config.DELTA_MAX_DEG + metrics.TOL_DELTA_DEG / 2
    r = runner.run_episode(_empty_road(), mpc=_FakeMPC([_res(10.0), _res(20.0), _res(25.0), _res(over)]))
    assert r.clip_numerical_count > 0
    monkeypatch.setattr(runner.metrics, "classify_clip", lambda after: None)
    r2 = runner.run_episode(_empty_road(), mpc=_FakeMPC([_res(40.0)]))
    assert r2.clip_count > 0 and r2.clip_numerical_count == 0 and r2.clip_violation_count == 0


def test_heading_lane_and_i2_deficits(monkeypatch):
    """갱신 후 상태가 ψ 80°·차로 경계를 넘으면 위반으로 분해하고, I2 하한(y·ψ)에 못 미치면 여유 미달로 기록한다."""
    _scripted_fsm(monkeypatch, [FSMState.EVADE_L])
    real_step = runner.vehicle_step
    monkeypatch.setattr(runner, "vehicle_step",
                        lambda v, d, vc, dt: dataclasses.replace(real_step(v, d, vc, dt), y=1.0, psi=1.6))
    mpc = _FakeMPC([_res(0.0, i2_active=True, i2_y_lower_bound=2.0, i2_psi_lower_bound=1.7),
                    _res(0.0, i2_active=True)])   # 둘째부터는 하한 값이 없는 활성(기록할 여유 없음)
    r = runner.run_episode(_empty_road(), mpc=mpc)
    bd = r.violation_breakdown
    assert bd["heading"]["count"] == r.total_steps and r.psi_violation_count == r.total_steps
    assert bd["lane"]["count"] == r.total_steps and r.y_violation_count == r.total_steps
    assert r.y_max_abs_violation_m > 0 and r.y_cumulative_violation_m > 0
    assert bd["i2_y_deficit"]["count"] == 1 and bd["i2_psi_deficit"]["count"] == 1


def test_observation_departure_settle_and_success(monkeypatch):
    """REQ-SIM-05(§6): 관찰 중 상태 이탈 → '관찰 중 상태 이탈', |y|>0.15 → '미정착', 그 밖에는 '성공'."""
    _scripted_fsm(monkeypatch, [FSMState.EVADE_L, FSMState.KEEP_L2, FSMState.KEEP_L2, FSMState.EVADE_L])
    r = runner.run_episode(_empty_road(), mpc=_FakeMPC([_res(0.0)]))
    assert r.outcome == "관찰 중 상태 이탈" and r.observed_transition_departure
    _scripted_fsm(monkeypatch, [FSMState.EVADE_L, FSMState.KEEP_L2])
    r = runner.run_episode(_empty_road(y0=0.2), mpc=_FakeMPC([_res(0.0)]))
    assert r.outcome == "미정착" and r.observed_settle_violation
    _scripted_fsm(monkeypatch, [FSMState.EVADE_L, FSMState.KEEP_L2])
    r = runner.run_episode(_empty_road(), mpc=_FakeMPC([_res(0.0)]))
    assert r.outcome == "성공" and r.total_steps == r.finish_step + config.OBSERVE_STEPS


def test_timeout_and_loop_guard(monkeypatch):
    """REQ-SIM-04: 장애물이 없으면 200 step에서 '타임아웃'. 루프 상한에 닿아 끝나도 '타임아웃'."""
    r = runner.run_episode(_empty_road())
    assert r.outcome == "타임아웃" and r.finish_step is None and r.total_steps == config.MAX_STEPS

    class _Grow:
        reads = 0

        def __getattr__(self, name):
            if name == "MAX_STEPS":
                type(self).reads += 1
                return 3 if type(self).reads == 1 else 10 ** 9
            return getattr(config, name)
    monkeypatch.setattr(runner, "config", _Grow())
    r = runner.run_episode(_empty_road())
    assert r.outcome == "타임아웃" and r.total_steps == 3 + config.OBSERVE_STEPS + 5


def test_front_obstacle_info_keeps_nearest_when_farther_comes_later():
    """REQ-SEN-01 원칙(가장 가까운 전방 장애물): 통로 안 장애물이 둘이면 가까운 것만 돌려준다(뒤에 오는 먼 것은 건너뜀)."""
    from lanechange.baseline.vehicle import VehicleState
    near = Obstacle(x_near=1.0, x_far=1.2, y_lo=-0.075, y_hi=0.075)
    far = Obstacle(x_near=2.0, x_far=2.2, y_lo=-0.075, y_hi=0.075)
    st = VehicleState(x=0.0, y=0.0, psi=0.0, v=0.4)
    info = improved_sensors.front_obstacle_info(st, [near, far])
    assert info is not None and abs(info.gap_near - (1.0 - base_sensors.front_x(st))) < 1e-12


def test_collision_has_priority_over_safe_stop():
    """REQ-SIM-08·WORK_RULES.md: 충돌 판정은 갱신 직후, 종료 판정보다 먼저 — 바로 앞·옆이 막혀 있으면 첫 step에 '충돌'."""
    front = Obstacle(x_near=-0.05, x_far=-0.05 + config.L, y_lo=-config.B / 2, y_hi=config.B / 2)
    left = Obstacle(x_near=-0.05, x_far=-0.05 + config.L, y_lo=config.W - config.B / 2, y_hi=config.W + config.B / 2)
    sc = Scenario(obstacles=[front, left], v0=0.4, y0=0.0, psi0_deg=0.0, seed=0, name="collision_priority")
    r = runner.run_episode(sc)
    assert r.outcome == "충돌" and r.finish_step == 1
