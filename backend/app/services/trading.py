"""Paper Trading Engine (report Listing 6.3).

Validated, atomic execution: the portfolio row is locked (SELECT ... FOR UPDATE on PostgreSQL) and
order + transaction + holding + cash changes are committed together. Money uses Decimal.
Prevents negative cash, overselling, invalid quantities and invalid prices.
"""
import threading
from decimal import ROUND_HALF_UP, Decimal

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Holding, Order, Portfolio, Transaction, User
from . import market

TWO = Decimal("0.01")
# per-user lock: serialises orders of one user even on SQLite (PostgreSQL also gets SELECT ... FOR UPDATE)
_user_locks: dict[str, threading.Lock] = {}
_guard = threading.Lock()


def _lock_for(user_id: str) -> threading.Lock:
    with _guard:
        return _user_locks.setdefault(user_id, threading.Lock())


def money(x) -> Decimal:
    return Decimal(str(x)).quantize(TWO, rounding=ROUND_HALF_UP)


def get_portfolio(db: Session, user: User, lock: bool = False) -> Portfolio:
    stmt = select(Portfolio).where(Portfolio.user_id == user.id)
    if lock:
        stmt = stmt.with_for_update()
    pf = db.execute(stmt).scalar_one_or_none()
    if pf is None:
        raise HTTPException(404, "Portfolio not found")
    return pf


def validate(req) -> None:
    if req.side not in ("BUY", "SELL"):
        raise HTTPException(400, "Side must be BUY or SELL")
    if req.order_type not in ("MARKET", "LIMIT"):
        raise HTTPException(400, "Order type must be MARKET or LIMIT")
    if req.quantity is None or req.quantity <= 0:
        raise HTTPException(400, "Quantity must be a positive whole number")
    if req.order_type == "LIMIT" and (req.limit_price is None or req.limit_price <= 0):
        raise HTTPException(400, "Limit price must be greater than zero")
    for name in ("stop_loss", "target"):
        v = getattr(req, name)
        if v is not None and v <= 0:
            raise HTTPException(400, f"{name.replace('_', ' ').title()} must be greater than zero")
    meta = market.check_symbol(req.symbol)  # 404 with a helpful message if the stock cannot be found
    if meta["exchange"] == "INDEX":
        raise HTTPException(400, f"{meta['name']} is an index and cannot be traded. Pick a stock instead.")


def _execute(db: Session, pf: Portfolio, order: Order, price: Decimal) -> Order:
    """Apply a fill to the (locked) portfolio. Raises 400 on rule violations."""
    qty = order.quantity
    cost = money(price * qty)
    holding = next((h for h in pf.holdings if h.symbol == order.symbol), None)
    if order.side == "BUY":
        if pf.cash_balance < cost:
            raise HTTPException(400, f"Insufficient virtual funds: need ₹{cost:,}, available ₹{pf.cash_balance:,}")
        pf.cash_balance = money(pf.cash_balance - cost)
        if holding:
            total = holding.avg_price * holding.quantity + cost
            holding.quantity += qty
            holding.avg_price = money(total / holding.quantity)
        else:
            pf.holdings.append(Holding(symbol=order.symbol, quantity=qty, avg_price=money(price)))
        amount = -cost
    else:
        if holding is None or holding.quantity < qty:
            held = holding.quantity if holding else 0
            raise HTTPException(400, f"Cannot sell more shares than held (held {held})")
        pnl = money((price - holding.avg_price) * qty)
        pf.cash_balance = money(pf.cash_balance + cost)
        pf.realised_pnl = money(pf.realised_pnl + pnl)
        order.realised_pnl = pnl
        holding.quantity -= qty
        if holding.quantity == 0:
            pf.holdings.remove(holding)  # delete-orphan removes the row
        amount = cost
    order.price = money(price)
    order.status = "FILLED"
    db.add(Transaction(order_id=order.id, amount=amount))
    return order


def place_order(db: Session, user: User, req) -> Order:
    req.symbol = req.symbol.upper().strip()
    validate(req)
    with _lock_for(user.id):
        db.expire_all()  # read the latest committed cash/holdings
        return _place(db, user, req)


def _place(db: Session, user: User, req) -> Order:
    q = market.quote(req.symbol)
    price = money(q["price"])
    pf = get_portfolio(db, user, lock=True)
    order = Order(portfolio_id=pf.id, symbol=req.symbol, side=req.side, order_type=req.order_type,
                  quantity=req.quantity, price=price, data_mode=q["data_mode"],
                  limit_price=money(req.limit_price) if req.limit_price else None,
                  stop_loss=money(req.stop_loss) if req.stop_loss else None,
                  target=money(req.target) if req.target else None)
    db.add(order)
    db.flush()
    try:
        if req.order_type == "LIMIT":
            lp = order.limit_price
            crosses = price <= lp if req.side == "BUY" else price >= lp
            if not crosses:
                # validated again when it fills
                if req.side == "BUY" and pf.cash_balance < money(lp * req.quantity):
                    raise HTTPException(400, "Insufficient virtual funds for this limit order")
                held = next((h.quantity for h in pf.holdings if h.symbol == req.symbol), 0)
                if req.side == "SELL" and held < req.quantity:
                    raise HTTPException(400, f"Cannot sell more shares than held (held {held})")
                order.price = lp
                order.status = "PENDING"
                order.note = f"Waiting for price to reach ₹{lp:,}"
                db.commit()
                return order
            price = min(price, lp) if req.side == "BUY" else max(price, lp)
        _execute(db, pf, order, price)
        db.commit()
    except HTTPException:
        db.rollback()  # ledger unchanged
        raise
    db.refresh(order)
    return order


