"use client";
import clsx from "clsx";
import { useEffect, useState } from "react";
import { api, apiMemo } from "@/lib/api";

// ---------- data fetching hook (with loading / error states) ----------
// Client-side cache: pages show the last data instantly, then refresh it in the background.
function readCache<T>(path: string): T | null {
  if (apiMemo.has(path)) return apiMemo.get(path) as T;
  try {
    const raw = typeof window !== "undefined" ? sessionStorage.getItem("stx:" + path) : null;
    if (raw) { const v = JSON.parse(raw); apiMemo.set(path, v); return v as T; }
  } catch { /* storage unavailable */ }
  return null;
}
function writeCache(path: string, v: unknown) {
  apiMemo.set(path, v);
  try { sessionStorage.setItem("stx:" + path, JSON.stringify(v)); } catch { /* full or unavailable */ }
}
export function useApi<T = any>(path: string | null, deps: unknown[] = []) {
  const [data, setDataState] = useState<T | null>(() => (path ? readCache<T>(path) : null));
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [tick, setTick] = useState(0);
  useEffect(() => {
    if (!path) return;
    let alive = true;
    const cached = readCache<T>(path);
    if (cached !== null) setDataState(cached);
    setLoading(true);
    api<T>(path)
      .then((d) => { if (!alive) return; writeCache(path, d); setDataState(d); setError(null); })
      .catch((e) => alive && cached === null && setError(e.message))
      .finally(() => alive && setLoading(false));
    return () => { alive = false; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [path, tick, ...deps]);
  const setData = (v: T | null | ((p: T | null) => T | null)) =>
    setDataState((prev) => { const n = typeof v === "function" ? (v as (p: T | null) => T | null)(prev) : v; if (path && n !== null) writeCache(path, n); return n; });
  return { data, error, loading, reload: () => setTick((t) => t + 1), setData };
}

// ---------- badges ----------
export function TrendPill({ trend }: { trend?: string }) {
  const t = (trend || "NEUTRAL").toUpperCase();
  const cls = t === "BULLISH" ? "bg-up/15 text-up" : t === "BEARISH" ? "bg-down/15 text-down" : "bg-muted/15 text-muted";
  return <span className={clsx("pill", cls)}>{t}</span>;
}
export function ModeBadge({ mode }: { mode?: string }) {
  const m = (mode || "DEMO").toUpperCase();
  const cls = m === "LIVE" ? "bg-up/15 text-up border-up/30" : "bg-warn/15 text-warn border-warn/30";
  return <span className={clsx("pill border", cls)} title="Data source">{m}</span>;
}
export function RiskPill({ band }: { band?: string | null }) {
  if (!band) return <span className="pill bg-muted/15 text-muted">—</span>;
  const b = band.toUpperCase();
  const cls = b === "LOW" ? "bg-up/15 text-up" : b === "MEDIUM" ? "bg-warn/15 text-warn" : "bg-down/15 text-down";
  return <span className={clsx("pill", cls)}>{b} RISK</span>;
}
export function AnomalyPill({ status }: { status?: string }) {
  const s = (status || "NORMAL").toUpperCase();
  const cls = s === "NORMAL" ? "bg-up/15 text-up" : s === "WATCH" ? "bg-warn/15 text-warn" : "bg-down/15 text-down";
  return <span className={clsx("pill", cls)}>{s}</span>;
}
export function Change({ v, className }: { v?: number | null; className?: string }) {
  if (v == null) return <span className="text-muted">—</span>;
  return (
    <span className={clsx(v >= 0 ? "text-up" : "text-down", "font-medium", className)}>
      {v >= 0 ? "▲ +" : "▼ "}{v.toFixed(2)}%
    </span>
  );
}

// ---------- layout bits ----------
export function PageHeader({ title, sub, right }: { title: string; sub?: string; right?: React.ReactNode }) {
  return (
    <div className="mb-5 flex flex-wrap items-end justify-between gap-3">
      <div>
        <h1 className="text-2xl font-bold">{title}</h1>
        {sub && <p className="mt-1 text-sm text-muted">{sub}</p>}
      </div>
      {right}
    </div>
  );
}
export function Card({ title, right, children, className }: { title?: React.ReactNode; right?: React.ReactNode; children: React.ReactNode; className?: string }) {
  return (
    <div className={clsx("card", className)}>
      {(title || right) && <div className="card-title"><span>{title}</span>{right}</div>}
      {children}
    </div>
  );
}
export function Stat({ label, value, sub, tone }: { label: string; value: React.ReactNode; sub?: React.ReactNode; tone?: "up" | "down" | "warn" }) {
  return (
    <div className="card">
      <div className="text-xs font-medium text-muted">{label}</div>
      <div className={clsx("mt-1 text-2xl font-bold", tone === "up" && "text-up", tone === "down" && "text-down", tone === "warn" && "text-warn")}>{value}</div>
      {sub && <div className="mt-1 text-xs text-muted">{sub}</div>}
    </div>
  );
}
export function Skeleton({ rows = 3, h = "h-5" }: { rows?: number; h?: string }) {
  return <div className="space-y-2">{Array.from({ length: rows }).map((_, i) => <div key={i} className={clsx("skeleton w-full", h)} />)}</div>;
}
export function ErrorBox({ msg, retry }: { msg: string; retry?: () => void }) {
  return (
    <div className="rounded-xl border border-down/40 bg-down/10 p-4 text-sm text-down">
      {msg} {retry && <button onClick={retry} className="ml-2 underline">Retry</button>}
    </div>
  );
}
export function Empty({ children }: { children: React.ReactNode }) {
  return <div className="rounded-xl border border-dashed border-line p-6 text-center text-sm text-muted">{children}</div>;
}
export function Disclaimer({ text = "AI-generated analysis. Not financial advice." }: { text?: string }) {
  return <p className="mt-3 text-xs italic text-muted">{text}</p>;
}
export function Bar({ value, tone = "accent" }: { value: number; tone?: "accent" | "up" | "down" | "warn" }) {
  const c = { accent: "bg-accent", up: "bg-up", down: "bg-down", warn: "bg-warn" }[tone];
  return <div className="h-2 w-full overflow-hidden rounded bg-panel2"><div className={clsx("h-full rounded", c)} style={{ width: `${Math.max(0, Math.min(100, value))}%` }} /></div>;
}

// ---------- toast ----------
type ToastT = { id: number; text: string; tone: "ok" | "err" };
let push: ((t: ToastT) => void) | null = null;
export function toast(text: string, tone: "ok" | "err" = "ok") { push?.({ id: Date.now() + Math.random(), text, tone }); }
export function Toaster() {
  const [items, setItems] = useState<ToastT[]>([]);
  useEffect(() => {
    push = (t) => { setItems((x) => [...x, t]); setTimeout(() => setItems((x) => x.filter((y) => y.id !== t.id)), 4000); };
    return () => { push = null; };
  }, []);
  return (
    <div className="fixed bottom-5 right-5 z-50 space-y-2">
      {items.map((t) => (
        <div key={t.id} className={clsx("rounded-lg px-4 py-3 text-sm font-medium text-white shadow-lg", t.tone === "ok" ? "bg-up" : "bg-down")}>{t.text}</div>
      ))}
    </div>
  );
}

export function Tabs({ tabs, value, onChange }: { tabs: string[]; value: string; onChange: (t: string) => void }) {
  return (
    <div className="mb-4 flex gap-1 overflow-x-auto border-b border-line">
      {tabs.map((t) => (
        <button key={t} onClick={() => onChange(t)}
          className={clsx("whitespace-nowrap px-3 py-2 text-sm", value === t ? "border-b-2 border-accent font-semibold text-fg" : "text-muted hover:text-fg")}>{t}</button>
      ))}
    </div>
  );
}
