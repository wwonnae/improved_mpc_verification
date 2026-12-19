"""변이 qp_refine:167·168(KKT 연립방정식 반복 정밀화 삭제·부호 반전)이 관찰 가능한 차이를 내는지 측정한다.
행 크기를 1e8배까지 다르게 한 무작위 QP 60개에서, Clarabel 해로 출발한 활성집합 정밀화 결과의 정상성 비율을 비교한다.
결과: probe_refinement_residual.json(test_mutation_gaps_v3.py의 문턱 1e-6의 근거)."""
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[3]))   # 저장소 루트
from _variants import variant  # noqa: E402
from lanechange.improved import qp_refine as Q  # noqa: E402
from lanechange.tests.test_mutation_gaps_v3 import _row_scaled_qps  # noqa: E402

LINE = "z = z + la.lu_solve(lu, rhs - K @ z, check_finite=False)"
V = {"original": Q, "qp_refine:167": variant("                " + LINE, "                pass"),
     "qp_refine:168": variant(LINE, LINE.replace("z = z +", "z = z -"))}


def main():
    res = {}
    for name, mod in V.items():
        st = []
        for H, q, A, l, u in _row_scaled_qps():
            x, lam, _ = Q.clarabel_solve(H, q, A, l, u)
            out = mod.active_set_refine(H, q, A, l, u, x, lam)
            if out[2]:
                st.append(Q.kkt_violation(H, q, A, l, u, out[0], out[1])["stationarity"])
        res[name] = dict(certified=len(st), stationarity_median=float(np.median(st)), stationarity_max=float(max(st)))
    (HERE / "probe_refinement_residual.json").write_text(json.dumps(res, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
