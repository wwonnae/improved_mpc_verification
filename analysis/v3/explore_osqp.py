"""dev 탐색용: ImprovedMPC를 만든 뒤 OSQP 설정만 바꿔 다시 setup하고 solve 정확도·시간을 잰다(제어 코드 무수정)."""
import json, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "analysis/v3"))
import osqp
import solve_accuracy as SA
from lanechange.baseline import config as base_config
from lanechange.improved import mpc as M
from lanechange.improved import run_dev_i5_ablation as DEV

V2 = dict(DEV.FINAL_COMBO_V1, enable_i5=True, i5_max_iter=972)
_init = M.ImprovedMPC.__init__
OVR = {}

def init(self, *a, **k):
    _init(self, *a, **k)
    if OVR:
        kw = dict(P=self.P, q=self._base_q(), A=self.A, l=self.l, u=self.u, verbose=False,
                  warm_starting=True, polishing=False, eps_abs=base_config.OSQP_EPS_ABS, eps_rel=M._EPS_REL,
                  max_iter=self.i5_max_iter, time_limit=1e10)
        kw.update(OVR)
        self.prob = osqp.OSQP(); self.prob.setup(**kw)
        self._osqp_max_iter = int(self.prob.settings.max_iter)
        self._osqp_check_termination = int(self.prob.settings.check_termination)

def main():
    name, ovr = sys.argv[1], json.loads(sys.argv[2]); tracks = sys.argv[3:] or ["paper"]
    OVR.update(ovr)
    M.ImprovedMPC.__init__ = init; M.ImprovedMPC.solve = SA.solve_wrapper
    out = {}
    for t, fn in DEV.TRACKS:
        if t not in tracks: continue
        SA.CUR["track"] = t; s = len(SA.RECORDS); fn(V2); out[t] = SA.summarize(SA.RECORDS[s:])
    a = SA.summarize(SA.RECORDS)
    print(name, json.dumps(dict(cap=a["cap_hits"], fb=a["fallback_solves"], err=a["err_ok_deg"], noncap=a["err_noncap_ok_deg"]["max"], ms=a["ms"], it=a["iters"])))

if __name__ == "__main__":
    main()
