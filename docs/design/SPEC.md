# 요구사항 명세 (SPEC)

차선변경 제어기의 요구사항을 REQ ID로 나눠 적은 문서입니다. 기준은 종합설계에서 만든 제어기 설계
(차량 모델, FSM, MPC, 규칙 기반 속도 제어, 센서, 시나리오)입니다.
구현에 필요한데 기준 설계에 정해지지 않은 동작과, 실현 가능성 계산으로 값을 정한 항목은
`SETTINGS_DECISION.md`에 결정과 근거를 남겼습니다. 계산 근거는 `FEASIBILITY_CHECK.md`에 있습니다.

열 설명: **결정·근거**가 "기준 설계"이면 기준 설계값을 그대로 구현한 항목이고,
`SETTINGS_DECISION.md` §n이면 그 절의 결정대로 구현한 항목입니다.

코드 주석에는 REQ ID를 남기고, 테스트는 REQ ID별로 만듭니다(`lanechange/tests/TRACEABILITY.md`,
`docs/verification/aspice/TRACE_MATRIX.md`).

---

## REQ-VEH: 차량 모델·파라미터

| ID | 내용 | 결정·근거 |
|---|---|---|
| REQ-VEH-01 | Kinematic bicycle model(후륜 중심 기준): ẋ=v·cos(ψ), ẏ=v·sin(ψ), ψ̇=(v/L)·tan(δ) | 기준 설계 |
| REQ-VEH-02 | 차량 파라미터: L=0.20m(축간거리), B=0.15m(차폭), δ_max=±25°, 속도범위 0.0–0.5 m/s, δ_rate_max=200deg/s | 기준 설계(고정 파라미터) |
| REQ-VEH-03 | 조향각 rate limiting: Δδ_max = 200deg/s × dt(0.05s) = 10°/step, `δ_cmd=clip(δ_desired, δ_prev−Δδ_max, δ_prev+Δδ_max)` | 기준 설계 |
| REQ-VEH-04 | 시뮬레이션 적분법: Euler 적분 | 기준 설계 |
| REQ-VEH-05 | 속도(v)에 대한 별도 동역학(가속도/관성) 방정식 없음 — v는 매 스텝 직접 지정되는 입력으로 취급 | 기준 설계(이 자체가 "SAFE_STOP=즉시 v=0" 판단의 근거) |

## REQ-FSM: 유한상태기계

| ID | 내용 | 결정·근거 |
|---|---|---|
| REQ-FSM-01 | 5개 상태: KEEP_L2, EVADE_L, KEEP_L1, RETURN_TO_L2, SAFE_STOP | 기준 설계 |
| REQ-FSM-02a | KEEP_L2→EVADE_L: front_gap<1.2 AND left_clear=True | 기준 설계 |
| REQ-FSM-02b | **모든 상태**→SAFE_STOP: front_gap<0.20 AND left_clear=False, 예외 없음 | 기준 설계(회피 기동 중에도 즉시 SAFE_STOP) |
| REQ-FSM-02c | EVADE_L→KEEP_L1: \|y−0.30\|≤0.08m | 기준 설계 |
| REQ-FSM-02d | KEEP_L1→RETURN_TO_L2: **right_clear(REQ-SEN-04) AND t>0.6s** | `SETTINGS_DECISION.md` §14 — "전방 장애물을 완전히 통과할 때까지 1차선 유지"를 시뮬레이터 좌표 직접 비교가 아니라 **센서(right_clear) 판정**으로 구현(제어기는 센서 출력만 입력). `keep_l1_return_check_v2.py` 계산: 시간 조건만이면 front_gap0=1.2/1.6/2.0m에서 RETURN 중 충돌, right_clear AND 시간이면 0.5–2.0m 전 구간(완료 79–140 step, +20 관찰 포함 99–160 step) 무충돌·200 step 이내 |
| REQ-SEN-04 | **right_clear**(left_clear와 대칭): L2 범위[−0.15,0.15] AND x∈[차체 후단−G_SAFE_MIN, 차체 전단+G_TRIG] 윈도우에 장애물이 없으면 True | `SETTINGS_DECISION.md` §14 — LiDAR 2D 스캔은 전방위 측정이라 반대쪽 차로 판정에도 같은 방식을 쓸 수 있음. left_clear(REQ-SEN-02)와 대칭 정의 |
| REQ-FSM-02e | RETURN_TO_L2→KEEP_L2: **\|y\|≤0.08m AND \|ψ\|≤20°** | `FEASIBILITY_CHECK.md` 계산2 — 위치 조건은 REQ-MPC-04의 KEEP_L2 위치제약(\|y\|≤0.15m)과 충돌하지 않도록 0.08m로 정함 |
| REQ-FSM-03 | 상태 전이 쿨다운 0.3초: 상태 변경 후 0.3초 내 추가 전이 차단 | 기준 설계 — 모든 전이에 일관 적용(아래 REQ-FSM-03a) |
| REQ-FSM-03a | 쿨다운 적용 범위: 전이 종류를 한정하지 않음 → 5개 전이(FSM-02a–02e) 전부에 동일하게 적용 | 기준 설계(쿨다운 규칙에 예외 문구 없음) |
| REQ-FSM-04 | SAFE_STOP 진입 시 회복 조건·재진입 로직 | `SETTINGS_DECISION.md` §1 |

