"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { Save, Trash2 } from "lucide-react";
import { api, compact, inr, pct } from "@/lib/api";
import { Card, Change, Empty, PageHeader, Skeleton, TrendPill, toast, useApi } from "@/components/ui";

type F = Record<string, any>;
const EMPTY: F = { sector: "", trend: "", rsi_min: "", rsi_max: "", vol_min: "", vol_max: "", change_min: "", change_max: "", price_min: "", price_max: "", near_52w_high: false };
const PRESETS: Record<string, F> = {
  "Momentum (RSI 50–70, bullish)": { ...EMPTY, rsi_min: 50, rsi_max: 70, trend: "BULLISH" },
  "Oversold (RSI < 35)": { ...EMPTY, rsi_max: 35 },
  "Low volatility (< 22%)": { ...EMPTY, vol_max: 22 },
  "Near 52-week high": { ...EMPTY, near_52w_high: true },
};

export default function Screener() {
  const sectors = useApi<string[]>("/sectors");
  const [f, setF] = useState<F>(EMPTY);
  const [rows, setRows] = useState<any[] | null>(null);
  const [busy, setBusy] = useState(false);
  const [saved, setSaved] = useState<Record<string, F>>({});
  useEffect(() => { try { setSaved(JSON.parse(localStorage.getItem("stx_screens") || "{}")); } catch {} run(EMPTY); }, []);
  const persist = (s: Record<string, F>) => { setSaved(s); try { localStorage.setItem("stx_screens", JSON.stringify(s)); } catch {} };

  async function run(ff = f) {
    setBusy(true);
    const body: F = {};
    for (const [k, v] of Object.entries(ff)) body[k] = v === "" ? null : v;
    try { setRows(await api("/screener", { body })); } catch (e: any) { toast(e.message, "err"); } finally { setBusy(false); }
  }
  const field = (k: string, label: string) => (
    <div><label className="label">{label}</label>
      <div className="flex gap-1"><input className="input" placeholder="min" type="number" value={f[k + "_min"]} onChange={(e) => setF({ ...f, [k + "_min"]: e.target.value === "" ? "" : +e.target.value })} />
        <input className="input" placeholder="max" type="number" value={f[k + "_max"]} onChange={(e) => setF({ ...f, [k + "_max"]: e.target.value === "" ? "" : +e.target.value })} /></div></div>);

  return (
    <div>
      <PageHeader title="Stock Screener" sub="Combine filters to find matching stocks" />
      <div className="grid gap-4 lg:grid-cols-[320px_1fr]">
        <Card title="Filters">
          <label className="label">Sector</label>
          <select className="input" value={f.sector} onChange={(e) => setF({ ...f, sector: e.target.value })}><option value="">Any</option>{sectors.data?.map((s) => <option key={s}>{s}</option>)}</select>
          <label className="label">Technical trend</label>
          <select className="input" value={f.trend} onChange={(e) => setF({ ...f, trend: e.target.value })}><option value="">Any</option><option>BULLISH</option><option>NEUTRAL</option><option>BEARISH</option></select>
          {field("rsi", "RSI (14)")}{field("vol", "Volatility % (annualised)")}{field("change", "1-month change %")}{field("price", "Price (₹)")}
          <label className="mt-3 flex items-center gap-2 text-sm"><input type="checkbox" checked={f.near_52w_high} onChange={(e) => setF({ ...f, near_52w_high: e.target.checked })} />Within 5% of 52-week high</label>
          <div className="mt-4 flex gap-2"><button className="btn flex-1" onClick={() => run()} disabled={busy}>{busy ? "Running…" : "Run screen"}</button>
            <button className="btn-ghost" title="Save screen" onClick={() => { const n = prompt("Name this screen"); if (n) { persist({ ...saved, [n]: f }); toast("Screen saved"); } }}><Save size={15} /></button>
            <button className="btn-ghost" onClick={() => { setF(EMPTY); run(EMPTY); }}>Reset</button></div>
          <div className="mt-5 text-xs font-semibold text-muted">PRESETS</div>
          {Object.entries(PRESETS).map(([n, p]) => <button key={n} className="mt-1 block w-full rounded-md px-2 py-1 text-left text-sm hover:bg-panel2" onClick={() => { setF(p); run(p); }}>{n}</button>)}
          {Object.keys(saved).length > 0 && <div className="mt-4 text-xs font-semibold text-muted">SAVED SCREENS</div>}
          {Object.entries(saved).map(([n, p]) => (
            <div key={n} className="flex items-center"><button className="flex-1 rounded-md px-2 py-1 text-left text-sm hover:bg-panel2" onClick={() => { setF(p); run(p); }}>{n}</button>
              <button className="text-muted hover:text-down" onClick={() => { const s = { ...saved }; delete s[n]; persist(s); }}><Trash2 size={14} /></button></div>))}
        </Card>
        <Card title={rows ? `${rows.length} matching stocks` : "Results"}>
          {!rows ? <Skeleton rows={8} /> : rows.length === 0 ? <Empty>No stocks match these filters.</Empty> : (
            <div className="overflow-x-auto"><table className="tbl">
              <thead><tr><th>Symbol</th><th>Sector</th><th className="text-right">Price</th><th className="text-right">Day</th><th className="text-right">1M</th><th className="text-right">RSI</th><th className="text-right">Volatility</th><th className="text-right">From 52W high</th><th className="text-right">Avg vol</th><th>Trend</th></tr></thead>
              <tbody>{rows.map((r) => (
                <tr key={r.symbol}><td><Link href={`/stocks/${r.symbol}`} className="font-semibold hover:text-accent">{r.symbol}</Link></td>
                  <td className="text-muted">{r.sector}</td><td className="text-right">{inr(r.price)}</td><td className="text-right"><Change v={r.change_pct} /></td>
                  <td className="text-right">{pct(r.change_1m)}</td><td className="text-right">{r.rsi14?.toFixed(1)}</td><td className="text-right">{r.volatility}%</td>
                  <td className="text-right">{pct(r.pct_from_52w_high, 1)}</td><td className="text-right">{compact(r.avg_volume)}</td><td><TrendPill trend={r.trend} /></td></tr>))}
              </tbody></table></div>)}
        </Card>
      </div>
    </div>
  );
}
