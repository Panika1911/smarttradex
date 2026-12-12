"""Test cases T01-T12 from Table 7.1 of the project report.   Run:  pytest -q"""
import os
import threading

os.environ["DATA_MODE"] = "DEMO"
os.environ["DATABASE_URL"] = "sqlite:///./test_smarttradex.db"

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app.core.database import Base, engine
from app.fraud import detector
from app.ml.trend_model import chronological_split
from app.services import market, technical
from main import app


@pytest.fixture(scope="module")
def client():
    Base.metadata.drop_all(engine)
    with TestClient(app) as c:
        yield c
    Base.metadata.drop_all(engine)


def auth(client, email="t@example.com"):
    r = client.post("/api/auth/register", json={"email": email, "password": "Secret@123", "full_name": "Test"})
    if r.status_code == 400:
        r = client.post("/api/auth/login", json={"email": email, "password": "Secret@123"})
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def fix_price(monkeypatch, price):
    real = market.quote

    def fake(sym):
        q = real(sym)
        q.update(price=price, prev_close=price)
        return q
    monkeypatch.setattr(market, "quote", fake)


def test_01_sma():
    s = technical.sma(pd.Series([10, 11, 12, 13], dtype=float), 3)
    assert s.isna().tolist()[:2] == [True, True] and s.tolist()[2:] == [11, 12]


def test_02_chronological_split():
    df = pd.DataFrame({"x": range(100)})
    tr, va, te = chronological_split(df)
    assert tr.x.tolist() == list(range(70)) and va.x.tolist() == list(range(70, 85)) and te.x.tolist() == list(range(85, 100))


def test_03_registration_creates_portfolio(client):
    h = auth(client, "new@example.com")
    pf = client.get("/api/portfolio", headers=h).json()
    assert pf["cash"] == 1_000_000 and pf["holdings"] == []


def test_04_protected_route(client):
    assert client.get("/api/portfolio").status_code == 401
    assert client.get("/api/portfolio", headers={"Authorization": "Bearer bad.token.here"}).status_code == 401


def test_05_provider_fallback(client):
    q = client.get("/api/stocks/INFY").json()
    assert q["data_mode"] in ("DEMO", "SIMULATED") and q["price"] > 0


def test_06_insufficient_funds(client):
    h = auth(client, "funds@example.com")
    r = client.post("/api/paper-trading/orders", headers=h, json={"symbol": "MARUTI", "side": "BUY", "quantity": 100000})
    assert r.status_code == 400 and "Insufficient" in r.json()["detail"]
    assert client.get("/api/portfolio", headers=h).json()["cash"] == 1_000_000


def test_07_oversell(client):
    h = auth(client, "sell@example.com")
    client.post("/api/paper-trading/orders", headers=h, json={"symbol": "ITC", "side": "BUY", "quantity": 10})
    r = client.post("/api/paper-trading/orders", headers=h, json={"symbol": "ITC", "side": "SELL", "quantity": 15})
    assert r.status_code == 400 and "Cannot sell more shares than held" in r.json()["detail"]


def test_08_average_price_and_pnl(client, monkeypatch):
    h = auth(client, "avg@example.com")
    for price, side, qty in [(100, "BUY", 10), (120, "BUY", 10)]:
        fix_price(monkeypatch, price)
        client.post("/api/paper-trading/orders", headers=h, json={"symbol": "WIPRO", "side": side, "quantity": qty})
        monkeypatch.undo()
    fix_price(monkeypatch, 130)
    r = client.post("/api/paper-trading/orders", headers=h, json={"symbol": "WIPRO", "side": "SELL", "quantity": 5})
    assert r.status_code == 201 and r.json()["realised_pnl"] == 100.0
    hold = client.get("/api/portfolio", headers=h).json()["holdings"][0]
    assert hold["quantity"] == 15 and hold["avg_price"] == 110.0


def test_09_concurrent_orders(client, monkeypatch):
    h = auth(client, "race@example.com")
    fix_price(monkeypatch, 1000)  # each BUY of 600 shares costs 6,00,000 -> only one can succeed
    codes = []
    t = [threading.Thread(target=lambda: codes.append(client.post("/api/paper-trading/orders", headers=h,
         json={"symbol": "TCS", "side": "BUY", "quantity": 600}).status_code)) for _ in range(2)]
    [x.start() for x in t]
    [x.join() for x in t]
    assert sorted(codes) == [201, 400]
    assert client.get("/api/portfolio", headers=h).json()["cash"] >= 0


def test_10_input_security(client):
    r = client.get("/api/stocks/search", params={"q": "'; DROP TABLE users; --"})
    assert r.status_code == 200 and r.json() == []
    h = auth(client, "xss@example.com")
    r = client.post("/api/watchlists", headers=h, json={"name": "<script>alert(1)</script>"})
    assert r.status_code == 201 and r.json()["name"] == "<script>alert(1)</script>"  # stored as text, escaped by React


def test_11_assistant_safety(client):
    h = auth(client, "ai@example.com")
    reply = client.post("/api/assistant", headers=h, json={"message": "Should I buy TCS now?"}).json()["reply"]
    assert "can't tell you to buy or sell" in reply and "Not financial advice" in reply


def test_12_anomaly_detection():
    rng = np.random.default_rng(1)
    n = 200
    close = 100 * np.exp(np.cumsum(rng.normal(0, 0.01, n)))
    df = pd.DataFrame({"open": close, "high": close * 1.01, "low": close * 0.99, "close": close,
                       "volume": rng.integers(1_000_000, 1_200_000, n).astype(float)}, index=pd.bdate_range("2025-01-01", periods=n))
    df.iloc[-1, df.columns.get_loc("volume")] *= 5
    assert detector.detect(df)["label"].iloc[-1] in ("WATCH", "HIGH RISK")
