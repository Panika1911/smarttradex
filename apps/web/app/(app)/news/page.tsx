"use client";
import clsx from "clsx";
import Link from "next/link";
import { useState } from "react";
import { Card, Disclaimer, Empty, PageHeader, Skeleton, useApi } from "@/components/ui";
import { Donut } from "@/components/charts";

export default function News() {
  const [sector, setSector] = useState("");
  const [sent, setSent] = useState("");
  const [sym, setSym] = useState("");
  const qs = new URLSearchParams({ ...(sector && { sector }), ...(sent && { sentiment: sent }), ...(sym && { symbol: sym }) }).toString();
  const news = useApi<any[]>(`/news?${qs}`, [qs]);
  const sum = useApi<any>(`/sentiment/summary${sym ? "?symbol=" + sym : ""}`, [sym]);
  const sectors = useApi<string[]>("/sectors");
  const stocks = useApi<any[]>("/stocks");
  const cls = (s: string) => s === "POSITIVE" ? "bg-up/15 text-up" : s === "NEGATIVE" ? "bg-down/15 text-down" : "bg-muted/15 text-muted";
  return (
    <div>
      <PageHeader title="News & Sentiment" sub="Headlines classified by the VADER-based sentiment engine (with a finance lexicon)" />
      <div className="mb-4 flex flex-wrap gap-2">
        <select className="input w-52" value={sym} onChange={(e) => setSym(e.target.value)}><option value="">All stocks</option>{stocks.data?.map((s) => <option key={s.symbol} value={s.symbol}>{s.symbol}</option>)}</select>
        <select className="input w-52" value={sector} onChange={(e) => setSector(e.target.value)}><option value="">All sectors</option>{sectors.data?.map((s) => <option key={s}>{s}</option>)}</select>
        {["", "POSITIVE", "NEUTRAL", "NEGATIVE"].map((s) => <button key={s} onClick={() => setSent(s)} className={clsx("rounded-full border px-3 py-1 text-sm", sent === s ? "border-accent bg-accent/15 text-accent" : "border-line text-muted")}>{s || "All"}</button>)}
      </div>
      <div className="grid gap-4 lg:grid-cols-[1fr_360px]">
        <div className="space-y-2">
          {!news.data ? <Skeleton rows={8} h="h-14" /> : news.data.length === 0 ? <Empty>No headlines match these filters.</Empty> : news.data.map((n, i) => (
            <div key={i} className="card flex items-center gap-3 py-3">
              <div className="flex-1">
                <div className="font-medium">{n.title}</div>
                <div className="mt-0.5 text-xs text-muted">{n.source} · {n.published_at ? new Date(n.published_at).toLocaleString("en-IN", { dateStyle: "medium", timeStyle: "short" }) : ""} · {n.symbol ? <Link href={`/stocks/${n.symbol}`} className="text-accent">{n.symbol}</Link> : n.sector} · {n.data_mode}</div>
              </div>
              <span className={clsx("pill", cls(n.sentiment))}>{n.sentiment}</span>
              <span className="w-20 text-right text-xs text-muted">score {n.score.toFixed(2)}</span>
            </div>))}
        </div>
        <div className="space-y-4">
          <Card title={`Overall sentiment${sym ? " — " + sym : ""}`}>{sum.data ? <>
            <Donut data={[{ name: "Positive", value: sum.data.positive }, { name: "Neutral", value: sum.data.neutral }, { name: "Negative", value: sum.data.negative }]} />
            <div className="mt-2 text-sm">Overall: <b>{sum.data.overall}</b> · {sum.data.count} headlines</div></> : <Skeleton rows={4} />}</Card>
          <Card title="✦ Market impact" className="border-accent/40">
            <p className="text-sm leading-relaxed">{sum.data?.impact}</p><Disclaimer />
          </Card>
          <p className="text-xs text-muted">Offline headlines come from the bundled DEMO set (illustrative, not real news). In API mode, live Yahoo Finance headlines are added for the selected stock.</p>
        </div>
      </div>
    </div>
  );
}
