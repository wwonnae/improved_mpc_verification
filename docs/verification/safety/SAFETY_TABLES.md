# 안전 분석 수치표 (자동 생성)

<!-- make_safety_tables.py가 생성. 손으로 고치지 않는다. 확인: python docs/verification/safety/make_safety_tables.py --check -->

ISO 26262·AIAG-VDA FMEA의 용어와 틀을 빌려 시뮬레이션 결과를 정리한 수치이며, 표준 준수나 안전 인증이 아니다.

- 폐루프 평가: `lanechange/results/anomaly/20261218_130639_vm_it4_closed_loop_eval` (seed 9000~9099), 오프라인 평가: `lanechange/results/anomaly/20261218_125835_vm_it4_eval_offline_eval`
- dt = 0.05 s (`lanechange/baseline/config.py:9`). 스텝 차이에 dt를 곱해 초로 바꾼다.
- 위험 사건 = outcome ∈ ['이탈', '충돌'] (`lanechange/anomaly/closed_loop.py:295`), 사건 스텝 = `total_steps`.
- 유해 고장 ['ir_stuck', 'left_clear_stuck', 'lidar_dropout', 'lidar_freeze', 'steer_delay', 'steer_stuck'] (`lanechange/anomaly/closed_loop.py:296`), 무해 고장 ['ir_dropout', 'lidar_spike', 'right_clear_stuck'] (`lanechange/anomaly/closed_loop.py:297`).

## T0. FDTI 근사의 전제 확인 — P1_A에서 경보가 없는 행이 P0와 같은가

탐지기는 경보 전까지 관찰만 하므로 경보가 없는 에피소드는 P0와 같아야 한다(열: outcome, total_steps, finish_step).

| 조합 | 경보 없는 행 | P0와 일치 | 불일치 seed |
|---|---:|---:|---|
| P1_A | 227 | 227 | 없음 |

## T1. 결과 심각도(시뮬레이션) 척도

| 수준 | 이름 | outcome |
|---:|---|---|
| 4 | 충돌 | 충돌 |
| 3 | 이탈 | 이탈 |
| 2 | 미완료(타임아웃·미정착·관찰 중 상태 이탈) | 관찰 중 상태 이탈, 미정착, 타임아웃 |
| 1 | 정지(SAFE_STOP·탐지 정지 — 안전 상태이나 임무 미완료) | SAFE_STOP, 탐지 정지 |
| 0 | 성공 | 성공 |
| 0 | 의도된 SAFE_STOP | none_leftobs의 SAFE_STOP |

## T2. 영향 — P0(탐지 없음) 폐루프, run별 100회 중 N회

열 출처: `episodes_P0.csv`의 run, outcome.

| run | 충돌 | 이탈 | 미완료(성공 아님) | outcome 분포 | 결과 심각도 최댓값 | 수준별 횟수(4/3/2/1/0) |
|---|---|---|---|---|---:|---|
| ir_stuck | 100회 중 0회 | 100회 중 32회 | 100회 중 32회 | 성공 68, 이탈 32 | 3 | 0/32/0/0/68 |
| left_clear_stuck | 100회 중 2회 | 100회 중 98회 | 100회 중 100회 | 이탈 98, 충돌 2 | 4 | 2/98/0/0/0 |
| lidar_dropout | 100회 중 34회 | 100회 중 0회 | 100회 중 36회 | SAFE_STOP 2, 성공 64, 충돌 34 | 4 | 34/0/0/2/64 |
| lidar_freeze | 100회 중 100회 | 100회 중 0회 | 100회 중 100회 | 충돌 100 | 4 | 100/0/0/0/0 |
| steer_delay | 100회 중 13회 | 100회 중 1회 | 100회 중 17회 | SAFE_STOP 1, 미정착 2, 성공 83, 이탈 1, 충돌 13 | 4 | 13/1/2/1/83 |
| steer_stuck | 100회 중 0회 | 100회 중 29회 | 100회 중 29회 | 성공 71, 이탈 29 | 3 | 0/29/0/0/71 |
| ir_dropout | 100회 중 0회 | 100회 중 0회 | 100회 중 0회 | 성공 100 | 0 | 0/0/0/0/100 |
| lidar_spike | 100회 중 0회 | 100회 중 0회 | 100회 중 0회 | 성공 100 | 0 | 0/0/0/0/100 |
| right_clear_stuck | 100회 중 0회 | 100회 중 0회 | 100회 중 0회 | 성공 100 | 0 | 0/0/0/0/100 |
| none | 100회 중 0회 | 100회 중 0회 | 100회 중 0회 | 성공 100 | 0 | 0/0/0/0/100 |
| none_leftobs | 100회 중 1회 | 100회 중 0회 | 100회 중 100회 | SAFE_STOP 99, 충돌 1 | 4 | 1/0/0/0/99 |

