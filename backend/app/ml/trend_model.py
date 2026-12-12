"""AI Prediction Engine (report Sections 6.1-6.2).

* Features: EMA gaps, RSI, MACD histogram, Bollinger position, ATR %, lagged returns, volatility, volume ratio
* Labels: Bullish / Neutral / Bearish from the forward 5-day return (threshold +/-1%)
* Chronological 70/15/15 split (never shuffled) -> no look-ahead bias
* Logistic-regression baseline + Random Forest (300 trees, depth 8, class-balanced)
* Model registry: joblib file + JSON metadata (version, dataset, date, metrics)
"""
import json
from datetime import datetime, timezone

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, f1_score, precision_score, recall_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from ..core.config import get_settings
from ..services.technical import add_indicators

FEATURES = ["ema20_gap", "ema50_gap", "rsi14", "macd_hist_pct", "bb_pos", "atr_pct",
            "ret_1", "ret_5", "ret_10", "vol_20", "volume_ratio"]
FEATURE_LABELS = {
    "ema20_gap": "Price vs EMA 20", "ema50_gap": "Price vs EMA 50", "rsi14": "RSI (14)",
    "macd_hist_pct": "MACD histogram", "bb_pos": "Bollinger position", "atr_pct": "ATR %",
    "ret_1": "1-day return", "ret_5": "5-day return", "ret_10": "10-day return",
    "vol_20": "20-day volatility", "volume_ratio": "Volume vs 20-day avg",
}
HORIZON, THETA = 5, 0.01
CLASSES = ["BEARISH", "NEUTRAL", "BULLISH"]


def make_features(df: pd.DataFrame) -> pd.DataFrame:
    d = add_indicators(df)
    c = d["close"]
    f = pd.DataFrame(index=d.index)
    f["ema20_gap"] = c / d["ema20"] - 1
    f["ema50_gap"] = c / d["ema50"] - 1
    f["rsi14"] = d["rsi14"]
    f["macd_hist_pct"] = d["macd_hist"] / c
    width = (d["bb_upper"] - d["bb_lower"]).replace(0, np.nan)
    f["bb_pos"] = (c - d["bb_lower"]) / width
    f["atr_pct"] = d["atr14"] / c
    f["ret_1"], f["ret_5"], f["ret_10"] = c.pct_change(1), c.pct_change(5), c.pct_change(10)
    f["vol_20"] = c.pct_change().rolling(20).std()
    f["volume_ratio"] = d["volume"] / d["volume"].rolling(20).mean()
    return f


def make_labels(close: pd.Series, horizon: int = HORIZON, theta: float = THETA) -> pd.Series:
    fwd = close.shift(-horizon) / close - 1
    lab = pd.Series(np.select([fwd > theta, fwd < -theta], ["BULLISH", "BEARISH"], "NEUTRAL"), index=close.index)
    return lab.where(fwd.notna())  # last `horizon` rows have no label yet


def chronological_split(df: pd.DataFrame, train: float = 0.70, val: float = 0.15):
    """Never shuffled: earliest 70% train, next 15% validation, most recent 15% test."""
    n = len(df)
    a, b = int(n * train), int(n * (train + val))
    return df.iloc[:a], df.iloc[a:b], df.iloc[b:]


