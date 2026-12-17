# 강건성 검증(S3–S7) 결과 — 검토·정정 반영판

**단계**: `ROBUSTNESS_PLAN.md` 실행 결과에 대한 사용자 검토(2026-09-22) 반영. baseline
제어 로직은 이 검토로 수정하지 않았습니다(front_gap 버그 수정은 별도 승인된 v1.1
변경이며 이 문서의 대상이 아닙니다 — `SETTINGS_DECISION.md` §7 개정 이력).

**환경 주의(중요)**: 이 결과는 호스트 **`3층PC104`**(하나의 SSAFY PC)에서 측정했습니다.
이전 세션의 일부 SSAFY PC 실행은 호스트 **`3층PC108`**(다른 PC)이었습니다 —
**같은 "SSAFY PC"라도 물리적으로 다른 기기**이므로, 절대 계산시간·CPU 특성을 두 호스트
간에 직접 비교하지 마십시오(둘 다 "참고값"이며 공식 측정 환경은 노트북
`DESKTOP-MDCKRJS`, `MEASURE_PLAN.md` 참고). `env.json`의 `hostname` 필드로 항상
구분됩니다.

---

## 1. S3 — 제어기 실패 경계 vs 물리 한계

**물리 한계**: `analysis/results/avoidance_feasibility_recheck.py`의
`min_feasible_front_gap(y0, v=V_MAX, psi0=0)`(bang-bang 최선 회피, rate limit만 적용,
목표 추종 없음)를 S3 격자의 y0 31개 값 전부에 대해 재계산(기존 4개 표본점 0/-0.046/
-0.10/-0.15 계산을 그대로 재사용하는 함수 확장 적용, 재구현 아님).

**결과**(y0∈[-0.15, 0.01], 관측된 실패가 있는 17개 열만 비교 — 그 밖의 y0는 격자
전체에서 이미 성공):

| y0(m) | 물리적 최소 feasible front_gap0(m) | baseline MPC 관측 실패 상한(m) | 여유(격차, m) |
|---|---|---|---|
| -0.15 | 0.331 | 0.90 | 0.569 |
| -0.10 | 0.307 | 0.80 | 0.493 |
| -0.05 | 0.276 | 0.65 | 0.374 |
| 0.00 | 0.236 | 0.50 | 0.264 |
| 0.01 | 0.227 | 0.50 | 0.273 |

**평균 여유(17개 열): 0.418m (범위 0.264–0.569m)** — 즉 baseline MPC는 물리적으로
가능한 것보다 평균 약 0.42m 더 큰 front_gap0이 있어야 회피에 성공합니다. 전체 데이터:
`analysis/results/out/s3_physical_limit_comparison.json`.

**히트맵(경계선 포함)**: `analysis/results/out/s3_with_physical_limit.png`
(점선=물리 한계, 색상=baseline 관측 성공/충돌). 기존 히트맵(경계선 없음)은
`lanechange/results/20260922_115241_3PC104_baseline_v1.1_ROBUSTNESS/R3_s3_grid/s3_heatmap.png`.

**해석**: 이 격차는 `IMPROVEMENT_BACKLOG.md` 후보4(MPC 비용함수에 장애물 근접도 반영)의
seed=85 단일 사례 관찰을 **961격자 전체로 일반화·정량화**합니다. 3단계 개선판은 이
0.42m 평균 격차를 얼마나 줄이는지를 같은 격자·같은 기준으로 재측정해 비교 목표로
삼습니다.

---

## 2. S6 — 초기 헤딩 오차 ψ0=-15° 제약 위반 (정정)

**결론(정정): (b) 제어기 설계 한계.** 최초 판정("초기조건 구조적 불가피")은 infeasible이
시작된 step 3 시점만 보고 계산한 오류였습니다. step 0(진짜 초기조건)부터 재계산하면
실현 가능한 경로가 있었음이 확인됩니다. 상세 근거와 해석 주석은 `ROBUSTNESS_PLAN.md` S6
절, 재계산 스크립트는 `analysis/results/s6_psi15_step0_reverify.py` 참고.

**step 0–3 상세**(seed=6, y0=-0.12766, ψ0=-15°, v0=0.3687):

| step | state | 제어경로 | ey_line | y | ψ(deg) | δ_cmd(raw) | δ_final | solver | fallback |
|---|---|---|---|---|---|---|---|---|---|
| 0(초기) | — | — | — | -0.12766 | -15.000 | — | — | — | — |
| 1 | KEEP_L2 | mpc | None | -0.13244 | -14.069 | **25.00** | 10.00 | solved | False |
| 2 | KEEP_L2 | mpc | None | -0.13851 | -11.462 | **25.00** | 20.00 | solved | False |
| 3 | KEEP_L2 | mpc | None | -0.14348 | -10.199 | 7.94 | 10.00 | primal infeasible | True |

