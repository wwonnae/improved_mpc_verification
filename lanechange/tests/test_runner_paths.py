"""
baseline `runner.run_episode`의 경로별 화이트박스 테스트(분기 커버리지 보강, docs/verification/COVERAGE.md).

정상 시나리오로는 잘 생기지 않는 경로를 가짜 MPC·가짜 FSM·가짜 설정으로 만든다. 판정 대상은 runner의 기록·종료 규칙이다
(REQ-SIM-04 에피소드 상한·종료, REQ-SIM-05 완료 뒤 관찰 구간, REQ-MPC-04 제약 만족률 집계, REQ-LAT-05 등).
"""
import numpy as np
import pytest

from lanechange.baseline import config, metrics, runner, sensors
from lanechange.baseline.fsm import FSM, FSMState
from lanechange.baseline.mpc import MPCResult
from lanechange.baseline.world import Scenario, generate_scenario


def _empty_road(y0=0.0, psi0_deg=0.0):
    """장애물 없는 도로: FSM은 KEEP_L2에 머물고 IR 라인추종만 쓴다."""
    return Scenario(obstacles=[], v0=0.4, y0=y0, psi0_deg=psi0_deg, seed=0, name="empty_road")


class _ScriptedMPC:
    """정해 둔 조향·성공 여부를 차례로 돌려주는 가짜 MPC(마지막 값을 반복)."""

    def __init__(self, script):
        self.script = list(script)
        self.calls = 0

    def solve(self, **kw):
        d, ok, fb = self.script[min(self.calls, len(self.script) - 1)]
        self.calls += 1
        return MPCResult(delta_deg=d, solver_status="solved" if ok else "maximum iterations reached",
                         ok=ok, fallback_used=fb, compute_time_ms=0.1)


def _scripted_fsm(monkeypatch, states):
    """runner.fsm_step을 대신해 step마다 정해 둔 상태를 돌려준다(마지막 값을 반복)."""
    calls = {"n": 0}

    def step(fsm, sensors_, y, psi_deg, t):
        s = states[min(calls["n"], len(states) - 1)]
        calls["n"] += 1
        if s == fsm.state:
            return fsm
        return FSM(state=s, last_change_t=t, state_enter_t=t)
    monkeypatch.setattr(runner, "fsm_step", step)


def test_noise_profile_path_runs_and_is_seed_reproducible():
    """S4(ROBUSTNESS_PLAN.md): noise_profile을 주면 노이즈 센서 경로를 쓰고, 같은 난수 스트림이면 결과가 같다."""
    prof = sensors.NOISE_PROFILES["high"]
    a = runner.run_episode(generate_scenario(100), noise_profile=prof, noise_rng=np.random.default_rng(1))
    b = runner.run_episode(generate_scenario(100), noise_profile=prof, noise_rng=np.random.default_rng(1))
    assert (a.outcome, a.total_steps) == (b.outcome, b.total_steps)
    assert [r["front_gap"] for r in a.logger.rows] == [r["front_gap"] for r in b.logger.rows]


def test_mpc_failure_fallback_and_constraint_counters(monkeypatch):
    """REQ-MPC-07(실패·fallback 집계), REQ-MPC-04(제약 만족률 집계), REQ-VEH-02/03(rate limit·clip 집계).
    가짜 MPC가 40°(허용 밖)를 계속 내면: 실패·fallback이 세어지고, rate limit 뒤 clip이 위반으로 분류되며, 조향 위반이 세어진다."""
    _scripted_fsm(monkeypatch, [FSMState.EVADE_L])
    mpc = _ScriptedMPC([(40.0, False, True)])
    r = runner.run_episode(_empty_road(), mpc=mpc)
    assert r.solver_fail_count == mpc.calls and r.fallback_count == mpc.calls
    assert r.delta_violation_count == r.delta_checked_count
    assert r.rate_limit_count > 0 and r.clip_violation_count > 0
    assert r.clip_count == r.clip_violation_count + r.clip_numerical_count