## REQ-MPC: MPC 횡방향 제어

| ID | 내용 | 결정·근거 |
|---|---|---|
| REQ-MPC-01 | 이산 선형 모델(2-state, y·ψ): y_{k+1}=y_k+v·dt·ψ_k, ψ_{k+1}=ψ_k+(v/L)·dt·δ_k | 기준 설계 |
| REQ-MPC-02 | 비용함수: J=Σ_{i=1}^N[qy(y_i−y_ref)²+qψ·ψ_i²] + rδ·δ_0² + Σ_{i=1}^{N-1} rΔδ(δ_i−δ_{i-1})² | 기준 설계 |
| REQ-MPC-03 | 가중치: qy=100, qψ=25, rδ=2, rΔδ=5, N=15(0.75s) | 기준 설계(고정 파라미터) |
| REQ-MPC-03a | rδ는 **첫 제어입력의 크기(δ_0²)에만** 곱해지고, rΔδ는 **연속 제어입력의 차분(δ_i−δ_{i-1})²에** 곱해진다 — 두 항은 서로 다른 대상(크기 vs 차분)을 벌점화하므로 Hessian에 rΔδ에 대응하는 **비대각(off-diagonal) 항**이 필요함(대각행렬만으로는 (a−b)² 항을 표현 불가) | 기준 설계(REQ-MPC-02 비용함수의 두 항) |
| REQ-MPC-04 | 제약: −25°≤δ_i≤25°; 헤딩 −80°≤ψ_i≤80°; 횡방향 위치 — L2주행 −0.15≤y≤0.15, L1주행 0.15≤y≤0.45, 차선변경구간 −0.15≤y≤0.45 | 기준 설계 |
| REQ-MPC-04a | 조향 변화율(Δδ) 제약의 **위치는 QP가 아니라 후처리 클리핑**이다 — QP 제약은 δ, ψ, y만 두고, Δδ_max(10°/step)는 REQ-VEH-03의 `δ_cmd=clip(δ_desired, δ_prev−Δδ_max, δ_prev+Δδ_max)`로 MPC 출력(δ_desired)에 사후 적용 | 기준 설계(QP 제약 목록과 rate limiting이 따로 정의됨) |
| REQ-MPC-05 | 횡방향 위치 제약의 상태별 매핑: KEEP_L2→"L2주행" 제약, KEEP_L1→"L1주행" 제약, EVADE_L·RETURN_TO_L2→"차선변경구간" 제약(가장 넓은 범위) | `SETTINGS_DECISION.md` §2(세 상태군과 제약 이름이 1:1로 대응) |
| REQ-MPC-06 | QP 정식화: minimize (1/2)zᵀHz+fᵀz s.t. l≤A_ineq·z≤u, z=[y1,ψ1,δ0,...,yN,ψN,δ_{N-1}]ᵀ, H=diag(qy,qψ,rδ,rΔδ 조합), OSQP solver, warm-start | 기준 설계. 솔버 설정은 `SETTINGS_DECISION.md` §18 |
| REQ-MPC-07 | Fallback: 최적화 실패 시 δ_fallback=−K_p·(y−y_ref), K_p=1.0 | 기준 설계 |
| REQ-MPC-07a | Fallback 게인 단위: K_p=1.0은 **rad/m**(δ_fallback_rad=−K_p·(y−y_ref), 이후 deg로 변환) | `SETTINGS_DECISION.md` §11 |
| REQ-MPC-07b | 부호 규약: **+y = 좌측(L1 방향), +ψ = 좌회전(반시계, 헤딩 증가), +δ = 좌회전(전륜을 좌측으로)** — REQ-VEH-01 식에서 δ>0→ψ̇>0(좌회전)→ẏ>0(좌측 이동)이 일관되게 성립 | REQ-VEH-01 식의 부호 구조로부터 유도(다른 부호 규약은 식과 모순), `SETTINGS_DECISION.md` §11 |
| REQ-MPC-08 | MPC는 속도를 결정하지 않음(z벡터에 v 없음, 비용함수에 속도 항 없음) | 기준 설계(속도는 REQ-SPD 규칙이 정함) |

## REQ-SPD: 규칙 기반 종방향 속도 제어

