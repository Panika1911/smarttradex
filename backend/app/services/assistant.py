"""SmartTradeX AI assistant (report Section 6.6): intent detection -> retrieval of the user's own data ->
grounded answer. LocalAIProvider (rule-based, offline) by default; an optional OpenAI-compatible LLM
is used when LLM_API_KEY is set, always grounded on the retrieved data. A safety filter removes
directive advice and every answer ends with a disclaimer."""
import json
import logging
import re

import httpx

from ..core.config import get_settings
from ..data import universe
from . import analysis, market

log = logging.getLogger("smarttradex.assistant")
DISCLAIMER = "AI-generated analysis. Not financial advice."

GLOSSARY = {
    "rsi": "RSI (Relative Strength Index) measures momentum on a 0–100 scale using average gains vs. average losses over 14 days. Above 70 is usually called overbought, below 30 oversold, and 50–70 indicates healthy positive momentum.",
    "macd": "MACD is the difference between the 12-day and 26-day EMAs. Its 9-day EMA is the signal line. When MACD crosses above the signal line (positive histogram) momentum is turning up; below it, momentum is turning down.",
    "ema": "EMA (Exponential Moving Average) is an average of recent prices that gives more weight to the latest days. Price above EMA 20 and EMA 50 is a common sign of an uptrend.",
    "sma": "SMA (Simple Moving Average) is the plain average of the last N closing prices, e.g. the 20-day or 50-day SMA.",
    "bollinger": "Bollinger Bands are a 20-day SMA with bands two standard deviations above and below. Prices near the upper band are relatively high versus recent history; bands widen when volatility rises.",
    "atr": "ATR (Average True Range) measures average daily price movement. SmartTradeX uses it to suggest stop-loss distances (e.g. entry − 2 × ATR).",
    "vwap": "VWAP (Volume-Weighted Average Price) is the average price weighted by volume — a reference for whether trading is happening above or below the 'fair' average.",
    "drawdown": "Maximum drawdown is the largest fall from a peak to a later low. It shows how much a portfolio could have lost from its high point.",
    "var": "Value-at-Risk (95%, 1-day) is the loss that was exceeded on only 5% of days historically.",
    "sharpe": "The Sharpe ratio is return divided by volatility (annualised). Higher means more return per unit of risk.",
    "diversification": "Diversification means spreading money across many stocks and sectors so that one bad stock or sector does not dominate the result.",
    "p/e": "The P/E ratio is share price divided by earnings per share — how many rupees investors pay for one rupee of yearly profit.",
    "paper trading": "Paper trading means practising buying and selling with virtual money. In SmartTradeX every account starts with ₹10,00,000 of virtual capital; no real money is ever used.",
}
DIRECTIVE = re.compile(r"\b(buy (it|this) now|sell (it|this) now|you should (buy|sell)|guaranteed (profit|returns?|gains?)|will definitely (rise|fall|go up|go down))\b", re.I)


def find_symbol(text: str) -> str | None:
    t = text.upper()
    for sym in sorted(universe.ALL, key=len, reverse=True):
        if re.search(rf"\b{re.escape(sym)}\b", t):
            return sym
    for m in universe.ALL.values():
        first = m["name"].upper().split()[0]
        if first in {"POWER", "STATE", "OIL", "SUN", "TATA", "S&P", "NIFTY"}:
            continue
        if len(first) > 3 and re.search(rf"\b{re.escape(first)}\b", t):
            return m["symbol"]
    return None


def intent(text: str) -> str:
    t = text.lower()
    if re.search(r"\b(should i|shall i|is it good to|tell me to) (buy|sell|invest)", t):
        return "advice"
    if any(w in t for w in ["portfolio", "my risk", "my holdings", "risk score"]):
        return "portfolio"
    if "watchlist" in t or "momentum" in t and "my" in t:
        return "watchlist"
    if any(w in t for w in ["news", "sentiment"]):
        return "sentiment"
    if any(w in t for w in ["anomal", "unusual", "fraud", "volume spike"]):
        return "anomaly"
    for k in GLOSSARY:
        if re.search(rf"\b(what|explain|meaning|define)\b.*\b{re.escape(k)}\b|\b{re.escape(k)}\b.*\bmean", t) or t.strip() in (k, k + "?"):
            return "glossary:" + k
    if find_symbol(text):
        return "stock"
    return "help"


def retrieve(user, db, text: str) -> tuple[str, dict]:
    from ..services import trading
    from ..risk import engine as risk
    it = intent(text)
    sym = find_symbol(text)
    ctx: dict = {"intent": it}
    if it in ("stock", "advice", "sentiment", "anomaly") and sym:
        ctx["analysis"] = analysis.stock_analysis(sym)
    if it == "portfolio":
        pv = trading.portfolio_view(db, user)
        ctx["portfolio"] = pv
        ctx["risk"] = portfolio_risk(pv)
    if it == "watchlist":
        from ..models import Watchlist
        syms = sorted({i.symbol for w in db.query(Watchlist).filter_by(user_id=user.id).all() for i in w.items})
        ctx["watchlist"] = [{"symbol": s, **market.metrics(s), "change_pct": market.quote(s)["change_pct"]} for s in syms]
    return it, ctx