## T3. 검출도 — 오프라인 탐지율 (고장 시작된 에피소드 중 탐지, Wilson 95% CI)

열 출처: `episodes_<탐지기>.csv`의 onset, total_steps, detected, delay_steps, alarm_before_onset, alarm_before_failure. 고장 시작 = onset ≤ total_steps(eval_offline.py와 같은 정의). summary.json과 교차 대조함.

| run | A 탐지 k/n [CI] | A 탐지 지연(스텝) | A 사건 전 경보 / 위험 사건 |
|---|---|---|---|
| ir_dropout | 100/100 [96.3, 100.0]% | n=100: 최소 2(0.10 s) / p50 2(0.10 s) / 최대 9(0.45 s) | 0/0 |
| ir_stuck | 99/100 [94.6, 99.8]% | n=99: 최소 0(0.00 s) / p50 1(0.05 s) / 최대 78(3.90 s) | 23/24 |
| left_clear_stuck | 100/100 [96.3, 100.0]% | n=100: 최소 34(1.70 s) / p50 55.5(2.78 s) / 최대 85(4.25 s) | 100/100 |
| lidar_dropout | 100/100 [96.3, 100.0]% | n=100: 최소 2(0.10 s) / p50 2(0.10 s) / 최대 2(0.10 s) | 35/35 |
| lidar_freeze | 100/100 [96.3, 100.0]% | n=100: 최소 5(0.25 s) / p50 7(0.35 s) / 최대 7(0.35 s) | 100/100 |
| lidar_spike | 74/100 [64.6, 81.6]% | n=74: 최소 0(0.00 s) / p50 0(0.00 s) / 최대 2(0.10 s) | 0/0 |
| right_clear_stuck | 100/100 [96.3, 100.0]% | n=100: 최소 1(0.05 s) / p50 2(0.10 s) / 최대 6(0.30 s) | 0/0 |
| steer_delay | 100/100 [96.3, 100.0]% | n=100: 최소 1(0.05 s) / p50 5(0.25 s) / 최대 52(2.60 s) | 12/12 |
| steer_stuck | 100/100 [96.3, 100.0]% | n=100: 최소 1(0.05 s) / p50 2(0.10 s) / 최대 5(0.25 s) | 29/29 |
| none | 오경보 1/100 [0.2, 5.4]% | — | — |
| none_leftobs | 오경보 0/100 [0.0, 3.7]% | — | — |

## T4. 검출도 — 폐루프 P1(첫 경보 즉시 정지) vs P0, 같은 seed 쌍

열 출처: `episodes_P0.csv`, `episodes_P1_<탐지기>.csv`의 outcome, unnecessary_stop.

