from __future__ import annotations

from datetime import datetime, timedelta, timezone
from fastapi import FastAPI, HTTPException, Query
from sqlalchemy import select, desc, and_
from packages.common.db import SessionLocal
from packages.common.models import Market, Snapshot, Score
from packages.common.schemas import MarketDetailOut, MarketOut, SnapshotOut, ScoreOut

app = FastAPI(title="market radar api")

@app.get("/health")
def health():
    return {"ok": True}

@app.get("/markets/new", response_model=list[MarketOut])
def markets_new(minutes: int = Query(120, ge=1, le=10080), limit: int = Query(50, ge=1, le=500)):
    cutoff = datetime.now(timezone.utc) - timedelta(minutes=minutes)
    with SessionLocal() as db:
        rows = db.execute(
            select(Market).where(Market.created_at >= cutoff).order_by(desc(Market.created_at)).limit(limit)
        ).scalars().all()
        return rows

@app.get("/markets/movers")
def markets_movers(minutes: int = Query(120, ge=1, le=10080), limit: int = Query(50, ge=1, le=500)):
    cutoff = datetime.now(timezone.utc) - timedelta(minutes=minutes)
    with SessionLocal() as db:
        # naive mover: abs(price_now - price_prev) on yes_price inside window
        # we approximate by sorting on latest snapshot ts and returning latest snapshots
        snaps = db.execute(
            select(Snapshot, Market)
            .join(Market, Market.id == Snapshot.market_pk)
            .where(Snapshot.ts >= cutoff)
            .order_by(desc(Snapshot.ts))
            .limit(limit)
        ).all()

        out = []
        for s, m in snaps:
            out.append({
                "source": m.source,
                "market_id": m.market_id,
                "title": m.title,
                "ts": s.ts,
                "yes_price": s.yes_price,
                "volume": s.volume,
                "spread": s.spread,
            })
        return out

@app.get("/markets/{source}/{market_id}", response_model=MarketDetailOut)
def market_detail(source: str, market_id: str):
    with SessionLocal() as db:
        m = db.execute(
            select(Market).where(and_(Market.source == source, Market.market_id == market_id))
        ).scalars().first()
        if not m:
            raise HTTPException(status_code=404, detail="market not found")

        snap = db.execute(
            select(Snapshot).where(Snapshot.market_pk == m.id).order_by(desc(Snapshot.ts)).limit(1)
        ).scalars().first()

        score = db.execute(
            select(Score).where(Score.market_pk == m.id).order_by(desc(Score.ts)).limit(1)
        ).scalars().first()

        return {
            "market": m,
            "latest_snapshot": snap,
            "latest_score": score,
        }
