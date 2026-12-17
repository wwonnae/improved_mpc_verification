"""
baseline 보조 모듈의 경로별 테스트(분기 커버리지 보강, docs/verification/COVERAGE.md)와
시나리오 생성 요구사항(REQ-SIM-02·02a·03) 블랙박스 테스트.
"""
import math
import sys
import types

import numpy as np
import pytest

from lanechange.baseline import collision, config, envinfo, sensors, summary, world
from lanechange.baseline.logger import StepLogger
from lanechange.baseline.vehicle import VehicleState


# ---------------- 시나리오 생성(REQ-SIM-02·02a·03) ----------------

def test_paper_scenarios_follow_req_sim_02_and_03():
    """REQ-SIM-02: L2 차선에 정지 장애물 1개(크기 L×B), 전단 기준 거리 front_gap0 ~ U(0.5,2.0).
    REQ-SIM-02a(§12): 장애물 위치는 차체 전단(x=L) 기준으로 잰다.
    REQ-SIM-03: v0 ~ U(0.3,0.5), y0 ~ TruncatedNormal(0, 0.05², [−0.15,0.15]), ψ0 = 0.
    seed 100개로 분포의 범위·중심을 확인한다(같은 seed는 같은 시나리오)."""
    gaps, v0s, y0s = [], [], []
    for s in range(100, 200):
        sc = world.generate_scenario(s)
        assert len(sc.obstacles) == 1
        ob = sc.obstacles[0]
        assert ob.x_far - ob.x_near == pytest.approx(config.L) and ob.y_hi - ob.y_lo == pytest.approx(config.B)
        assert (ob.y_lo + ob.y_hi) / 2 == pytest.approx(0.0)
        gaps.append(ob.x_near - config.L)          # 전단(x=L) 기준 거리
        v0s.append(sc.v0)
        y0s.append(sc.y0)
        assert sc.psi0_deg == 0.0
    assert 0.5 <= min(gaps) and max(gaps) <= 2.0 and 1.0 < np.mean(gaps) < 1.5
    assert 0.3 <= min(v0s) and max(v0s) <= 0.5
    assert -0.15 <= min(y0s) and max(y0s) <= 0.15 and abs(np.mean(y0s)) < 0.02 and 0.03 < np.std(y0s) < 0.06
    a, b = world.generate_scenario(123), world.generate_scenario(123)
    assert (a.v0, a.y0, a.obstacles[0].x_near) == (b.v0, b.y0, b.obstacles[0].x_near)


class _FixedRng:
    """normal()이 정해 둔 값을 차례로 돌려주는 가짜 난수 생성기."""

    def __init__(self, values):
        self.values = list(values)

    def normal(self, mu, sd):
        return self.values.pop(0) if len(self.values) > 1 else self.values[0]


def test_truncated_y0_rejects_until_in_range_and_falls_back():
    """REQ-SIM-03 절단: 범위 밖 값은 버리고 다시 뽑는다. 1000번 모두 밖이면 0.0으로 둔다(안전장치)."""
    assert world._sample_truncated_y0(_FixedRng([0.5, -0.3, 0.07])) == 0.07
    assert world._sample_truncated_y0(_FixedRng([1.0])) == 0.0


def test_robustness_scenario_generators():
    """S3·S7a·S7b 시나리오(ROBUSTNESS_PLAN.md): 격자는 난수 없이 정해진 값, S7a는 장애물 크기만 다르고 v0·y0는 paper와 같은 순서,
    S7b는 같은 차로 뒤쪽에 장애물을 하나 더 둔다."""
    g = world.generate_grid_scenario(1.25, -0.05)
    assert g.obstacles[0].x_near == pytest.approx(config.L + 1.25) and g.y0 == -0.05 and g.v0 == config.V_MAX
    p, c = world.generate_scenario(150), world.generate_scenario_custom_obstacle(150, obstacle_length=0.4, obstacle_width=0.3)
    assert (c.v0, c.y0, c.obstacles[0].x_near) == (p.v0, p.y0, p.obstacles[0].x_near)
    assert c.obstacles[0].x_far - c.obstacles[0].x_near == pytest.approx(0.4)
    assert c.obstacles[0].y_hi - c.obstacles[0].y_lo == pytest.approx(0.3)
    fr = world.generate_front_rear_scenario(150, front_gap0=1.0, rear_gap=0.3)
    assert (fr.v0, fr.y0) == (p.v0, p.y0) and len(fr.obstacles) == 2
    rear = fr.obstacles[1]
    assert rear.x_far == pytest.approx(-0.3) and rear.x_far - rear.x_near == pytest.approx(config.OBSTACLE_LENGTH)


