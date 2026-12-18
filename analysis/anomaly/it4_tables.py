"""iteration 3·4 결과 표(lanechange/anomaly/DESIGN.md §31). 저장된 summary.json만 읽는다(다시 실행하지 않음).
사용(저장소 루트): python analysis/anomaly/it4_tables.py
"""
import json
from pathlib import Path

RES = Path(__file__).resolve().parents[2] / "lanechange" / "results" / "anomaly"
OFF = {3: "20261002_145638_3층PC108_it3_eval_offline_eval", 4: "20261218_125835_vm_it4_eval_offline_eval"}
CL = {3: "20261012_142758_3층PC109_it3_closed_loop_eval", 4: "20261218_130639_vm_it4_closed_loop_eval"}
ORDER = ["충돌", "이탈", "탐지 정지", "SAFE_STOP", "성공", "타임아웃"]


def load(name):
    return json.loads((RES / name / "summary.json").read_text(encoding="utf-8"))


def offline():
    s = {it: load(n)["A"] for it, n in OFF.items()}
    print("| 항목 | iteration 3 (seed 4000–4099) | iteration 4 (seed 8000–8099) |")
    print("|---|---|---|")
    for key, label in (("normal_far", "정상 원거리 경보"), ("normal_leftobs", "정상 좌측 장애물 경보")):
        print(f"| {label} | " + " | ".join(f"{s[it][key]['episodes']['k']}/{s[it][key]['episodes']['n']}" for it in (3, 4)) + " |")
    for kind in s[3]["per_kind"]:
        cells = []
        for it in (3, 4):
            k = s[it]["per_kind"][kind]
            cells.append(f"{k['detected']}/{k['fault_started']}, 지연 중앙 {k['delay_median']}, F1 {k['step_prf1']['f1']:.3f}")
        tag = "유해" if s[3]["per_kind"][kind]["harmful"] else "무해"
        print(f"| {kind} ({tag}) | " + " | ".join(cells) + " |")


def closed_loop():
    s = {it: load(n) for it, n in CL.items()}
    print("| iteration | 조합 | " + " | ".join(ORDER) + " | 기타 | 충돌 | 완료 | 불필요 정지(정상/무해/고장 전) |")
    print("|---|---|" + "---|" * (len(ORDER) + 4))
    for it in (3, 4):
        for pol, v in s[it].items():
            oc = v["outcome_counts"]
            other = v["n"] - sum(oc.values())
            comp = oc["SAFE_STOP"] + oc["성공"]
            u = v["unnecessary_stops"]
            print(f"| {it} | {pol} | " + " | ".join(str(oc[k]) for k in ORDER)
                  + f" | {other}{'(' + ','.join(v['unexpected_outcomes']) + ')' if other else ''} | {v['collisions']}/{v['n']}"
                  + f" | {comp}/{v['n']} | {u['total']} ({u['normal']}/{u['harmless']}/{u['before_onset']}) |")


if __name__ == "__main__":
    offline()
    print()
    closed_loop()
