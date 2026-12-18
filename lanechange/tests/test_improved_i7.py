"""I7(헤딩 인지 라인추종 전환, docs/design/DESIGN_IMPROVED_V3.md §5) 단위 테스트."""
import math

import pytest

from lanechange.baseline.fsm import FSMState
from lanechange.improved.lateral import compute_lateral
from lanechange.improved.mpc import ImprovedMPC

_FLAGS = dict(enable_i1=True, enable_i1b=True, enable_i2=True, enable_i3=True, i2_variant="narrow",
              enable_i5=True, i5_max_iter=972, enable_i6=True)


def _lat(mpc, state, psi_deg, ey=0.0, y=0.3):
    return compute_lateral(state, ey, y, math.radians(psi_deg), 0.5, mpc, 0.0)


def test_i7_off_keeps_line_follow_at_large_heading():
    mpc = ImprovedMPC(**_FLAGS, enable_i7=False)
    assert _lat(mpc, FSMState.KEEP_L1, 40.0).mode == "line_follow"


@pytest.mark.parametrize("state", [FSMState.KEEP_L1, FSMState.KEEP_L2])
@pytest.mark.parametrize("psi_deg,mode", [(25.0, "mpc"), (-25.0, "mpc"), (15.0, "line_follow"),
                                          (-15.0, "line_follow"), (20.0, "line_follow")])
def test_i7_switches_to_mpc_only_above_threshold(state, psi_deg, mode):
    mpc = ImprovedMPC(**_FLAGS, enable_i7=True, i7_psi_max_deg=20.0)
    y = 0.3 if state == FSMState.KEEP_L1 else 0.0
    r = _lat(mpc, state, psi_deg, y=y)
    assert r.mode == mode
    assert (r.mpc_result is not None) == (mode == "mpc")


def test_i7_no_line_still_uses_mpc():
    mpc = ImprovedMPC(**_FLAGS, enable_i7=True, i7_psi_max_deg=20.0)
    assert _lat(mpc, FSMState.KEEP_L1, 5.0, ey=None).mode == "mpc"


def test_i7_does_not_change_lane_change_states():
    mpc = ImprovedMPC(**_FLAGS, enable_i7=True, i7_psi_max_deg=20.0)
    for st in (FSMState.EVADE_L, FSMState.RETURN_TO_L2):
        assert _lat(mpc, st, 5.0).mode == "mpc"
    assert _lat(mpc, FSMState.SAFE_STOP, 40.0).mode == "hold_last"


def test_i7_requires_positive_threshold(monkeypatch):
    from lanechange.improved import config as improved_config
    monkeypatch.setattr(improved_config, "I7_PSI_LINE_FOLLOW_MAX_DEG", None)
    with pytest.raises(AssertionError):
        ImprovedMPC(**_FLAGS, enable_i7=True)  # 임계값 미지정 + config 기본값 없음
    with pytest.raises(AssertionError):
        ImprovedMPC(**_FLAGS, enable_i7=True, i7_psi_max_deg=0.0)
