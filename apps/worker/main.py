from __future__ import annotations

import json
import logging
from datetime import datetime, timezone

from apscheduler.schedulers.blocking import BlockingScheduler
from sqlalchemy import select, desc
from sqlalchemy.exc import OperationalError

from packages.common.db import engine, SessionLocal
from packages.common.models import Base, Market, Snapshot, Score
from packages.common.settings import settings

from apps.worker.kalshi import fetch_markets as kalshi_markets, fetch_orderbook as kalshi_orderbook
from apps.worker.polymarket import fetch_markets as polymarket_markets
from apps.worker.scoring import compute_scores

# after-market helper 
from dateutil.parser import isoparse 

def clamp_str(x, n: int):
    if x is None:
        return None
    x = str(x)
    return x[:n]

def parse_dt(x):
    if not x:
        return None
    if isinstance(x, datetime):
        return x if x.tzinfo else x.replace(tzinfo=timezone.utc)
    if isinstance(x, str):
        try:
            dt = isoparse(x)
            return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
        except Exception:
            return None
    return None

log = logging.getLogger("worker")

def safe_float(x):
    try:
        if x is None:
            return None
        return float(x)
    except Exception:
        return None

def parse_polymarket_outcome_prices(m: dict):
    # gamma returns outcomes/outcomePrices often as json-encoded strings
    outcomes = m.get("outcomes")
    prices = m.get("outcomePrices")
    try:
        outcomes_list = json.loads(outcomes) if isinstance(outcomes, str) else outcomes
    except Exception:
        outcomes_list = outcomes
    try:
        prices_list = json.loads(prices) if isinstance(prices, str) else prices
    except Exception:
        prices_list = prices
    return outcomes_list, prices_list

def upsert_market(db, *, source: str, market_id: str, title: str, slug=None, url=None, close_time=None, raw=None) -> Market:
    title = clamp_str(title, 512)
    slug = clamp_str(slug, 512)
    url = clamp_str(url, 1024)
    m = db.execute(
        select(Market).where(Market.source == source, Market.market_id == market_id)
    ).scalars().first()
    if m:
        m.title = title
        m.slug = slug
        m.url = url
        m.close_time = close_time
        m.raw = raw
        m.updated_at = datetime.now(timezone.utc)
        return m

    m = Market(
        source=source,
        market_id=market_id,
        title=title,
        slug=slug,
        url=url,
        close_time=close_time,
        raw=raw,
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
    )
    db.add(m)
    db.flush()
    return m

def latest_snapshot_raw(db, market_pk: int) -> dict | None:
    s = db.execute(
        select(Snapshot).where(Snapshot.market_pk == market_pk).order_by(desc(Snapshot.ts)).limit(1)
    ).scalars().first()
    return s.raw if s else None

def insert_snapshot_and_score(db, market: Market, snapshot_fields: dict, raw: dict):
    snap = Snapshot(
        market_pk=market.id,
        ts=datetime.now(timezone.utc),
        yes_price=snapshot_fields.get("yes_price"),
        no_price=snapshot_fields.get("no_price"),
        volume=snapshot_fields.get("volume"),
        best_bid=snapshot_fields.get("best_bid"),
        best_ask=snapshot_fields.get("best_ask"),
        spread=snapshot_fields.get("spread"),
        raw=raw,
    )
    db.add(snap)
    db.flush()

    prev_raw = latest_snapshot_raw(db, market.id)
    scores = compute_scores(
        source=market.source,
        close_time=market.close_time,
        snapshot=raw,
        prev_snapshot=prev_raw,
    )
    sc = Score(
        market_pk=market.id,
        ts=snap.ts,
        liquidity=scores["liquidity"],
        time_to_resolve=scores["time_to_resolve"],
        info_velocity=scores["info_velocity"],
        total=scores["total"],
        details=scores["details"],
    )
    db.add(sc)