| run | P0 위험 사건 | A: P1 위험 / 막음 / 새 위험 / 불필요 정지 |
|---|---:|---|
| ir_stuck | 32 | 0 / 32 / 0 / 0 |
| left_clear_stuck | 100 | 0 / 100 / 0 / 0 |
| lidar_dropout | 34 | 0 / 34 / 0 / 0 |
| lidar_freeze | 100 | 0 / 100 / 0 / 0 |
| steer_delay | 14 | 0 / 14 / 0 / 0 |
| steer_stuck | 29 | 0 / 29 / 0 / 0 |
| ir_dropout | 0 | 0 / 0 / 0 / 100 |
| lidar_spike | 0 | 0 / 0 / 0 / 70 |
| right_clear_stuck | 0 | 0 / 0 / 0 / 100 |
| none | 0 | 0 / 0 / 0 / 3 |
| none_leftobs | 1 | 1 / 0 / 0 / 0 |

## T5. FTTI 근사 — P0에서 고장 시작 → 위험 사건(충돌·이탈)

FTTI 근사 = (사건 스텝 `total_steps` − `onset`) × dt. **대표값 = 최솟값**(가장 빠른 위험 사건). 분포도 함께 보인다.

| run | P0 위험 사건 | 고장 시작 전 사건 | FTTI 근사 대표값(최소) | 분포(스텝, 초) |
|---|---:|---:|---|---|
| ir_stuck | 32 | 0 | 17 스텝 = 0.85 s (seed 9092) | n=32: 최소 17(0.85 s) / p50 57.5(2.88 s) / 최대 115(5.75 s) |
| left_clear_stuck | 100 | 0 | 56 스텝 = 2.80 s (seed 9049) | n=100: 최소 56(2.80 s) / p50 74.5(3.73 s) / 최대 103(5.15 s) |
| lidar_dropout | 34 | 0 | 52 스텝 = 2.60 s (seed 9000) | n=34: 최소 52(2.60 s) / p50 55.5(2.78 s) / 최대 59(2.95 s) |
| lidar_freeze | 100 | 0 | 53 스텝 = 2.65 s (seed 9026) | n=100: 최소 53(2.65 s) / p50 67.5(3.38 s) / 최대 99(4.95 s) |
| steer_delay | 14 | 0 | 57 스텝 = 2.85 s (seed 9018) | n=14: 최소 57(2.85 s) / p50 70(3.50 s) / 최대 88(4.40 s) |
| steer_stuck | 29 | 0 | 21 스텝 = 1.05 s (seed 9041) | n=29: 최소 21(1.05 s) / p50 23(1.15 s) / 최대 31(1.55 s) |
| ir_dropout | 0 | 0 | 데이터 없음 — P0 위험 사건 0회 | 데이터 없음 — P0 위험 사건 0회 |
| lidar_spike | 0 | 0 | 데이터 없음 — P0 위험 사건 0회 | 데이터 없음 — P0 위험 사건 0회 |
| right_clear_stuck | 0 | 0 | 데이터 없음 — P0 위험 사건 0회 | 데이터 없음 — P0 위험 사건 0회 |

## T6. FDTI 근사 — 고장 시작 → 첫 경보 (탐지기 A)

FDTI 근사 = (`first_alarm_step` − `onset`) × dt, 해당 조합 CSV. 고장 시작 전 경보는 FDTI에서 빼고 따로 센다.

