"""Searching and trading stocks outside the built-in list (Yahoo search is mocked, so no network is needed)."""
import os

os.environ["DATA_MODE"] = "DEMO"
os.environ["DATABASE_URL"] = "sqlite:///./test_smarttradex.db"

import pytest
from fastapi.testclient import TestClient

from app.core.database import Base, engine
from app.data import universe
from app.services import discovery, market
from main import app

FAKE = [
    {"symbol": "TATASTEEL.NS", "shortname": "TATA STEEL LTD", "longname": "Tata Steel Limited", "quoteType": "EQUITY", "exchange": "NSI"},
    {"symbol": "TATASTEEL.BO", "shortname": "TATA STEEL LTD", "quoteType": "EQUITY", "exchange": "BSE"},
    {"symbol": "TTM", "shortname": "Tata Motors ADR", "quoteType": "EQUITY", "exchange": "NYQ"},
    {"symbol": "TATA.L", "shortname": "Some UK listing", "quoteType": "EQUITY", "exchange": "LSE"},
    {"symbol": "^TATA", "shortname": "An index", "quoteType": "INDEX", "exchange": "NSI"},
]


@pytest.fixture()
def client(monkeypatch):
    Base.metadata.drop_all(engine)
    monkeypatch.setattr(discovery, "live_enabled", lambda: True)
    monkeypatch.setattr(discovery, "_yahoo_search", lambda q, limit=10: FAKE if "TATA" in q.upper() else [])
    monkeypatch.setattr(discovery, "_has_data", lambda t: None)
    discovery._search_cache.clear()
    universe._DYNAMIC.clear()
    with TestClient(app) as c:
        yield c
    Base.metadata.drop_all(engine)


def test_search_finds_stocks_outside_builtin_list(client):
    r = client.get("/api/stocks/search?q=tata").json()
    syms = [x["symbol"] for x in r]
    assert syms[0] == "TCS"                    # built-in match comes first, with a price
    assert "TATASTEEL" in syms and "TTM" in syms
    assert syms.count("TATASTEEL") == 1        # BSE duplicate of an NSE listing is dropped
    assert not any("." in s or "^" in s for s in syms)


def test_trade_discovered_stock(client):
    r = client.post("/api/auth/register", json={"email": "d@example.com", "password": "Secret@123", "full_name": "D"})
    h = {"Authorization": f"Bearer {r.json()['access_token']}"}
    assert client.get("/api/stocks/TATASTEEL").status_code == 200
    for path in ("analysis", "technical", "risk", "history?days=100"):
        assert client.get(f"/api/stocks/TATASTEEL/{path}").status_code == 200, path
    assert client.get("/api/fraud/TATASTEEL").status_code == 200
    assert client.get("/api/news?symbol=TATASTEEL").status_code == 200
    o = client.post("/api/paper-trading/orders", headers=h,
                    json={"symbol": "tatasteel", "side": "BUY", "order_type": "MARKET", "quantity": 2})
    assert o.status_code == 201, o.text
    pf = client.get("/api/portfolio", headers=h).json()
    assert pf["holdings"][0]["symbol"] == "TATASTEEL" and pf["holdings"][0]["name"] == "Tata Steel Limited"
    universe._DYNAMIC.clear()                  # simulate a restart: the stock is reloaded from the database
    assert client.get("/api/portfolio", headers=h).status_code == 200


def test_unknown_symbol_gives_helpful_message(client):
    r = client.get("/api/stocks/NOSUCHSTOCK")
    assert r.status_code == 404 and "search" in r.json()["detail"].lower()
    r2 = client.post("/api/auth/register", json={"email": "e@example.com", "password": "Secret@123", "full_name": "E"})
    h = {"Authorization": f"Bearer {r2.json()['access_token']}"}
    o = client.post("/api/paper-trading/orders", headers=h, json={"symbol": "NIFTY50", "side": "BUY", "quantity": 1})
    assert o.status_code == 400 and "index" in o.json()["detail"]
