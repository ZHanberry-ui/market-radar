from __future__ import annotations

from datetime import datetime
from sqlalchemy import (
    String, Integer, Float, DateTime, JSON, ForeignKey, UniqueConstraint, Index
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

class Base(DeclarativeBase):
    pass

class Market(Base):
    __tablename__ = "markets"
    __table_args__ = (
        UniqueConstraint("source", "market_id", name="uq_market_source_id"),
        Index("ix_markets_source", "source"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    source: Mapped[str] = mapped_column(String(32), nullable=False)  # kalshi | polymarket
    market_id: Mapped[str] = mapped_column(String(128), nullable=False)  # ticker or gamma id
    title: Mapped[str] = mapped_column(String(512), nullable=False)

    slug: Mapped[str | None] = mapped_column(String(512), nullable=True)
    url: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    close_time: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    raw: Mapped[dict | None] = mapped_column(JSON, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)

    snapshots: Mapped[list["Snapshot"]] = relationship(back_populates="market", cascade="all, delete-orphan")
    scores: Mapped[list["Score"]] = relationship(back_populates="market", cascade="all, delete-orphan")

class Snapshot(Base):
    __tablename__ = "snapshots"
    __table_args__ = (
        Index("ix_snapshots_market_ts", "market_pk", "ts"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    market_pk: Mapped[int] = mapped_column(ForeignKey("markets.id"), nullable=False)
    ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow, nullable=False)

    yes_price: Mapped[float | None] = mapped_column(Float, nullable=True)  # cents for kalshi, 0..1 for polymarket
    no_price: Mapped[float | None] = mapped_column(Float, nullable=True)
    volume: Mapped[float | None] = mapped_column(Float, nullable=True)

    best_bid: Mapped[float | None] = mapped_column(Float, nullable=True)
    best_ask: Mapped[float | None] = mapped_column(Float, nullable=True)
    spread: Mapped[float | None] = mapped_column(Float, nullable=True)

    raw: Mapped[dict | None] = mapped_column(JSON, nullable=True)

    market: Mapped["Market"] = relationship(back_populates="snapshots")

class Score(Base):
    __tablename__ = "scores"
    __table_args__ = (
        Index("ix_scores_market_ts", "market_pk", "ts"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    market_pk: Mapped[int] = mapped_column(ForeignKey("markets.id"), nullable=False)
    ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow, nullable=False)

    liquidity: Mapped[float] = mapped_column(Float, default=0.0)
    time_to_resolve: Mapped[float] = mapped_column(Float, default=0.0)
    info_velocity: Mapped[float] = mapped_column(Float, default=0.0)
    total: Mapped[float] = mapped_column(Float, default=0.0)

    details: Mapped[dict | None] = mapped_column(JSON, nullable=True)

    market: Mapped["Market"] = relationship(back_populates="scores")