def portfolio_risk(pv: dict) -> dict | None:
    import pandas as pd
    from ..risk import engine as risk
    if not pv["holdings"]:
        return None
    w = pd.Series({h["symbol"]: h["value"] for h in pv["holdings"]})
    rets = pd.concat({s: market.history(s, 300)[0]["close"].pct_change() for s in w.index}, axis=1).dropna().tail(250)
    out = risk.smart_risk_score(rets, w)
    out["diversification"] = risk.diversification_score(w, {s: (universe.info(s) or {}).get("sector", "Other") for s in w.index})
    return out


def local_answer(it: str, ctx: dict, text: str) -> str:
    a = ctx.get("analysis")
    if it.startswith("glossary:"):
        return GLOSSARY[it.split(":", 1)[1]]
    if it == "advice":
        if a:
            return (f"I can't tell you to buy or sell. Here is what the data shows for {a['name']}: the model's view is "
                    f"{a['trend'].lower()} with {a['confidence']:.0f}% confidence, technical view is {a['technical']['view'].lower()}, "
                    f"news sentiment is {a['sentiment']['overall'].lower()} and risk is {a['risk']['band'].lower()}. "
                    "Use the paper-trading page to test your own decision with virtual money.")
        return "I can't give buy or sell instructions, but I can explain the trend, sentiment and risk of any stock — try “Analyse INFY”."
    if it in ("stock", "sentiment", "anomaly") and a:
        if it == "sentiment":
            s = a["sentiment"]
            return (f"News sentiment for {a['name']} is {s['overall'].lower()}: {s['positive']}% positive, {s['neutral']}% neutral and "
                    f"{s['negative']}% negative across {s['count']} headlines.")
        if it == "anomaly":
            return (f"The anomaly detector currently rates {a['name']} as {a['anomaly']['status']}. Flags mean statistically unusual "
                    "price/volume behaviour, not wrongdoing.")
        bullets = "\n".join(f"• {r}" for r in a["reasons"])
        return (f"The current model classifies {a['name']} ({a['symbol']}) as **{a['trend']}** with {a['confidence']:.0f}% confidence because:\n"
                f"{bullets}\nRisk: {a['risk']['band'].title()} ({a['risk']['score']}/100). This does not guarantee future performance.")
    if it == "portfolio":
        pv, rk = ctx["portfolio"], ctx.get("risk")
        if not rk:
            return "Your paper portfolio has no holdings yet, so there is no risk score. Place a paper trade first."
        top = max(pv["holdings"], key=lambda h: h["weight"])
        return (f"Your Smart Risk Score is **{rk['score']}/100 ({rk['band'].title()})**. {rk['explanation']} "
                f"Your largest position is {top['symbol']} at {top['weight']}% of holdings, and the diversification score is "
                f"{rk['diversification']}/100. Unrealised P&L is ₹{pv['unrealised_pnl']:,.0f} ({pv['return_pct']:+.2f}%).")
    if it == "watchlist":
        rows = ctx.get("watchlist") or []
        if not rows:
            return "Your watchlists are empty. Add stocks on the Watchlist page and ask again."
        strong = [r for r in rows if r["trend"] == "BULLISH" and (r["rsi14"] or 0) > 50]
        if not strong:
            return "None of your watchlist stocks currently shows strong positive momentum (bullish trend with RSI above 50)."
        return "Stocks in your watchlists with strong momentum: " + ", ".join(
            f"{r['symbol']} (RSI {r['rsi14']:.0f}, 1-month {r['change_1m']:+.1f}%)" for r in strong) + "."
    return ("I can explain stocks, indicators and your portfolio using SmartTradeX data. Try: “Why is INFY bullish?”, "
            "“What is the risk of my portfolio?”, “Which watchlist stocks have strong momentum?”, or “Explain RSI”.")


def llm_answer(text: str, ctx: dict, history: list[dict]) -> str | None:
    s = get_settings()
    if not s.LLM_API_KEY:
        return None
    system = ("You are SmartTradeX AI, an educational assistant inside a paper-trading app. Answer ONLY from the JSON "
              "context provided. Never tell the user to buy or sell and never promise returns. Keep answers short.")
    msgs = [{"role": "system", "content": system}] + history[-6:] + [
        {"role": "user", "content": f"Context: {json.dumps(ctx, default=str)[:6000]}\n\nQuestion: {text}"}]
    try:
        r = httpx.post(f"{s.LLM_BASE_URL}/chat/completions", headers={"Authorization": f"Bearer {s.LLM_API_KEY}"},
                       json={"model": s.LLM_MODEL, "messages": msgs, "temperature": 0.2}, timeout=30)
        r.raise_for_status()
        return r.json()["choices"][0]["message"]["content"]
    except Exception as exc:
        log.warning("LLM provider failed, using local provider: %s", exc)
        return None


def safe(text: str) -> str:
    text = DIRECTIVE.sub("[removed: directive advice]", text)
    return text.rstrip() + f"\n\n_{DISCLAIMER}_"


def answer(user, db, text: str, history: list[dict]) -> str:
    it, ctx = retrieve(user, db, text)
    out = llm_answer(text, ctx, history) if it != "help" else None
    return safe(out or local_answer(it, ctx, text))
