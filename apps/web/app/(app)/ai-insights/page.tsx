"use client";
import Link from "next/link";
import { useState } from "react";
import { pct } from "@/lib/api";
import { Bar, Card, Disclaimer, ErrorBox, PageHeader, Skeleton, Stat, TrendPill, useApi } from "@/components/ui";
import { HBars } from "@/components/charts";

const fx = (v?: number) => (v == null ? "—" : (v * 100).toFixed(1) + "%");

export default function AIInsights() {
  const m = useApi<any>("/models/current");
  const stocks = useApi<any[]>("/stocks");
  const [sym, setSym] = useState("INFY");
  const a = useApi<any>(`/stocks/${sym}/analysis`, [sym]);
  const mt = m.data?.metrics;
  return (
    <div>
      <PageHeader title="AI Insights" sub="Trend prediction engine — Random Forest with a logistic-regression baseline, evaluated on a chronological test split" />
      <div className="grid gap-4 lg:grid-cols-3">
        <Card className="lg:col-span-2" title="AI stock analysis" right={
          <select className="input w-56" value={sym} onChange={(e) => setSym(e.target.value)}>{stocks.data?.map((s) => <option key={s.symbol} value={s.symbol}>{s.symbol} — {s.name}</option>)}</select>}>
          {a.error ? <ErrorBox msg={a.error} /> : !a.data ? <Skeleton rows={6} /> : (
            <div>
              <div className="flex flex-wrap items-center gap-3"><span className="text-xl font-bold">{a.data.name}</span><TrendPill trend={a.data.trend} /><span className="text-sm text-muted">Confidence {a.data.confidence}%</span>
                <span className="text-sm">Technical: <b>{a.data.technical.view}</b></span><span className="text-sm">Sentiment: <b>{a.data.sentiment.overall}</b></span><span className="text-sm">Risk: <b>{a.data.risk.band}</b></span></div>
              <ul className="mt-3 space-y-1.5 text-sm">{a.data.reasons.map((r: string) => <li key={r}>✔ {r}</li>)}</ul>
              <Link href={`/stocks/${sym}`} className="mt-2 inline-block text-xs text-accent">Open {sym} →</Link>
              <Disclaimer />
            </div>)}
        </Card>
        <Card title="Model registry">
          {!m.data ? (m.error ? <ErrorBox msg={m.error} /> : <Skeleton rows={6} />) : <div className="space-y-1.5 text-sm">
            <div className="flex justify-between"><span className="text-muted">Model</span><span>{m.data.name}</span></div>
            <div className="flex justify-between"><span className="text-muted">Version</span><span>{m.data.version}</span></div>
            <div className="flex justify-between"><span className="text-muted">Dataset</span><span>{m.data.dataset_version}</span></div>
            <div className="flex justify-between"><span className="text-muted">Trained</span><span>{new Date(m.data.trained_at).toLocaleString("en-IN")}</span></div>
            <div className="flex justify-between"><span className="text-muted">Horizon / label threshold</span><span>{m.data.horizon_days} days / ±{m.data.threshold * 100}%</span></div>
            <div className="flex justify-between"><span className="text-muted">Split</span><span>Chronological 70/15/15</span></div>
            <div className="flex justify-between"><span className="text-muted">Test period</span><span>{mt?.periods?.test?.join(" → ")}</span></div>
          </div>}
        </Card>
      </div>
      {mt && (<>
        <h2 className="mb-3 mt-6 text-lg font-bold">Model performance on the chronological test split</h2>
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
          <Stat label="Random Forest accuracy" value={fx(mt.random_forest.accuracy)} sub={`Macro F1 ${fx(mt.random_forest.f1_macro)} · n=${mt.random_forest.n}`} />
          <Stat label="Logistic regression accuracy" value={fx(mt.logistic_regression.accuracy)} sub={`Macro F1 ${fx(mt.logistic_regression.f1_macro)}`} />
          <Stat label="Majority-class baseline" value={fx(mt.baseline.accuracy)} sub={`Macro F1 ${fx(mt.baseline.f1_macro)}`} />
          <Stat label="RF signal win rate" value={fx(mt.random_forest_trading.win_rate)} sub={`${mt.random_forest_trading.trades ?? 0} simulated trades`} />
        </div>
        <div className="mt-4 grid gap-4 lg:grid-cols-2">
          <Card title="Table 7.2 — model comparison">
            <table className="tbl"><thead><tr><th>Model</th><th className="text-right">Accuracy</th><th className="text-right">Precision</th><th className="text-right">Recall</th><th className="text-right">Macro F1</th></tr></thead>
              <tbody>{[["Majority-class baseline", mt.baseline], ["Logistic Regression", mt.logistic_regression], ["Random Forest", mt.random_forest]].map(([n, r]: any) => (
                <tr key={n}><td>{n}</td><td className="text-right">{fx(r.accuracy)}</td><td className="text-right">{fx(r.precision_macro)}</td><td className="text-right">{fx(r.recall_macro)}</td><td className="text-right">{fx(r.f1_macro)}</td></tr>))}</tbody></table>
            <table className="tbl mt-4"><thead><tr><th>Strategy</th><th className="text-right">Win rate</th><th className="text-right">Total return</th><th className="text-right">Max drawdown</th><th className="text-right">Sharpe</th></tr></thead>
              <tbody>
                <tr><td>Random Forest signal</td><td className="text-right">{fx(mt.random_forest_trading.win_rate)}</td><td className="text-right">{fx(mt.random_forest_trading.total_return)}</td><td className="text-right">{fx(mt.random_forest_trading.max_drawdown)}</td><td className="text-right">{mt.random_forest_trading.sharpe ?? "—"}</td></tr>
                <tr><td>Buy-and-hold (avg.)</td><td className="text-right">—</td><td className="text-right">{fx(mt.buy_and_hold?.total_return)}</td><td className="text-right">{fx(mt.buy_and_hold?.max_drawdown)}</td><td className="text-right">{mt.buy_and_hold?.sharpe ?? "—"}</td></tr>
              </tbody></table>
            <p className="mt-3 text-xs text-muted">Short-horizon stock direction is hard to predict. A model is only useful if it clearly beats the majority-class baseline under chronological (leakage-free) evaluation. Retrain on real Yahoo data with <code>python seed.py --retrain</code>.</p>
          </Card>
          <Card title="Feature importance (Random Forest)"><HBars data={Object.entries(mt.feature_importance).map(([k, v]: any) => ({ name: k, value: +(v * 100).toFixed(1) }))} height={320} /></Card>
        </div>
        <Card className="mt-4" title="Class distribution">
          <div className="grid gap-4 md:grid-cols-3">{Object.entries(mt.class_distribution).map(([split, d]: any) => {
            const tot = Object.values(d).reduce((a: number, b: any) => a + b, 0) as number;
            return <div key={split}><div className="mb-1 text-sm font-semibold capitalize">{split} ({tot})</div>
              {Object.entries(d).map(([c, n]: any) => <div key={c} className="mb-1"><div className="flex justify-between text-xs"><span>{c}</span><span>{n} ({pct(n / tot * 100, 1).replace("+", "")})</span></div><Bar value={n / tot * 100} tone={c === "BULLISH" ? "up" : c === "BEARISH" ? "down" : "accent"} /></div>)}</div>;
          })}</div>
        </Card>
      </>)}
    </div>
  );
}
