"use client";
import clsx from "clsx";
import Link from "next/link";
import { inr, pct } from "@/lib/api";
import { Bar, Card, Empty, ErrorBox, PageHeader, Skeleton, Stat, useApi } from "@/components/ui";
import { Donut, ValueArea } from "@/components/charts";

export default function Portfolio() {
  const { data: p, error, reload } = useApi<any>("/portfolio");
  const risk = useApi<any>("/risk/portfolio");
  if (error) return <ErrorBox msg={error} retry={reload} />;
  if (!p) return <Skeleton rows={10} h="h-10" />;
  return (
    <div>
      <PageHeader title="Portfolio" sub="Recomputed from the trade ledger on every price update · SIMULATED" />
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-5">
        <Stat label="Total investment" value={inr(p.invested, 0)} />
        <Stat label="Current value" value={inr(p.holdings_value, 0)} />
        <Stat label="Unrealised P&L" value={inr(p.unrealised_pnl, 0)} tone={p.unrealised_pnl >= 0 ? "up" : "down"} sub={`Realised ${inr(p.realised_pnl, 0)}`} />
        <Stat label="Today's P&L" value={inr(p.today_pnl, 0)} tone={p.today_pnl >= 0 ? "up" : "down"} />
        <Stat label="Return" value={pct(p.return_pct)} tone={p.return_pct >= 0 ? "up" : "down"} sub={`Account ${pct(p.account_return_pct)} · cash ${inr(p.cash, 0)}`} />
      </div>
      {p.holdings.length === 0 ? <div className="mt-4"><Empty>No holdings yet. <Link href="/paper-trading" className="text-accent">Place a paper trade →</Link></Empty></div> : (
        <div className="mt-4 grid gap-4 xl:grid-cols-3">
          <div className="space-y-4 xl:col-span-2">
            <Card title="Holdings">
              <div className="overflow-x-auto"><table className="tbl">
                <thead><tr><th>Symbol</th><th className="text-right">Qty</th><th className="text-right">Avg price</th><th className="text-right">LTP</th><th className="text-right">Value</th><th className="text-right">P&L</th><th className="text-right">Return</th><th className="text-right">Weight</th></tr></thead>
                <tbody>{p.holdings.map((h: any) => (
                  <tr key={h.symbol}><td><Link href={`/stocks/${h.symbol}`} className="font-semibold hover:text-accent">{h.symbol}</Link><div className="text-[11px] text-muted">{h.sector}</div></td>
                    <td className="text-right">{h.quantity}</td><td className="text-right">{inr(h.avg_price)}</td><td className="text-right">{inr(h.ltp)}</td><td className="text-right">{inr(h.value, 0)}</td>
                    <td className={clsx("text-right", h.pnl >= 0 ? "text-up" : "text-down")}>{inr(h.pnl, 0)}</td><td className={clsx("text-right", h.pnl_pct >= 0 ? "text-up" : "text-down")}>{pct(h.pnl_pct)}</td>
                    <td className="text-right">{h.weight}%</td></tr>))}
                </tbody></table></div>
            </Card>
            <Card title="Account value — last 30 days (current holdings + cash)"><ValueArea data={p.holdings_history} fmt={(v) => "₹" + Math.round(v).toLocaleString("en-IN")} color="#22c55e" /></Card>
          </div>
          <div className="space-y-4">
            <Card title="Sector allocation"><Donut data={p.sector_allocation.map((s: any) => ({ name: s.sector, value: s.pct }))} /></Card>
            <Card title="Portfolio intelligence">
              <div className="flex justify-between text-sm"><span>Diversification score</span><b>{p.diversification_score} / 100</b></div>
              <div className="mb-3 mt-1"><Bar value={p.diversification_score} tone={p.diversification_score > 60 ? "up" : p.diversification_score > 35 ? "warn" : "down"} /></div>
              <div className="flex justify-between text-sm"><span>Portfolio risk</span><b>{risk.data?.score ?? "—"} / 100</b></div>
              <div className="mb-3 mt-1"><Bar value={risk.data?.score || 0} tone={(risk.data?.score || 0) > 60 ? "down" : (risk.data?.score || 0) > 30 ? "warn" : "up"} /></div>
              <p className="text-sm text-muted">{p.concentration_warning || "No single stock dominates your portfolio."}</p>
              {p.sector_allocation[0] && <p className="mt-2 text-sm text-muted">Largest sector: {p.sector_allocation[0].sector} ({p.sector_allocation[0].pct}%). {p.sector_allocation[0].pct > 40 ? "Adding exposure to other sectors may improve diversification." : ""}</p>}
              <Link href="/risk" className="mt-3 inline-block text-xs text-accent">See full risk breakdown →</Link>
            </Card>
          </div>
        </div>
      )}
    </div>
  );
}
