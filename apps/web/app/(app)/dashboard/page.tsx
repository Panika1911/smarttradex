"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { api, inr, pct, compact, getUser } from "@/lib/api";
import { Card, Change, Disclaimer, ErrorBox, ModeBadge, PageHeader, Skeleton, TrendPill, useApi } from "@/components/ui";
import { Spark } from "@/components/charts";

function IndexCard({ q }: { q: any }) {
  const [hist, setHist] = useState<number[]>([]);
  useEffect(() => { api(`/stocks/${q.symbol}/history?days=40`).then((h) => setHist(h.rows.map((r: any) => r.close))).catch(() => {}); }, [q.symbol]);
  return (
    <Link href={`/stocks/${q.symbol}`} className="card block hover:border-accent/50">
      <div className="card-title"><span>{q.name}</span><ModeBadge mode={q.data_mode} /></div>
      <div className="text-2xl font-bold">{q.price.toLocaleString("en-IN", { maximumFractionDigits: 2 })}</div>
      <Change v={q.change_pct} className="text-sm" />
      <div className="mt-2">{hist.length ? <Spark data={hist} up={q.change_pct >= 0} /> : <div className="skeleton h-[50px]" />}</div>
    </Link>
  );
}

function MoverTable({ rows }: { rows: any[] }) {
  return (
    <table className="tbl"><tbody>
      {rows.map((r) => (
        <tr key={r.symbol}>
          <td><Link href={`/stocks/${r.symbol}`} className="font-semibold hover:text-accent">{r.symbol}</Link><div className="text-[11px] text-muted">{r.name}</div></td>
          <td className="text-right">{inr(r.price)}</td>
          <td className="text-right"><Change v={r.change_pct} /></td>
        </tr>
      ))}
    </tbody></table>
  );
}

export default function Dashboard() {
  const ov = useApi<any>("/market/overview");
  const sm = useApi<any>("/market/summary");
  const wl = useApi<any[]>("/watchlists");
  const pf = useApi<any>("/portfolio");
  const [tab, setTab] = useState<"gainers" | "losers" | "most_active">("gainers");
  const user = typeof window !== "undefined" ? getUser() : null;
  const hour = new Date().getHours();
  const greet = hour < 12 ? "Good morning" : hour < 17 ? "Good afternoon" : "Good evening";
  return (
    <div>
      <PageHeader title={`${greet}${user?.full_name ? ", " + user.full_name.split(" ")[0] : ""}`} sub="Market overview · values are labelled LIVE, DEMO or SIMULATED" />
      {ov.error && <ErrorBox msg={ov.error} retry={ov.reload} />}
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {ov.data ? ov.data.indices.map((q: any) => <IndexCard key={q.symbol} q={q} />) : Array.from({ length: 4 }).map((_, i) => <div key={i} className="card"><Skeleton rows={3} /></div>)}
      </div>
      <div className="mt-4 grid gap-4 xl:grid-cols-3">
        <Card className="xl:col-span-2" title="My Watchlist" right={<Link href="/watchlist" className="text-xs text-accent">Manage →</Link>}>
          {wl.loading ? <Skeleton rows={5} /> : (
            <div className="overflow-x-auto">
              <table className="tbl">
                <thead><tr><th>Symbol</th><th className="text-right">Price</th><th className="text-right">Change</th><th className="text-right">Volume</th><th>Trend</th><th>AI score</th></tr></thead>
                <tbody>
                  {(wl.data?.[0]?.items || []).map((r: any) => (
                    <tr key={r.symbol}>
                      <td><Link href={`/stocks/${r.symbol}`} className="font-semibold hover:text-accent">{r.symbol}</Link></td>
                      <td className="text-right">{inr(r.price)}</td><td className="text-right"><Change v={r.change_pct} /></td>
                      <td className="text-right">{compact(r.volume)}</td><td><TrendPill trend={r.trend} /></td>
                      <td title="Model probability of a bullish 5-day outlook">{r.ai_score.toFixed(0)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Card>
        <div className="space-y-4">
          <Card title="Paper Portfolio" right={<span className="pill bg-warn/15 text-warn">SIMULATED</span>}>
            {pf.data ? (
              <div>
                <div className="text-xs text-muted">Account value (cash + holdings)</div>
                <div className="text-2xl font-bold">{inr(pf.data.account_value, 0)}</div>
                <div className={pf.data.total_pnl >= 0 ? "text-up" : "text-down"}>{pf.data.total_pnl >= 0 ? "▲" : "▼"} {inr(pf.data.total_pnl, 0)} ({pct(pf.data.account_return_pct)})</div>
                <div className="mt-3 grid grid-cols-2 gap-1 text-sm">
                  <span className="text-muted">Invested</span><span className="text-right">{inr(pf.data.invested, 0)}</span>
                  <span className="text-muted">Current value</span><span className="text-right">{inr(pf.data.holdings_value, 0)}</span>
                  <span className="text-muted">Return</span><span className={"text-right " + (pf.data.return_pct >= 0 ? "text-up" : "text-down")}>{pct(pf.data.return_pct)}</span>
                  <span className="text-muted">Cash</span><span className="text-right">{inr(pf.data.cash, 0)}</span>
                </div>
              </div>
            ) : <Skeleton rows={4} />}
          </Card>
          <Card title="✦ AI Market Summary" className="border-accent/40">
            {sm.data ? (
              <div className="space-y-2 text-sm">
                <div><b>Market sentiment:</b> <span className={sm.data.sentiment.includes("Bear") ? "text-down" : sm.data.sentiment.includes("Bull") ? "text-up" : ""}>{sm.data.sentiment}</span></div>
                <p className="leading-relaxed">{sm.data.summary}</p>
                <div><b>Risk level:</b> <span className="text-warn">{sm.data.risk_level}</span></div>
                <Disclaimer />
              </div>
            ) : <Skeleton rows={4} />}
          </Card>
        </div>
      </div>
      <Card className="mt-4" title="Market Movers" right={
        <div className="flex gap-1">{(["gainers", "losers", "most_active"] as const).map((t) => (
          <button key={t} onClick={() => setTab(t)} className={"rounded-md px-2 py-1 text-xs " + (tab === t ? "bg-accent text-white" : "text-muted hover:bg-panel2")}>{t === "most_active" ? "Most active" : t[0].toUpperCase() + t.slice(1)}</button>
        ))}</div>}>
        {ov.data ? <MoverTable rows={ov.data[tab]} /> : <Skeleton rows={5} />}
      </Card>
    </div>
  );
}
