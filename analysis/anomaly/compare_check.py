"""저장된 이상탐지 결과와 다시 계산한 결과를 열별로 비교한다(읽기 전용).

`--check`는 바이트 비교라서 마지막 자리 부동소수점 차이도 불일치로 나온다.
이 스크립트는 차이를 (1) 상대차 1e-9 이하의 부동소수점 차이와 (2) 그 밖의 차이로 나눠 보여 준다.

사용:
    python analysis/anomaly/compare_check.py <저장 폴더> <재계산 폴더>
재계산 폴더에는 저장 폴더와 같은 이름의 episodes_*.csv와 summary.json이 있어야 한다.
"""
import csv
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

REL_TOL = 1e-9


def _tiny(a: str, b: str) -> bool:
    try:
        x, y = float(a), float(b)
    except ValueError:
        return False
    return abs(x - y) <= REL_TOL * max(1.0, abs(x))


def compare_csv(saved: Path, recomputed: Path) -> None:
    a = list(csv.DictReader(open(saved, encoding="utf-8")))
    b = list(csv.DictReader(open(recomputed, encoding="utf-8")))
    if len(a) != len(b):
        print(f"{saved.name}: 행 수 다름 {len(a)} vs {len(b)}")
        return
    tiny, other = Counter(), defaultdict(list)
    for ra, rb in zip(a, b):
        for k in ra:
            if ra[k] == rb[k]:
                continue
            if _tiny(ra[k], rb[k]):
                tiny[k] += 1
            else:
                other[k].append((ra.get("run"), ra.get("seed"), ra[k], rb[k]))
    print(f"{saved.name}: {len(a)}행, 부동소수점 끝자리 차이 {dict(tiny) or '없음'}")
    for k, rows in other.items():
        for run, seed, va, vb in rows:
            print(f"  열 {k}: run={run} seed={seed} 저장본 {va!r} vs 재계산 {vb!r}")


def _walk(a, b, path=""):
    if isinstance(a, dict):
        for k in a:
            yield from _walk(a[k], b.get(k) if isinstance(b, dict) else None, f"{path}/{k}")
    elif isinstance(a, list):
        for i, (x, y) in enumerate(zip(a, b or [])):
            yield from _walk(x, y, f"{path}[{i}]")
    elif a != b:
        if isinstance(a, float) and isinstance(b, float) and abs(a - b) <= REL_TOL * max(1.0, abs(a)):
            return
        yield path, a, b


def compare_summary(saved: Path, recomputed: Path) -> None:
    a = json.load(open(saved, encoding="utf-8"))
    b = json.load(open(recomputed, encoding="utf-8"))
    diffs = list(_walk(a, b))
    print(f"{saved.name}: 끝자리 차이를 뺀 다른 값 {len(diffs)}개")
    for path, va, vb in diffs:
        print(f"  {path}: 저장본 {va!r} vs 재계산 {vb!r}")


def main() -> None:
    saved_dir, re_dir = Path(sys.argv[1]), Path(sys.argv[2])
    for p in sorted(saved_dir.glob("episodes*.csv")):
        q = re_dir / p.name
        if q.exists():
            compare_csv(p, q)
    if (re_dir / "summary.json").exists():
        compare_summary(saved_dir / "summary.json", re_dir / "summary.json")


if __name__ == "__main__":
    main()
