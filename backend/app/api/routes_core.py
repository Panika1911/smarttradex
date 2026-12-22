"""Auth, market, stocks, technical, predictions, news/sentiment, fraud and screener endpoints."""
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from ..core.config import get_settings
from ..core.database import get_db
from ..core.ratelimit import limit
from ..core.security import create_access_token, hash_password, verify_password
from ..data import universe
from ..fraud import detector
from ..ml import trend_model
from ..models import Portfolio, User
from ..providers.providers import get_chain, set_mode
from ..risk import engine as risk
from ..schemas import LoginIn, RegisterIn, ScreenerIn, TokenOut
from ..sentiment import vader_engine
from ..services import analysis, market, technical
from .deps import get_current_user

router = APIRouter()


# ------------------------------------------------------------------ auth
def _user_out(u: User) -> dict:
    return {"id": u.id, "email": u.email, "full_name": u.full_name}


@router.post("/auth/register", response_model=TokenOut, status_code=201, tags=["Auth"])
def register(body: RegisterIn, request: Request, db: Session = Depends(get_db)):
    limit(request, "register", 10)
    if db.query(User).filter(User.email == body.email.lower()).first():
        raise HTTPException(400, "An account with this e-mail already exists")
    cap = Decimal(str(get_settings().INITIAL_CAPITAL))
    user = User(email=body.email.lower(), full_name=body.full_name.strip(), password_hash=hash_password(body.password))
    user.portfolio = Portfolio(cash_balance=cap, initial_capital=cap)
    db.add(user)
    db.commit()
    return {"access_token": create_access_token(user.id), "user": _user_out(user)}


@router.post("/auth/login", response_model=TokenOut, tags=["Auth"])
def login(body: LoginIn, request: Request, db: Session = Depends(get_db)):
    limit(request, "login", 20)
    user = db.query(User).filter(User.email == body.email.lower()).first()
    if not user or not verify_password(body.password, user.password_hash):
        raise HTTPException(401, "Incorrect e-mail or password")
    return {"access_token": create_access_token(user.id), "user": _user_out(user)}


@router.post("/auth/token", include_in_schema=False)
def token(form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    """OAuth2 form login so the Swagger 'Authorize' button works."""
    user = db.query(User).filter(User.email == form.username.lower()).first()
    if not user or not verify_password(form.password, user.password_hash):
        raise HTTPException(401, "Incorrect e-mail or password")
    return {"access_token": create_access_token(user.id), "token_type": "bearer"}


@router.get("/auth/me", tags=["Auth"])
def me(user: User = Depends(get_current_user)):
    return _user_out(user)


# ------------------------------------------------------------------ system / market
@router.get("/health", tags=["System"])
def health():
    model, meta = trend_model.load()
    return {"status": "ok", "data_mode": get_settings().DATA_MODE.upper(), "model_loaded": model is not None,
            "model_version": meta["version"] if meta else None}


@router.post("/settings/data-mode", tags=["System"])
def data_mode(mode: str = Query(pattern="^(DEMO|API)$"), user: User = Depends(get_current_user)):
    get_settings().DATA_MODE = mode
    set_mode(mode)
    market.clear_cache()
    return {"data_mode": mode}


@router.get("/market/overview", tags=["Market"])
def overview():
    return {"indices": market.quotes(universe.INDEX_SYMBOLS), **market.movers()}


@router.get("/market/summary", tags=["Market"])
def ai_market_summary():
    return market._cached(("summary",), 120, analysis.market_summary)


@router.get("/stocks", tags=["Stocks"])
def list_stocks():
    return market.quotes(universe.STOCK_SYMBOLS)


@router.get("/stocks/search", tags=["Stocks"])
def search(q: str = Query("", max_length=40)):
    return market.search(q)


@router.get("/stocks/{symbol}", tags=["Stocks"])
def stock(symbol: str):
    return market.detail(symbol.upper())


@router.get("/stocks/{symbol}/history", tags=["Stocks"])
def stock_history(symbol: str, days: int = Query(365, ge=5, le=1500)):
    df, mode = market.history(symbol.upper(), max(days + 60, 120))  # extra rows so indicators are warmed up
    return {"symbol": symbol.upper(), "data_mode": mode, "rows": technical.series_payload(df)[-days:]}


@router.get("/stocks/{symbol}/technical", tags=["Technical"])
def stock_technical(symbol: str):
    df, mode = market.history(symbol.upper(), 300)
    return {"symbol": symbol.upper(), "data_mode": mode, **technical.snapshot(df)}


@router.get("/stocks/{symbol}/analysis", tags=["AI"])
def stock_analysis(symbol: str):
    return analysis.stock_analysis(symbol.upper())


@router.get("/predictions/{symbol}", tags=["AI"])
def prediction(symbol: str):
    df, mode = market.history(symbol.upper(), 400)
    return {"symbol": symbol.upper(), "data_mode": mode, **trend_model.predict(df), "disclaimer": analysis.DISCLAIMER}


@router.get("/models/current", tags=["AI"])
def model_info():
    _, meta = trend_model.load()
    if not meta:
        raise HTTPException(404, "Model not trained. Run python seed.py")
    return meta


@router.get("/stocks/{symbol}/risk", tags=["Risk"])
def stock_risk(symbol: str):
    df, _ = market.history(symbol.upper(), 300)
    return risk.stock_risk(df["close"].tail(250))


@router.get("/fraud/{symbol}", tags=["Fraud / Anomaly"])
def anomalies(symbol: str):
    df, mode = market.history(symbol.upper(), 400)
    return {"symbol": symbol.upper(), "data_mode": mode, **detector.summary(df)}


@router.get("/fraud", tags=["Fraud / Anomaly"])
def anomalies_all():
    return market._cached(("fraud",), 300, _anomalies_all)


def _anomalies_all():
    out = []
    for s in universe.STOCK_SYMBOLS:
        sm = detector.summary(market.history(s, 400)[0])
        out.append({"symbol": s, "name": universe.ALL[s]["name"], "status": sm["status"],
                    "latest": sm["events"][0] if sm["events"] else None})
    counts = {k: sum(o["status"] == k for o in out) for k in ("NORMAL", "WATCH", "HIGH RISK")}
    return {"counts": counts, "stocks": out}


@router.get("/news", tags=["News & Sentiment"])
def news(symbol: str | None = None, sector: str | None = None, sentiment: str | None = None):
    return vader_engine.get_news(symbol.upper() if symbol else None, sector, sentiment)


@router.get("/sentiment/summary", tags=["News & Sentiment"])
def sentiment_summary(symbol: str | None = None):
    s = vader_engine.summary(symbol.upper() if symbol else None)
    sectors = {}
    for n in vader_engine.get_news():
        sectors.setdefault(n["sector"], []).append(n["score"])
    best = max(sectors, key=lambda k: sum(sectors[k]) / len(sectors[k])) if sectors else None
    worst = min(sectors, key=lambda k: sum(sectors[k]) / len(sectors[k])) if sectors else None
    s["impact"] = (f"The recent news flow is {s['overall'].lower()}, with {best} stocks receiving the most positive "
                   f"sentiment and {worst} the most negative.") if best else ""
    s["disclaimer"] = analysis.DISCLAIMER
    return s


@router.post("/screener", tags=["Screener"])
def screener(f: ScreenerIn):
    return market.screener(f.model_dump())


@router.get("/sectors", tags=["Stocks"])
def sectors():
    return sorted({s["sector"] for s in universe.STOCKS})