def poll_kalshi():
    log.info("poll kalshi start")
    markets = kalshi_markets(limit=settings.kalshi_limit)

    with SessionLocal() as db:
        for m in markets:
            ticker = m.get("ticker")
            if not ticker:
                continue
            title = m.get("title") or ticker
            close_time = parse_dt(m.get("close_time") or m.get("closeTime"))  # api uses snake in many places
            url = f"https://kalshi.com/markets/{(m.get('series_ticker') or '').lower()}" if m.get("series_ticker") else None

            market = upsert_market(
                db,
                source="kalshi",
                market_id=ticker,
                title=title,
                slug=m.get("series_ticker"),
                url=url,
                close_time=close_time,
                raw=m,
            )

            yes_price = safe_float(m.get("yes_price"))
            volume = safe_float(m.get("volume"))

            # optional orderbook for top N by volume
            raw_snap = {
                "yes_price": yes_price,
                "volume": volume or 0.0,
            }

            snapshot_fields = {
                "yes_price": yes_price,
                "no_price": None,
                "volume": volume,
                "best_bid": None,
                "best_ask": None,
                "spread": None,
            }

            db.commit()

        # orderbook pass: only for the biggest ones
        biggest = db.execute(
            select(Market).where(Market.source == "kalshi").order_by(desc(Market.updated_at)).limit(settings.kalshi_orderbook_top_n)
        ).scalars().all()

        for market in biggest:
            ob = kalshi_orderbook(market.market_id)
            if not ob:
                continue

            orderbook = (ob or {}).get("orderbook") or {}
            yes_levels = orderbook.get("yes") or []
            no_levels = orderbook.get("no") or []

            best_yes = safe_float(yes_levels[0][0]) if yes_levels else None
            best_no = safe_float(no_levels[0][0]) if no_levels else None

            # implied yes ask from best no bid: ask_yes = 100 - best_no
            best_bid = best_yes
            best_ask = (100.0 - best_no) if best_no is not None else None
            spread = (best_ask - best_bid) if (best_ask is not None and best_bid is not None) else None

            depth_top3 = 0.0
            for lvl in yes_levels[:3]:
                q = safe_float(lvl[1])
                if q:
                    depth_top3 += q
            for lvl in no_levels[:3]:
                q = safe_float(lvl[1])
                if q:
                    depth_top3 += q

            raw_snap = {
                "yes_price": None,  # filled from market list in earlier pass; keep raw focused on ob
                "volume": 0.0,
                "best_bid": best_bid,
                "best_ask": best_ask,
                "spread": spread,
                "depth_top3": depth_top3,
                "orderbook_top": {
                    "yes": yes_levels[:3],
                    "no": no_levels[:3],
                }
            }

            snapshot_fields = {
                "yes_price": None,
                "no_price": None,
                "volume": None,
                "best_bid": best_bid,
                "best_ask": best_ask,
                "spread": spread,
            }

            insert_snapshot_and_score(db, market, snapshot_fields, raw_snap)

        db.commit()

    log.info("poll kalshi done")

def poll_polymarket():
    log.info("poll polymarket start")
    markets = polymarket_markets(limit=settings.polymarket_limit, offset=0)

    with SessionLocal() as db:
        for m in markets:
            mid = str(m.get("id"))
            title = m.get("question") or m.get("slug") or mid
            slug = m.get("slug")
            close_time = parse_dt(m.get("endDateIso") or m.get("endDate"))

            outcomes, prices = parse_polymarket_outcome_prices(m)
            yes_price = None
            no_price = None
            if isinstance(outcomes, list) and isinstance(prices, list) and len(outcomes) == len(prices):
                # try to map yes/no if binary
                if len(outcomes) == 2:
                    try:
                        idx_yes = outcomes.index("Yes")
                        idx_no = outcomes.index("No")
                        yes_price = safe_float(prices[idx_yes])
                        no_price = safe_float(prices[idx_no])
                    except Exception:
                        yes_price = safe_float(prices[0])
                        no_price = safe_float(prices[1])
                else:
                    yes_price = safe_float(prices[0])

            volume = safe_float(m.get("volume24hr")) or safe_float(m.get("volumeNum")) or safe_float(m.get("volume"))

            best_bid = safe_float(m.get("bestBid"))
            best_ask = safe_float(m.get("bestAsk"))
            spread = safe_float(m.get("spread"))
            if spread is None and best_bid is not None and best_ask is not None:
                spread = best_ask - best_bid

            market = upsert_market(
                db,
                source="polymarket",
                market_id=mid,
                title=title,
                slug=slug,
                url=(f"https://polymarket.com/market/{slug}" if slug else None),
                close_time=close_time,
                raw=m,
            )

            raw_snap = {
                "yes_price": yes_price,
                "no_price": no_price,
                "volume": volume or 0.0,
                "best_bid": best_bid,
                "best_ask": best_ask,
                "spread": spread,
                "depth_top3": safe_float(m.get("liquidityNum")) or 0.0,
            }

            snapshot_fields = {
                "yes_price": yes_price,
                "no_price": no_price,
                "volume": volume,
                "best_bid": best_bid,
                "best_ask": best_ask,
                "spread": spread,
            }

            insert_snapshot_and_score(db, market, snapshot_fields, raw_snap)

        db.commit()

    log.info("poll polymarket done")

def main():
    logging.basicConfig(level=getattr(logging, settings.log_level.upper(), logging.INFO))
    log.info("worker boot")

    # mvp safety: create tables if migrations weren't run yet
    try:
        Base.metadata.create_all(engine)
    except OperationalError:
        log.exception("db not ready yet")
        raise

    sched = BlockingScheduler(timezone="UTC")
    sched.add_job(poll_kalshi, "interval", seconds=settings.poll_seconds, id="kalshi")
    sched.add_job(poll_polymarket, "interval", seconds=max(2 * settings.poll_seconds, 60), id="polymarket")

    # run once immediately
    poll_kalshi()
    poll_polymarket()

    log.info("scheduler starting")
    sched.start()

if __name__ == "__main__":
    main()
