"""User-specific endpoints: watchlists, paper trading, portfolio, portfolio risk, alerts, AI assistant."""
import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..core.database import get_db
from ..core.ratelimit import limit
from ..data import universe
from ..models import AIConversation, AIMessage, Alert, Order, User, Watchlist, WatchlistItem
from ..risk import engine as risk
from ..schemas import AlertIn, ChatIn, OrderIn, OrderOut, StopLossIn, WatchItemIn, WatchlistIn
from ..services import alerts as alert_svc
from ..services import assistant, market, technical, trading
from .deps import get_current_user

router = APIRouter()


# ------------------------------------------------------------------ watchlists
def _wl_row(symbol: str) -> dict:
    q = market.quote(symbol)
    m = market.metrics(symbol)
    pred = market.prediction(symbol)
    return {**q, "rsi14": m["rsi14"], "trend": m["trend"], "ai_trend": pred["trend"],
            "ai_score": pred["probabilities"].get("BULLISH", 0)}


def _wl_out(w: Watchlist) -> dict:
    # all rows are built in parallel and served from the cache
    items = list(market._pool.map(_wl_row, [i.symbol for i in w.items]))
    return {"id": w.id, "name": w.name, "items": items}


def _own_wl(db, user, wid) -> Watchlist:
    w = db.get(Watchlist, wid)
    if not w or w.user_id != user.id:
        raise HTTPException(404, "Watchlist not found")
    return w


