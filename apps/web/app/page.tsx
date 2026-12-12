"use client";
import Link from "next/link";
import { Bot, Brain, Gauge, LineChart, Newspaper, ShieldAlert, Wallet, Layers } from "lucide-react";
import { Logo, ThemeToggle } from "@/components/shell";
import { useApi, ModeBadge, Change } from "@/components/ui";
import { Spark } from "@/components/charts";

const FEATURES = [
  { icon: LineChart, t: "Technical Analysis", d: "Interactive candlestick charts with SMA, EMA, RSI, MACD, Bollinger Bands, VWAP and ATR computed on the server." },
  { icon: Wallet, t: "Paper Trading", d: "Practise with ₹10,00,000 of virtual capital — market and limit orders, stop-loss and target, exact P&L." },
  { icon: Brain, t: "AI Prediction", d: "Random Forest trend model (Bullish / Neutral / Bearish) with confidence, evaluated without look-ahead bias." },
  { icon: Newspaper, t: "Sentiment Analysis", d: "Financial headlines classified as positive, neutral or negative with an overall market-impact summary." },
  { icon: Gauge, t: "Risk Management", d: "Explainable Smart Risk Score (0–100) from volatility, drawdown, concentration, VaR and correlation." },
  { icon: ShieldAlert, t: "Anomaly Detection", d: "Isolation Forest + Z-score flags unusual price and volume behaviour as NORMAL / WATCH / HIGH RISK." },
  { icon: Bot, t: "AI Assistant", d: "Ask about your stocks, indicators and portfolio — answers are grounded in your own platform data." },
  { icon: Layers, t: "Zero-cost Architecture", d: "Next.js + FastAPI + PostgreSQL with a provider chain: free API → mock → demo dataset, works offline." },
];

export default function Landing() {
  const hist = useApi<any>("/stocks/NIFTY50/history?days=90").data;
  const q = useApi<any>("/stocks/NIFTY50").data;
  return (
    <div className="min-h-screen">
      <nav className="mx-auto flex max-w-7xl items-center gap-6 px-6 py-5">
        <Logo />
        <div className="flex-1" />
        <a href="#features" className="hidden text-sm text-muted hover:text-fg md:inline">Features</a>
        <a href="#architecture" className="hidden text-sm text-muted hover:text-fg md:inline">Architecture</a>
        <ThemeToggle />
        <Link href="/login" className="btn-ghost">Login</Link>
        <Link href="/register" className="btn">Get Started</Link>
      </nav>
      <section className="mx-auto grid max-w-7xl items-center gap-10 px-6 py-12 lg:grid-cols-2">
        <div>
          <span className="pill border border-warn/30 bg-warn/15 text-warn">ACADEMIC PROJECT · EDUCATIONAL PROTOTYPE</span>
          <h1 className="mt-5 text-5xl font-extrabold leading-tight tracking-tight">
            Trade Smarter.<br /><span className="bg-gradient-to-r from-accent to-accent2 bg-clip-text text-transparent">Understand More.</span><br />Risk Better.
          </h1>
          <p className="mt-5 max-w-xl text-lg text-muted">AI-powered market intelligence, technical analysis, risk analytics and paper trading in one platform. Practise with virtual money and see the reasons behind every signal.</p>
          <div className="mt-8 flex gap-3">
            <Link href="/register" className="btn px-6 py-3 text-base">Start Paper Trading →</Link>
            <Link href="/login" className="btn-ghost px-6 py-3 text-base">Explore Markets</Link>
          </div>
          <p className="mt-4 text-xs text-muted">Demo login: demo@smarttradex.app / Demo@1234</p>
        </div>
        <div className="card">
          <div className="card-title"><span>NIFTY 50</span>{q && <ModeBadge mode={q.data_mode} />}</div>
          <div className="text-3xl font-bold">{q ? q.price.toLocaleString("en-IN") : "—"} {q && <Change v={q.change_pct} className="text-base" />}</div>
          <div className="mt-3">{hist?.rows ? <Spark data={hist.rows.map((r: any) => r.close)} up={hist.rows.at(-1).close >= hist.rows[0].close} height={220} /> : <div className="skeleton h-[220px]" />}</div>
          <p className="mt-2 text-xs text-muted">Backend not running? Start it with <code>uvicorn main:app</code> — see README.</p>
        </div>
      </section>
      <section id="features" className="mx-auto max-w-7xl px-6 py-10">
        <h2 className="mb-6 text-2xl font-bold">Everything a learner needs, in one place</h2>
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {FEATURES.map(({ icon: Icon, t, d }) => (
            <div key={t} className="card">
              <Icon className="text-accent" size={22} />
              <div className="mt-3 font-semibold">{t}</div>
              <p className="mt-1 text-sm text-muted">{d}</p>
            </div>
          ))}
        </div>
      </section>
      <section id="architecture" className="mx-auto max-w-7xl px-6 py-10">
        <h2 className="mb-4 text-2xl font-bold">How it works</h2>
        <div className="flex flex-wrap items-center gap-2 text-sm">
          {["Market Data", "Technical Analysis", "Machine Learning", "Sentiment", "Risk", "Anomaly Detection", "AI Explanation", "Paper Trading"].map((s, i, a) => (
            <span key={s} className="flex items-center gap-2"><span className="rounded-lg border border-line bg-panel px-3 py-2 font-medium">{s}</span>{i < a.length - 1 && <span className="text-muted">→</span>}</span>
          ))}
        </div>
        <p className="mt-6 text-sm text-muted">Built with Next.js · React · TypeScript · Tailwind CSS · Python FastAPI · PostgreSQL · scikit-learn · VADER. No real money is ever used.</p>
      </section>
      <footer className="border-t border-line py-6 text-center text-xs text-muted">© 2026-27 SmartTradeX · Final-year CSE project, Ghousia College of Engineering · Not financial advice.</footer>
    </div>
  );
}