| run | 조합 | 경보(고장 후) | 고장 전 경보 | 경보 없음 | FDTI 분포(스텝, 초) |
|---|---|---:|---:|---:|---|
| ir_stuck | P1_A | 100 | 0 | 0 | n=100: 최소 0(0.00 s) / p50 1(0.05 s) / 최대 73(3.65 s) |
| ir_stuck | P2_A | 100 | 0 | 0 | n=100: 최소 0(0.00 s) / p50 1(0.05 s) / 최대 73(3.65 s) |
| left_clear_stuck | P1_A | 100 | 0 | 0 | n=100: 최소 36(1.80 s) / p50 55.5(2.78 s) / 최대 86(4.30 s) |
| left_clear_stuck | P2_A | 100 | 0 | 0 | n=100: 최소 36(1.80 s) / p50 55.5(2.78 s) / 최대 86(4.30 s) |
| lidar_dropout | P1_A | 100 | 0 | 0 | n=100: 최소 2(0.10 s) / p50 2(0.10 s) / 최대 2(0.10 s) |
| lidar_dropout | P2_A | 100 | 0 | 0 | n=100: 최소 2(0.10 s) / p50 2(0.10 s) / 최대 2(0.10 s) |
| lidar_freeze | P1_A | 100 | 0 | 0 | n=100: 최소 5(0.25 s) / p50 7(0.35 s) / 최대 7(0.35 s) |
| lidar_freeze | P2_A | 100 | 0 | 0 | n=100: 최소 5(0.25 s) / p50 7(0.35 s) / 최대 7(0.35 s) |
| steer_delay | P1_A | 100 | 0 | 0 | n=100: 최소 1(0.05 s) / p50 7(0.35 s) / 최대 53(2.65 s) |
| steer_delay | P2_A | 100 | 0 | 0 | n=100: 최소 1(0.05 s) / p50 7(0.35 s) / 최대 53(2.65 s) |
| steer_stuck | P1_A | 100 | 0 | 0 | n=100: 최소 1(0.05 s) / p50 1(0.05 s) / 최대 4(0.20 s) |
| steer_stuck | P2_A | 100 | 0 | 0 | n=100: 최소 1(0.05 s) / p50 1(0.05 s) / 최대 4(0.20 s) |
| ir_dropout | P1_A | 100 | 0 | 0 | n=100: 최소 2(0.10 s) / p50 2(0.10 s) / 최대 4(0.20 s) |
| ir_dropout | P2_A | 100 | 0 | 0 | n=100: 최소 2(0.10 s) / p50 2(0.10 s) / 최대 4(0.20 s) |
| lidar_spike | P1_A | 70 | 0 | 30 | n=70: 최소 0(0.00 s) / p50 0(0.00 s) / 최대 161(8.05 s) |
| lidar_spike | P2_A | 70 | 0 | 30 | n=70: 최소 0(0.00 s) / p50 0(0.00 s) / 최대 161(8.05 s) |
| right_clear_stuck | P1_A | 100 | 0 | 0 | n=100: 최소 1(0.05 s) / p50 2(0.10 s) / 최대 6(0.30 s) |
| right_clear_stuck | P2_A | 100 | 0 | 0 | n=100: 최소 1(0.05 s) / p50 2(0.10 s) / 최대 6(0.30 s) |

## T7. FRTI 근사 — 첫 경보 → 정지(탐지 정지·SAFE_STOP), 탐지기 A

FRTI 근사 = (`finish_step` − `first_alarm_step`) × dt, outcome이 탐지 정지 또는 SAFE_STOP인 행. `policy_action`별.

