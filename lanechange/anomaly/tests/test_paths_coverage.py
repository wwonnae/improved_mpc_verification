"""
이상탐지 라이브러리 모듈(common·faults·runner·config)의 경로별 화이트박스 테스트(분기 커버리지 보강,
docs/verification/COVERAGE.md). dev 대역이나 장애물 없는 합성 시나리오만 쓴다(평가 seed 사용 금지).
"""
import dataclasses
import json
import sys
import types

import numpy as np
import pytest

from lanechange.baseline import config
from lanechange.baseline.fsm import FSM, FSMState
from lanechange.baseline.vehicle import VehicleState
from lanechange.baseline.world import Scenario
from lanechange.improved.mpc import MPCResult
from lanechange.improved.sensors import FrontObstacleInfo
from lanechange.anomaly import common, faults, runner
from lanechange.anomaly import config as an_config


# ---------------- config: iteration별 제어기 선택(DESIGN.md §30) ----------------

def test_use_iteration_selects_controller_flags():
    """iteration 1~3 결과는 v2 제어기로, iteration 4는 v3(I6+I7, 상한 486)로 다시 계산해야 한다."""
    saved = dict(an_config.MPC_FLAGS)
    try:
        for it, expect_v3 in ((None, False), (1, False), (3, False), (4, True)):
            an_config.use_iteration(it)
            assert an_config.MPC_FLAGS.get("enable_i6", False) is expect_v3
            assert an_config.MPC_FLAGS.get("enable_i7", False) is expect_v3
            assert an_config.MPC_FLAGS["i5_max_iter"] == (486 if expect_v3 else 972)
            from lanechange.improved import config as improved_config
            assert improved_config.I5_TIME_LIMIT_SEC == an_config.CHECK_TIME_LIMIT_SEC  # --check는 안전망을 끈다
    finally:
        an_config.MPC_FLAGS = saved
    assert an_config.MPC_FLAGS == an_config.MPC_FLAGS_BY_ITERATION[an_config.ITERATION]
    assert not (set(an_config.SEEDS_OFFLINE_EVAL) & set(an_config.SEEDS_USED_BEFORE_IT4))
    assert not (set(an_config.SEEDS_CLOSED_LOOP) & set(an_config.SEEDS_USED_BEFORE_IT4))


# ---------------- common ----------------

def test_new_out_dir_and_csv_roundtrip(tmp_path):
    out = common.new_out_dir(str(tmp_path), "unit")
    assert out.is_dir() and out.name.endswith("_unit")
    rows = [dict(a=1.5, b=None, c=True, d="x"), dict(a=0.1 + 0.2, b=2, c=False, d="y")]
    common.write_csv(out / "t.csv", ["a", "b", "c", "d"], rows)
    text = common.read_csv_text(out / "t.csv")
    assert text == "a,b,c,d\n1.5,,1,x\n0.30000000000000004,2,0,y\n"   # float는 repr, None은 빈 칸, bool은 0/1


def test_git_info_success_failure_and_exception(monkeypatch):
    outs = {"rev-parse": (0, "abc\n"), "status": (0, " M f\n"), "describe": (128, "")}

    def run(args, **kw):
        rc, out = outs[args[1]]
        return types.SimpleNamespace(returncode=rc, stdout=out)
    monkeypatch.setattr(common.subprocess, "run", run)
    assert common.git_info() == dict(commit="abc", dirty=True, tag=None)

    def boom(*a, **k):
        raise OSError("git 없음")
    monkeypatch.setattr(common.subprocess, "run", boom)
    assert common.git_info() == dict(commit=None, dirty=False, tag=None)


def test_write_env_records_packages_git_and_extra(tmp_path, monkeypatch):
    monkeypatch.setitem(sys.modules, "pandas", None)    # pandas가 없는 환경
    common.write_env(tmp_path, extra=dict(purpose="unit"))
    env = json.loads((tmp_path / "env.json").read_text(encoding="utf-8"))
    assert env["anomaly_packages"] == {"pandas": None} and env["purpose"] == "unit"
    assert env["git"] == common._GIT_SNAPSHOT and "machine" in env["cpu"]
    monkeypatch.setitem(sys.modules, "pandas", types.SimpleNamespace(__version__="9.9"))
    common.write_env(tmp_path)
    env = json.loads((tmp_path / "env.json").read_text(encoding="utf-8"))
    assert env["anomaly_packages"] == {"pandas": "9.9"} and "purpose" not in env


def test_normal_runs_and_scenario_names():
    assert common.normal_runs([1, 2], ("far", "leftobs")) == [("far", 1), ("far", 2), ("leftobs", 1), ("leftobs", 2)]
    assert common.is_leftobs("leftobs") and not common.is_leftobs("far")
    with pytest.raises(AssertionError):
        common.is_leftobs("other")


# ---------------- faults ----------------

def test_shift_obstacle_info_none_and_out_of_range():
    info = FrontObstacleInfo(gap_near=1.0, gap_far=1.2, y_lo=-0.075, y_hi=0.075)
    assert faults._shift_obstacle_info(None, 0.5) is None
    assert faults._shift_obstacle_info(info, config.LIDAR_MAX_RANGE) is None
    moved = faults._shift_obstacle_info(info, 0.5)
    assert moved.gap_near == 0.5 and moved.gap_far == pytest.approx(0.7)


