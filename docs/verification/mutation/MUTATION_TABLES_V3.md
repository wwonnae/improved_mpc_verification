# Mutation testing 3·4차 표 (v3 신규 코드)

`make_mutation_tables_v3.py`가 원자료에서 만든다. 손으로 고치지 않는다(CI `--check`).

## 1. 실행 조건

| 실행 | 원자료 | 커밋 | 작업 트리 | Python | 시작 | 끝 | 깨끗한 사본 L1(초) | L2(초) |
|---|---|---|---|---|---|---|---|---|
| 3차(보강 전) | `raw/run3_v3.json` | `07c297e` | clean | 3.9.25 | 2026-12-19T15:39:18 | 2026-12-19T15:59:42 | improved_lateral_i7 3.37, improved_mpc_i6i7 1.73, qp_refine 1.85 | 12.14 |
| 4차(보강 후) | `raw/run4_v3_after.json` | `f825965` | clean | 3.9.25 | 2026-12-19T16:26:55 | 2026-12-19T16:38:26 | improved_lateral_i7 0.44, improved_mpc_i6i7 1.75, qp_refine 1.83 | 11.31 |

## 2. 모듈별 결과

| 실행 | 모듈 | 생성 | 무효 | killed | killed_exception | timeout | survived | 원점수 | 등가 제외 점수 | L1에서 잡힘 | L2에서 잡힘 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 3차(보강 전) | improved_lateral_i7 | 13 | 0 | 11 | 2 | 0 | 0 | 100.0% | 100.0% (13/13) | 13 | 0 |
| 3차(보강 전) | improved_mpc_i6i7 | 35 | 0 | 14 | 13 | 0 | 8 | 77.1% | 77.1% (27/35) | 25 | 2 |
| 3차(보강 전) | qp_refine | 251 | 0 | 68 | 107 | 0 | 76 | 69.7% | 73.8% (175/237) | 175 | 0 |
| 3차(보강 전) | **합계** | 299 | 0 | 93 | 122 | 0 | 84 | 71.9% | 75.4% (215/285) | 213 | 2 |
| 4차(보강 후) | improved_lateral_i7 | 13 | 0 | 11 | 2 | 0 | 0 | 100.0% | 100.0% (13/13) | 13 | 0 |
| 4차(보강 후) | improved_mpc_i6i7 | 35 | 0 | 22 | 13 | 0 | 0 | 100.0% | 100.0% (35/35) | 25 | 10 |
| 4차(보강 후) | qp_refine | 251 | 0 | 129 | 108 | 0 | 14 | 94.4% | 100.0% (237/237) | 175 | 62 |
| 4차(보강 후) | **합계** | 299 | 0 | 162 | 123 | 0 | 14 | 95.3% | 100.0% (285/285) | 213 | 72 |

## 3. 3차 → 4차 상태 변화

| 3차 | 4차 | 개수 |
|---|---|---:|
| survived | killed | 69 |
| survived | killed_exception | 1 |

- 3차에서 잡혔는데 4차에서 생존한 변이: 0개

## 4. 3차 생존 변이 분류 (equivalence_v3.json)

| 모듈 | 테스트 공백 | 등가(판단, 코드) | 등가(판단, 실험) |
|---|---:|---:|---:|
| improved_mpc_i6i7 | 8 | 0 | 0 |
| qp_refine | 62 | 11 | 3 |

## 5. 4차 생존 변이

| id | 3차 분류 |
|---|---|
| `qp_refine:030` | equivalent_judgement |
| `qp_refine:041` | equivalent_judgement |
| `qp_refine:070` | equivalent_judgement |
| `qp_refine:077` | equivalent_judgement |
| `qp_refine:089` | equivalent_judgement |
| `qp_refine:092` | equivalent_judgement |
| `qp_refine:093` | equivalent_judgement |
| `qp_refine:122` | equivalent_judgement |
| `qp_refine:137` | equivalent_judgement |
| `qp_refine:207` | equivalent_judgement |
| `qp_refine:210` | equivalent_judgement |
| `qp_refine:223` | equivalent_judgement |
| `qp_refine:224` | equivalent_judgement |
| `qp_refine:225` | equivalent_judgement |