@router.get("/watchlists", tags=["Watchlists"])
def watchlists(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    wls = db.query(Watchlist).filter_by(user_id=user.id).order_by(Watchlist.created_at).all()
    if not wls:  # every user starts with one list
        w = Watchlist(user_id=user.id, name="My Stocks")
        w.items = [WatchlistItem(symbol=s) for s in ("INFY", "TCS", "RELIANCE", "HDFCBANK", "SBIN")]
        db.add(w)
        db.commit()
        wls = [w]
    return [_wl_out(w) for w in wls]


@router.post("/watchlists", status_code=201, tags=["Watchlists"])
def create_wl(body: WatchlistIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    w = Watchlist(user_id=user.id, name=body.name)
    db.add(w)
    db.commit()
    return _wl_out(w)


@router.patch("/watchlists/{wid}", tags=["Watchlists"])
def rename_wl(wid: str, body: WatchlistIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    w = _own_wl(db, user, wid)
    w.name = body.name
    db.commit()
    return _wl_out(w)


@router.delete("/watchlists/{wid}", status_code=204, tags=["Watchlists"])
def delete_wl(wid: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    db.delete(_own_wl(db, user, wid))
    db.commit()


@router.post("/watchlists/{wid}/items", status_code=201, tags=["Watchlists"])
def add_item(wid: str, body: WatchItemIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    w = _own_wl(db, user, wid)
    sym = body.symbol.upper().strip()
    market.check_symbol(sym)
    if any(i.symbol == sym for i in w.items):
        raise HTTPException(400, f"{sym} is already in this watchlist")
    w.items.append(WatchlistItem(symbol=sym))
    db.commit()
    return _wl_out(w)


@router.delete("/watchlists/{wid}/items/{symbol}", tags=["Watchlists"])
def remove_item(wid: str, symbol: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    w = _own_wl(db, user, wid)
    w.items = [i for i in w.items if i.symbol != symbol.upper()]
    db.commit()
    return _wl_out(w)


# ------------------------------------------------------------------ paper trading
@router.post("/paper-trading/orders", response_model=OrderOut, status_code=201, tags=["Paper Trading"])
def create_order(body: OrderIn, request: Request, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """Place a simulated BUY/SELL order. Virtual funds only."""
    limit(request, "order", 30)
    return trading.place_order(db, user, body)


@router.get("/paper-trading/orders", response_model=list[OrderOut], tags=["Paper Trading"])
def list_orders(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    trading.process_pending(db, user)
    pf = trading.get_portfolio(db, user)
    return db.execute(select(Order).where(Order.portfolio_id == pf.id).order_by(Order.created_at.desc()).limit(200)).scalars().all()


@router.post("/paper-trading/orders/{oid}/cancel", response_model=OrderOut, tags=["Paper Trading"])
def cancel_order(oid: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return trading.cancel(db, user, oid)


@router.post("/paper-trading/reset", tags=["Paper Trading"])
def reset(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    pf = trading.get_portfolio(db, user)
    db.query(Order).filter_by(portfolio_id=pf.id).delete()
    pf.holdings.clear()
    pf.cash_balance = pf.initial_capital
    pf.realised_pnl = 0
    db.commit()
    return {"ok": True}


# ------------------------------------------------------------------ portfolio & risk
@router.get("/portfolio", tags=["Portfolio"])
def portfolio(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    trading.process_pending(db, user)
    pv = trading.portfolio_view(db, user)
    if pv["holdings"]:
        w = pd.Series({h["symbol"]: h["value"] for h in pv["holdings"]})
        pv["diversification_score"] = risk.diversification_score(w, {s: (universe.info(s) or {}).get("sector", "Other") for s in w.index})
        closes = pd.concat({h["symbol"]: market.history(h["symbol"], 60)[0]["close"] * h["quantity"] for h in pv["holdings"]}, axis=1)
        series = closes.sum(axis=1).tail(30)
        pv["holdings_history"] = [{"time": t.strftime("%Y-%m-%d"), "value": round(float(v) + pv["cash"], 2)} for t, v in series.items()]
        top = max(pv["holdings"], key=lambda h: h["weight"])
        pv["concentration_warning"] = (f"{top['symbol']} makes up {top['weight']}% of your holdings — consider whether one stock "
                                       "dominates your portfolio.") if top["weight"] > 40 else None
    else:
        pv.update(diversification_score=0, holdings_history=[], concentration_warning=None)
    return pv


@router.get("/risk/portfolio", tags=["Risk"])
def portfolio_risk(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    pv = trading.portfolio_view(db, user)
    rk = assistant.portfolio_risk(pv)
    if not rk:
        return {"score": None, "band": None, "factors": [], "explanation": "Add holdings to compute a portfolio risk score.",
                "drawdown_series": []}
    w = pd.Series({h["symbol"]: h["value"] for h in pv["holdings"]})
    rets = pd.concat({s: market.history(s, 300)[0]["close"].pct_change() for s in w.index}, axis=1).dropna().tail(250)
    eq = (1 + rets @ (w / w.sum())).cumprod()
    dd = (eq / eq.cummax() - 1) * 100
    rk["drawdown_series"] = [{"time": t.strftime("%Y-%m-%d"), "value": round(float(v), 2)} for t, v in dd.tail(120).items()]
    return rk


@router.post("/risk/stop-loss", tags=["Risk"])
def stop_loss(body: StopLossIn):
    df, _ = market.history(body.symbol.upper(), 300)
    atr = technical.snapshot(df)["atr14"]
    return risk.stop_loss(body.entry, atr, body.capital, body.risk_pct, body.tolerance, body.reward_multiple)


# ------------------------------------------------------------------ alerts
def _alert_out(a: Alert) -> dict:
    return {"id": a.id, "symbol": a.symbol, "kind": a.kind, "value": a.value, "triggered": a.triggered,
            "message": a.message, "created_at": a.created_at}


@router.get("/alerts", tags=["Alerts"])
def list_alerts(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return [_alert_out(a) for a in alert_svc.evaluate(db, user.id)]


@router.post("/alerts", status_code=201, tags=["Alerts"])
def create_alert(body: AlertIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    kind = body.kind.upper()
    if kind not in alert_svc.KINDS:
        raise HTTPException(400, f"Unknown alert type. Use one of {sorted(alert_svc.KINDS)}")
    market.check_symbol(body.symbol.upper())
    a = Alert(user_id=user.id, symbol=body.symbol.upper(), kind=kind, value=body.value)
    db.add(a)
    db.commit()
    return _alert_out(a)


@router.delete("/alerts/{aid}", status_code=204, tags=["Alerts"])
def delete_alert(aid: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    a = db.get(Alert, aid)
    if not a or a.user_id != user.id:
        raise HTTPException(404, "Alert not found")
    db.delete(a)
    db.commit()


# ------------------------------------------------------------------ assistant
def _conv_out(c: AIConversation, full=False) -> dict:
    out = {"id": c.id, "title": c.title, "updated_at": c.updated_at}
    if full:
        out["messages"] = [{"role": m.role, "content": m.content, "created_at": m.created_at} for m in c.messages]
    return out


@router.get("/assistant/conversations", tags=["AI Assistant"])
def conversations(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    cs = db.query(AIConversation).filter_by(user_id=user.id).order_by(AIConversation.updated_at.desc()).all()
    return [_conv_out(c) for c in cs]


@router.get("/assistant/conversations/{cid}", tags=["AI Assistant"])
def conversation(cid: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    c = db.get(AIConversation, cid)
    if not c or c.user_id != user.id:
        raise HTTPException(404, "Conversation not found")
    return _conv_out(c, True)


@router.delete("/assistant/conversations/{cid}", status_code=204, tags=["AI Assistant"])
def delete_conversation(cid: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    c = db.get(AIConversation, cid)
    if not c or c.user_id != user.id:
        raise HTTPException(404, "Conversation not found")
    db.delete(c)
    db.commit()


@router.post("/assistant", tags=["AI Assistant"])
def ask(body: ChatIn, request: Request, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    limit(request, "assistant", 30)
    c = db.get(AIConversation, body.conversation_id) if body.conversation_id else None
    if c is None or c.user_id != user.id:
        c = AIConversation(user_id=user.id, title=body.message[:60])
        db.add(c)
        db.flush()
    history = [{"role": m.role, "content": m.content} for m in c.messages]
    reply = assistant.answer(user, db, body.message, history)
    c.messages.append(AIMessage(role="user", content=body.message))
    c.messages.append(AIMessage(role="assistant", content=reply))
    c.title = c.title or body.message[:60]
    db.commit()
    return {"conversation_id": c.id, "reply": reply}
