from __future__ import annotations

from datetime import datetime, timezone
from dateutil.parser import isoparse

def _clamp(x: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, x))

def compute_scores(*, source: str, close_time, snapshot: dict, prev_snapshot: dict | None) -> dict:
    """
    returns normalized scores in 0..1 plus total in 0..100
    snapshot is a dict with fields we store in Snapshot.raw
    """
    now = datetime.now(timezone.utc)

    # ---- liquidity ----
    spread = snapshot.get("spread")
    depth = snapshot.get("depth_top3", 0.0)

    # kalshi spread in cents (0..100). polymarket spread often in decimals.
    if source == "polymarket" and isinstance(spread, (int, float)):
        spread_cents = float(spread) * 100.0
    else:
        spread_cents = float(spread) if isinstance(spread, (int, float)) else 100.0

    spread_score = _clamp(1.0 - (spread_cents / 10.0))   # 10c spread => 0
    depth_score = _clamp(float(depth) / 1000.0)          # 1000 contracts at top => 1
    liquidity = 0.7 * spread_score + 0.3 * depth_score

    # ---- time to resolve ----
    days = None
    if close_time:
        if isinstance(close_time, str):
            try:
                close_dt = isoparse(close_time)
            except Exception:
                close_dt = None
        else:
            close_dt = close_time
        if close_dt:
            delta = (close_dt - now).total_seconds()
            days = max(0.0, delta / 86400.0)

    # sooner is better for "time-to-resolution", but we don't want it to dominate
    if days is None:
        time_score = 0.3
    else:
        time_score = 1.0 / (1.0 + (days / 7.0))  # 7 days => ~0.5

    # ---- info velocity ----
    # for kalshi: use abs price delta + volume accel proxy
    info = 0.0
    yes = snapshot.get("yes_price")
    vol = snapshot.get("volume") or 0.0
    if prev_snapshot and isinstance(yes, (int, float)) and isinstance(prev_snapshot.get("yes_price"), (int, float)):
        dprice = abs(float(yes) - float(prev_snapshot["yes_price"]))
        info += _clamp(dprice / 10.0) * 0.6  # 10c move => strong
    else:
        info += 0.1

    # volume proxy (normalized)
    info += _clamp(float(vol) / 5000.0) * 0.4

    info_velocity = _clamp(info)

    total = (0.45 * liquidity + 0.30 * time_score + 0.25 * info_velocity) * 100.0

    return {
        "liquidity": float(liquidity),
        "time_to_resolve": float(time_score),
        "info_velocity": float(info_velocity),
        "total": float(round(total, 2)),
        "details": {
            "spread_cents": spread_cents,
            "depth_top3": depth,
            "days_to_close": days,
        },
    }