| run | 조합 | policy_action | 경보 | 정지 도달 | FRTI 분포(스텝, 초) | 정지 못 한 행의 outcome |
|---|---|---|---:|---:|---|---|
| ir_stuck | P1_A | stop | 100 | 100 | n=100: 최소 0(0.00 s) / p50 0(0.00 s) / 최대 0(0.00 s) | — |
| ir_stuck | P2_A | override_ey | 100 | 0 | 데이터 없음 — 정지 도달 0회 | 성공 100 |
| left_clear_stuck | P1_A | stop | 100 | 100 | n=100: 최소 0(0.00 s) / p50 0(0.00 s) / 최대 0(0.00 s) | — |
| left_clear_stuck | P2_A | override_lc | 100 | 100 | n=100: 최소 0(0.00 s) / p50 13.5(0.68 s) / 최대 23(1.15 s) | — |
| lidar_dropout | P1_A | stop | 100 | 100 | n=100: 최소 0(0.00 s) / p50 0(0.00 s) / 최대 0(0.00 s) | — |
| lidar_dropout | P2_A | stop | 100 | 100 | n=100: 최소 0(0.00 s) / p50 0(0.00 s) / 최대 0(0.00 s) | — |
| lidar_freeze | P1_A | stop | 100 | 100 | n=100: 최소 0(0.00 s) / p50 0(0.00 s) / 최대 0(0.00 s) | — |
| lidar_freeze | P2_A | stop | 100 | 100 | n=100: 최소 0(0.00 s) / p50 0(0.00 s) / 최대 0(0.00 s) | — |
| steer_delay | P1_A | stop | 100 | 100 | n=100: 최소 0(0.00 s) / p50 0(0.00 s) / 최대 0(0.00 s) | — |
| steer_delay | P2_A | stop | 100 | 100 | n=100: 최소 0(0.00 s) / p50 0(0.00 s) / 최대 0(0.00 s) | — |
| steer_stuck | P1_A | stop | 100 | 100 | n=100: 최소 0(0.00 s) / p50 0(0.00 s) / 최대 0(0.00 s) | — |
| steer_stuck | P2_A | stop | 100 | 100 | n=100: 최소 0(0.00 s) / p50 0(0.00 s) / 최대 0(0.00 s) | — |
| ir_dropout | P1_A | stop | 100 | 100 | n=100: 최소 0(0.00 s) / p50 0(0.00 s) / 최대 0(0.00 s) | — |
| ir_dropout | P2_A | override_ey | 100 | 0 | 데이터 없음 — 정지 도달 0회 | 성공 100 |
| lidar_spike | P1_A | stop | 70 | 70 | n=70: 최소 0(0.00 s) / p50 0(0.00 s) / 최대 0(0.00 s) | — |
| lidar_spike | P2_A | override_rc | 1 | 0 | 데이터 없음 — 정지 도달 0회 | 타임아웃 1 |
| lidar_spike | P2_A | stop | 69 | 69 | n=69: 최소 0(0.00 s) / p50 0(0.00 s) / 최대 0(0.00 s) | — |
| right_clear_stuck | P1_A | stop | 100 | 100 | n=100: 최소 0(0.00 s) / p50 0(0.00 s) / 최대 0(0.00 s) | — |
| right_clear_stuck | P2_A | override_rc | 100 | 0 | 데이터 없음 — 정지 도달 0회 | 타임아웃 100 |

## T8. FDTI + FRTI < FTTI 판정 — P0 위험 사건 N회 중 만족 M, 저하 운행 회피 G, 미달 K, 제외 J

N = P0에서 고장 시작 후 일어난 위험 사건(충돌·이탈) 수(같은 seed의 해당 조합 행으로 판정). 네 범주(M + G + K + J = N):

- **만족**: 경보가 onset 이후이고, 정지 스텝(`finish_step`, 해당 조합) < P0 사건 스텝(`total_steps`).
- **저하 운행으로 회피(정지 없음, 위험 사건 없음)**: 경보가 onset 이후, 정지하지 않았고(P2_A의 ey·rc 덮어쓰기 등), 해당 조합에서 그 seed에 위험 사건이 없음.
- **미달**: 경보가 없거나, 정지 스텝 ≥ P0 사건 스텝(같은 스텝 포함 — 보수적), 또는 경보 후 정지하지 않았는데 위험 사건이 일어남.
- **판정 제외(고장 전 오경보)**: 경보가 onset 이전. FDTI가 정의되지 않는다.

'실제로 위험 사건 아님'은 해당 조합에서 그 seed의 outcome이 충돌·이탈이 아닌 수(조건 판정과 실제 결과의 교차 확인).