# ---------------- 센서·충돌·로거 ----------------

def test_ir_pattern_explicit_lines_and_tie_keeps_first():
    """REQ-SEN-03: 후보 라인을 직접 줄 수 있고, 두 라인이 같은 거리면 먼저 본 라인을 유지한다."""
    st = VehicleState(x=0.0, y=0.0, psi=0.0, v=0.4)
    assert sensors.ir_pattern(st, candidate_lines=(0.0,)) == (0, 1, 0)
    assert sensors.ir_pattern(st, candidate_lines=(0.0, 0.0)) == (0, 1, 0)
    assert sensors.ir_pattern(st, candidate_lines=(0.04, 0.0)) == (0, 1, 0)   # 가까운 라인(0.0)이 이긴다


def test_sat_overlap_skips_degenerate_edge():
    """REQ-SIM-08: 다각형에 길이 0인 변(같은 점 반복)이 있어도 그 축은 건너뛰고 판정한다."""
    square = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
    degenerate = [(0.5, 0.5), (0.5, 0.5), (1.5, 0.5), (1.5, 1.5), (0.5, 1.5)]
    far = [(3.0, 3.0), (3.0, 3.0), (4.0, 3.0), (4.0, 4.0)]
    assert collision._sat_overlap(square, degenerate)
    assert not collision._sat_overlap(square, far)


def test_logger_has_all_fields_when_empty():
    assert StepLogger().has_all_fields()


# ---------------- 계산 시간 판정 표기(summary) ----------------

@pytest.mark.parametrize("env, expected", [
    ({"hostname": "H", "is_official_measurement_host": True,
      "power": {"meets_official_condition": True, "power_mode_overlay_confirms_best_performance": True}},
     "공식(H, AC+최고성능 확인: overlay 감지)"),
    ({"hostname": "H", "is_official_measurement_host": True,
      "power": {"meets_official_condition": True, "power_mode_overlay_confirms_best_performance": False}},
     "공식(H, AC+최고성능 확인: 사용자 육안 확인(--power-mode-confirmed))"),
    ({"hostname": "H", "is_official_measurement_host": True, "power": {"ac_status": "AC"}},
     "참고(H, AC는 확인되나 최고 성능 모드 미확인 -- --power-mode-confirmed 없이 실행됨)"),
    ({"hostname": "H", "is_official_measurement_host": True, "power": {"ac_status": "battery"}},
     "참고(H, 배터리 구동 -- 공식 호스트지만 AC 조건 미충족)"),
    ({"hostname": "H", "is_official_measurement_host": False, "power": {}}, "참고(H)"),
])
def test_measurement_status_labels(env, expected):
    """MEASURE_PLAN.md 공통 원칙: 공식 계산 시간은 공식 호스트 + AC + 최고 성능(감지 또는 육안 확인)일 때만."""
    from lanechange.baseline.runner import run_episode
    s = summary.build_summary([run_episode(world.generate_scenario(100))], "paper", env)
    assert s["step_time_ms"]["measurement_status"] == expected


# ---------------- 실행 환경 기록(envinfo) — Windows 전용 경로를 가짜 모듈로 확인 ----------------

class _Proc:
    def __init__(self, rc, out):
        self.returncode, self.stdout = rc, out


@pytest.mark.parametrize("proc, expected", [
    (_Proc(0, "전원 구성표 GUID: 381b4222-...  (균형 조정)\n"), "균형 조정"),
    (_Proc(0, "no parentheses here"), "unknown"),
    (_Proc(1, ""), "unknown"),
])
def test_power_plan_name_parsing(monkeypatch, proc, expected):
    monkeypatch.setattr(envinfo.subprocess, "run", lambda *a, **k: proc)
    assert envinfo._get_power_plan_name() == expected