- step 1·2에서 MPC가 이미 활성(라인 미검출, line_follow 아님)이고 원하는 조향은 이미
  +25°(포화)였으며 `solved`(feasible)였음 — 그런데 `postprocess`의 rate limit(10°/step,
  `delta_prev=0` 시작)가 실제로는 10°, 20°만 반영. `mpc.py:solve()`는 `delta_prev`/rate
  limit을 전혀 받지 않아 매 step "즉시 25° 적용 가능"이라고 낙관적으로 재계획함
- **step 0부터 재계산(실제 제약 하 이론상 최선, `s6_psi15_step0_reverify.py`)**: y0,
  ψ0=-15°에서 \|δ\|≤25°·rate limit 10°/step·δ_prev=0·실제 v 스케줄(REQ-SPD-01)로 "가능한
  한 빨리 +25°로 램프업"하는 궤적을 실제 비선형 `vehicle.step`으로 15 step 시뮬레이션한
  결과 **최소 y=-0.14973m(step 6) — 위반 없음**. 즉 **진짜 초기조건에서는 제약을 지키는
  경로가 존재**했습니다
- 실제로는 step 3에서 QP가 infeasible로 전환된 뒤 fallback(K_p=1.0)이 이론상 최선
  (+25° 포화)에 못 미치는 약한 교정(+7.9–9.5°)만 내놓아 실제 y가 -0.166m까지 밀림
- 원인(정정): REQ-MPC-06(MPC가 이전 조향값을 모르는 정식화) + REQ-MPC-07(fallback이
  약함)의 **제어기 설계 한계**. REQ-SIM-03 초기조건 자체는 문제 없었음. baseline
  `paper`(ψ0=0 고정)에는 영향 없음. 개선 후보: `IMPROVEMENT_BACKLOG.md` 후보8

---

## 3. S7a 폭 0.30m — SAFE_STOP 원인 정정

**정정된 설명**: "회피 통로가 물리적으로 막혔다"는 **사실이 아닙니다.**

- `sensors.py:_window_clear`의 겹침 판정: `lat_overlap = not (obs.y_hi < y_lo or
  obs.y_lo > y_hi)` — 장애물 y_hi가 차로 경계와 **정확히 같아도**(0.15==0.15) `<`가
  거짓이라 겹침(막힘)으로 판정되는 **보수적(경계=닫힌 구간) 정의**
- 장애물 폭 0.30m, 중심 y=0 → y 범위 [-0.15, 0.15]. left_clear가 보는 L1 범위는
  [0.15, 0.45] → obs.y_hi(0.15) == y_lo(0.15), 경계 접촉으로 "막힘"
- **차량이 실제로 통과 가능한지 계산**: 차량 폭 B=0.15 → 목표 L1 중심 y=0.30에서 차량
  풋프린트는 [0.225, 0.375]. 장애물 y 범위[-0.15,0.15]와 **전혀 겹치지 않음**(0.225 >
  0.15) → **물리적으로는 통과 가능한 여유(0.075m)가 있었습니다.**
- 즉 SAFE_STOP 100/100(충돌 0건)은 "회피 불가능"이 아니라 **left_clear의 보수적
  경계 판정이 차로 절반 전체를 "막힘"으로 조기 결론**낸 결과입니다. 다행히 이 보수성은
  안전한 방향(충돌 대신 정지)으로 작동했습니다.
- `SETTINGS_DECISION.md` left_clear 절에 "경계 접촉 = 막힘(보수적)" 정의를 명시했고,
  동작 변경은 `IMPROVEMENT_BACKLOG.md` 후보7(3단계 후보)로만 기록했습니다. **동작은
  바꾸지 않았습니다.**

---

## 4. S5 제어 지연 적용 검증

- 100 seed 전부(delay=1, delay=2 각각)에서 baseline(delay=0) 대비 `delta_final` 시계열에
  0이 아닌 차이 발생(전 에피소드 100/100) — 지연이 실제로 적용됨을 확인
- 직접 메커니즘 확인(seed=0, ψ0=0 → 지연이 있으면 처음 N step 동안 psi가 정확히 0에
  머물러야 함): delay=2일 때 step 1–2에서 psi=0.0000°(델타가 아직 차량에 반영 안 됨),
  step 3부터 psi 변화 시작 — 설계한 지연 메커니즘과 정확히 일치
- finish_step 차이: delay=1 평균 +0.38 step, delay=2 평균 +0.63 step(완료가 약간
  느려짐, 방향·크기 모두 물리적으로 타당)