| run | 조합 | 판정 (N회 중) | 미달 내역: 경보 없음 / 정지 ≥ 사건 / 경보 후 정지 안 함·위험 사건 발생 | 실제로 위험 사건 아님 |
|---|---|---|---|---:|
| ir_stuck | P1_A | 32회 중 만족 32, 저하 운행 회피 0, 미달 0, 제외 0 | 0 / 0 / 0 | 32 |
| ir_stuck | P2_A | 32회 중 만족 0, 저하 운행 회피 32, 미달 0, 제외 0 | 0 / 0 / 0 | 32 |
| left_clear_stuck | P1_A | 100회 중 만족 100, 저하 운행 회피 0, 미달 0, 제외 0 | 0 / 0 / 0 | 100 |
| left_clear_stuck | P2_A | 100회 중 만족 100, 저하 운행 회피 0, 미달 0, 제외 0 | 0 / 0 / 0 | 100 |
| lidar_dropout | P1_A | 34회 중 만족 34, 저하 운행 회피 0, 미달 0, 제외 0 | 0 / 0 / 0 | 34 |
| lidar_dropout | P2_A | 34회 중 만족 34, 저하 운행 회피 0, 미달 0, 제외 0 | 0 / 0 / 0 | 34 |
| lidar_freeze | P1_A | 100회 중 만족 100, 저하 운행 회피 0, 미달 0, 제외 0 | 0 / 0 / 0 | 100 |
| lidar_freeze | P2_A | 100회 중 만족 100, 저하 운행 회피 0, 미달 0, 제외 0 | 0 / 0 / 0 | 100 |
| steer_delay | P1_A | 14회 중 만족 14, 저하 운행 회피 0, 미달 0, 제외 0 | 0 / 0 / 0 | 14 |
| steer_delay | P2_A | 14회 중 만족 14, 저하 운행 회피 0, 미달 0, 제외 0 | 0 / 0 / 0 | 14 |
| steer_stuck | P1_A | 29회 중 만족 29, 저하 운행 회피 0, 미달 0, 제외 0 | 0 / 0 / 0 | 29 |
| steer_stuck | P2_A | 29회 중 만족 29, 저하 운행 회피 0, 미달 0, 제외 0 | 0 / 0 / 0 | 29 |
| ir_dropout | P1_A | 데이터 없음 — P0 위험 사건 0회 | — | — |
| ir_dropout | P2_A | 데이터 없음 — P0 위험 사건 0회 | — | — |
| lidar_spike | P1_A | 데이터 없음 — P0 위험 사건 0회 | — | — |
| lidar_spike | P2_A | 데이터 없음 — P0 위험 사건 0회 | — | — |
| right_clear_stuck | P1_A | 데이터 없음 — P0 위험 사건 0회 | — | — |
| right_clear_stuck | P2_A | 데이터 없음 — P0 위험 사건 0회 | — | — |

## T9. 비주입 이상

- MPC time_limit 발동(`diag_timing.csv`의 time_limit_hits): 3300행 중 합계 0회 (조합별 P0 0, P1_A 0, P2_A 0), 에피소드별 최대 solve 시간의 최댓값 12.734 ms.
- 고장 없는 정상 run의 P0 위험 사건(`episodes_P0.csv`), 같은 seed의 조합별 outcome:
  - none_leftobs:9032: 충돌, 사건 스텝 101 — P0 충돌, P1_A 충돌, P2_A 충돌

## T10. P2_A run별 outcome (가용성 손실 분리용)

| run | outcome 분포 |
|---|---|
| ir_stuck | 성공 100 |
| left_clear_stuck | SAFE_STOP 100 |
| lidar_dropout | 탐지 정지 100 |
| lidar_freeze | 탐지 정지 100 |
| steer_delay | 탐지 정지 100 |
| steer_stuck | 탐지 정지 100 |
| ir_dropout | 성공 100 |
| lidar_spike | 성공 30, 타임아웃 1, 탐지 정지 69 |
| right_clear_stuck | 타임아웃 100 |
| none | 성공 97, 타임아웃 1, 탐지 정지 2 |
| none_leftobs | SAFE_STOP 99, 충돌 1 |