def test_injector_rejects_unknown_kinds(monkeypatch):
    """주입기는 아는 고장 종류만 처리한다. 종류 목록과 처리 코드가 어긋나면 바로 실패해야 한다."""
    frame = faults.SensorFrame(front_gap=1.0, left_clear=True, right_clear=True, ir_pattern=(0, 1, 0),
                               ey_line=0.0, obstacle_info=None)
    spec = faults.FaultSpec("lidar_spike", 1, None, magnitude=0.5)
    inj = faults.FaultInjector(spec)
    bogus = types.SimpleNamespace(kind="made_up", active=lambda k: True)
    inj.spec = bogus
    monkeypatch.setattr(faults, "SENSOR_KINDS", faults.SENSOR_KINDS | {"made_up"})
    with pytest.raises(AssertionError):
        inj.apply_sensors(1, frame)
    monkeypatch.setattr(faults, "ACTUATOR_KINDS", faults.ACTUATOR_KINDS | {"made_up"})
    with pytest.raises(AssertionError):
        inj.apply_actuator(1, 0.0)
    from lanechange.anomaly.scenarios import generate_anomaly_scenario
    monkeypatch.setitem(faults.FAULT_IDS, "made_up", 99)
    with pytest.raises(AssertionError):
        faults.sample_fault("made_up", generate_anomaly_scenario(3200))


# ---------------- runner ----------------

def _empty(y0=0.0):
    return Scenario(obstacles=[], v0=0.4, y0=y0, psi0_deg=0.0, seed=0, name="empty_road")


class _FakeMPC:
    enable_i1 = True
    enable_i7 = False  # I7 꺼짐(REQ-LAT 그대로)

    def solve(self, **kw):
        return MPCResult(delta_deg=0.0, solver_status="solved", ok=True, fallback_used=False,
                         warm_start_shift_used=False, compute_time_ms=0.1)


def _scripted_fsm(monkeypatch, states):
    calls = {"n": 0}

    def step(fsm, sensors_, y, psi_deg, t):
        s = states[min(calls["n"], len(states) - 1)]
        calls["n"] += 1
        return fsm if s == fsm.state else FSM(state=s, last_change_t=t, state_enter_t=t)
    monkeypatch.setattr(runner, "fsm_step", step)


def test_vehicle_off_road_modes():
    """D5(DESIGN.md §10): 이탈 판정은 'corner'(네 모서리) 또는 'center'(차체 기하 중심), 그 밖의 값은 오류."""
    edge = VehicleState(x=0.0, y=0.40, psi=0.0, v=0.4)        # 중심은 도로 안, 모서리(+B/2)는 밖
    assert runner.vehicle_off_road(edge, "corner") and not runner.vehicle_off_road(edge, "center")
    with pytest.raises(ValueError):
        runner.vehicle_off_road(edge, "wheel")


def test_observation_departure_settle_and_offroad(monkeypatch):
    """관찰 구간(REQ-SIM-05): 상태가 바뀌면 '관찰 중 상태 이탈', |y|>0.15면 '미정착', 이탈 종료가 켜져 있으면 관찰 중에도 '이탈'."""
    _scripted_fsm(monkeypatch, [FSMState.EVADE_L, FSMState.KEEP_L2, FSMState.KEEP_L2, FSMState.EVADE_L])
    r = runner.run_episode(_empty(), mpc=_FakeMPC())
    assert r.outcome == "관찰 중 상태 이탈"
    _scripted_fsm(monkeypatch, [FSMState.EVADE_L, FSMState.KEEP_L2])
    r = runner.run_episode(_empty(y0=0.2), mpc=_FakeMPC())
    assert r.outcome == "미정착"
    _scripted_fsm(monkeypatch, [FSMState.EVADE_L, FSMState.KEEP_L2])
    real = runner.vehicle_step
    calls = {"n": 0}

    def step(v, d, vc, dt):
        calls["n"] += 1
        out = real(v, d, vc, dt)
        return dataclasses.replace(out, y=1.0) if calls["n"] >= 4 else out
    monkeypatch.setattr(runner, "vehicle_step", step)
    r = runner.run_episode(_empty(), mpc=_FakeMPC(), terminate_on_departure=True)
    assert r.outcome == "이탈" and r.departed


def test_timeout_and_loop_guard(monkeypatch):
    r = runner.run_episode(_empty(), mpc=_FakeMPC(), max_steps=7)
    assert r.outcome == "타임아웃" and r.total_steps == 7 and r.finish_step is None

    class _Grow:
        reads = 0

        def __getattr__(self, name):
            if name == "OBSERVE_STEPS":
                type(self).reads += 1
                return 2 if type(self).reads == 1 else 10 ** 9
            return getattr(config, name)
    _scripted_fsm(monkeypatch, [FSMState.EVADE_L, FSMState.KEEP_L2])
    monkeypatch.setattr(runner, "config", _Grow())
    r = runner.run_episode(_empty(), mpc=_FakeMPC(), max_steps=5)
    assert r.outcome == "타임아웃" and r.total_steps == 5 + 2 + 5


def test_check_tmp_kept_only_on_mismatch_with_env(tmp_path, monkeypatch):
    from lanechange.anomaly import common
    for keep, same, exists in (("1", False, True), ("1", True, False), ("", False, False)):
        monkeypatch.setenv("ANOMALY_CHECK_KEEP", keep)
        p = tmp_path / "_check_x.csv"
        p.write_text("a", encoding="utf-8")
        common.discard_check_tmp(p, same)
        assert p.exists() is exists
        if p.exists():
            p.unlink()
        q = tmp_path / "_check_summary.json"
        common.keep_check_text(q, "{}", same)
        assert q.exists() is exists
        if q.exists():
            q.unlink()
