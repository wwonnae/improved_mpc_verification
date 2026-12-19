"""변이 qp_refine:223·224·225(Clarabel tol_ktratio·max_iter 설정)가 clarabel_solve 출력을 바꾸는 입력이 있는지 탐색한다.
결과: probe_clarabel_settings.json. 사용(저장소 루트): python docs/verification/mutation/probes_v3/probe_clarabel_settings.py"""
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[3]))   # 저장소 루트
import clarabel  # noqa: E402
from _variants import variant  # noqa: E402
from lanechange.baseline.world import generate_scenario  # noqa: E402
from lanechange.improved import config as ic  # noqa: E402
from lanechange.improved import qp_refine as Q  # noqa: E402
from lanechange.improved.mpc import ImprovedMPC  # noqa: E402
from lanechange.improved.runner import run_episode  # noqa: E402
from lanechange.tests.test_qp_refine import _random_qp  # noqa: E402

V = {"qp_refine:223": variant("    s.tol_ktratio = 1e-8\n", "    pass\n"),
     "qp_refine:224": variant("    s.tol_ktratio = 1e-8\n", "    s.tol_ktratio = 0.0\n"),
     "qp_refine:225": variant("    s.max_iter = 100\n", "    pass\n")}
max_it = [0]
_orig = clarabel.DefaultSolver


class _Spy:
    def __init__(self, *a):
        self.s = _orig(*a)

    def solve(self):
        r = self.s.solve()
        max_it[0] = max(max_it[0], int(r.iterations))
        return r


def problems():
    for seed in range(300):
        for sc in (1, 1e4, 1e8):
            H, q, A, l, u = _random_qp(seed, n=10, m_eq=3, m_box=8)
            s = np.logspace(0, np.log10(sc), A.shape[0])
            np.random.default_rng(seed).shuffle(s)
            yield "random", H, q, A * s[:, None], l * s, u * s
    for seed in range(100, 130):
        mpc = ImprovedMPC(**ic.V3_FLAGS)
        cap = []
        orig_update = mpc.prob.update

        def upd(**k):
            cap.append(k)
            return orig_update(**k)
        mpc.prob.update = upd
        run_episode(generate_scenario(seed), mpc=mpc)
        for k in cap:
            if "q" in k:
                A = mpc.A.copy()
                A.data[k["Ax_idx"]] = k["Ax"]
                yield "mpc_dev", mpc._H_dense, k["q"], A.toarray(), k["l"], k["u"]


def main():
    clarabel.DefaultSolver = _Spy
    count = {"random": 0, "mpc_dev": 0}
    diff = {k: 0 for k in V}
    for kind, H, q, A, l, u in problems():
        xo, lo, so = Q.clarabel_solve(H, q, A, l, u)
        count[kind] += 1
        for k, mod in V.items():
            xm, lm, sm = mod.clarabel_solve(H, q, A, l, u)
            if so != sm or not np.array_equal(xo, xm) or not np.array_equal(lo, lm):
                diff[k] += 1
    res = dict(problems=count, differing_outputs=diff, clarabel_max_iterations=max_it[0])
    (HERE / "probe_clarabel_settings.json").write_text(json.dumps(res, indent=1) + "\n", encoding="utf-8")
    print(res)


if __name__ == "__main__":
    main()