| ID | 내용 | 결정·근거 |
|---|---|---|
| REQ-SPD-01 | v_ref=0.5m/s, KEEP_L2·EVADE_L·KEEP_L1·RETURN_TO_L2 상태에서 유지 | 기준 설계 |
| REQ-SPD-02 | SAFE_STOP: v=0으로 설정 | 기준 설계 |
| REQ-SPD-03 | SAFE_STOP 감속 방식: "가능한 한 빠르게 감속" | `SETTINGS_DECISION.md` §3 — REQ-VEH-05(속도에 가속도 방정식 없음)에 따라 즉시 0으로 스텝 점프 |
| REQ-SPD-04 | G_TRIG=1.2m(회피 시작), G_SAFE_MIN=0.20m(비상정지) | 기준 설계(고정 파라미터) |
| REQ-SPD-05 | front_gap은 속도를 직접(연속적으로) 결정하지 않는다 — 속도는 FSM **상태**에 의해서만 결정되고(REQ-SPD-01/02), front_gap은 G_TRIG/G_SAFE_MIN 문턱을 통해 FSM 상태 전이(REQ-FSM-02a/02b)에만 관여한다 | 기준 설계 |

## REQ-SEN: 센서 모델

| ID | 내용 | 결정·근거 |
|---|---|---|
| REQ-SEN-01 | front_gap 계산: LiDAR가 "전방 장애물까지의 거리"를 측정 — 구체적 기하 공식(장애물 통과 후 처리 등) | `SETTINGS_DECISION.md` §7 |
| REQ-SEN-02 | left_clear 계산: "좌측 차선의 장애물 유무" | `SETTINGS_DECISION.md` "left_clear" 절 — 하드코딩하지 않고 LiDAR 기반으로 계산 |
| REQ-SEN-03 | IR 3개(0.04m 간격, 이진패턴) → ey_line 변환 공식 | `SETTINGS_DECISION.md` §9 |

## REQ-LAT: 횡방향 제어 법칙(모드별)

| ID | 내용 | 결정·근거 |
|---|---|---|
| REQ-LAT-01 | 라인추종: δ=−K_ey·ey_line, K_ey=1.5 — KEEP_L2에서 라인이 명확히 감지될 때 사용 | 기준 설계(식·값). K_ey 단위 rad/m는 `SETTINGS_DECISION.md` §17 |
| REQ-LAT-02 | MPC 모드: 라인이 감지되지 않거나 차선 변경 중(EVADE_L, RETURN_TO_L2)에 사용 — EVADE_L·RETURN_TO_L2는 라인 감지 여부와 무관하게 **항상** MPC | 기준 설계 |
| REQ-LAT-03 | "라인이 감지되지 않음"의 판정 기준 | `SETTINGS_DECISION.md` §4 — 매 스텝 IR 센서 값이 존재하면 "감지됨", 존재하지 않으면(가려짐 등) "감지 안 됨" |
| REQ-LAT-04 | KEEP_L1 상태에서의 횡방향 제어 모드 | `SETTINGS_DECISION.md` §5 — KEEP_L1도 "차선 유지" 상태이므로 KEEP_L2와 대칭적으로 "라인 감지 시 라인추종(목표 y=0.30), 아니면 MPC" |
| REQ-LAT-05 | SAFE_STOP 상태의 횡방향 제어(조향) | `SETTINGS_DECISION.md` §16 — 구현 중 `KeyError` 재현으로 발견. MPC·라인추종 호출 없이 직전 최종 조향각 유지(수정안 a) |

## REQ-CTRL: 계층 통합 (상위 구조)

| ID | 내용 | 결정·근거 |
|---|---|---|
| REQ-CTRL-01 | 횡방향(REQ-LAT, 라인추종 또는 MPC) + 종방향(REQ-SPD, 규칙기반) 계층 통합 | 기준 설계 |

## REQ-SIM: P트랙 물리 폐루프 시뮬레이터(시나리오·에피소드)

제어기 요구사항은 아니지만, 폐루프(SIL) 검증에 필요한 시뮬레이션 환경 요구사항입니다.
센서 계산식은 REQ-SEN을 참고하십시오.

