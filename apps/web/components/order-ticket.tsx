"use client";
import clsx from "clsx";
import { useEffect, useRef, useState } from "react";
import { api, inr } from "@/lib/api";
import { toast } from "./ui";
import { SearchResults, useSymbolSearch } from "./symbol-search";

export function OrderTicket({ symbol: initial, onDone }: { symbol?: string; onDone?: () => void }) {
  const [symbol, setSymbol] = useState(initial || "INFY");
  const [side, setSide] = useState<"BUY" | "SELL">("BUY");
  const [type, setType] = useState<"MARKET" | "LIMIT">("MARKET");
  const [qty, setQty] = useState("10");
  const [limit, setLimit] = useState("");
  const [sl, setSl] = useState("");
  const [tg, setTg] = useState("");
  const [quote, setQuote] = useState<any>(null);
  const [cash, setCash] = useState<number | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [find, setFind] = useState("");
  const [picking, setPicking] = useState(false);
  const [quoteErr, setQuoteErr] = useState("");
  const [quoteLoading, setQuoteLoading] = useState(false);
  const search = useSymbolSearch(find, { stocksOnly: true });
  const pickBox = useRef<HTMLDivElement>(null);

  useEffect(() => { if (initial) setSymbol(initial.toUpperCase()); }, [initial]);
  useEffect(() => { api("/portfolio").then((p) => setCash(p.cash)).catch(() => {}); }, []);
  useEffect(() => {
    let alive = true;
    setQuote(null); setQuoteErr(""); setQuoteLoading(true);
    api(`/stocks/${encodeURIComponent(symbol)}`)
      .then((d) => alive && setQuote(d))
      .catch((e) => alive && setQuoteErr(e.message))
      .finally(() => alive && setQuoteLoading(false));
    return () => { alive = false; };
  }, [symbol]);
  useEffect(() => {
    const h = (e: MouseEvent | TouchEvent) => { if (pickBox.current && !pickBox.current.contains(e.target as Node)) setPicking(false); };
    document.addEventListener("mousedown", h);
    document.addEventListener("touchstart", h);
    return () => { document.removeEventListener("mousedown", h); document.removeEventListener("touchstart", h); };
  }, []);
  const pick = (s: string) => { setSymbol(s.toUpperCase()); setFind(""); setPicking(false); setErr(""); };

  const q = parseInt(qty || "0", 10);
  const price = type === "LIMIT" && limit ? parseFloat(limit) : quote?.price || 0;
  const cost = q > 0 ? q * price : 0;
  const rr = sl && tg && price ? ((parseFloat(tg) - price) / (price - parseFloat(sl))) : null;

  const submit = async () => {
    setErr("");
    if (!quote) { setErr(quoteErr || "Wait for the price to load, or pick a stock from the search."); return; }
    if (!(q > 0)) { setErr("Enter a quantity of at least 1."); return; }
    setBusy(true);
    try {
      const o = await api("/paper-trading/orders", { body: {
        symbol, side, order_type: type, quantity: q,
        limit_price: type === "LIMIT" ? parseFloat(limit) : null,
        stop_loss: sl ? parseFloat(sl) : null, target: tg ? parseFloat(tg) : null } });
      toast(o.status === "FILLED" ? `${side} ${q} ${symbol} filled at ${inr(o.price)}` : `${type} order placed — ${o.note}`);
      api("/portfolio").then((p) => setCash(p.cash)).catch(() => {});
      onDone?.();
    } catch (e: any) { setErr(e.message); toast(e.message, "err"); } finally { setBusy(false); }
  };

  return (
    <div className="card">
      <div className="card-title"><span>Order ticket</span><span className="pill bg-warn/15 text-warn">VIRTUAL MONEY</span></div>
      <div className="grid grid-cols-2 gap-2">
        {(["BUY", "SELL"] as const).map((s) => (
          <button key={s} onClick={() => setSide(s)} className={clsx("rounded-lg py-2 text-sm font-bold", side === s ? (s === "BUY" ? "bg-up text-white" : "bg-down text-white") : "border border-line text-muted")}>{s}</button>
        ))}
      </div>
      <label className="label">Symbol</label>
      <div ref={pickBox} className="relative">
        <input className="input" type="search" autoComplete="off" autoCorrect="off" autoCapitalize="characters" spellCheck={false}
          aria-label="Stock to trade" enterKeyHint="search"
          placeholder={`${symbol}${quote?.name ? " — " + quote.name : ""} · type to change`}
          value={find} onFocus={() => setPicking(true)}
          onChange={(e) => { setFind(e.target.value); setPicking(true); }}
          onKeyDown={(e) => {
            if (e.key === "Enter") { e.preventDefault(); if (search.res[0]) pick(search.res[0].symbol); else if (find.trim() && !search.loading) pick(find.trim()); }
            if (e.key === "Escape") setPicking(false);
          }} />
        {picking && <SearchResults q={find} res={search.res} loading={search.loading} error={search.error} onPick={pick} />}
      </div>
      <div className="mt-1 text-xs">
        <b>{symbol}</b>{quote?.name ? ` — ${quote.name}` : ""}{" · "}
        {quoteLoading ? <span className="text-muted">loading price…</span>
          : quote ? <span className="text-muted">Last price {inr(quote.price)} · {quote.data_mode}</span>
          : <span className="text-down">{quoteErr || "Price unavailable"}</span>}
      </div>
      <div className="grid grid-cols-2 gap-2">
        <div><label className="label">Order type</label>
          <select className="input" value={type} onChange={(e) => setType(e.target.value as any)}><option>MARKET</option><option>LIMIT</option></select></div>
        <div><label className="label">Quantity</label><input className="input" type="number" min={1} value={qty} onChange={(e) => setQty(e.target.value)} /></div>
      </div>
      {type === "LIMIT" && (<><label className="label">Limit price (₹)</label><input className="input" type="number" step="0.05" value={limit} onChange={(e) => setLimit(e.target.value)} placeholder={quote?.price?.toString()} /></>)}
      {side === "BUY" && (
        <div className="grid grid-cols-2 gap-2">
          <div><label className="label">Stop-loss (optional)</label><input className="input" type="number" step="0.05" value={sl} onChange={(e) => setSl(e.target.value)} /></div>
          <div><label className="label">Target (optional)</label><input className="input" type="number" step="0.05" value={tg} onChange={(e) => setTg(e.target.value)} /></div>
        </div>
      )}
      <div className="mt-4 space-y-1 rounded-lg bg-panel2 p-3 text-sm">
        <div className="flex justify-between"><span className="text-muted">Estimated {side === "BUY" ? "cost" : "proceeds"}</span><b>{inr(cost)}</b></div>
        <div className="flex justify-between"><span className="text-muted">Available cash</span><span>{inr(cash)}</span></div>
        {rr != null && isFinite(rr) && rr > 0 && <div className="flex justify-between"><span className="text-muted">Risk / reward</span><span>1 : {rr.toFixed(2)}</span></div>}
      </div>
      {err && <p className="mt-2 text-sm text-down">{err}</p>}
      <button onClick={submit} disabled={busy || !q} className={clsx("btn mt-3 w-full py-2.5", side === "BUY" ? "!bg-up" : "!bg-down")}>
        {busy ? "Placing…" : `Place ${side} order`}
      </button>
      <p className="mt-2 text-xs italic text-muted">Simulated execution with virtual funds. No real money is used.</p>
    </div>
  );
}
