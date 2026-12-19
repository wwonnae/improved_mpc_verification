"""3·4차 실행(v3 신규 코드, PREREGISTRATION_V3.md) 표를 원자료에서 만든다 → MUTATION_TABLES_V3.md.

입력: raw/run3_v3.json(보강 전), raw/run4_v3_after.json(보강 후), equivalence_v3.json(3차 생존 분류).
사용(저장소 루트): python docs/verification/mutation/make_mutation_tables_v3.py [--check]
"""
import json
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUNS = [("3차(보강 전)", "raw/run3_v3.json"), ("4차(보강 후)", "raw/run4_v3_after.json")]
CAUGHT = ("killed", "killed_exception", "timeout")


def load(p):
    return json.loads((HERE / p).read_text(encoding="utf-8"))


def pct(a, b):
    return f"{100.0 * a / b:.1f}%" if b else "—"


def build():
    eq = load("equivalence_v3.json")
    eq_ids = {m["id"] for m in eq["mutants"] if m["classification"] == "equivalent_judgement"}
    runs = [(name, p, load(p)) for name, p in RUNS]
    mods = list(runs[0][2]["modules"])
    out = ["# Mutation testing 3·4차 표 (v3 신규 코드)", "",
           "`make_mutation_tables_v3.py`가 원자료에서 만든다. 손으로 고치지 않는다(CI `--check`).", ""]
    out += ["## 1. 실행 조건", "", "| 실행 | 원자료 | 커밋 | 작업 트리 | Python | 시작 | 끝 | 깨끗한 사본 L1(초) | L2(초) |",
            "|---|---|---|---|---|---|---|---|---|"]
    for name, p, r in runs:
        l1 = ", ".join(f"{m} {v['seconds']:.2f}" for m, v in r["clean_run"]["per_module_l1"].items())
        out.append(f"| {name} | `{p}` | `{r['git']['commit'][:7]}` | {'dirty' if r['git']['dirty'] else 'clean'} | {r['python']} | "
                   f"{r['started']} | {r['finished']} | {l1} | {r['clean_run']['l2']['seconds']:.2f} |")
    out += ["", "## 2. 모듈별 결과", "",
            "| 실행 | 모듈 | 생성 | 무효 | killed | killed_exception | timeout | survived | 원점수 | 등가 제외 점수 | L1에서 잡힘 | L2에서 잡힘 |",
            "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    totals = {}
    for name, _, r in runs:
        tot = Counter()
        for mod in mods + ["합계"]:
            ms = [m for m in r["mutants"] if mod == "합계" or m["module"] == mod]
            c = Counter(m["status"] for m in ms)
            n, inv = len(ms), c.get("invalid", 0)
            caught = sum(c.get(s, 0) for s in CAUGHT)
            neq = sum(1 for m in ms if m["id"] in eq_ids and m["status"] == "survived")
            lay = Counter(m.get("first_layer") for m in ms if m["status"] in CAUGHT)
            label = f"**{mod}**" if mod == "합계" else mod
            out.append(f"| {name} | {label} | {n} | {inv} | {c.get('killed', 0)} | {c.get('killed_exception', 0)} | {c.get('timeout', 0)} | "
                       f"{c.get('survived', 0)} | {pct(caught, n - inv)} | {pct(caught, n - inv - neq)} ({caught}/{n - inv - neq}) | "
                       f"{lay.get('L1', 0)} | {lay.get('L2', 0)} |")
            if mod == "합계":
                totals[name] = dict(n=n, caught=caught, survived=c.get("survived", 0), neq=neq)
    a, b = runs[0][2], runs[1][2]
    sa = {m["id"]: m["status"] for m in a["mutants"]}
    sb = {m["id"]: m["status"] for m in b["mutants"]}
    became = Counter((sa[i], sb[i]) for i in sa if sa[i] != sb[i])
    out += ["", "## 3. 3차 → 4차 상태 변화", "", "| 3차 | 4차 | 개수 |", "|---|---|---:|"]
    out += [f"| {x} | {y} | {n} |" for (x, y), n in sorted(became.items())]
    regress = [i for i in sa if sa[i] in CAUGHT and sb[i] == "survived"]
    out += ["", f"- 3차에서 잡혔는데 4차에서 생존한 변이: {len(regress)}개" + (f" ({', '.join(regress)})" if regress else "")]
    out += ["", "## 4. 3차 생존 변이 분류 (equivalence_v3.json)", "", "| 모듈 | 테스트 공백 | 등가(판단, 코드) | 등가(판단, 실험) |",
            "|---|---:|---:|---:|"]
    for mod in mods:
        ms = [m for m in eq["mutants"] if m["module"] == mod]
        if not ms:
            continue
        g = sum(1 for m in ms if m["classification"] == "test_gap")
        ec = sum(1 for m in ms if m["classification"] == "equivalent_judgement" and m["evidence_type"] == "코드")
        ee = sum(1 for m in ms if m["classification"] == "equivalent_judgement" and m["evidence_type"] == "실험")
        out.append(f"| {mod} | {g} | {ec} | {ee} |")
    surv_b = [i for i in sb if sb[i] == "survived"]
    out += ["", "## 5. 4차 생존 변이", "", "| id | 3차 분류 |", "|---|---|"]
    cls = {m["id"]: m["classification"] for m in eq["mutants"]}
    out += [f"| `{i}` | {cls.get(i, '3차에서는 잡힘')} |" for i in surv_b]
    return "\n".join(out) + "\n"


def main():
    text = build()
    dst = HERE / "MUTATION_TABLES_V3.md"
    if "--check" in sys.argv:
        same = dst.exists() and dst.read_text(encoding="utf-8") == text
        print("[make_mutation_tables_v3 --check]", "일치: MUTATION_TABLES_V3.md" if same else "불일치")
        sys.exit(0 if same else 1)
    dst.write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
