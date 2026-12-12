"""Pydantic request/response schemas (input validation for every endpoint)."""
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class RegisterIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=72)
    full_name: str = Field(default="", max_length=120)


class LoginIn(BaseModel):
    email: EmailStr
    password: str


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: dict


class OrderIn(BaseModel):
    symbol: str = Field(min_length=1, max_length=20)

    @field_validator("symbol")
    @classmethod
    def _upper(cls, v: str) -> str:
        return v.strip().upper()
    side: str
    order_type: str = "MARKET"
    quantity: int
    limit_price: float | None = None
    stop_loss: float | None = None
    target: float | None = None

    @field_validator("side", "order_type")
    @classmethod
    def upper(cls, v: str) -> str:
        return v.upper().strip()


class OrderOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    symbol: str
    side: str
    order_type: str
    quantity: int
    price: float
    limit_price: float | None
    stop_loss: float | None
    target: float | None
    status: str
    realised_pnl: float | None
    data_mode: str
    note: str
    created_at: datetime


class WatchlistIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)

    @field_validator("name")
    @classmethod
    def strip(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Name cannot be empty")
        return v


class WatchItemIn(BaseModel):
    symbol: str


class AlertIn(BaseModel):
    symbol: str
    kind: str
    value: float = 0


class StopLossIn(BaseModel):
    symbol: str
    entry: float = Field(gt=0)
    capital: float = Field(gt=0)
    risk_pct: float = Field(gt=0, le=100)
    tolerance: str = "moderate"
    reward_multiple: float = Field(default=1.6, gt=0, le=10)


class ChatIn(BaseModel):
    message: str = Field(min_length=1, max_length=1000)
    conversation_id: str | None = None


class ScreenerIn(BaseModel):
    sector: str | None = None
    trend: str | None = None
    rsi_min: float | None = None
    rsi_max: float | None = None
    vol_min: float | None = None
    vol_max: float | None = None
    change_min: float | None = None
    change_max: float | None = None
    price_min: float | None = None
    price_max: float | None = None
    near_52w_high: bool = False
