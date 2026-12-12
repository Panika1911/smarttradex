"""Concrete providers: Yahoo Finance (free API) -> Mock -> Historical/Demo dataset, and the fallback chain."""
import logging
import time
import zlib
from datetime import date

import numpy as np
import pandas as pd

from ..core.config import get_settings
from ..data import universe
from .base import MarketDataProvider, ProviderUnavailable, Quote

log = logging.getLogger("smarttradex.providers")


class HistoricalProvider(MarketDataProvider):
    """Reads the bundled CSV dataset (data/historical/*.csv). Always available offline."""
    mode = "DEMO"
    _cache: dict[str, pd.DataFrame] = {}

    def _load(self, symbol: str) -> pd.DataFrame:
        if symbol not in self._cache:
            path = get_settings().DATA_DIR / "historical" / f"{symbol}.csv"
            if not path.exists() and symbol in universe.ALL:  # only built-in stocks have demo data
                from ..data.demo_data import write_dataset
                write_dataset()
            if not path.exists():
                raise ProviderUnavailable(f"{symbol} not in demo dataset")
            df = pd.read_csv(path, parse_dates=["date"], index_col="date")
            # shift dates so the demo series always ends on the latest business day
            end = pd.bdate_range(end=date.today(), periods=1)[0]
            df.index = pd.bdate_range(end=end, periods=len(df))
            self._cache[symbol] = df
        return self._cache[symbol]

    def get_history(self, symbol: str, days: int = 400) -> pd.DataFrame:
        return self._load(symbol).tail(days).copy()

    def get_quote(self, symbol: str) -> Quote:
        q = super().get_quote(symbol)
        # small time-based movement so demo prices tick during the day (clearly labelled DEMO)
        t = time.time() / 60.0
        jitter = 0.004 * np.sin(t / 7 + zlib.crc32(symbol.encode()) % 97) + 0.002 * np.sin(t / 2.3 + zlib.crc32(symbol.encode()) % 13)
        q.price = round(q.price * (1 + jitter), 2)
        q.high, q.low = max(q.high, q.price), min(q.low, q.price)
        return q


class MockProvider(MarketDataProvider):
    """Deterministic synthetic prices (used in tests and when the dataset is missing a symbol)."""
    mode = "SIMULATED"

    def get_history(self, symbol: str, days: int = 400) -> pd.DataFrame:
        meta = universe.info(symbol)
        if not meta:
            raise ProviderUnavailable(f"unknown symbol {symbol}")
        rng = np.random.default_rng(zlib.crc32(symbol.encode()))
        idx = pd.bdate_range(end=date.today(), periods=days)
        close = meta["base"] * np.exp(np.cumsum(rng.normal(0.0003, meta["vol"], days)))
        close = close / close[-1] * meta["base"]
        df = pd.DataFrame({"open": close * (1 + rng.normal(0, 0.003, days)), "close": close}, index=idx)
        df["high"] = df[["open", "close"]].max(axis=1) * 1.005
        df["low"] = df[["open", "close"]].min(axis=1) * 0.995
        df["volume"] = rng.integers(500_000, 2_000_000, days)
        return df.round(2)


class YahooProvider(MarketDataProvider):
    """Free Yahoo Finance data through the open-source yfinance package (no API key)."""
    mode = "LIVE"
    _hist: dict[tuple[str, int], tuple[float, pd.DataFrame]] = {}
    _down_until = 0.0  # back off for a while after a network failure

    def _ticker(self, symbol: str) -> str:
        meta = universe.info(symbol)
        if not meta:
            raise ProviderUnavailable(f"unknown symbol {symbol}")
        return meta["yahoo"]

    def get_history(self, symbol: str, days: int = 400) -> pd.DataFrame:
        if time.time() < YahooProvider._down_until:
            raise ProviderUnavailable("yahoo temporarily unavailable")
        key = (symbol, days)
        hit = self._hist.get(key)
        if hit and time.time() - hit[0] < 300:
            return hit[1].copy()
        try:
            import yfinance as yf
            period = "5d" if days <= 5 else ("1y" if days <= 250 else ("2y" if days <= 500 else "5y"))
            raw = yf.download(self._ticker(symbol), period=period, interval="1d", progress=False,
                              auto_adjust=False, multi_level_index=False, timeout=8)
        except Exception as exc:  # network error, package missing...
            YahooProvider._down_until = time.time() + 120
            raise ProviderUnavailable(str(exc)) from exc
        if raw is None or raw.empty:  # this one symbol has no data; Yahoo itself is fine
            raise ProviderUnavailable(f"no yahoo data for {symbol}")
        df = raw.rename(columns=str.lower)[["open", "high", "low", "close", "volume"]].dropna()
        df.index = pd.to_datetime(df.index).tz_localize(None)
        df.index.name = "date"
        df = df.tail(days)
        self._hist[key] = (time.time(), df)
        return df.copy()

    _fund: dict[str, tuple[float, dict]] = {}

    def fundamentals(self, symbol: str) -> dict:
        hit = self._fund.get(symbol)
        if hit and time.time() - hit[0] < 3600:
            return hit[1]
        if time.time() < YahooProvider._down_until:
            raise ProviderUnavailable("yahoo temporarily unavailable")
        try:
            import yfinance as yf
            fi = yf.Ticker(self._ticker(symbol)).info or {}
        except Exception as exc:
            raise ProviderUnavailable(str(exc)) from exc
        out = {"market_cap": fi.get("marketCap"), "pe": fi.get("trailingPE"), "eps": fi.get("trailingEps"),
               "dividend_yield": fi.get("dividendYield"), "roe": fi.get("returnOnEquity")}
        self._fund[symbol] = (time.time(), out)
        return out


class ProviderChain:
    """Tries each provider in order and labels the response with the provider's data mode."""

    def __init__(self, providers: list[MarketDataProvider]):
        self.providers = providers

    def get_history(self, symbol: str, days: int = 400) -> tuple[pd.DataFrame, str]:
        for p in self.providers:
            try:
                df = p.get_history(symbol, days)
                if df is not None and len(df) > 1:
                    return df, p.mode
            except ProviderUnavailable as exc:
                log.info("%s failed for %s: %s", type(p).__name__, symbol, exc)
        raise ProviderUnavailable(f"no provider could serve {symbol}")

    def get_quote(self, symbol: str) -> Quote:
        for p in self.providers:
            try:
                q = p.get_quote(symbol)
                q.data_mode = p.mode  # LIVE / DEMO / SIMULATED
                return q
            except ProviderUnavailable as exc:
                log.info("%s quote failed for %s: %s", type(p).__name__, symbol, exc)
        raise ProviderUnavailable(f"no provider could serve {symbol}")

    def fundamentals(self, symbol: str) -> dict:
        for p in self.providers:
            if hasattr(p, "fundamentals"):
                try:
                    return p.fundamentals(symbol)
                except ProviderUnavailable:
                    pass
        return {}  # not available offline: the UI shows "—"


_chain: ProviderChain | None = None


def build_chain(mode: str | None = None) -> ProviderChain:
    mode = (mode or get_settings().DATA_MODE).upper()
    if mode == "DEMO":
        return ProviderChain([HistoricalProvider(), MockProvider()])
    return ProviderChain([YahooProvider(), HistoricalProvider(), MockProvider()])


def get_chain() -> ProviderChain:
    global _chain
    if _chain is None:
        _chain = build_chain()
    return _chain


def set_mode(mode: str) -> None:
    global _chain
    _chain = build_chain(mode)
