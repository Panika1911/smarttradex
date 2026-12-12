"""ORM models (PostgreSQL schema from Chapter 5 of the report).

UUID primary keys (stored as 36-char strings for portability), foreign keys,
CHECK constraints and created_at/updated_at audit columns on every table.
"""
import uuid
from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import (JSON, Boolean, CheckConstraint, DateTime, Float, ForeignKey, Index, Integer,
                        Numeric, String, Text, UniqueConstraint)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .core.database import Base


def uid() -> str:
    return str(uuid.uuid4())


def now() -> datetime:
    return datetime.now(timezone.utc)


class Audit:
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now, onupdate=now)


# ---------------------------------------------------------------- identity
class User(Audit, Base):
    __tablename__ = "users"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    full_name: Mapped[str] = mapped_column(String(120), default="")
    password_hash: Mapped[str] = mapped_column(String(255))
    portfolio: Mapped["Portfolio"] = relationship(back_populates="user", uselist=False, cascade="all, delete-orphan")


# ---------------------------------------------------------------- market reference data
class Stock(Audit, Base):
    __tablename__ = "stocks"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    symbol: Mapped[str] = mapped_column(String(20), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(160))
    exchange: Mapped[str] = mapped_column(String(10), default="NSE")
    sector: Mapped[str] = mapped_column(String(60), default="")
    is_index: Mapped[bool] = mapped_column(Boolean, default=False)


# ---------------------------------------------------------------- lists
class Watchlist(Audit, Base):
    __tablename__ = "watchlists"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(80))
    items: Mapped[list["WatchlistItem"]] = relationship(cascade="all, delete-orphan", lazy="selectin")


class WatchlistItem(Audit, Base):
    __tablename__ = "watchlist_items"
    __table_args__ = (UniqueConstraint("watchlist_id", "symbol"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    watchlist_id: Mapped[str] = mapped_column(ForeignKey("watchlists.id", ondelete="CASCADE"), index=True)
    symbol: Mapped[str] = mapped_column(String(20))


# ---------------------------------------------------------------- trading & portfolio
class Portfolio(Audit, Base):
    __tablename__ = "portfolios"
    __table_args__ = (CheckConstraint("cash_balance >= 0", name="ck_cash_non_negative"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True)
    cash_balance: Mapped[Decimal] = mapped_column(Numeric(16, 2))
    initial_capital: Mapped[Decimal] = mapped_column(Numeric(16, 2))
    realised_pnl: Mapped[Decimal] = mapped_column(Numeric(16, 2), default=Decimal("0"))
    user: Mapped[User] = relationship(back_populates="portfolio")
    holdings: Mapped[list["Holding"]] = relationship(cascade="all, delete-orphan", lazy="selectin")


class Holding(Audit, Base):
    __tablename__ = "holdings"
    __table_args__ = (UniqueConstraint("portfolio_id", "symbol"), CheckConstraint("quantity > 0", name="ck_qty_positive"))
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    portfolio_id: Mapped[str] = mapped_column(ForeignKey("portfolios.id", ondelete="CASCADE"), index=True)
    symbol: Mapped[str] = mapped_column(String(20))
    quantity: Mapped[int] = mapped_column(Integer)
    avg_price: Mapped[Decimal] = mapped_column(Numeric(14, 2))


class Order(Audit, Base):
    __tablename__ = "orders"
    __table_args__ = (
        CheckConstraint("side IN ('BUY','SELL')", name="ck_side"),
        CheckConstraint("order_type IN ('MARKET','LIMIT')", name="ck_type"),
        CheckConstraint("quantity > 0", name="ck_order_qty"),
        Index("idx_orders_portfolio_time", "portfolio_id", "created_at"),
    )
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    portfolio_id: Mapped[str] = mapped_column(ForeignKey("portfolios.id", ondelete="CASCADE"))
    symbol: Mapped[str] = mapped_column(String(20))
    side: Mapped[str] = mapped_column(String(4))
    order_type: Mapped[str] = mapped_column(String(6))
    quantity: Mapped[int] = mapped_column(Integer)
    price: Mapped[Decimal] = mapped_column(Numeric(14, 2))            # fill price or limit price
    limit_price: Mapped[Decimal | None] = mapped_column(Numeric(14, 2), nullable=True)
    stop_loss: Mapped[Decimal | None] = mapped_column(Numeric(14, 2), nullable=True)
    target: Mapped[Decimal | None] = mapped_column(Numeric(14, 2), nullable=True)
    status: Mapped[str] = mapped_column(String(10), default="PENDING")  # PENDING/FILLED/REJECTED/CANCELLED
    realised_pnl: Mapped[Decimal | None] = mapped_column(Numeric(14, 2), nullable=True)
    data_mode: Mapped[str] = mapped_column(String(12), default="DEMO")
    note: Mapped[str] = mapped_column(String(200), default="")


class Transaction(Audit, Base):
    __tablename__ = "transactions"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    order_id: Mapped[str] = mapped_column(ForeignKey("orders.id", ondelete="CASCADE"), index=True)
    amount: Mapped[Decimal] = mapped_column(Numeric(16, 2))  # +credit / -debit to cash


# ---------------------------------------------------------------- intelligence outputs
class Prediction(Audit, Base):
    __tablename__ = "predictions"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    symbol: Mapped[str] = mapped_column(String(20), index=True)
    model_version: Mapped[str] = mapped_column(String(40))
    trend: Mapped[str] = mapped_column(String(10))
    confidence: Mapped[float] = mapped_column(Float)


class MLModel(Audit, Base):
    __tablename__ = "models"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    name: Mapped[str] = mapped_column(String(60))
    version: Mapped[str] = mapped_column(String(40), unique=True)
    dataset_version: Mapped[str] = mapped_column(String(80))
    metrics: Mapped[dict] = mapped_column(JSON, default=dict)  # model_metrics


# ---------------------------------------------------------------- engagement
class Alert(Audit, Base):
    __tablename__ = "alerts"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    symbol: Mapped[str] = mapped_column(String(20))
    kind: Mapped[str] = mapped_column(String(20))  # PRICE_ABOVE, PRICE_BELOW, PCT_CHANGE, RSI_ABOVE, RSI_BELOW, TREND
    value: Mapped[float] = mapped_column(Float, default=0)
    triggered: Mapped[bool] = mapped_column(Boolean, default=False)
    message: Mapped[str] = mapped_column(String(200), default="")


class AIConversation(Audit, Base):
    __tablename__ = "ai_conversations"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(120), default="New chat")
    messages: Mapped[list["AIMessage"]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                        order_by="AIMessage.created_at")


class AIMessage(Audit, Base):
    __tablename__ = "ai_messages"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    conversation_id: Mapped[str] = mapped_column(ForeignKey("ai_conversations.id", ondelete="CASCADE"), index=True)
    role: Mapped[str] = mapped_column(String(10))  # user / assistant
    content: Mapped[str] = mapped_column(Text)
