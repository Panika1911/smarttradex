"use client";
import clsx from "clsx";
import Link from "next/link";
import { useEffect, useState } from "react";
import { Pencil, Plus, Trash2, X } from "lucide-react";
import { api, compact, inr } from "@/lib/api";
import { Bar, Card, Change, Empty, ErrorBox, PageHeader, Skeleton, TrendPill, toast, useApi } from "@/components/ui";

export default function WatchlistPage() {
  const wl = useApi<any[]>("/watchlists");
  const stocks = useApi<any[]>("/stocks");
  const [active, setActive] = useState<string | null>(null);
  const [add, setAdd] = useState("");
  useEffect(() => { if (wl.data?.length && !wl.data.find((w) => w.id === active)) setActive(wl.data[0].id); }, [wl.data, active]);
  const cur = wl.data?.find((w) => w.id === active);

  const run = async (fn: () => Promise<any>, ok?: string) => {
    try { await fn(); ok && toast(ok); wl.reload(); } catch (e: any) { toast(e.message, "err"); }
  };
  const create = () => { const n = prompt("Watchlist name (e.g. IT Stocks, Banking, Long Term)"); if (n) run(() => api("/watchlists", { body: { name: n } }), "Watchlist created"); };
  const rename = () => { const n = prompt("New name", cur?.name); if (n && cur) run(() => api(`/watchlists/${cur.id}`, { method: "PATCH", body: { name: n } }), "Renamed"); };
  const remove = () => { if (cur && confirm(`Delete watchlist "${cur.name}"?`)) run(() => api(`/watchlists/${cur.id}`, { method: "DELETE" }), "Deleted"); };
  const addItem = () => { if (add && cur) run(() => api(`/watchlists/${cur.id}/items`, { body: { symbol: add } }), `${add} added`).then(() => setAdd("")); };
  const removeItem = (s: string) => cur && run(() => api(`/watchlists/${cur.id}/items/${s}`, { method: "DELETE" }), `${s} removed`);

  return (
    <div>
      <PageHeader title="Watchlists" sub="Track stocks with a live technical snapshot and AI score" right={<button className="btn" onClick={create}><Plus size={16} />New watchlist</button>} />
      {wl.error && <ErrorBox msg={wl.error} retry={wl.reload} />}
      <div className="mb-4 flex flex-wrap gap-1 border-b border-line">
        {wl.data?.map((w) => (
          <button key={w.id} onClick={() => setActive(w.id)} className={clsx("px-3 py-2 text-sm", active === w.id ? "border-b-2 border-accent font-semibold" : "text-muted")}>{w.name} ({w.items.length})</button>
        ))}
      </div>
      {!wl.data ? <Skeleton rows={6} /> : !cur ? <Empty>No watchlists yet.</Empty> : (
        <Card title={cur.name} right={<div className="flex gap-2">
          <button className="btn-ghost py-1" onClick={rename}><Pencil size={14} />Rename</button>
          <button className="btn-ghost py-1 text-down" onClick={remove}><Trash2 size={14} />Delete</button></div>}>
          <div className="mb-3 flex gap-2">
            <select className="input max-w-xs" value={add} onChange={(e) => setAdd(e.target.value)}>
              <option value="">Add a stock…</option>
              {(stocks.data || []).filter((s) => !cur.items.some((i: any) => i.symbol === s.symbol)).map((s) => <option key={s.symbol} value={s.symbol}>{s.symbol} — {s.name}</option>)}
            </select>
            <button className="btn" disabled={!add} onClick={addItem}><Plus size={16} />Add</button>
          </div>
          {cur.items.length === 0 ? <Empty>This watchlist is empty — add a stock above.</Empty> : (
            <div className="overflow-x-auto">
              <table className="tbl">
                <thead><tr><th>Symbol</th><th className="text-right">Price</th><th className="text-right">Change</th><th className="text-right">Volume</th><th className="text-right">RSI 14</th><th>Trend</th><th>AI score (bullish %)</th><th /></tr></thead>
                <tbody>{cur.items.map((r: any) => (
                  <tr key={r.symbol}>
                    <td><Link href={`/stocks/${r.symbol}`} className="font-semibold hover:text-accent">{r.symbol}</Link><div className="text-[11px] text-muted">{r.name}</div></td>
                    <td className="text-right">{inr(r.price)}</td><td className="text-right"><Change v={r.change_pct} /></td>
                    <td className="text-right">{compact(r.volume)}</td><td className="text-right">{r.rsi14?.toFixed(1)}</td>
                    <td><TrendPill trend={r.trend} /></td>
                    <td><div className="flex items-center gap-2"><div className="w-24"><Bar value={r.ai_score} /></div>{r.ai_score.toFixed(0)}</div></td>
                    <td><button className="text-muted hover:text-down" title="Remove" onClick={() => removeItem(r.symbol)}><X size={16} /></button></td>
                  </tr>))}
                </tbody>
              </table>
            </div>
          )}
        </Card>
      )}
    </div>
  );
}
