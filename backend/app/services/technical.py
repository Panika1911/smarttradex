"""Technical Analysis Engine (report Section 6.1): SMA, EMA, RSI, MACD, Bollinger Bands, VWAP, ATR.

All indicators are computed server-side with vectorised pandas so every page uses identical values.
"""
import numpy as np
import pandas as pd


def sma(s: pd.Series, n: int) -> pd.Series:
    return s.rolling(n).mean()


def ema(s: pd.Series, n: int) -> pd.Series:
    return s.ewm(span=n, adjust=False).mean()


def rsi(close: pd.Series, n: int = 14) -> pd.Series:
    delta = close.diff()
    gain = delta.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean()
    loss = (-delta.clip(upper=0)).ewm(alpha=1 / n, adjust=False).mean()
    rs = gain / loss.replace(0, np.nan)
    out = 100 - 100 / (1 + rs)
    return out.where(loss != 0, 100.0)


def macd(close: pd.Series):
    line = ema(close, 12) - ema(close, 26)
    signal = ema(line, 9)
    return line, signal, line - signal


def bollinger(close: pd.Series, n: int = 20, k: float = 2.0):
    mid = sma(close, n)
    sd = close.rolling(n).std()
    return mid + k * sd, mid, mid - k * sd


def vwap(df: pd.DataFrame, n: int = 20) -> pd.Series:
    tp = (df["high"] + df["low"] + df["close"]) / 3
    return (tp * df["volume"]).rolling(n).sum() / df["volume"].rolling(n).sum()


def atr(df: pd.DataFrame, n: int = 14) -> pd.Series:
    prev = df["close"].shift(1)
    tr = pd.concat([df["high"] - df["low"], (df["high"] - prev).abs(), (df["low"] - prev).abs()], axis=1).max(axis=1)
    return tr.ewm(alpha=1 / n, adjust=False).mean()


def add_indicators(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    c = df["close"]
    df["sma20"], df["sma50"] = sma(c, 20), sma(c, 50)
    df["ema20"], df["ema50"] = ema(c, 20), ema(c, 50)
    df["rsi14"] = rsi(c)
    df["macd"], df["macd_signal"], df["macd_hist"] = macd(c)
    df["bb_upper"], df["bb_mid"], df["bb_lower"] = bollinger(c)
    df["vwap"] = vwap(df)
    df["atr14"] = atr(df)
    return df


def _r(x, d=2):
    return None if x is None or (isinstance(x, float) and np.isnan(x)) else round(float(x), d)


def snapshot(df: pd.DataFrame) -> dict:
    """Latest indicator values plus a simple rule-based trend summary."""
    d = add_indicators(df)
    last = d.iloc[-1]
    price = float(last.close)
    score = 0
    score += 1 if price > last.ema20 else -1
    score += 1 if last.ema20 > last.ema50 else -1
    score += 1 if last.macd_hist > 0 else -1
    score += 1 if 50 < last.rsi14 < 70 else (-1 if last.rsi14 < 45 else 0)
    trend = "BULLISH" if score >= 2 else ("BEARISH" if score <= -2 else "NEUTRAL")
    return {
        "price": _r(price), "sma20": _r(last.sma20), "sma50": _r(last.sma50),
        "ema20": _r(last.ema20), "ema50": _r(last.ema50), "rsi14": _r(last.rsi14, 1),
        "macd": _r(last.macd, 3), "macd_signal": _r(last.macd_signal, 3), "macd_hist": _r(last.macd_hist, 3),
        "macd_state": "bullish" if last.macd_hist > 0 else "bearish",
        "bb_upper": _r(last.bb_upper), "bb_mid": _r(last.bb_mid), "bb_lower": _r(last.bb_lower),
        "vwap": _r(last.vwap), "atr14": _r(last.atr14), "trend": trend,
    }


def series_payload(df: pd.DataFrame) -> list[dict]:
    """Chart-ready rows with indicators (NaN -> null)."""
    d = add_indicators(df)
    d = d.replace([np.inf, -np.inf], np.nan).astype(object).where(d.notna(), None)
    rows = []
    for ts, r in d.iterrows():
        row = {"time": ts.strftime("%Y-%m-%d")}
        for k in ["open", "high", "low", "close", "volume", "sma20", "sma50", "ema20", "ema50", "rsi14", "macd",
                  "macd_signal", "macd_hist", "bb_upper", "bb_mid", "bb_lower", "vwap", "atr14"]:
            v = r[k]
            row[k] = None if v is None else (int(v) if k == "volume" else round(float(v), 3))
        rows.append(row)
    return rows
