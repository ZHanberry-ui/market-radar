from __future__ import annotations
from datetime import datetime
from pydantic import BaseModel

class MarketOut(BaseModel):
    source: str
    market_id: str
    title: str
    slug: str | None = None
    url: str | None = None
    close_time: datetime | None = None

    class Config:
        from_attributes = True

class SnapshotOut(BaseModel):
    ts: datetime
    yes_price: float | None = None
    no_price: float | None = None
    volume: float | None = None
    best_bid: float | None = None
    best_ask: float | None = None
    spread: float | None = None

    class Config:
        from_attributes = True

class ScoreOut(BaseModel):
    ts: datetime
    liquidity: float
    time_to_resolve: float
    info_velocity: float
    total: float

    class Config:
        from_attributes = True

class MarketDetailOut(BaseModel):
    market: MarketOut
    latest_snapshot: SnapshotOut | None = None
    latest_score: ScoreOut | None = None
