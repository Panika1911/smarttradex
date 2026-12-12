"""Alerts: price, % change, RSI and AI-trend alerts, evaluated when the user opens the app."""
from sqlalchemy.orm import Session

from ..ml import trend_model
from ..models import Alert
from . import market

KINDS = {"PRICE_ABOVE", "PRICE_BELOW", "PCT_CHANGE", "RSI_ABOVE", "RSI_BELOW", "TREND_BULLISH", "TREND_BEARISH"}


def evaluate(db: Session, user_id: str) -> list[Alert]:
    alerts = db.query(Alert).filter_by(user_id=user_id).order_by(Alert.created_at.desc()).all()
    for a in alerts:
        if a.triggered:
            continue
        q = market.quote(a.symbol)
        msg = None
        if a.kind == "PRICE_ABOVE" and q["price"] >= a.value:
            msg = f"{a.symbol} crossed ₹{a.value:,.2f} (now ₹{q['price']:,.2f})"
        elif a.kind == "PRICE_BELOW" and q["price"] <= a.value:
            msg = f"{a.symbol} fell below ₹{a.value:,.2f} (now ₹{q['price']:,.2f})"
        elif a.kind == "PCT_CHANGE" and abs(q["change_pct"]) >= a.value:
            msg = f"{a.symbol} moved {q['change_pct']:+.2f}% today"
        elif a.kind in ("RSI_ABOVE", "RSI_BELOW"):
            rsi = market.metrics(a.symbol)["rsi14"]
            if (a.kind == "RSI_ABOVE" and rsi >= a.value) or (a.kind == "RSI_BELOW" and rsi <= a.value):
                msg = f"{a.symbol} RSI is {rsi:.1f}"
        elif a.kind.startswith("TREND_"):
            pred = trend_model.predict(market.history(a.symbol, 400)[0])
            if pred["trend"] == a.kind.split("_")[1]:
                msg = f"AI trend for {a.symbol} is now {pred['trend']} ({pred['confidence']:.0f}%)"
        if msg:
            a.triggered, a.message = True, msg
    db.commit()
    return alerts
