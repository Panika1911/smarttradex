"""Market-data service: quotes, history, search, movers and screener metrics (with a small in-memory cache)."""
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pandas as pd
from fastapi import HTTPException

from ..data import universe
from ..providers.base import ProviderUnavailable
from ..providers.providers import get_chain
from . import discovery, technical

_cache: dict[tuple, tuple[float, object]] = {}
_refreshing: set = set()
_lock = threading.Lock()
_bg = ThreadPoolExecutor(max_workers=4, thread_name_prefix="refresh")


def _refresh(key, fn):
    try:
        _cache[key] = (time.time(), fn())
    except Exception:
        pass  # keep the old value; the next request will try again
    finally:
        with _lock:
            _refreshing.discard(key)


def _cached(key, ttl, fn):
    """Stale-while-revalidate: a fresh value is returned as is; an old value is returned
    IMMEDIATELY and refreshed in the background, so users never wait for Yahoo twice."""
    hit = _cache.get(key)
    if hit:
        if time.time() - hit[0] >= ttl:
            with _lock:
                start = key not in _refreshing
                _refreshing.add(key)
            if start:
                _bg.submit(_refresh, key, fn)
        return hit[1]
    val = fn()
    _cache[key] = (time.time(), val)
    return val


def clear_cache():
    _cache.clear()


def check_symbol(symbol: str) -> dict:
    meta = universe.info(symbol) or discovery.resolve(symbol)
    if not meta:
        hint = "" if discovery.live_enabled() else " Only the built-in stocks are available in DEMO mode."
        raise HTTPException(404, f"Stock '{symbol.upper()}' was not found. Try searching by company name, e.g. 'Tata Motors'.{hint}")
    discovery.remember(meta)
    return meta


def history(symbol: str, days: int = 400) -> tuple[pd.DataFrame, str]:
    check_symbol(symbol)
    try:
        return _cached(("h", symbol, days), 300, lambda: get_chain().get_history(symbol, days))
    except ProviderUnavailable:
        raise HTTPException(503, "No market-data provider available")


def quote(symbol: str) -> dict:
    meta = check_symbol(symbol)
    try:
        q = _cached(("q", symbol), 30, lambda: get_chain().get_quote(symbol))
    except ProviderUnavailable:
        raise HTTPException(503, "No market-data provider available")
    return {"symbol": meta["symbol"], "name": meta["name"], "exchange": meta["exchange"], "sector": meta["sector"],
            "price": round(q.price, 2), "change": q.change, "change_pct": q.change_pct, "open": round(q.open, 2),
            "high": round(q.high, 2), "low": round(q.low, 2), "prev_close": round(q.prev_close, 2), "volume": q.volume,
            "data_mode": q.data_mode}


_pool = ThreadPoolExecutor(max_workers=8, thread_name_prefix="quotes")


def quotes(symbols: list[str]) -> list[dict]:
    return list(_pool.map(quote, symbols))


def prediction(symbol: str) -> dict:
    """AI trend prediction for one stock, cached for 5 minutes (the model only changes daily)."""
    from ..ml import trend_model
    return _cached(("p", symbol), 300, lambda: trend_model.predict(history(symbol, 400)[0]))


def warm(symbols: list[str]) -> None:
    """Fill every cache for these symbols so pages load from memory."""
    for s in symbols:
        try:
            quote(s); metrics(s); prediction(s)
        except Exception:
            pass


def detail(symbol: str) -> dict:
    q = quote(symbol)
    df, _ = history(symbol, 300)
    yr = df.tail(252)
    fund = _cached(("f", symbol), 3600, lambda: get_chain().fundamentals(symbol))
    return {**q, "week52_high": round(float(yr["high"].max()), 2), "week52_low": round(float(yr["low"].min()), 2),
            "avg_volume_20": int(df["volume"].tail(20).mean()),
            "market_cap": fund.get("market_cap"), "pe": fund.get("pe"), "eps": fund.get("eps"),
            "dividend_yield": fund.get("dividend_yield"), "roe": fund.get("roe")}


def search(q: str) -> list[dict]:
    q = q.strip().upper()
    if not q:
        return []
    hits = [m for m in universe.ALL.values() if q in m["symbol"] or q in m["name"].upper()]
    hits.sort(key=lambda m: (m["symbol"] != q, not m["symbol"].startswith(q), m["symbol"]))
    hits = hits[:8]
    out = [{**r, "is_index": m["exchange"] == "INDEX"} for m, r in zip(hits, quotes([m["symbol"] for m in hits]))]
    # any other NSE / BSE / US stock, found live through Yahoo search (price is loaded on the stock page)
    known = {m["symbol"] for m in hits}
    for m in discovery.search(q):
        if m["symbol"] not in known and len(out) < 12:
            known.add(m["symbol"])
            out.append({"symbol": m["symbol"], "name": m["name"], "exchange": m["exchange"], "sector": m["sector"],
                        "price": None, "change": None, "change_pct": None, "data_mode": "LIVE", "is_index": False})
    return out


def metrics(symbol: str) -> dict:
    """Per-stock metrics for watchlists and the screener."""
    def compute():
        df, mode = history(symbol, 300)
        snap = technical.snapshot(df)
        c = df["close"]
        yr = df.tail(252)
        return {"rsi14": snap["rsi14"], "trend": snap["trend"],
                "volatility": round(float(c.pct_change().tail(60).std() * np.sqrt(252) * 100), 1),
                "change_1m": round(float(c.iloc[-1] / c.iloc[-22] - 1) * 100, 2) if len(c) > 22 else None,
                "week52_high": round(float(yr["high"].max()), 2), "week52_low": round(float(yr["low"].min()), 2),
                "pct_from_52w_high": round(float(c.iloc[-1] / yr["high"].max() - 1) * 100, 1),
                "avg_volume": int(df["volume"].tail(20).mean())}
    return _cached(("m", symbol), 300, compute)


def movers() -> dict:
    qs = quotes(universe.STOCK_SYMBOLS)
    by = sorted(qs, key=lambda x: x["change_pct"])
    return {"gainers": by[::-1][:5], "losers": by[:5], "most_active": sorted(qs, key=lambda x: -x["volume"])[:5]}


def screener(f: dict) -> list[dict]:
    out = []
    for sym in universe.STOCK_SYMBOLS:
        meta = universe.ALL[sym]
        m = metrics(sym)
        q = quote(sym)
        row = {**q, **m}

        def between(val, lo, hi):
            return val is not None and (lo is None or val >= lo) and (hi is None or val <= hi)

        if f.get("sector") and meta["sector"] != f["sector"]:
            continue
        if not between(row["rsi14"], f.get("rsi_min"), f.get("rsi_max")):
            continue
        if not between(row["volatility"], f.get("vol_min"), f.get("vol_max")):
            continue
        if not between(row["change_1m"], f.get("change_min"), f.get("change_max")):
            continue
        if not between(row["price"], f.get("price_min"), f.get("price_max")):
            continue
        if f.get("trend") and row["trend"] != f["trend"]:
            continue
        if f.get("near_52w_high") and row["pct_from_52w_high"] < -5:
            continue
        out.append(row)
    return out
