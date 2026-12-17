"""
평가 지표 REQ-EVAL-01·02·04(`docs/design/SPEC.md`, `SETTINGS_DECISION.md` §10) 계산.

에피소드 결과(baseline·improved runner의 `EpisodeResult`, step 기록 `logger.rows` 포함)에서 사후 계산한다. 제어에는 쓰지 않는다.
REQ-EVAL-03(계산 시간 통계)은 `baseline/summary.py`가 이미 계산한다.

- REQ-EVAL-01 제어 성능: 횡방향 오차(가장 가까운 차로 중심까지), 헤딩각 오차(차로 방향 0° 기준), 조향각 변화율(step 간 최종 조향 변화 / dt),
  목표 추종 오차(그 step 상태의 목표 차선 중심까지, fsm.target_line_y). 각각 평균·표준편차·RMS·최대 절댓값.
  SAFE_STOP step은 목표 차선이 정의되지 않으므로(REQ-LAT-05) 목표 추종 오차에서 뺀다.
- REQ-EVAL-02 안전성: 제약 만족률(REQ-MPC-04 대비, runner 집계), 충돌 횟수, 최소 장애물 거리(차체 사각형과 장애물 사각형 사이 최단 거리,
  겹치면 0).
- REQ-EVAL-04 회피 성공률(§10): SAFE_STOP 미발생 AND 충돌 미발생 AND 완료(REQ-SIM-05) 충족인 에피소드 수 / 전체.
"""
import math
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

from lanechange.baseline import collision, config
from lanechange.baseline.fsm import FSMState, target_line_y
from lanechange.baseline.vehicle import VehicleState
from lanechange.baseline.world import Obstacle

Point = Tuple[float, float]
_RAD2DEG = 180.0 / math.pi
_LANE_CENTERS = (0.0, config.W)


def _stats(values: Sequence[float]) -> Dict[str, Optional[float]]:
    """평균·표준편차(모집단)·RMS·최대 절댓값. 값이 없으면 모두 None."""
    if not values:
        return dict(n=0, mean=None, std=None, rms=None, max_abs=None)
    n = len(values)
    mean = sum(values) / n
    var = sum((v - mean) ** 2 for v in values) / n
    rms = math.sqrt(sum(v * v for v in values) / n)
    return dict(n=n, mean=mean, std=math.sqrt(var), rms=rms, max_abs=max(abs(v) for v in values))


def control_performance(rows: Iterable[dict]) -> Dict[str, Dict[str, Optional[float]]]:
    """REQ-EVAL-01: step 기록에서 네 가지 제어 성능 지표의 통계를 낸다."""
    lateral, heading, rate, tracking = [], [], [], []
    prev_delta = 0.0
    for r in rows:
        y = r["y"]
        lateral.append(min((y - c for c in _LANE_CENTERS), key=abs))
        heading.append(r["psi"] * _RAD2DEG)
        rate.append((r["delta_final"] - prev_delta) / config.DT)
        prev_delta = r["delta_final"]
        if r["state"] != FSMState.SAFE_STOP.value:
            tracking.append(y - target_line_y(FSMState(r["state"])))
    return dict(lateral_error_m=_stats(lateral), heading_error_deg=_stats(heading),
                steering_rate_deg_s=_stats(rate), tracking_error_m=_stats(tracking))


def _point_segment_distance(p: Point, a: Point, b: Point) -> float:
    ax, ay = a
    dx, dy = b[0] - ax, b[1] - ay
    seg2 = dx * dx + dy * dy
    t = 0.0 if seg2 == 0.0 else max(0.0, min(1.0, ((p[0] - ax) * dx + (p[1] - ay) * dy) / seg2))
    return math.hypot(p[0] - (ax + t * dx), p[1] - (ay + t * dy))


def polygon_distance(p1: List[Point], p2: List[Point]) -> float:
    """볼록 다각형 두 개 사이 최단 거리. 겹치면 0(REQ-SIM-08과 같은 SAT 판정)."""
    if collision._sat_overlap(p1, p2):
        return 0.0
    best = math.inf
    for poly_a, poly_b in ((p1, p2), (p2, p1)):
        n = len(poly_b)
        for p in poly_a:
            for i in range(n):
                best = min(best, _point_segment_distance(p, poly_b[i], poly_b[(i + 1) % n]))
    return best


def min_obstacle_distance(rows: Iterable[dict], obstacles: List[Obstacle]) -> Optional[float]:
    """REQ-EVAL-02: 기록된 모든 step(갱신 후 상태)에서 차체와 가장 가까운 장애물까지의 최단 거리. 장애물이 없으면 None."""
    if not obstacles:
        return None
    obs_polys = [collision._obstacle_corners(o) for o in obstacles]
    best = math.inf
    for r in rows:
        body = collision._vehicle_corners(VehicleState(x=r["x"], y=r["y"], psi=r["psi"], v=r["v"]))
        best = min(best, min(polygon_distance(body, op) for op in obs_polys))
    return None if best == math.inf else best


def avoidance_success(result) -> bool:
    """REQ-EVAL-04(§10) 에피소드 판정: SAFE_STOP 미발생 AND 충돌 미발생 AND 완료(REQ-SIM-05, finish_step 기록) 충족."""
    if result.outcome in ("충돌", "SAFE_STOP"):
        return False
    if any(t.to_state == FSMState.SAFE_STOP.value for t in result.transitions):
        return False
    return result.finish_step is not None


def safety_summary(results, scenarios) -> dict:
    """REQ-EVAL-02·04: 에피소드 묶음의 제약 만족률·충돌 수·최소 장애물 거리, 회피 성공률."""
    results = list(results)
    d_chk = sum(r.delta_checked_count for r in results)
    y_chk = sum(r.y_checked_count for r in results)
    dists = [min_obstacle_distance(r.logger.rows, sc.obstacles) for r, sc in zip(results, scenarios)]
    dists = [d for d in dists if d is not None]
    n = len(results)
    k = sum(avoidance_success(r) for r in results)
    return dict(
        n_episodes=n,
        delta_within_tolerance_rate=(1 - sum(r.delta_violation_count for r in results) / d_chk) if d_chk else None,
        psi_within_tolerance_rate=(1 - sum(r.psi_violation_count for r in results) / d_chk) if d_chk else None,
        y_within_tolerance_rate=(1 - sum(r.y_violation_count for r in results) / y_chk) if y_chk else None,
        collision_count=sum(r.outcome == "충돌" for r in results),
        min_obstacle_distance_m=min(dists) if dists else None,
        avoidance_success_count=k,
        avoidance_success_rate=(k / n) if n else None,
    )
