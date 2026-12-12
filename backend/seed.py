"""Seed script:  python seed.py

1. writes the bundled DEMO dataset (data/historical/*.csv) and demo headlines (data/news_demo.json)
2. creates the database tables and the stock reference table
3. trains the trend-prediction model (Yahoo data when online, otherwise the demo dataset) and stores it
   in the model registry (models/trend_model.joblib + .json + `models` table)
4. creates a demo account:  demo@smarttradex.app / Demo@1234
"""
import argparse
import logging
from decimal import Decimal

from app.core.config import get_settings
from app.core.database import SessionLocal, init_db
from app.data import universe
from app.data.demo_data import write_dataset
from app.data.demo_news import write_news
from app.ml import trend_model
from app.models import MLModel, Portfolio, Stock, User
from app.providers.providers import get_chain

log = logging.getLogger("seed")


def train_model() -> dict:
    histories, modes = {}, set()
    for s in universe.STOCK_SYMBOLS:
        df, mode = get_chain().get_history(s, 1000)
        histories[s] = df
        modes.add(mode)
    dataset_version = f"{'+'.join(sorted(modes))}:{len(histories)}stocks:{min(len(d) for d in histories.values())}d"
    meta = trend_model.train(histories, dataset_version)
    db = SessionLocal()
    db.add(MLModel(name=meta["name"], version=meta["version"], dataset_version=dataset_version, metrics=meta["metrics"]))
    db.commit()
    db.close()
    m = meta["metrics"]
    print(f"Model {meta['version']} trained on {dataset_version}")
    for k in ("baseline", "logistic_regression", "random_forest"):
        print(f"  {k:20s} accuracy={m[k]['accuracy']:.4f}  macro-F1={m[k]['f1_macro']:.4f}")
    return meta


def main(train_only: bool = False):
    s = get_settings()
    if not (s.DATA_DIR / "historical").exists():
        print("Writing demo dataset:", write_dataset(), "series")
    if not (s.DATA_DIR / "news_demo.json").exists():
        print("Writing demo headlines:", write_news())
    init_db()
    db = SessionLocal()
    for m in universe.ALL.values():
        if not db.query(Stock).filter_by(symbol=m["symbol"]).first():
            db.add(Stock(symbol=m["symbol"], name=m["name"], exchange=m["exchange"], sector=m["sector"],
                         is_index=m["exchange"] == "INDEX"))
    db.commit()
    if not db.query(User).filter_by(email="demo@smarttradex.app").first():
        from app.core.security import hash_password
        cap = Decimal(str(s.INITIAL_CAPITAL))
        u = User(email="demo@smarttradex.app", full_name="Demo Learner", password_hash=hash_password("Demo@1234"))
        u.portfolio = Portfolio(cash_balance=cap, initial_capital=cap)
        db.add(u)
        db.commit()
        print("Demo account: demo@smarttradex.app / Demo@1234")
    db.close()
    model, _ = trend_model.load()
    if model is None or not train_only:
        train_model()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--retrain", action="store_true", help="retrain the model even if one exists")
    a = ap.parse_args()
    logging.basicConfig(level=logging.WARNING)
    main(train_only=not a.retrain)
