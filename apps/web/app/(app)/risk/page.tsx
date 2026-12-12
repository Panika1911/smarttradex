"use client";
import clsx from "clsx";
import Link from "next/link";
import { useEffect, useState } from "react";
import { api, inr, num, pct } from "@/lib/api";
import { Bar, Card, Disclaimer, Empty, PageHeader, RiskPill, Skeleton, toast, useApi } from "@/components/ui";
import { ValueArea } from "@/components/charts";

function Gauge({ score }: { score: number }) {
  const a = Math.PI * (1 - score / 100);
  const x = 150 + 110 * Math.cos(a), y = 150 - 110 * Math.sin(a);
  const color = score <= 30 ? "#22c55e" : score <= 60 ? "#f59e0b" : score <= 80 ? "#f97316" : "#ef4444";
  return (
    <svg viewBox="0 0 300 175" className="mx-auto w-full max-w-xs">
      <path d="M40 150 A110 110 0 0 1 260 150" fill="none" stroke="rgb(var(--panel2))" strokeWidth="24" strokeLinecap="round" />
      <path d={`M40 150 A110 110 0 0 1 ${x} ${y}`} fill="none" stroke={color} strokeWidth="24" strokeLinecap="round" />
      <text x="150" y="135" textAnchor="middle" fontSize="48" fontWeight="700" fill="currentColor">{score}</text>
      <text x="150" y="162" textAnchor="middle" fontSize="13" fill="rgb(var(--muted))">out of 100</text>
    </svg>
  );
}

function StopLossCalc() {
  const stocks = useApi<any[]>("/stocks");
  const [f, setF] = useState({ symbol: "INFY", entry: "", capital: "200000", risk_pct: "1", tolerance: "moderate", reward_multiple: "1.6" });
  const [r, setR] = useState<any>(null);
  useEffect(() => { api(`/stocks/${f.symbol}`).then((q) => setF((x) => ({ ...x, entry: String(q.price) }))).catch(() => {}); }, [f.symbol]);
  const calc = async () => {
    try { setR(await api("/risk/stop-loss", { body: { ...f, entry: +f.entry, capital: +f.capital, risk_pct: +f.risk_pct, reward_multiple: +f.reward_multiple } })); }
    catch (e: any) { toast(e.message, "err"); }
  };
  return (
    <Card title="Stop-loss & target calculator">
      <div className="grid gap-x-3 sm:grid-cols-2">
        <div><label className="label">Symbol</label><select className="input" value={f.symbol} onChange={(e) => setF({ ...f, symbol: e.target.value })}>{stocks.data?.map((s) => <option key={s.symbol}>{s.symbol}</option>)}</select></div>
        <div><label className="label">Entry price (₹)</label><input className="input" type="number" value={f.entry} onChange={(e) => setF({ ...f, entry: e.target.value })} /></div>
        <div><label className="label">Capital (₹)</label><input className="input" type="number" value={f.capital} onChange={(e) => setF({ ...f, capital: e.target.value })} /></div>
        <div><label className="label">Risk per trade (%)</label><input className="input" type="number" step="0.1" value={f.risk_pct} onChange={(e) => setF({ ...f, risk_pct: e.target.value })} /></div>
        <div><label className="label">Risk tolerance</label><select className="input" value={f.tolerance} onChange={(e) => setF({ ...f, tolerance: e.target.value })}><option value="conservative">Conservative (1.5 × ATR)</option><option value="moderate">Moderate (2 × ATR)</option><option value="aggressive">Aggressive (2.5 × ATR)</option></select></div>
        <div><label className="label">Reward multiple</label><input className="input" type="number" step="0.1" value={f.reward_multiple} onChange={(e) => setF({ ...f, reward_multiple: e.target.value })} /></div>
      </div>
      <button className="btn mt-4" onClick={calc}>Calculate</button>
      {r && <div className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-4">
        <div className="rounded-lg bg-panel2 p-3"><div className="text-xs text-muted">Suggested stop</div><div className="text-lg font-bold text-down">{inr(r.stop_loss)}</div><div className="text-[11px] text-muted">entry − {r.atr_multiple} × ATR ({num(r.atr)})</div></div>
        <div className="rounded-lg bg-panel2 p-3"><div className="text-xs text-muted">Target</div><div className="text-lg font-bold text-up">{inr(r.target)}</div></div>
        <div className="rounded-lg bg-panel2 p-3"><div className="text-xs text-muted">Risk / reward</div><div className="text-lg font-bold">{r.risk_reward}</div></div>
        <div className="rounded-lg bg-panel2 p-3"><div className="text-xs text-muted">Max quantity</div><div className="text-lg font-bold">{r.max_quantity}</div><div className="text-[11px] text-muted">risking {inr(r.capital_at_risk, 0)}</div></div>
      </div>}
      {r && <Disclaimer text={r.disclaimer} />}
    </Card>
  );
}

export default function Risk() {
  const { data: r, loading } = useApi<any>("/risk/portfolio");
  return (
    <div>
      <PageHeader title="Risk Analysis" sub="Smart Risk Score for your paper portfolio — an explainable composite of five factors" />
      {loading ? <Skeleton rows={8} h="h-10" /> : !r?.score && r?.score !== 0 ? <Empty>{r?.explanation} <Link href="/paper-trading" className="text-accent">Go to paper trading →</Link></Empty> : (
        <div className="grid gap-4 lg:grid-cols-[380px_1fr]">
          <Card title="Smart Risk Score">
            <Gauge score={r.score} />
            <div className="text-center"><RiskPill band={r.band} /></div>
            <div className="mt-3 flex justify-between text-[11px] text-muted"><span>Low 0–30</span><span>Medium 31–60</span><span>High 61–80</span><span>Very high 81–100</span></div>
            <p className="mt-3 text-sm">{r.explanation}</p>
            <p className="mt-2 text-sm text-muted">Diversification score: <b className="text-fg">{r.diversification}/100</b></p>
          </Card>
          <div className="space-y-4">
            <Card title="Contributing factors">
              <table className="tbl"><thead><tr><th>Factor</th><th className="text-right">Value</th><th className="text-right">Normalised</th><th className="text-right">Weight</th><th className="w-1/3">Weighted contribution</th></tr></thead>
                <tbody>{r.factors.map((f: any) => (
                  <tr key={f.key}><td>{f.label}</td>
                    <td className="text-right">{["concentration", "correlation"].includes(f.key) ? num(f.value, 2) : pct(f.value * 100).replace("+", "")}</td>
                    <td className="text-right">{f.normalised}</td><td className="text-right">{f.weight}</td>
                    <td><div className="flex items-center gap-2"><Bar value={f.contribution / 30 * 100} tone={f.normalised > 60 ? "down" : f.normalised > 30 ? "warn" : "up"} /><span className="w-8 text-right text-xs">{f.contribution}</span></div></td></tr>))}
                </tbody></table>
            </Card>
            <Card title="Portfolio drawdown (%) — last 120 trading days"><ValueArea data={r.drawdown_series} color="#ef4444" fmt={(v) => v.toFixed(1) + "%"} /></Card>
          </div>
        </div>
      )}
      <div className="mt-4"><StopLossCalc /></div>
    </div>
  );
}
