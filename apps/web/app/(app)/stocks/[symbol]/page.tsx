"use client";
import clsx from "clsx";
import { useParams } from "next/navigation";
import { useMemo, useState } from "react";
import { Star } from "lucide-react";
import { api, compact, inr, num, pct } from "@/lib/api";
import { AnomalyPill, Bar, Card, Change, Disclaimer, ErrorBox, ModeBadge, RiskPill, Skeleton, Tabs, TrendPill, toast, useApi } from "@/components/ui";
import { IndicatorChart, PriceChart, type Row } from "@/components/charts";
import { OrderTicket } from "@/components/order-ticket";

const TABS = ["Overview", "Chart", "Technical", "Fundamentals", "AI Analysis", "News", "Risk", "Paper Trade"];
const RANGES: Record<string, number> = { "1W": 5, "1M": 22, "3M": 66, "6M": 130, "1Y": 252, "2Y": 504 };
const OVERLAYS = ["EMA 20", "EMA 50", "SMA 20", "SMA 50", "Bollinger", "VWAP", "Volume"];

function KV({ k, v }: { k: string; v: React.ReactNode }) {
  return <div className="flex justify-between border-b border-line/60 py-1.5 text-sm"><span className="text-muted">{k}</span><span className="font-medium">{v}</span></div>;
}

function ChartPanel({ rows, compactView = false }: { rows: Row[]; compactView?: boolean }) {
  const [range, setRange] = useState("6M");
  const [type, setType] = useState<"Candles" | "Line" | "Area">("Candles");
  const [ov, setOv] = useState<Record<string, boolean>>({ "EMA 20": true, "EMA 50": true, Volume: true });
  const [ind, setInd] = useState({ RSI: true, MACD: !compactView });
  const view = useMemo(() => rows.slice(-RANGES[range]), [rows, range]);
  return (
    <div>
      <div className="mb-2 flex flex-wrap items-center gap-1 text-xs">
        {Object.keys(RANGES).map((r) => <button key={r} onClick={() => setRange(r)} className={clsx("rounded px-2 py-1", range === r ? "bg-accent text-white" : "hover:bg-panel2 text-muted")}>{r}</button>)}
        <span className="mx-2 h-4 w-px bg-line" />
        {(["Candles", "Line", "Area"] as const).map((t) => <button key={t} onClick={() => setType(t)} className={clsx("rounded px-2 py-1", type === t ? "bg-panel2 font-semibold" : "text-muted")}>{t}</button>)}
        <span className="mx-2 h-4 w-px bg-line" />
        {OVERLAYS.map((o) => <button key={o} onClick={() => setOv({ ...ov, [o]: !ov[o] })} className={clsx("rounded-full border px-2 py-0.5", ov[o] ? "border-accent bg-accent/15 text-accent" : "border-line text-muted")}>{o}</button>)}
        {(["RSI", "MACD"] as const).map((o) => <button key={o} onClick={() => setInd({ ...ind, [o]: !ind[o] })} className={clsx("rounded-full border px-2 py-0.5", ind[o] ? "border-accent2 bg-accent2/15 text-accent2" : "border-line text-muted")}>{o}</button>)}
      </div>
      <PriceChart rows={view} type={type} overlays={ov} height={compactView ? 320 : 420} />
      {ind.RSI && <><div className="mt-2 text-xs text-muted">RSI (14) · {num(view.at(-1)?.rsi14, 1)}</div><IndicatorChart rows={view} kind="RSI" /></>}
      {ind.MACD && <><div className="mt-2 text-xs text-muted">MACD (12, 26, 9)</div><IndicatorChart rows={view} kind="MACD" /></>}
      <p className="mt-1 text-[11px] text-muted">Zoom with the mouse wheel, drag to pan, hover for the crosshair.</p>
    </div>
  );
}

