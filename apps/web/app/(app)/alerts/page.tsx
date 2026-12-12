"use client";
import clsx from "clsx";
import { useState } from "react";
import { Bell, Trash2 } from "lucide-react";
import { api } from "@/lib/api";
import { Card, Empty, PageHeader, Skeleton, toast, useApi } from "@/components/ui";

const KINDS: Record<string, string> = {
  PRICE_ABOVE: "Price rises above (₹)", PRICE_BELOW: "Price falls below (₹)", PCT_CHANGE: "Daily move of at least (%)",
  RSI_ABOVE: "RSI rises above", RSI_BELOW: "RSI falls below", TREND_BULLISH: "AI trend turns BULLISH", TREND_BEARISH: "AI trend turns BEARISH",
};

export default function Alerts() {
  const alerts = useApi<any[]>("/alerts");
  const stocks = useApi<any[]>("/stocks");
  const [f, setF] = useState({ symbol: "INFY", kind: "PRICE_ABOVE", value: "" });
  const create = async () => {
    try { await api("/alerts", { body: { ...f, value: +f.value || 0 } }); toast("Alert created"); alerts.reload(); } catch (e: any) { toast(e.message, "err"); }
  };
  const del = async (id: string) => { await api(`/alerts/${id}`, { method: "DELETE" }); alerts.reload(); };
  return (
    <div>
      <PageHeader title="Alerts" sub="Price, % change, RSI and AI-trend alerts — checked every time you open this page" />
      <div className="grid gap-4 lg:grid-cols-[360px_1fr]">
        <Card title="New alert">
          <label className="label">Symbol</label>
          <select className="input" value={f.symbol} onChange={(e) => setF({ ...f, symbol: e.target.value })}>{stocks.data?.map((s) => <option key={s.symbol}>{s.symbol}</option>)}</select>
          <label className="label">Condition</label>
          <select className="input" value={f.kind} onChange={(e) => setF({ ...f, kind: e.target.value })}>{Object.entries(KINDS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select>
          {!f.kind.startsWith("TREND") && <><label className="label">Value</label><input className="input" type="number" value={f.value} onChange={(e) => setF({ ...f, value: e.target.value })} /></>}
          <button className="btn mt-4 w-full" onClick={create}><Bell size={16} />Create alert</button>
        </Card>
        <Card title="Your alerts">
          {!alerts.data ? <Skeleton rows={4} /> : alerts.data.length === 0 ? <Empty>No alerts yet.</Empty> : (
            <div className="space-y-2">{alerts.data.map((a) => (
              <div key={a.id} className={clsx("flex items-center gap-3 rounded-lg border p-3", a.triggered ? "border-up/40 bg-up/10" : "border-line")}>
                <Bell size={16} className={a.triggered ? "text-up" : "text-muted"} />
                <div className="flex-1 text-sm"><b>{a.symbol}</b> · {KINDS[a.kind]} {!a.kind.startsWith("TREND") && a.value}
                  {a.triggered && <div className="text-up">Triggered: {a.message}</div>}</div>
                <span className={clsx("pill", a.triggered ? "bg-up/15 text-up" : "bg-muted/15 text-muted")}>{a.triggered ? "TRIGGERED" : "WATCHING"}</span>
                <button className="text-muted hover:text-down" onClick={() => del(a.id)}><Trash2 size={15} /></button>
              </div>))}</div>)}
        </Card>
      </div>
    </div>
  );
}