def test_power_plan_name_exception(monkeypatch):
    def boom(*a, **k):
        raise FileNotFoundError("powercfg")
    monkeypatch.setattr(envinfo.subprocess, "run", boom)
    assert envinfo._get_power_plan_name() == "unknown"


def _fake_winreg(values, friendly=None):
    """ActiveOverlayAcPowerScheme 값과 FriendlyName(경로별)을 흉내 내는 winreg 모듈."""
    mod = types.ModuleType("winreg")
    mod.HKEY_LOCAL_MACHINE = "HKLM"

    class _Key:
        def __init__(self, path):
            self.path = path

        def __enter__(self):
            if friendly is not None and self.path in friendly and friendly[self.path] is FileNotFoundError:
                raise FileNotFoundError(self.path)
            return self

        def __exit__(self, *a):
            return False

    def OpenKey(root, path):
        return _Key(path)

    def QueryValueEx(key, name):
        if name == "ActiveOverlayAcPowerScheme":
            if "guid" not in values:
                raise FileNotFoundError(name)
            return values["guid"], 1
        if name == "FriendlyName":
            v = (friendly or {}).get(key.path)
            if v is None:
                raise FileNotFoundError(name)
            return v, 1
        raise AssertionError(name)
    mod.OpenKey, mod.QueryValueEx = OpenKey, QueryValueEx
    return mod


BASE = r"SYSTEM\CurrentControlSet\Control\Power\User\PowerSchemes"
GUID = envinfo.BEST_PERFORMANCE_OVERLAY_GUID


def test_overlay_missing_value(monkeypatch):
    monkeypatch.setitem(sys.modules, "winreg", _fake_winreg({}))
    assert envinfo._get_power_mode_overlay().startswith("감지 불가(ActiveOverlayAcPowerScheme")


def test_overlay_friendly_name_mui_fallback(monkeypatch):
    """FriendlyName이 MUI 간접 문자열(@dll,-id,Fallback)이면 마지막 텍스트만 쓴다."""
    fr = {f"{BASE}\\{GUID}": "@%SystemRoot%\\system32\\powrprof.dll,-1,Max Performance Overlay"}
    monkeypatch.setitem(sys.modules, "winreg", _fake_winreg({"guid": GUID}, fr))
    out = envinfo._get_power_mode_overlay()
    assert out == f"Max Performance Overlay ({GUID})" and envinfo._overlay_is_best_performance(out)


def test_overlay_friendly_from_default_tree_or_guid(monkeypatch):
    """사용자 트리에 이름이 없으면 기본 트리에서 찾고, 둘 다 없으면 GUID만 쓴다."""
    default = f"SYSTEM\\CurrentControlSet\\Control\\Power\\User\\Default\\PowerSchemes\\{GUID}"
    fr = {f"{BASE}\\{GUID}": FileNotFoundError, default: "Plain Name"}
    monkeypatch.setitem(sys.modules, "winreg", _fake_winreg({"guid": GUID}, fr))
    assert envinfo._get_power_mode_overlay() == f"Plain Name ({GUID})"
    monkeypatch.setitem(sys.modules, "winreg", _fake_winreg({"guid": "abc"}, {}))
    assert envinfo._get_power_mode_overlay() == "abc (abc)"


def test_overlay_registry_failure(monkeypatch):
    monkeypatch.setitem(sys.modules, "winreg", None)   # import 실패
    assert envinfo._get_power_mode_overlay() == "감지 불가(레지스트리 조회 실패)"


@pytest.mark.parametrize("ok, line, expected", [(0, 1, "unknown"), (1, 1, "AC"), (1, 0, "battery"), (1, 255, "unknown")])
def test_ac_status_via_fake_windll(monkeypatch, ok, line, expected):
    import ctypes

    class _K32:
        def GetSystemPowerStatus(self, ptr):
            ptr._obj.ACLineStatus = line
            return ok
    monkeypatch.setattr(ctypes, "windll", types.SimpleNamespace(kernel32=_K32()), raising=False)
    assert envinfo._get_ac_status() == expected
