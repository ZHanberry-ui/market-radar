"""init tables

Revision ID: 0001
Revises:
Create Date: 2026-02-04
"""
from alembic import op
import sqlalchemy as sa

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

def upgrade() -> None:
    op.create_table(
        "markets",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("source", sa.String(length=32), nullable=False),
        sa.Column("market_id", sa.String(length=128), nullable=False),
        sa.Column("title", sa.String(length=512), nullable=False),
        sa.Column("slug", sa.String(length=512), nullable=True),
        sa.Column("url", sa.String(length=1024), nullable=True),
        sa.Column("close_time", sa.DateTime(timezone=True), nullable=True),
        sa.Column("raw", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("source", "market_id", name="uq_market_source_id"),
    )
    op.create_index("ix_markets_source", "markets", ["source"])

    op.create_table(
        "snapshots",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("market_pk", sa.Integer(), sa.ForeignKey("markets.id"), nullable=False),
        sa.Column("ts", sa.DateTime(timezone=True), nullable=False),
        sa.Column("yes_price", sa.Float(), nullable=True),
        sa.Column("no_price", sa.Float(), nullable=True),
        sa.Column("volume", sa.Float(), nullable=True),
        sa.Column("best_bid", sa.Float(), nullable=True),
        sa.Column("best_ask", sa.Float(), nullable=True),
        sa.Column("spread", sa.Float(), nullable=True),
        sa.Column("raw", sa.JSON(), nullable=True),
    )
    op.create_index("ix_snapshots_market_ts", "snapshots", ["market_pk", "ts"])

    op.create_table(
        "scores",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("market_pk", sa.Integer(), sa.ForeignKey("markets.id"), nullable=False),
        sa.Column("ts", sa.DateTime(timezone=True), nullable=False),
        sa.Column("liquidity", sa.Float(), nullable=False, server_default="0"),
        sa.Column("time_to_resolve", sa.Float(), nullable=False, server_default="0"),
        sa.Column("info_velocity", sa.Float(), nullable=False, server_default="0"),
        sa.Column("total", sa.Float(), nullable=False, server_default="0"),
        sa.Column("details", sa.JSON(), nullable=True),
    )
    op.create_index("ix_scores_market_ts", "scores", ["market_pk", "ts"])

def downgrade() -> None:
    op.drop_index("ix_scores_market_ts", table_name="scores")
    op.drop_table("scores")
    op.drop_index("ix_snapshots_market_ts", table_name="snapshots")
    op.drop_table("snapshots")
    op.drop_index("ix_markets_source", table_name="markets")
    op.drop_table("markets")