def test_clip_numerical_classified(monkeypatch):
    """REQ-MPC-04·§18: rate limit 뒤 25°를 eps_abs 안에서만 넘으면 clip_numerical(위반 아님)으로 센다."""
    _scripted_fsm(monkeypatch, [FSMState.EVADE_L])
    over = config.DELTA_MAX_DEG + metrics.TOL_DELTA_DEG / 2
    mpc = _ScriptedMPC([(10.0, True, False), (20.0, True, False), (25.0, True, False), (over, True, False)])
    r = runner.run_episode(_empty_road(), mpc=mpc)
    assert r.clip_numerical_count > 0
    assert r.solver_fail_count == 0 and r.fallback_count == 0


def test_clip_without_kind_counts_only_clip(monkeypatch):
    """분류 함수가 None을 주는 clip(경계 정의가 어긋나는 경우)은 clip 총계에만 든다(분류 카운터는 그대로)."""
    _scripted_fsm(monkeypatch, [FSMState.EVADE_L])
    monkeypatch.setattr(runner.metrics, "classify_clip", lambda after: None)
    r = runner.run_episode(_empty_road(), mpc=_ScriptedMPC([(40.0, True, False)]))
    assert r.clip_count > 0 and r.clip_numerical_count == 0 and r.clip_violation_count == 0


def test_psi_and_y_violation_counters(monkeypatch):
    """REQ-MPC-04: 갱신 후 상태가 ψ·y 허용 범위를 넘으면 각각 센다(판정 함수는 metrics에 있다)."""
    monkeypatch.setattr(runner.metrics, "psi_within_tolerance", lambda psi_deg: False)
    monkeypatch.setattr(runner.metrics, "y_within_tolerance", lambda y, state: False)
    r = runner.run_episode(_empty_road())
    assert r.psi_violation_count == r.total_steps
    assert r.y_violation_count == r.y_checked_count == r.total_steps


def test_timeout_when_no_obstacle():
    """REQ-SIM-04: 회피·완료·SAFE_STOP 없이 상한(200 step)에 닿으면 '타임아웃', finish_step 없음."""
    r = runner.run_episode(_empty_road())
    assert r.outcome == "타임아웃" and r.finish_step is None and r.total_steps == config.MAX_STEPS


def test_transition_during_observation_is_departure(monkeypatch):
    """REQ-SIM-05(§6) 관찰 구간: 완료(KEEP_L2 복귀) 뒤 관찰 중 상태가 바뀌면 '관찰 중 상태 이탈'."""
    _scripted_fsm(monkeypatch, [FSMState.EVADE_L, FSMState.KEEP_L2, FSMState.KEEP_L2, FSMState.EVADE_L])
    r = runner.run_episode(_empty_road(), mpc=_ScriptedMPC([(0.0, True, False)]))
    assert r.outcome == "관찰 중 상태 이탈" and r.observed_transition_departure
    assert r.finish_step == 2 and r.total_steps == 4


def test_settle_violation_during_observation(monkeypatch):
    """REQ-SIM-05(§6) 관찰 구간: 관찰 중 |y|>0.15가 한 번이라도 있으면 끝나도 '미정착'."""
    _scripted_fsm(monkeypatch, [FSMState.EVADE_L, FSMState.KEEP_L2])
    r = runner.run_episode(_empty_road(y0=0.2), mpc=_ScriptedMPC([(0.0, True, False)]))
    assert r.outcome == "미정착" and r.observed_settle_violation
    assert r.total_steps == r.finish_step + config.OBSERVE_STEPS


class _GrowingMaxSteps:
    """config 대신 쓰는 객체: 첫 MAX_STEPS 조회(루프 상한 계산)에만 작은 값을 주고 그 뒤로는 큰 값을 준다."""

    def __init__(self, first):
        self.first = first
        self.reads = 0

    def __getattr__(self, name):
        if name == "MAX_STEPS":
            self.reads += 1
            return self.first if self.reads == 1 else 10 ** 9
        return getattr(config, name)


def test_loop_guard_ends_as_timeout(monkeypatch):
    """루프 상한(MAX_STEPS + OBSERVE_STEPS + 5)은 종료 판정이 어긋나도 에피소드가 끝나게 하는 안전장치다.
    상한에 닿아 루프가 끝나면 결과는 '타임아웃'이다(REQ-SIM-04)."""
    monkeypatch.setattr(runner, "config", _GrowingMaxSteps(first=3))
    r = runner.run_episode(_empty_road())
    assert r.outcome == "타임아웃" and r.finish_step is None
    assert r.total_steps == 3 + config.OBSERVE_STEPS + 5
