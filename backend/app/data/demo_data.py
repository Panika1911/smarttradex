"""Generates the bundled DEMO / HISTORICAL dataset used when no market-data API is reachable.

The series are synthetic (geometric Brownian motion with regime changes, a shared market factor,
sector factors and occasional volume spikes) and are always labelled DEMO in the UI.
They are NOT real market prices. With internet access the Yahoo Finance provider is used instead.
"""
from datetime import date, timedelta

import numpy as np
import pandas as pd

from ..core.config import get_settings
from .universe import INDICES, STOCKS

N_DAYS = 750  # about 3 years of trading days


def trading_days(n: int, end: date | None = None) -> pd.DatetimeIndex:
    end = end or date.today()
    days = pd.bdate_range(end=end, periods=n)
    return days


def generate(seed: int = 42) -> dict[str, pd.DataFrame]:
    rng = np.random.default_rng(seed)
    idx = trading_days(N_DAYS)
    n = len(idx)
    # market factor with regimes (bull / sideways / bear)
    regime_drift = np.repeat(rng.choice([0.0009, 0.0002, -0.0006], size=n // 50 + 1, p=[0.45, 0.35, 0.20]), 50)[:n]
    market = rng.normal(regime_drift, 0.008)
    sectors = {s["sector"] for s in STOCKS}
    sector_f = {sec: rng.normal(0, 0.006, n) for sec in sectors}
    out: dict[str, pd.DataFrame] = {}

    def make(base, vol, beta, sec_noise, idio_drift):
        r = beta * market + sec_noise + rng.normal(idio_drift, vol, n)
        close = base * np.exp(np.cumsum(r) - np.cumsum(r)[-1] * 0.0)  # path
        close = close / close[-1] * base  # end near the base level
        open_ = np.r_[close[0], close[:-1]] * (1 + rng.normal(0, vol / 4, n))
        hi = np.maximum(open_, close) * (1 + np.abs(rng.normal(0, vol / 2, n)))
        lo = np.minimum(open_, close) * (1 - np.abs(rng.normal(0, vol / 2, n)))
        volume = rng.lognormal(mean=13.5, sigma=0.35, size=n)
        volume *= 1 + 3 * (np.abs(r) > 2.5 * vol)  # big moves come with big volume
        spikes = rng.choice(n, size=3, replace=False)  # a few unusual volume days (anomaly demo)
        volume[spikes] *= rng.uniform(4, 6, size=3)
        return pd.DataFrame({"open": open_, "high": hi, "low": lo, "close": close, "volume": volume.astype(np.int64)},
                            index=idx).round({"open": 2, "high": 2, "low": 2, "close": 2})

    for i in INDICES:
        out[i["symbol"]] = make(i["base"], i["vol"], 1.0, 0, 0)
    for s in STOCKS:
        out[s["symbol"]] = make(s["base"], s["vol"], rng.uniform(0.7, 1.3), sector_f[s["sector"]],
                                rng.normal(0.0002, 0.0004))
    for df in out.values():
        df.index.name = "date"
    return out


def write_dataset() -> int:
    d = get_settings().DATA_DIR / "historical"
    d.mkdir(parents=True, exist_ok=True)
    data = generate()
    for sym, df in data.items():
        df.to_csv(d / f"{sym}.csv")
    return len(data)
