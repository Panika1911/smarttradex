"""Live stock discovery: find any NSE / BSE / US-listed stock through Yahoo Finance search.

The 26 built-in stocks always work (also offline). Other stocks are looked up on demand when the data
mode is API, then remembered in the `stocks` table so holdings and watchlists keep working.
"""
import logging
import re
import threading
import time

from ..core.config import get_settings
from ..data import universe

log = logging.getLogger("smarttradex.discovery")

# Yahoo exchange codes -> our exchange labels
_US = {"NMS": "NASDAQ", "NGM": "NASDAQ", "NCM": "NASDAQ", "NAS": "NASDAQ", "NYQ": "NYSE", "NYS": "NYSE",
       "ASE": "NYSE", "PCX": "NYSE", "BTS": "NYSE"}
_VALID = re.compile(r"^[A-Z0-9&\-\.]{1,20}$")
_search_cache: dict[str, tuple[float, list[dict]]] = {}
_down_until = 0.0
_locks: dict[str, threading.Lock] = {}
_locks_guard = threading.Lock()


def live_enabled() -> bool:
    return get_settings().DATA_MODE.upper() != "DEMO" and time.time() >= _down_until


def _mark_down(exc: Exception) -> None:
    global _down_until
    _down_until = time.time() + 60
    log.info("yahoo search unavailable: %s", exc)


def _to_meta(q: dict) -> dict | None:
    """Convert one Yahoo search quote into our stock metadata (None if not a supported listing)."""
    if q.get("quoteType") not in ("EQUITY", "ETF"):
        return None
    ysym = (q.get("symbol") or "").upper()
    name = q.get("longname") or q.get("shortname") or ysym
    sector = q.get("sectorDisp") or q.get("sector") or q.get("industryDisp") or "Other"
    if ysym.endswith(".NS"):
        sym, exch = ysym[:-3], "NSE"
    elif ysym.endswith(".BO"):
        sym, exch = ysym[:-3], "BSE"
    elif "." not in ysym and q.get("exchange") in _US:
        sym, exch = ysym, _US[q["exchange"]]
    else:
        return None  # other countries are not supported
    if not _VALID.match(sym):
        return None
    return universe.make_meta(sym, name, exch, sector)


def _yahoo_search(query: str, limit: int = 10) -> list[dict]:
    import yfinance as yf
    try:
        res = yf.Search(query, max_results=limit, news_count=0, timeout=6)
    except TypeError:  # older yfinance without some keyword arguments
        res = yf.Search(query, max_results=limit)
    return list(getattr(res, "quotes", None) or [])


def search(query: str, limit: int = 10) -> list[dict]:
    """Stock metadata matching `query` from Yahoo (empty list in DEMO mode or when offline)."""
    query = query.strip()
    if len(query) < 2 or not live_enabled():
        return []
    key = query.upper()
    hit = _search_cache.get(key)
    if hit and time.time() - hit[0] < 600:
        return hit[1]
    try:
        quotes = _yahoo_search(query, limit)
    except Exception as exc:
        _mark_down(exc)
        return []
    out, seen = [], set()
    for q in quotes:
        meta = _to_meta(q)
        if not meta or meta["symbol"] in seen:
            continue
        if meta["exchange"] == "BSE" and any((x.get("symbol") or "").upper() == meta["symbol"] + ".NS" for x in quotes):
            continue  # prefer the NSE listing of the same company
        seen.add(meta["symbol"])
        known = universe.info(meta["symbol"]) if meta["symbol"] in universe.ALL else None
        out.append(known or universe.register(meta))
    _search_cache[key] = (time.time(), out)
    return out


def _has_data(ticker: str) -> float | None:
    import yfinance as yf
    df = yf.download(ticker, period="5d", interval="1d", progress=False, auto_adjust=False,
                     multi_level_index=False, timeout=6)
    if df is None or df.empty:
        return None
    return float(df["Close"].dropna().iloc[-1])


def resolve(symbol: str) -> dict | None:
    """Find a stock typed as a ticker (e.g. TATASTEEL, M&M, NVDA) that is not in the built-in list."""
    symbol = (symbol or "").upper().strip()
    if not _VALID.match(symbol) or not live_enabled():
        return None
    with _locks_guard:
        lock = _locks.setdefault(symbol, threading.Lock())
    with lock:  # the stock page asks for several things at once; look the symbol up only once
        known = universe.info(symbol)
        return known or _resolve(symbol)


def _resolve(symbol: str) -> dict | None:
    for m in search(symbol, 10):  # exact ticker match from search keeps the proper company name
        if m["symbol"] == symbol:
            return m
    for ticker, exch in ((symbol + ".NS", "NSE"), (symbol + ".BO", "BSE"), (symbol, "NASDAQ")):
        try:
            price = _has_data(ticker)
        except Exception as exc:
            _mark_down(exc)
            return None
        if price:
            return universe.register(universe.make_meta(symbol, symbol, exch, "Other", price))
    return None


def remember(meta: dict) -> None:
    """Store a discovered stock in the database so it survives restarts (best effort)."""
    if not meta.get("dynamic") or meta.get("saved"):
        return
    try:
        from ..core.database import SessionLocal
        from ..models import Stock
        db = SessionLocal()
        try:
            if not db.query(Stock).filter_by(symbol=meta["symbol"]).first():
                db.add(Stock(symbol=meta["symbol"], name=meta["name"][:160], exchange=meta["exchange"],
                             sector=(meta["sector"] or "")[:60], is_index=False))
                db.commit()
            meta["saved"] = True
        finally:
            db.close()
    except Exception as exc:
        log.info("could not save %s: %s", meta.get("symbol"), exc)
