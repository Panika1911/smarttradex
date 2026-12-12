"""News & Sentiment engine: VADER with a small finance lexicon (report Section 6.4).

News comes from the bundled demo headline set (data/news_demo.json, clearly labelled DEMO) or,
when online, from Yahoo Finance news for the symbol. No website scraping.
"""
import json
import logging
import time
from datetime import datetime, timedelta, timezone

from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer

from ..core.config import get_settings
from ..data import universe

log = logging.getLogger("smarttradex.sentiment")

_an = SentimentIntensityAnalyzer()
_an.lexicon.update({
    "beat": 2.0, "beats": 2.0, "outperform": 2.0, "upgrade": 1.8, "upgraded": 1.8, "record": 1.2,
    "surge": 1.8, "surges": 1.8, "rally": 1.6, "rallies": 1.6, "bullish": 1.8, "expands": 1.2, "wins": 1.5,
    "bags": 1.4, "growth": 1.2, "profit": 1.2, "dividend": 0.8,
    "downgrade": -2.0, "downgraded": -2.0, "miss": -1.8, "misses": -1.8, "default": -2.5, "probe": -1.5,
    "slump": -1.8, "slumps": -1.8, "plunge": -2.2, "plunges": -2.2, "bearish": -1.8, "weak": -1.4,
    "penalty": -1.8, "fraud": -2.5, "layoffs": -1.6, "decline": -1.4, "declines": -1.4, "cut": -1.0,
})


def classify(text: str) -> dict:
    c = _an.polarity_scores(text)["compound"]
    label = "POSITIVE" if c >= 0.05 else ("NEGATIVE" if c <= -0.05 else "NEUTRAL")
    return {"label": label, "score": round(c, 3), "confidence": round(min(1.0, abs(c) + (0.5 if label == "NEUTRAL" else 0)), 2)}


_demo_cache: list | None = None


def demo_news() -> list[dict]:
    global _demo_cache
    if _demo_cache is None:
        path = get_settings().DATA_DIR / "news_demo.json"
        items = json.loads(path.read_text()) if path.exists() else []
        base = datetime.now(timezone.utc)
        for i, it in enumerate(items):
            it["published_at"] = (base - timedelta(hours=3 * i + 1)).isoformat()
            it["data_mode"] = "DEMO"
        _demo_cache = items
    return _demo_cache


_live_cache: dict[str, tuple[float, list]] = {}


def live_news(symbol: str) -> list[dict]:
    if get_settings().DATA_MODE.upper() == "DEMO":
        return []
    hit = _live_cache.get(symbol)
    if hit and time.time() - hit[0] < 900:
        return hit[1]
    out = []
    try:
        import yfinance as yf
        meta = universe.info(symbol)
        for n in (yf.Ticker(meta["yahoo"]).news or [])[:8]:
            c = n.get("content", n)
            title = c.get("title")
            if not title:
                continue
            prov = c.get("provider", {})
            out.append({"title": title, "source": prov.get("displayName", "Yahoo Finance") if isinstance(prov, dict) else str(prov),
                        "symbol": symbol, "sector": meta["sector"], "published_at": c.get("pubDate", ""),
                        "data_mode": "LIVE"})
    except Exception as exc:
        log.info("live news unavailable for %s: %s", symbol, exc)
    _live_cache[symbol] = (time.time(), out)
    return out


def get_news(symbol: str | None = None, sector: str | None = None, sentiment: str | None = None) -> list[dict]:
    items = live_news(symbol) if symbol else []
    items = items + [n for n in demo_news() if (not symbol or n["symbol"] == symbol)]
    if sector:
        items = [n for n in items if n.get("sector") == sector]
    out = []
    for n in items:
        s = classify(n["title"])
        row = {**n, "sentiment": s["label"], "score": s["score"], "confidence": s["confidence"]}
        if not sentiment or row["sentiment"] == sentiment.upper():
            out.append(row)
    return out


def summary(symbol: str | None = None) -> dict:
    items = get_news(symbol)
    n = len(items) or 1
    pos = sum(i["sentiment"] == "POSITIVE" for i in items)
    neg = sum(i["sentiment"] == "NEGATIVE" for i in items)
    neu = len(items) - pos - neg
    avg = sum(i["score"] for i in items) / n if items else 0
    overall = "Positive" if avg > 0.1 else ("Negative" if avg < -0.1 else ("Moderately positive" if avg > 0.03 else
                                                                            ("Moderately negative" if avg < -0.03 else "Neutral")))
    return {"positive": round(pos / n * 100), "neutral": round(neu / n * 100), "negative": round(neg / n * 100),
            "average_score": round(avg, 3), "overall": overall, "count": len(items)}