def build_dataset(histories: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Pooled dataset; each stock is split chronologically, then the splits are concatenated."""
    parts = {"train": [], "val": [], "test": []}
    for sym, df in histories.items():
        f = make_features(df)
        f["label"] = make_labels(df["close"])
        f = f.replace([np.inf, -np.inf], np.nan).dropna()
        f["symbol"] = sym
        tr, va, te = chronological_split(f)
        parts["train"].append(tr); parts["val"].append(va); parts["test"].append(te)
    return {k: pd.concat(v) for k, v in parts.items()}


def evaluate(model, X, y) -> dict:
    p = model.predict(X)
    return {"accuracy": round(accuracy_score(y, p), 4),
            "precision_macro": round(precision_score(y, p, average="macro", zero_division=0), 4),
            "recall_macro": round(recall_score(y, p, average="macro", zero_division=0), 4),
            "f1_macro": round(f1_score(y, p, average="macro", zero_division=0), 4), "n": int(len(y))}


def trading_metrics(test: pd.DataFrame, preds: np.ndarray, histories: dict[str, pd.DataFrame]) -> dict:
    """Hold for HORIZON days whenever the model says BULLISH (non-overlapping), vs buy-and-hold."""
    rets = []
    for sym, g in test.assign(pred=preds).groupby("symbol"):
        close = histories[sym]["close"]
        i = 0
        idx = list(g.index)
        while i < len(idx):
            if g["pred"].iloc[i] == "BULLISH":
                t0 = close.index.get_loc(idx[i])
                if t0 + HORIZON < len(close):
                    rets.append(close.iloc[t0 + HORIZON] / close.iloc[t0] - 1)
                i += HORIZON
            else:
                i += 1
    if not rets:
        return {"trades": 0}
    r = np.array(rets)
    eq = np.cumprod(1 + r)
    dd = float((1 - eq / np.maximum.accumulate(eq)).max())
    sharpe = float(r.mean() / r.std() * np.sqrt(252 / HORIZON)) if r.std() > 0 else 0.0
    return {"trades": int(len(r)), "win_rate": round(float((r > 0).mean()), 4),
            "total_return": round(float(eq[-1] - 1), 4), "max_drawdown": round(dd, 4), "sharpe": round(sharpe, 3)}


def train(histories: dict[str, pd.DataFrame], dataset_version: str) -> dict:
    ds = build_dataset(histories)
    tr, va, te = ds["train"], ds["val"], ds["test"]
    baseline_class = tr["label"].value_counts().idxmax()
    base_metrics = evaluate(type("B", (), {"predict": lambda self, X: np.full(len(X), baseline_class)})(), te[FEATURES], te["label"])

    logreg = make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000, class_weight="balanced"))
    logreg.fit(tr[FEATURES], tr["label"])

    best, best_f1 = None, -1
    for depth in (6, 8, 10):  # tune on the validation split only
        rf = RandomForestClassifier(n_estimators=300, max_depth=depth, min_samples_leaf=5,
                                    class_weight="balanced", random_state=42, n_jobs=-1)
        rf.fit(tr[FEATURES], tr["label"])
        f1 = f1_score(va["label"], rf.predict(va[FEATURES]), average="macro")
        if f1 > best_f1:
            best, best_f1 = rf, f1

    rf_pred = best.predict(te[FEATURES])
    metrics = {
        "baseline": base_metrics,
        "logistic_regression": evaluate(logreg, te[FEATURES], te["label"]),
        "random_forest": {**evaluate(best, te[FEATURES], te["label"]), "max_depth": best.max_depth},
        "random_forest_trading": trading_metrics(te, rf_pred, histories),
        "buy_and_hold": _buy_hold(te, histories),
        "class_distribution": {k: {c: int(v) for c, v in d["label"].value_counts().items()} for k, d in ds.items()},
        "periods": {k: [str(d.index.min().date()), str(d.index.max().date())] for k, d in ds.items()},
        "feature_importance": {FEATURE_LABELS[f]: round(float(v), 4) for f, v in
                               sorted(zip(FEATURES, best.feature_importances_), key=lambda x: -x[1])},
    }
    version = "rf-" + datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    meta = {"name": "RandomForestClassifier", "version": version, "dataset_version": dataset_version,
            "trained_at": datetime.now(timezone.utc).isoformat(), "horizon_days": HORIZON, "threshold": THETA,
            "features": FEATURES, "metrics": metrics}
    d = get_settings().MODEL_DIR
    d.mkdir(parents=True, exist_ok=True)
    joblib.dump(best, d / "trend_model.joblib")
    (d / "trend_model.json").write_text(json.dumps(meta, indent=2))
    global _model, _meta
    _model, _meta = best, meta
    return meta


def _buy_hold(test: pd.DataFrame, histories) -> dict:
    rets = []
    for sym, g in test.groupby("symbol"):
        c = histories[sym]["close"].loc[g.index.min():g.index.max()]
        if len(c) > 1:
            rets.append(c.iloc[-1] / c.iloc[0] - 1)
    if not rets:
        return {}
    daily = pd.concat([histories[s]["close"].loc[g.index.min():g.index.max()].pct_change()
                       for s, g in test.groupby("symbol")], axis=1).mean(axis=1).dropna()
    eq = (1 + daily).cumprod()
    return {"total_return": round(float(np.mean(rets)), 4),
            "max_drawdown": round(float((1 - eq / eq.cummax()).max()), 4),
            "sharpe": round(float(daily.mean() / daily.std() * np.sqrt(252)), 3) if daily.std() > 0 else 0.0}


_model, _meta = None, None


def load():
    global _model, _meta
    if _model is None:
        d = get_settings().MODEL_DIR
        if (d / "trend_model.joblib").exists():
            _model = joblib.load(d / "trend_model.joblib")
            _meta = json.loads((d / "trend_model.json").read_text())
    return _model, _meta


def predict(df: pd.DataFrame) -> dict:
    model, meta = load()
    if model is None:
        raise RuntimeError("Model not trained yet. Run: python seed.py")
    f = make_features(df).replace([np.inf, -np.inf], np.nan)
    f["volume_ratio"] = f["volume_ratio"].fillna(1.0)  # indices from Yahoo often report zero volume
    f = f.dropna()
    if f.empty:
        raise RuntimeError("Not enough price history to make a prediction")
    latest = f.iloc[[-1]][FEATURES]
    proba = model.predict_proba(latest)[0]
    k = int(proba.argmax())
    probs = {c: round(float(p) * 100, 1) for c, p in zip(model.classes_, proba)}
    return {"trend": model.classes_[k], "confidence": round(float(proba[k]) * 100, 1), "probabilities": probs,
            "features": {FEATURE_LABELS[c]: round(float(latest[c].iloc[0]), 4) for c in FEATURES},
            "model_version": meta["version"]}
