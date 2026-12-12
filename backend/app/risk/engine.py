"""Risk Management Engine (report Section 6.4).

Smart Risk Score = sum(w_i * f_i) over five normalised factors (0-100):
volatility 0.30, drawdown 0.20, concentration (HHI) 0.20, 95% historical VaR 0.20, avg correlation 0.10.
Bands: Low 0-30, Medium 31-60, High 61-80, Very High 81-100.
"""
import numpy as np
import pandas as pd

WEIGHTS = {"volatility": 0.30, "drawdown": 0.20, "concentration": 0.20, "var95": 0.20, "correlation": 0.10}
BOUNDS = {"volatility": (0.10, 0.45), "drawdown": (0.05, 0.40), "concentration": (0.15, 0.60),
          "var95": (0.01, 0.05), "correlation": (0.10, 0.80)}
LABELS = {"volatility": "Annualised volatility", "drawdown": "Maximum drawdown", "concentration": "Concentration (HHI)",
          "var95": "1-day historical VaR (95%)", "correlation": "Average pairwise correlation"}


def normalise(x: float, lo: float, hi: float) -> float:
    return float(np.clip((x - lo) / (hi - lo) * 100, 0, 100))


def band(score: float) -> str:
    return "LOW" if score <= 30 else "MEDIUM" if score <= 60 else "HIGH" if score <= 80 else "VERY HIGH"


def avg_pairwise_corr(returns: pd.DataFrame) -> float:
    if returns.shape[1] < 2:
        return 1.0
    c = returns.corr().values
    return float(c[np.triu_indices(c.shape[0], 1)].mean())


def smart_risk_score(returns: pd.DataFrame, weights: pd.Series) -> dict:
    weights = weights / weights.sum()
    port = returns[weights.index].fillna(0) @ weights
    equity = (1 + port).cumprod()
    raw = {
        "volatility": float(port.std() * np.sqrt(252)),
        "drawdown": float((1 - equity / equity.cummax()).max()),
        "concentration": float((weights ** 2).sum()),
        "var95": float(-np.percentile(port, 5)),
        "correlation": avg_pairwise_corr(returns[weights.index]),
    }
    parts = {k: WEIGHTS[k] * normalise(v, *BOUNDS[k]) for k, v in raw.items()}
    score = int(round(sum(parts.values())))
    top = sorted(parts, key=parts.get, reverse=True)[:2]
    return {
        "score": score, "band": band(score),
        "factors": [{"key": k, "label": LABELS[k], "value": round(raw[k], 4), "normalised": round(normalise(raw[k], *BOUNDS[k])),
                     "weight": WEIGHTS[k], "contribution": round(parts[k], 1)} for k in WEIGHTS],
        "top_contributors": [LABELS[k] for k in top],
        "explanation": f"Score {score}/100 ({band(score).title()} risk). The largest contributors are "
                       f"{LABELS[top[0]].lower()} and {LABELS[top[1]].lower()}.",
    }


def stock_risk(close: pd.Series) -> dict:
    """Single-stock risk (concentration = 100% in one stock)."""
    r = close.pct_change().dropna().to_frame("x")
    return smart_risk_score(r, pd.Series({"x": 1.0}))


def diversification_score(weights: pd.Series, sectors: dict[str, str]) -> int:
    if weights.empty:
        return 0
    w = weights / weights.sum()
    hhi = float((w ** 2).sum())
    sec_w = w.groupby(lambda s: sectors.get(s, "Other")).sum()
    sec_hhi = float((sec_w ** 2).sum())
    return int(round(100 * (1 - 0.5 * hhi - 0.5 * sec_hhi)))


def stop_loss(entry: float, atr: float, capital: float, risk_pct: float, tolerance: str = "moderate",
              reward_multiple: float = 1.6) -> dict:
    k = {"conservative": 1.5, "moderate": 2.0, "aggressive": 2.5}.get(tolerance, 2.0)
    stop = entry - k * atr
    risk_per_share = entry - stop
    target = entry + reward_multiple * risk_per_share
    max_qty = int((capital * risk_pct / 100) // risk_per_share) if risk_per_share > 0 else 0
    return {"entry": round(entry, 2), "atr": round(atr, 2), "atr_multiple": k, "stop_loss": round(stop, 2),
            "target": round(target, 2), "risk_reward": f"1 : {reward_multiple}", "risk_per_share": round(risk_per_share, 2),
            "max_quantity": max_qty, "capital_at_risk": round(max_qty * risk_per_share, 2),
            "disclaimer": "Analytical estimate — not financial advice."}