| ID | 내용 | 결정·근거 |
|---|---|---|
| REQ-SIM-01 | 도로: 2차선, 차선폭 W=0.30m, L2 중심 y=0, L1 중심 y=0.30 | 기준 설계(고정 파라미터 W) |
| REQ-SIM-02 | 장애물: L2 차선에 정지 장애물 1개(크기 L×B, 차량과 동일 풋프린트로 가정), 위치 X_obs–U(0.5,2.0)m | 기준 설계(분포). 장애물 크기는 `SETTINGS_DECISION.md` §8 |
| REQ-SIM-02a | "장애물 위치"의 측정 기준점: 차량 후륜(kinematic model 원점) 기준인지, 차체 전단(LiDAR가 실제로 있을 위치) 기준인지 | `SETTINGS_DECISION.md` §12 — 두 해석의 실현 가능성이 다름(계산 근거 있음) |
| REQ-SIM-03 | 초기 조건: v0–U(0.3,0.5)m/s, y0–**TruncatedNormal(0, 0.05², [−0.15,0.15])**, ψ0=0 | `SETTINGS_DECISION.md` "확정된 설정값 목록" 2 — 절단하지 않으면 KEEP_L2 위치제약 \|y\|≤0.15(REQ-MPC-04)를 벗어난 값을 뽑을 수 있어 첫 스텝부터 QP infeasible 가능. ψ0는 0으로 둠 |
| REQ-SIM-04 | 에피소드: 최대 200 step(10s at 20Hz), "안전하게 회피 및 복귀를 완료" 또는 SAFE_STOP 도달 시 종료 | 기준 설계(구조). "완료"의 정확한 트리거는 REQ-SIM-05 |
| REQ-SIM-05 | "완료" 트리거 정의 | `SETTINGS_DECISION.md` §6 — EVADE_L에 진입했던 에피소드가 다시 KEEP_L2 상태가 되면 완료(REQ-FSM-02e 조건이 위치·헤딩을 요구하므로 "안전하게"를 내포) |
| REQ-SIM-07 | 기준 시나리오(`paper`)의 좌측 차로(L1)에는 장애물이 없다 — 따라서 left_clear는 항상 참이고 SAFE_STOP은 0건이 기대값이다. 좌측 차로 장애물(REQ-FSM-02b, SAFE_STOP 경로)은 별도의 추가 검증 시나리오(`left_obstacle`)로 확인한다 | 기준 설계(시나리오 범위). 측정 기대값은 `MEASURE_PLAN.md` P트랙 표 |
| REQ-SIM-08 | 충돌(collision) 판정: 실거리 기반 기하 판정 — front_gap(종방향)만으로는 차선변경 중 옆면·모서리 접촉을 못 잡음(재검토로 확인) | `SETTINGS_DECISION.md` §8(안전거리 G_SAFE_MIN=0.20은 "정지 거리"이지 "충돌 거리"가 아님) |

## REQ-EVAL: 평가 지표 정의

| ID | 내용 | 결정·근거 |
|---|---|---|
| REQ-EVAL-01 | 제어 성능 지표: 횡방향 오차, 헤딩각 오차, 조향각 변화율, 목표 추종 오차 | 기준 설계(지표 목록). 통계는 평균±표준편차, RMS 병기(`MEASURE_PLAN.md`) |
| REQ-EVAL-02 | 안전성 지표: 제약 만족률, 충돌 횟수, 최소 장애물 거리 | 기준 설계(지표 목록). 제약 만족률은 REQ-MPC-04 제약 대비 위반 스텝 비율 |
| REQ-EVAL-03 | 계산 효율성 지표: 평균 계산시간, 최대 계산시간, 계산시간 표준편차, 백분위수 | 기준 설계 |
| REQ-EVAL-04 | 회피 성공률 | `SETTINGS_DECISION.md` §10 — (SAFE_STOP도 충돌도 없이 에피소드 종료)/(전체 에피소드) |

---

## 개선 후보 (baseline엔 포함 안 함, 처리 결과는 `IMPROVEMENT_BACKLOG.md`)

- SAFE_STOP 회복 로직(REQ-FSM-04는 최소 가정만 baseline에 넣었고, 더 정교한 이력/재시도 로직은 반영하지 않음)
- RETURN_TO_L2→KEEP_L2에 헤딩각 조건(REQ-FSM-02e)을 넣었을 때의 안정성 튜닝(튜닝은 하지 않음)

## 요약: 결정이 필요했던 항목

`SETTINGS_DECISION.md`에서 다룹니다: §1 SAFE_STOP 복귀 조건(REQ-FSM-04), §2 MPC 위치제약
상태매핑(REQ-MPC-05), §3 SAFE_STOP 감속 방식(REQ-SPD-03), §4 라인 미감지 판정 기준
(REQ-LAT-03), §5 KEEP_L1 횡방향 제어 모드(REQ-LAT-04), §6 에피소드 "완료" 트리거
(REQ-SIM-05), §7 front_gap 계산식(REQ-SEN-01), §8 충돌 판정 기준(REQ-SIM-08),
§9 IR→ey_line 변환(REQ-SEN-03), §10 회피 성공률 정의(REQ-EVAL-04), §16 SAFE_STOP 횡방향
제어(REQ-LAT-05), §17 K_ey 단위(REQ-LAT-01), §18 OSQP 솔버 설정(REQ-MPC-06 관련,
교차 환경 재현성).
