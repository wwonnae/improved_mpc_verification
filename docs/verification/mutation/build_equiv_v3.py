"""3차 실행(v3 신규 코드) 생존 변이 84개의 분류(equivalence_v3.json)를 만든다. PREREGISTRATION_V3.md §3.

분류 판단은 이 파일의 표(EQUIV)에 적은 것이고, 나머지 생존 변이는 테스트 공백(test_gap)이다.
스크립트는 변이 전후 코드를 원자료(raw/run3_v3.json)와 mutate.py에서 채워 넣기만 한다.
판단은 LLM(Claude Code, claude-opus-5-5)이 적었고, 사용자 확인은 받지 않았다.

사용(저장소 루트): python docs/verification/mutation/build_equiv_v3.py [--check]
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import mutate as M  # noqa: E402

PROBE = ("실험(probes_v3/probe_clarabel_settings.py: 무작위 볼록 QP 900개 + v3 폐루프 dev seed 100–129에서 나온 MPC QP 3418개, "
         "원본과 변이의 clarabel_solve 출력(x, λ, 상태)이 모두 비트 단위로 같음. Clarabel 반복 수 최대 17회)")
EQUIV = {
    "qp_refine:030": ("코드", "keep 배열의 초기값(-1 → 0)은 바로 아래 반복문이 모든 묶음 번호에 대해 덮어쓴다(묶음 번호는 0…n_new−1이고 각 번호에 적어도 한 행이 있다)."),
    "qp_refine:041": ("코드", "λ = 0인 묶음에서만 고르는 경계(u/l)가 바뀌는데, 그 묶음에 주는 값이 0이라 결과 λ가 같다."),
    "qp_refine:070": ("코드", "상한이 무한인 행은 분자가 −inf라서 분모의 (1+0)이 (1+1)로 바뀌어도 −inf다."),
    "qp_refine:077": ("코드", "하한이 무한인 행은 분자가 −inf라서 분모가 바뀌어도 −inf다."),
    "qp_refine:089": ("코드", "λ = 0이면 두 분기 모두 0을 낸다(np.where(유한 u, 0, λ=0))."),
    "qp_refine:092": ("코드", "λ = 0이면 두 분기 모두 0을 낸다(−0.0의 절댓값도 0)."),
    "qp_refine:093": ("코드", "이 분기는 λ ≤ 0일 때만 닿는다(λ > 0은 앞 분기). λ ≤ 0이면 λ < 0과 λ < 1의 차이는 λ = 0뿐이고, 그때 두 결과가 모두 0이다."),
    "qp_refine:122": ("코드", "H는 정사각이라 shape[0] == shape[1]이다."),
    "qp_refine:137": ("코드", "max(1.0, max(|y|, 초기값))에서 초기값 0.0과 1.0은 결과가 같다(바깥 max가 이미 1.0을 넣는다)."),
    "qp_refine:207": ("코드", "k == max_iter는 마지막 시도이고, 그 뒤 갱신한 활성집합은 반복이 끝나 쓰이지 않는다."),
    "qp_refine:210": ("코드", "갱신 뒤 U와 L이 겹치려면 L에 있는(하한에 고정된) 행이 상한을 1e-9·(1+|u|)보다 크게 넘어야 하는데, l < u이고 "
                      "고정된 행은 Ax = l을 LU 정밀도로 만족하므로 생기지 않는다. 처음 집합은 134행이 겹침을 없앤다. "
                      "근거가 수치 정밀도라 '판단'이다."),
    "qp_refine:223": ("실험", "Clarabel tol_ktratio 설정 삭제. " + PROBE),
    "qp_refine:224": ("실험", "Clarabel tol_ktratio 1e-8 → 0.0. " + PROBE),
    "qp_refine:225": ("실험", "Clarabel max_iter 100 설정 삭제(기본 200). " + PROBE),
}


def main(check: bool):
    raw = json.loads((HERE / "raw" / "run3_v3.json").read_text(encoding="utf-8"))
    texts = {}
    out = dict(status="drafted_by_llm_not_user_confirmed", source_run="raw/run3_v3.json",
               criteria="PREREGISTRATION_V3.md §3", mutants=[])
    for m in raw["mutants"]:
        if m["status"] != "survived":
            continue
        mod = m["module"]
        if mod not in texts:
            path = M.TARGETS[mod]["path"]
            text = (M.ROOT / path).read_text(encoding="utf-8")
            texts[mod] = (path, text, {x.id: x for x in M.generate(mod, text)})
        path, text, muts = texts[mod]
        mu = muts[m["id"]]
        line = text.splitlines()[mu.line - 1].strip()
        e = dict(id=m["id"], module=mod, path=path, source_line=mu.line, operator=mu.operator,
                 before=line, after=M.mutated_text(text, mu).splitlines()[mu.line - 1].strip())
        if m["id"] in EQUIV:
            kind, reason = EQUIV[m["id"]]
            e.update(classification="equivalent_judgement", evidence_type=kind, reason=reason)
        else:
            e.update(classification="test_gap", reinforced_by="lanechange/tests/test_mutation_gaps_v3.py")
        out["mutants"].append(e)
    text = json.dumps(out, ensure_ascii=False, indent=1) + "\n"
    dst = HERE / "equivalence_v3.json"
    if check:
        same = dst.exists() and dst.read_text(encoding="utf-8") == text
        print("[build_equiv_v3 --check]", "일치" if same else "불일치")
        sys.exit(0 if same else 1)
    dst.write_text(text, encoding="utf-8")
    from collections import Counter
    print(Counter((x["module"], x["classification"]) for x in out["mutants"]))


if __name__ == "__main__":
    main("--check" in sys.argv)