export default function StockPage() {
  const { symbol } = useParams<{ symbol: string }>();
  const sym = decodeURIComponent(symbol).toUpperCase();
  const enc = encodeURIComponent(sym);
  const [tab, setTab] = useState("Overview");
  const d = useApi<any>(`/stocks/${enc}`);
  const h = useApi<any>(`/stocks/${enc}/history?days=520`);
  const tech = useApi<any>(`/stocks/${enc}/technical`);
  const isIdx = ["NIFTY50", "SENSEX", "BANKNIFTY", "NASDAQ"].includes(sym);
  const ai = useApi<any>(isIdx ? null : `/stocks/${enc}/analysis`);
  const news = useApi<any[]>(isIdx ? null : `/news?symbol=${enc}`);
  const risk = useApi<any>(`/stocks/${enc}/risk`);
  const anom = useApi<any>(isIdx ? null : `/fraud/${enc}`);
  const isIndex = d.data?.exchange === "INDEX";

  const addToWatchlist = async () => {
    try {
      const wls = await api("/watchlists");
      await api(`/watchlists/${wls[0].id}/items`, { body: { symbol: sym } });
      toast(`${sym} added to ${wls[0].name}`);
    } catch (e: any) { toast(e.message, "err"); }
  };

  if (d.error) return <ErrorBox msg={d.error} retry={d.reload} />;
  const q = d.data;
  return (
    <div>
      <div className="mb-4 flex flex-wrap items-end gap-4">
        <div>
          <div className="text-xs text-muted">{q?.exchange} · {q?.sector}</div>
          <h1 className="text-2xl font-bold">{sym} <span className="text-base font-normal text-muted">{q?.name}</span></h1>
        </div>
        {q && <><div className="text-3xl font-bold">{inr(q.price)}</div>
          <div className={clsx("pb-1 text-lg font-semibold", q.change >= 0 ? "text-up" : "text-down")}>{q.change >= 0 ? "+" : ""}{num(q.change)} ({pct(q.change_pct)})</div>
          <div className="pb-1.5"><ModeBadge mode={q.data_mode} /></div></>}
        <div className="flex-1" />
        {!isIndex && <>
          <button className="btn !bg-up" onClick={() => setTab("Paper Trade")}>BUY</button>
          <button className="btn !bg-down" onClick={() => setTab("Paper Trade")}>SELL</button>
          <button className="btn-ghost" onClick={addToWatchlist}><Star size={15} /> Watch</button></>}
      </div>
      <Tabs tabs={isIndex ? ["Overview", "Chart", "Technical", "Risk"] : TABS} value={tab} onChange={setTab} />

      {tab === "Overview" && (
        <div className="grid gap-4 xl:grid-cols-3">
          <Card className="xl:col-span-2" title="Price chart">{h.data ? <ChartPanel rows={h.data.rows} compactView /> : <Skeleton rows={8} h="h-8" />}</Card>
          <div className="space-y-4">
            <Card title="Key statistics">{q ? <>
              <KV k="Open" v={inr(q.open)} /><KV k="High" v={inr(q.high)} /><KV k="Low" v={inr(q.low)} /><KV k="Previous close" v={inr(q.prev_close)} />
              <KV k="Volume" v={compact(q.volume)} /><KV k="52-week high" v={inr(q.week52_high)} /><KV k="52-week low" v={inr(q.week52_low)} />
              <KV k="Market cap" v={q.market_cap ? "₹" + compact(q.market_cap) : "—"} /><KV k="P/E" v={num(q.pe)} /><KV k="EPS" v={num(q.eps)} />
            </> : <Skeleton rows={8} />}</Card>
            {ai.data && !isIndex && <Card title="✦ AI market view" className="border-accent/40">
              <div className="flex items-center gap-2"><TrendPill trend={ai.data.trend} /><span className="text-sm">Confidence {ai.data.confidence}%</span></div>
              <div className="mt-2 text-sm">Technical: <b>{ai.data.technical.view}</b> · Sentiment: <b>{ai.data.sentiment.overall}</b> · Risk: <b>{ai.data.risk.band}</b></div>
              <button className="mt-2 text-xs text-accent" onClick={() => setTab("AI Analysis")}>Why? →</button>
            </Card>}
          </div>
        </div>
      )}

      {tab === "Chart" && <Card>{h.data ? <ChartPanel rows={h.data.rows} /> : <Skeleton rows={10} h="h-8" />}</Card>}

      {tab === "Technical" && (
        <div className="grid gap-4 lg:grid-cols-2">
          <Card title="Technical indicators (computed on the server)">{tech.data ? <>
            <KV k="SMA 20 / SMA 50" v={`${inr(tech.data.sma20)} / ${inr(tech.data.sma50)}`} />
            <KV k="EMA 20 / EMA 50" v={`${inr(tech.data.ema20)} / ${inr(tech.data.ema50)}`} />
            <KV k="RSI (14)" v={num(tech.data.rsi14, 1)} />
            <KV k="MACD / Signal" v={`${num(tech.data.macd, 3)} / ${num(tech.data.macd_signal, 3)}`} />
            <KV k="MACD state" v={<span className={tech.data.macd_state === "bullish" ? "text-up" : "text-down"}>{tech.data.macd_state}</span>} />
            <KV k="Bollinger (upper / mid / lower)" v={`${num(tech.data.bb_upper)} / ${num(tech.data.bb_mid)} / ${num(tech.data.bb_lower)}`} />
            <KV k="VWAP (20)" v={inr(tech.data.vwap)} /><KV k="ATR (14)" v={num(tech.data.atr14)} />
            <KV k="Technical trend" v={<TrendPill trend={tech.data.trend} />} />
          </> : <Skeleton rows={9} />}</Card>
          <Card title="How to read these">
            <ul className="list-disc space-y-2 pl-5 text-sm text-muted">
              <li><b className="text-fg">Price above EMA 20 and EMA 50</b> usually indicates an uptrend.</li>
              <li><b className="text-fg">RSI</b> above 70 = overbought, below 30 = oversold, 50–70 = healthy momentum.</li>
              <li><b className="text-fg">MACD</b> histogram above zero = momentum turning up.</li>
              <li><b className="text-fg">Bollinger Bands</b> widen when volatility rises; price near the upper band is high relative to recent history.</li>
              <li><b className="text-fg">ATR</b> is the average daily range — used for stop-loss distances.</li>
            </ul>
          </Card>
        </div>
      )}

      {tab === "Fundamentals" && (
        <Card title="Fundamentals">
          {q && <div className="grid gap-x-8 md:grid-cols-2">
            <KV k="Market capitalisation" v={q.market_cap ? "₹" + compact(q.market_cap) : "—"} /><KV k="P/E ratio" v={num(q.pe)} />
            <KV k="EPS" v={num(q.eps)} /><KV k="Dividend yield" v={q.dividend_yield != null ? pct(q.dividend_yield * (q.dividend_yield < 1 ? 100 : 1)) : "—"} />
            <KV k="Return on equity" v={q.roe != null ? pct(q.roe * 100) : "—"} /><KV k="Average volume (20d)" v={compact(q.avg_volume_20)} />
          </div>}
          <p className="mt-3 text-xs text-muted">Fundamentals are fetched from Yahoo Finance in API mode. In offline DEMO mode they show “—”.</p>
        </Card>
      )}

      {tab === "AI Analysis" && (ai.error ? <ErrorBox msg={ai.error} /> : !ai.data ? <Skeleton rows={6} /> : (
        <div className="grid gap-4 lg:grid-cols-3">
          <div className="grid gap-4 sm:grid-cols-2 lg:col-span-3 lg:grid-cols-4">
            <Card title="AI market view"><TrendPill trend={ai.data.trend} /><div className="mt-1 text-xs text-muted">5-day outlook · {ai.data.model_version}</div></Card>
            <Card title="Confidence"><div className="text-2xl font-bold">{ai.data.confidence}%</div><Bar value={ai.data.confidence} /></Card>
            <Card title="Sentiment"><div className="text-lg font-bold">{ai.data.sentiment.overall}</div><div className="text-xs text-muted">{ai.data.sentiment.positive}% pos · {ai.data.sentiment.neutral}% neu · {ai.data.sentiment.negative}% neg</div></Card>
            <Card title="Risk"><RiskPill band={ai.data.risk.band} /><div className="mt-1 text-xs text-muted">Score {ai.data.risk.score}/100 · anomaly <AnomalyPill status={ai.data.anomaly.status} /></div></Card>
          </div>
          <Card className="lg:col-span-2 border-accent/40" title="✦ Why does the model think so?">
            <ul className="space-y-2 text-sm">{ai.data.reasons.map((r: string) => <li key={r}>✔ {r}</li>)}</ul>
            <Disclaimer text="AI-generated analysis based on the available data. It does not guarantee future performance and is not financial advice." />
          </Card>
          <Card title="Class probabilities">
            {Object.entries(ai.data.probabilities).map(([k, v]: any) => (
              <div key={k} className="mb-2"><div className="flex justify-between text-sm"><span>{k}</span><span>{v}%</span></div>
                <Bar value={v} tone={k === "BULLISH" ? "up" : k === "BEARISH" ? "down" : "accent"} /></div>))}
            <div className="mt-4 text-xs font-semibold text-muted">Model inputs (latest)</div>
            {Object.entries(ai.data.features).map(([k, v]: any) => <KV key={k} k={k} v={num(v, 3)} />)}
          </Card>
        </div>
      ))}

      {tab === "News" && (
        <Card title={`News for ${sym}`}>
          {!news.data ? <Skeleton rows={4} /> : news.data.length === 0 ? <p className="text-sm text-muted">No headlines.</p> :
            <div className="space-y-2">{news.data.map((n, i) => (
              <div key={i} className="flex items-center gap-3 rounded-lg border border-line p-3">
                <div className="flex-1"><div className="font-medium">{n.title}</div><div className="text-xs text-muted">{n.source} · {n.data_mode}</div></div>
                <span className={clsx("pill", n.sentiment === "POSITIVE" ? "bg-up/15 text-up" : n.sentiment === "NEGATIVE" ? "bg-down/15 text-down" : "bg-muted/15 text-muted")}>{n.sentiment}</span>
              </div>))}</div>}
        </Card>
      )}

      {tab === "Risk" && (
        <div className="grid gap-4 lg:grid-cols-2">
          <Card title="Stock risk score (if 100% of capital were in this stock)">{risk.data ? <>
            <div className="flex items-center gap-3"><span className="text-4xl font-bold">{risk.data.score}</span><RiskPill band={risk.data.band} /></div>
            <p className="mt-2 text-sm text-muted">{risk.data.explanation}</p>
            {risk.data.factors.map((f: any) => <div key={f.key} className="mt-2"><div className="flex justify-between text-sm"><span>{f.label}</span><span className="text-muted">{f.key === "concentration" || f.key === "correlation" ? num(f.value, 2) : pct(f.value * 100)}</span></div><Bar value={f.normalised} tone={f.normalised > 60 ? "down" : f.normalised > 30 ? "warn" : "up"} /></div>)}
          </> : <Skeleton rows={6} />}</Card>
          {!isIndex && <Card title="Anomaly check">{anom.data ? <>
            <AnomalyPill status={anom.data.status} />
            <div className="mt-3 space-y-2 text-sm">{anom.data.events.slice(0, 5).map((e: any) => <div key={e.date} className="flex gap-2"><span className="w-24 text-muted">{e.date}</span><AnomalyPill status={e.label} /><span className="flex-1">{e.message}</span></div>)}</div>
            <p className="mt-3 text-xs italic text-muted">{anom.data.note}</p>
          </> : <Skeleton rows={4} />}</Card>}
        </div>
      )}

      {tab === "Paper Trade" && <div className="max-w-md"><OrderTicket symbol={sym} /></div>}
    </div>
  );
}
