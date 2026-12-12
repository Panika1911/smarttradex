"""Provider abstraction for market data (report Section 5.1 / Listing 6.2).

Every quote/history carries a `data_mode` label: LIVE, HISTORICAL, DEMO or SIMULATED.
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field

import pandas as pd


class ProviderUnavailable(Exception):
    """Raised when a provider cannot serve a request (network down, symbol missing, needs payment...)."""


@dataclass
class Quote:
    symbol: str
    price: float
    prev_close: float
    open: float
    high: float
    low: float
    volume: int
    data_mode: str = "DEMO"
    extra: dict = field(default_factory=dict)  # market cap, P/E, EPS when the provider has them

    @property
    def change(self) -> float:
        return round(self.price - self.prev_close, 2)

    @property
    def change_pct(self) -> float:
        return round((self.price / self.prev_close - 1) * 100, 2) if self.prev_close else 0.0


class MarketDataProvider(ABC):
    mode: str = "DEMO"

    @abstractmethod
    def get_history(self, symbol: str, days: int = 400) -> pd.DataFrame:
        """Daily OHLCV with columns open, high, low, close, volume and a DatetimeIndex."""

    def get_quote(self, symbol: str) -> Quote:
        df = self.get_history(symbol, days=5)
        if df is None or len(df) < 2:
            raise ProviderUnavailable(f"no data for {symbol}")
        last, prev = df.iloc[-1], df.iloc[-2]
        return Quote(symbol, float(last.close), float(prev.close), float(last.open), float(last.high),
                     float(last.low), int(last.volume), self.mode)
