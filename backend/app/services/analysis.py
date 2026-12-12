"""AI Explanation Layer: combines technical, ML prediction, sentiment, risk and anomaly signals into one
explained view used by the stock page, dashboard and assistant (report Section 6.6 / integration)."""
from ..fraud import detector
from ..ml import trend_model
from ..risk import engine as risk
from ..sentiment import vader_engine
from . import market, technical

DISCLAIMER = "AI-generated analysis. Not financial advice."


def reasons(snap: dict, pred: dict, sent: dict, vol_ratio: float) -> list[str]:
    r = []
    p = snap["price"]
    if snap["ema20"] and snap["ema50"]:
        if p > snap["ema20"] and p > snap["ema50"]:
            r.append(f"Price (₹{p:,.2f}) remains above EMA 20 (₹{snap['ema20']:,.2f}) and EMA 50 (₹{snap['ema50']:,.2f})")
        elif p < snap["ema20"] and p < snap["ema50"]:
            r.append(f"Price (₹{p:,.2f}) is below EMA 20 and EMA 50, showing a weak trend")
        else:
            r.append("Price is between EMA 20 and EMA 50, so the short-term trend is mixed")
    rsi = snap["rsi14"]
    if rsi is not None:
        if rsi >= 70:
            r.append(f"RSI is {rsi:.1f} — momentum is strong but the stock looks overbought")
        elif rsi >= 55:
            r.append(f"RSI at {rsi:.1f} indicates positive momentum without being overbought")
        elif rsi <= 30:
            r.append(f"RSI is {rsi:.1f} — the stock looks oversold")
        elif rsi <= 45:
            r.append(f"RSI at {rsi:.1f} indicates weak momentum")
        else:
            r.append(f"RSI at {rsi:.1f} is neutral")
    r.append(f"MACD is {snap['macd_state']} (histogram {snap['macd_hist']:+.3f})")
    if vol_ratio >= 1.3:
        r.append(f"Recent volume is {vol_ratio:.1f}× its 20-day average")
    if sent["count"]:
        r.append(f"News sentiment is {sent['overall'].lower()} ({sent['positive']}% positive, {sent['negative']}% negative)")
    r.append(f"The model assigns {pred['confidence']:.0f}% probability to a {pred['trend'].lower()} 5-day outlook")
    return r


def stock_analysis(symbol: str) -> dict:
    meta = market.check_symbol(symbol)
    df, mode = market.history(symbol, 400)
    snap = technical.snapshot(df)
    pred = trend_model.predict(df)
    sent = vader_engine.summary(symbol)
    rk = risk.stock_risk(df["close"].tail(250))
    anom = detector.summary(df)
    avg_vol = float(df["volume"].tail(20).mean())
    vol_ratio = float(df["volume"].iloc[-1] / avg_vol) if avg_vol > 0 else 1.0
    tech_view = {"BULLISH": "Positive", "BEARISH": "Negative"}.get(snap["trend"], "Neutral")
    return {"symbol": meta["symbol"], "name": meta["name"], "data_mode": mode, "trend": pred["trend"],
            "confidence": pred["confidence"], "probabilities": pred["probabilities"], "model_version": pred["model_version"],
            "technical": {**snap, "view": tech_view}, "sentiment": sent,
            "risk": {"score": rk["score"], "band": rk["band"], "explanation": rk["explanation"]},
            "anomaly": {"status": anom["status"]}, "features": pred["features"],
            "reasons": reasons(snap, pred, sent, vol_ratio), "disclaimer": DISCLAIMER}


def market_summary() -> dict:
    from ..data import universe
    trends = {"BULLISH": 0, "BEARISH": 0, "NEUTRAL": 0}
    for s in universe.STOCK_SYMBOLS:
        trends[market.metrics(s)["trend"]] += 1
    n = sum(trends.values())
    breadth = (trends["BULLISH"] - trends["BEARISH"]) / n
    mood = ("Bullish" if breadth > 0.35 else "Moderately Bullish" if breadth > 0.1 else
            "Bearish" if breadth < -0.35 else "Moderately Bearish" if breadth < -0.1 else "Neutral")
    nifty, _ = market.history("NIFTY50", 300)
    rk = risk.stock_risk(nifty["close"].tail(120))
    sent = vader_engine.summary()
    best_sector = _best_sector()
    text = (f"{trends['BULLISH']} of {n} tracked stocks show a bullish technical trend and {trends['BEARISH']} a bearish one. "
            f"Momentum is strongest in {best_sector}. Overall news sentiment is {sent['overall'].lower()}.")
    return {"sentiment": mood, "summary": text, "risk_level": rk["band"].title(), "breadth": trends, "disclaimer": DISCLAIMER}


def _best_sector() -> str:
    from collections import defaultdict
    from ..data import universe
    agg = defaultdict(list)
    for s in universe.STOCKS:
        ch = market.metrics(s["symbol"])["change_1m"]
        if ch is not None and s["sector"] != "Global Tech":
            agg[s["sector"]].append(ch)
    return max(agg, key=lambda k: sum(agg[k]) / len(agg[k])) if agg else "large caps"