def process_pending(db: Session, user: User) -> int:
    """Fill pending limit orders whose price has been reached, and trigger stop-loss / target exits."""
    with _lock_for(user.id):
        db.expire_all()
        return _process(db, user)


def _process(db: Session, user: User) -> int:
    pf = get_portfolio(db, user, lock=True)
    filled = 0
    pending = db.execute(select(Order).where(Order.portfolio_id == pf.id, Order.status == "PENDING")).scalars().all()
    for o in pending:
        price = money(market.quote(o.symbol)["price"])
        if (o.side == "BUY" and price <= o.limit_price) or (o.side == "SELL" and price >= o.limit_price):
            try:
                _execute(db, pf, o, o.limit_price)
                o.note = "Limit order filled"
                filled += 1
            except HTTPException as e:
                o.status, o.note = "REJECTED", str(e.detail)[:200]
    # stop-loss / target on open BUY positions
    for h in list(pf.holdings):
        last_buy = db.execute(select(Order).where(Order.portfolio_id == pf.id, Order.symbol == h.symbol,
                                                  Order.side == "BUY", Order.status == "FILLED")
                              .order_by(Order.created_at.desc())).scalars().first()
        if not last_buy or not (last_buy.stop_loss or last_buy.target):
            continue
        price = money(market.quote(h.symbol)["price"])
        reason = ("Stop-loss hit" if last_buy.stop_loss and price <= last_buy.stop_loss else
                  "Target reached" if last_buy.target and price >= last_buy.target else None)
        if reason:
            o = Order(portfolio_id=pf.id, symbol=h.symbol, side="SELL", order_type="MARKET", quantity=h.quantity,
                      price=price, note=f"{reason} (auto exit)")
            db.add(o)
            db.flush()
            _execute(db, pf, o, price)
            last_buy.stop_loss = last_buy.target = None
            filled += 1
    db.commit()
    return filled


def cancel(db: Session, user: User, order_id: str) -> Order:
    pf = get_portfolio(db, user)
    o = db.get(Order, order_id)
    if not o or o.portfolio_id != pf.id:
        raise HTTPException(404, "Order not found")
    if o.status != "PENDING":
        raise HTTPException(400, "Only pending orders can be cancelled")
    o.status, o.note = "CANCELLED", "Cancelled by user"
    db.commit()
    return o


def portfolio_view(db: Session, user: User) -> dict:
    from ..data import universe
    pf = get_portfolio(db, user)
    rows, invested, current, today = [], Decimal(0), Decimal(0), Decimal(0)
    for h in pf.holdings:
        q = market.quote(h.symbol)
        price = money(q["price"])
        inv = money(h.avg_price * h.quantity)
        val = money(price * h.quantity)
        invested += inv
        current += val
        today += money((price - money(q["prev_close"])) * h.quantity)
        rows.append({"symbol": h.symbol, "name": (universe.info(h.symbol) or {}).get("name", h.symbol),
                     "sector": (universe.info(h.symbol) or {}).get("sector", "Other"),
                     "quantity": h.quantity, "avg_price": float(h.avg_price), "ltp": float(price), "invested": float(inv),
                     "value": float(val), "pnl": float(val - inv), "pnl_pct": round(float((val - inv) / inv * 100), 2) if inv else 0,
                     "day_change_pct": q["change_pct"], "data_mode": q["data_mode"]})
    total_value = current + pf.cash_balance
    for r in rows:
        r["weight"] = round(r["value"] / float(current) * 100, 1) if current else 0
    sectors: dict[str, float] = {}
    for r in rows:
        sectors[r["sector"]] = sectors.get(r["sector"], 0) + r["value"]
    return {"cash": float(pf.cash_balance), "initial_capital": float(pf.initial_capital), "invested": float(invested),
            "holdings_value": float(current), "account_value": float(total_value),
            "unrealised_pnl": float(current - invested), "realised_pnl": float(pf.realised_pnl),
            "total_pnl": float(total_value - pf.initial_capital),
            "return_pct": round(float((current - invested) / invested * 100), 2) if invested else 0.0,
            "account_return_pct": round(float((total_value / pf.initial_capital - 1) * 100), 2),
            "today_pnl": float(today), "holdings": sorted(rows, key=lambda r: -r["value"]),
            "sector_allocation": [{"sector": k, "value": round(v, 2), "pct": round(v / float(current) * 100, 1)}
                                  for k, v in sorted(sectors.items(), key=lambda x: -x[1])] if current else []}
