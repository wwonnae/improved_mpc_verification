"""qp_refine.py의 특정 변이를 메모리 안에서만 만든다(저장소 파일은 바꾸지 않는다). 탐색 스크립트 공용."""
from pathlib import Path

from lanechange.improved import qp_refine as Q

_SRC = (Path(__file__).resolve().parents[4] / "lanechange/improved/qp_refine.py").read_text(encoding="utf-8")


def variant(old: str, new: str):
    assert _SRC.count(old) == 1, old
    mod = type(Q)("qp_refine_variant")
    exec(compile(_SRC.replace(old, new), "qp_refine_variant", "exec"), mod.__dict__)
    return mod
