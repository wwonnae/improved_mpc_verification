"""dev ablation 결과 표(DESIGN_IMPROVED_V3.md §3). solve_accuracy.py 출력 JSON들을 읽어 정확도·안전성 비교를 출력한다.
사용: python analysis/v3/dev_table.py <json>...  (첫 번째가 비교 기준 v2)
"""
import json
import re
import sys


def walk(o, path=""):
    """track→(하위 묶음)→집계 dict를 평평하게 편다."""
    if isinstance(o, dict) and "n_episodes" in o:
        yield path, o
    elif isinstance(o, dict) and "n_total" in o and "n_fail" in o:
        yield path, o
    elif isinstance(o, dict):
        for k, v in o.items():
            yield from walk(v, f"{path}/{k}" if path else k)


def num(fmt):
    m = re.match(r"(\d+)/(\d+)", fmt)
    return int(m.group(1)), int(m.group(2))


def safety(d):
    out = {}
    for name, tr in d["tracks"].items():
        for p, agg in walk(tr.get("dev", {}), name):
            if "n_fail" in agg:
                out[p] = dict(s3_fail=agg["n_fail"])
                continue
            vb = agg.get("violation_breakdown", {})
            out[p] = dict(collision=num(agg["collision_rate_formatted"])[0],
                          success=num(agg["success_rate_formatted"])[0],
                          **{f"viol_{k}": vb[k]["count"] for k in ("lane", "heading", "steering_angle") if k in vb})
    return out


def main(paths):
    ds = [json.load(open(p)) for p in paths]
    names = [d["combo"] for d in ds]
    print("| 조합 | solve 수 | 인증(활성집합/Clarabel/미인증) | fallback | 오차 > 0.01° | 오차 최대(°) |")
    print("|---|---|---|---|---|---|")
    for d in ds:
        a = d["all"]
        s = a["i6_sources"]
        print(f"| {d['combo']} | {a['n_solves']} | {s.get('active_set',0)}/{s.get('clarabel',0)}/{s.get('',0)} | "
              f"{a['fallback_solves']} | {a['err_ok_deg']['n_over_0p01']} | {a['err_ok_deg']['max']:.3g} |")
    print()
    base = safety(ds[0])
    worse = {}
    for d in ds[1:]:
        s = safety(d)
        w = []
        for p, m in base.items():
            for k, v in m.items():
                x = s[p][k]
                bad = (x < v) if k == "success" else (x > v)
                if bad:
                    w.append(f"{p}.{k}: {v}->{x}")
        worse[d["combo"]] = w
    print("| 묶음 | " + " | ".join(names) + " |")
    print("|---|" + "---|" * len(names))
    for p in base:
        cells = []
        for d in ds:
            m = safety(d)[p]
            cells.append(", ".join(f"{k}={v}" for k, v in m.items()))
        print(f"| {p} | " + " | ".join(cells) + " |")
    print()
    for c, w in worse.items():
        print(f"{c}: v2보다 나빠진 항목 {len(w)}개", w)


if __name__ == "__main__":
    main(sys.argv[1:])
