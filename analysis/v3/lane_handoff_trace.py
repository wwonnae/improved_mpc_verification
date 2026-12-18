"""차로 위반 에피소드의 스텝별 횡방향 모드 추적(DESIGN_IMPROVED_V3.md §5-1).

사용: python analysis/v3/lane_handoff_trace.py {S6|S5} <seed> <combo> <시작 step> <끝 step>
  S6 = dev S6 ψ0=−15°, S5 = dev S5 지연 2 step. combo는 solve_accuracy.py의 COMBOS 이름.
출력: step, FSM 상태, 횡방향 모드, ey(라인 미감지면 None), y, ψ(°), 요구 조향(°).
MPC 인스턴스를 에피소드마다 새로 만든다(dev 트랙은 인스턴스를 공유하지만, I6가 켜진 조합은 해가 유일한 최적해라 같은 궤적이 나온다).
"""
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "analysis" / "v3"))

import solve_accuracy as SA  # noqa: E402
from lanechange.improved import run_dev_i5_ablation as DEV, runner as RN  # noqa: E402
from lanechange.improved.mpc import ImprovedMPC  # noqa: E402


def trace(track, seed, combo):
    rows = []
    orig = RN.compute_lateral

    def wrapped(state, ey, y, psi, v, mpc, dp, obstacle_info=None):
        r = orig(state, ey, y, psi, v, mpc, dp, obstacle_info=obstacle_info)
        rows.append((state.value, r.mode, None if ey is None else round(ey, 4), round(y, 4),
                     round(psi * 180 / math.pi, 1), round(r.delta_desired_deg, 2)))
        return r

    RN.compute_lateral = wrapped
    try:
        mpc = ImprovedMPC(**SA.COMBOS[combo])
        if track == "S6":
            DEV.improved_run_episode(DEV.generate_scenario(seed, psi0_deg=-15.0), mpc=mpc)
        else:
            DEV.improved_run_episode(DEV.generate_scenario(seed), mpc=mpc, control_delay_steps=2)
    finally:
        RN.compute_lateral = orig
    return rows


if __name__ == "__main__":
    tr, sd, cb, a, b = sys.argv[1], int(sys.argv[2]), sys.argv[3], int(sys.argv[4]), int(sys.argv[5])
    for i, row in enumerate(trace(tr, sd, cb)[a:b], a):
        print(i, *row)
