"""Fraud / Anomaly detection (report Listing 6.4): Z-score + Isolation Forest.

Labels are deliberately non-accusatory: NORMAL, WATCH, HIGH RISK ("potential anomaly detected").
"""
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest


def detect(df: pd.DataFrame) -> pd.DataFrame:
    f = pd.DataFrame(index=df.index)
    f["ret"] = df["close"].pct_change()
    f["vol_ratio"] = df["volume"] / df["volume"].rolling(20).mean()
    f["volatility"] = f["ret"].rolling(10).std()
    f["range"] = (df["high"] - df["low"]) / df["close"]
    f = f.replace([np.inf, -np.inf], np.nan).dropna()
    if len(f) < 70:
        f["label"] = "NORMAL"
        return f
    z = ((f - f.rolling(60).mean()) / f.rolling(60).std()).abs()
    z_flag = (z[["ret", "vol_ratio"]] > 3).any(axis=1)
    iso = IsolationForest(n_estimators=200, contamination=0.02, random_state=42)
    if_flag = iso.fit_predict(f[["ret", "vol_ratio", "volatility", "range"]]) == -1
    f["z_ret"], f["z_vol"] = z["ret"], z["vol_ratio"]
    f["label"] = np.where(if_flag & z_flag, "HIGH RISK", np.where(if_flag | z_flag, "WATCH", "NORMAL"))
    return f


def describe(row: pd.Series) -> str:
    parts = []
    if row.get("vol_ratio", 0) >= 2:
        parts.append(f"volume {row['vol_ratio']:.1f}x its 20-day average")
    if abs(row.get("ret", 0)) >= 0.03:
        parts.append(f"daily move of {row['ret'] * 100:+.1f}%")
    if row.get("range", 0) >= 0.04:
        parts.append(f"intraday range of {row['range'] * 100:.1f}%")
    return ("Potential anomaly detected: " + ", ".join(parts)) if parts else "Potential anomaly detected: unusual combination of price, volume and volatility"


def summary(df: pd.DataFrame, lookback: int = 60) -> dict:
    f = detect(df)
    recent = f.tail(lookback)
    events = [{"date": ts.strftime("%Y-%m-%d"), "label": r["label"], "message": describe(r),
               "volume_ratio": round(float(r["vol_ratio"]), 2), "return_pct": round(float(r["ret"]) * 100, 2)}
              for ts, r in recent[recent["label"] != "NORMAL"].iterrows()]
    latest = f["label"].iloc[-1] if len(f) else "NORMAL"
    last10 = set(f["label"].tail(10))  # status reflects the last two trading weeks
    worst = "HIGH RISK" if "HIGH RISK" in last10 else ("WATCH" if "WATCH" in last10 else "NORMAL")
    return {"status": worst, "latest_label": latest, "events": events[::-1],
            "volume_series": [{"time": ts.strftime("%Y-%m-%d"), "volume_ratio": round(float(r["vol_ratio"]), 2), "label": r["label"]}
                              for ts, r in f.tail(90).iterrows()],
            "note": "Flags indicate statistical unusualness only, not wrongdoing by any company or participant."}
