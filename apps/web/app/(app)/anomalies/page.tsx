"use client";
import clsx from "clsx";
import { useEffect, useState } from "react";
import { AnomalyPill, Card, PageHeader, Skeleton, Stat, useApi } from "@/components/ui";
import { VolumeBars } from "@/components/charts";

export default function Anomalies() {
  const all = useApi<any>("/fraud");
  const [sym, setSym] = useState<string | null>(null);
  useEffect(() => {
    if (all.data && !sym) setSym((all.data.stocks.find((s: any) => s.status === "HIGH RISK") || all.data.stocks[0]).symbol);
  }, [all.data, sym]);
  const one = useApi<any>(sym ? `/fraud/${sym}` : null, [sym]);
  return (
    <div>
      <PageHeader title="Anomaly Detection" sub="Isolation Forest + Z-score on price, volume and volatility · flags indicate statistical unusualness, not wrongdoing" />
      <div className="grid gap-4 sm:grid-cols-3">
        <Stat label="NORMAL" value={all.data?.counts.NORMAL ?? "—"} tone="up" />
        <Stat label="WATCH" value={all.data?.counts.WATCH ?? "—"} tone="warn" />
        <Stat label="HIGH RISK" value={all.data?.counts["HIGH RISK"] ?? "—"} tone="down" />
      </div>
      <div className="mt-4 grid gap-4 xl:grid-cols-[1fr_1.2fr]">
        <Card title="All stocks (status over the last 10 trading days)">
          {!all.data ? <Skeleton rows={10} /> : (
            <div className="max-h-[560px] overflow-y-auto"><table className="tbl">
              <thead><tr><th>Symbol</th><th>Status</th><th>Most recent flag</th></tr></thead>
              <tbody>{all.data.stocks.map((s: any) => (
                <tr key={s.symbol} onClick={() => setSym(s.symbol)} className={clsx("cursor-pointer hover:bg-panel2", sym === s.symbol && "bg-accent/10")}>
                  <td className="font-semibold">{s.symbol}</td><td><AnomalyPill status={s.status} /></td>
                  <td className="text-xs text-muted">{s.latest ? `${s.latest.date}: ${s.latest.message.replace("Potential anomaly detected: ", "")}` : "—"}</td></tr>))}
              </tbody></table></div>)}
        </Card>
        <Card title={sym ? `${sym} — volume vs 20-day average (90 days)` : "Details"} right={one.data && <AnomalyPill status={one.data.status} />}>
          {!one.data ? <Skeleton rows={6} /> : <>
            <VolumeBars data={one.data.volume_series} />
            <div className="mt-3 space-y-2">{one.data.events.slice(0, 6).map((e: any) => (
              <div key={e.date} className="flex items-start gap-2 rounded-lg border border-line p-2 text-sm"><span className="w-24 shrink-0 text-muted">{e.date}</span><AnomalyPill status={e.label} /><span>{e.message}</span></div>))}
              {one.data.events.length === 0 && <p className="text-sm text-muted">No unusual activity in the last 60 trading days.</p>}</div>
            <p className="mt-3 text-xs italic text-muted">{one.data.note}</p></>}
        </Card>
      </div>
    </div>
  );
}
