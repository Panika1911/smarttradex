"use client";
import { useEffect, useRef, useState } from "react";
import { createChart, ColorType, CrosshairMode, type IChartApi, type UTCTimestamp } from "lightweight-charts";
import { Area, AreaChart, Bar as RBar, BarChart, Cell, Line, LineChart, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis, ReferenceLine } from "recharts";

export type Row = {
  time: string; open: number; high: number; low: number; close: number; volume: number;
  sma20: number | null; sma50: number | null; ema20: number | null; ema50: number | null; rsi14: number | null;
  macd: number | null; macd_signal: number | null; macd_hist: number | null;
  bb_upper: number | null; bb_mid: number | null; bb_lower: number | null; vwap: number | null; atr14: number | null;
};

function cssVar(name: string) {
  if (typeof window === "undefined") return "#888";
  const v = getComputedStyle(document.documentElement).getPropertyValue(`--${name}`).trim().split(" ");
  return `rgb(${v.join(",")})`;
}
const ts = (t: string) => (Date.parse(t) / 1000) as UTCTimestamp;
const pts = (rows: Row[], k: keyof Row) => rows.filter((r) => r[k] != null).map((r) => ({ time: ts(r.time), value: r[k] as number }));

// re-render charts when the user switches dark/light theme
function useThemeKey() {
  const [k, setK] = useState(0);
  useEffect(() => {
    const h = () => setK((x) => x + 1);
    window.addEventListener("stx-theme", h);
    return () => window.removeEventListener("stx-theme", h);
  }, []);
  return k;
}

function baseChart(el: HTMLDivElement, height: number): IChartApi {
  return createChart(el, {
    height, autoSize: true,
    layout: { background: { type: ColorType.Solid, color: "transparent" }, textColor: cssVar("muted"), fontSize: 11 },
    grid: { vertLines: { color: cssVar("line") }, horzLines: { color: cssVar("line") } },
    crosshair: { mode: CrosshairMode.Normal },
    rightPriceScale: { borderColor: cssVar("line") },
    timeScale: { borderColor: cssVar("line"), timeVisible: false },
  });
}

export function PriceChart({ rows, type = "Candles", overlays, height = 380 }:
  { rows: Row[]; type?: "Candles" | "Line" | "Area"; overlays: Record<string, boolean>; height?: number }) {
  const ref = useRef<HTMLDivElement>(null);
  const theme = useThemeKey();
  useEffect(() => {
    if (!ref.current || !rows.length) return;
    const chart = baseChart(ref.current, height);
    const up = cssVar("up"), down = cssVar("down"), accent = cssVar("accent");
    if (type === "Candles") {
      const s = chart.addCandlestickSeries({ upColor: up, downColor: down, borderVisible: false, wickUpColor: up, wickDownColor: down });
      s.setData(rows.map((r) => ({ time: ts(r.time), open: r.open, high: r.high, low: r.low, close: r.close })));
    } else if (type === "Line") {
      chart.addLineSeries({ color: accent, lineWidth: 2 }).setData(pts(rows, "close"));
    } else {
      chart.addAreaSeries({ lineColor: accent, topColor: accent.replace("rgb", "rgba").replace(")", ",0.35)"), bottomColor: "rgba(0,0,0,0)" }).setData(pts(rows, "close"));
    }
    const line = (k: keyof Row, color: string, style = 0) => chart.addLineSeries({ color, lineWidth: 1, lineStyle: style, priceLineVisible: false, lastValueVisible: false }).setData(pts(rows, k));
    if (overlays["EMA 20"]) line("ema20", "#f59e0b");
    if (overlays["EMA 50"]) line("ema50", "#a78bfa");
    if (overlays["SMA 20"]) line("sma20", "#06b6d4");
    if (overlays["SMA 50"]) line("sma50", "#ec4899");
    if (overlays["VWAP"]) line("vwap", "#10b981", 2);
    if (overlays["Bollinger"]) { line("bb_upper", "#60a5fa", 2); line("bb_mid", "#60a5fa", 1); line("bb_lower", "#60a5fa", 2); }
    if (overlays["Volume"]) {
      const v = chart.addHistogramSeries({ priceFormat: { type: "volume" }, priceScaleId: "vol", lastValueVisible: false, priceLineVisible: false });
      chart.priceScale("vol").applyOptions({ scaleMargins: { top: 0.82, bottom: 0 } });
      v.setData(rows.map((r) => ({ time: ts(r.time), value: r.volume, color: r.close >= r.open ? up + "" : down + "" }))
        .map((p) => ({ ...p, color: p.color.replace("rgb", "rgba").replace(")", ",0.45)") })));
    }
    chart.timeScale().fitContent();
    return () => chart.remove();
  }, [rows, type, overlays, height, theme]);
  return <div ref={ref} className="w-full" style={{ height }} />;
}

export function IndicatorChart({ rows, kind, height = 130 }: { rows: Row[]; kind: "RSI" | "MACD"; height?: number }) {
  const ref = useRef<HTMLDivElement>(null);
  const theme = useThemeKey();
  useEffect(() => {
    if (!ref.current || !rows.length) return;
    const chart = baseChart(ref.current, height);
    if (kind === "RSI") {
      const s = chart.addLineSeries({ color: "#a78bfa", lineWidth: 2, priceLineVisible: false });
      s.setData(pts(rows, "rsi14"));
      s.createPriceLine({ price: 70, color: cssVar("down"), lineStyle: 2, lineWidth: 1, axisLabelVisible: true, title: "70" });
      s.createPriceLine({ price: 30, color: cssVar("up"), lineStyle: 2, lineWidth: 1, axisLabelVisible: true, title: "30" });
    } else {
      chart.addHistogramSeries({ priceLineVisible: false, lastValueVisible: false }).setData(
        rows.filter((r) => r.macd_hist != null).map((r) => ({ time: ts(r.time), value: r.macd_hist as number, color: (r.macd_hist as number) >= 0 ? cssVar("up") : cssVar("down") })));
      chart.addLineSeries({ color: cssVar("accent"), lineWidth: 1, priceLineVisible: false }).setData(pts(rows, "macd"));
      chart.addLineSeries({ color: "#f59e0b", lineWidth: 1, priceLineVisible: false }).setData(pts(rows, "macd_signal"));
    }
    chart.timeScale().fitContent();
    return () => chart.remove();
  }, [rows, kind, height, theme]);
  return <div ref={ref} className="w-full" style={{ height }} />;
}

// ---------- recharts helpers ----------
const PALETTE = ["#4f8cff", "#7c5cff", "#22c55e", "#f59e0b", "#ef4444", "#06b6d4", "#ec4899", "#84cc16"];

export function Spark({ data, up = true, height = 50 }: { data: number[]; up?: boolean; height?: number }) {
  const d = data.map((v, i) => ({ i, v }));
  const c = up ? "#22c55e" : "#ef4444";
  return (
    <ResponsiveContainer width="100%" height={height}>
      <AreaChart data={d} margin={{ top: 4, bottom: 0, left: 0, right: 0 }}>
        <YAxis hide domain={["dataMin", "dataMax"]} />
        <Area type="monotone" dataKey="v" stroke={c} fill={c} fillOpacity={0.15} strokeWidth={2} isAnimationActive={false} />
      </AreaChart>
    </ResponsiveContainer>
  );
}

export function ValueArea({ data, dataKey = "value", height = 200, color = "#4f8cff", fmt }:
  { data: any[]; dataKey?: string; height?: number; color?: string; fmt?: (v: number) => string }) {
  return (
    <ResponsiveContainer width="100%" height={height}>
      <AreaChart data={data} margin={{ top: 8, right: 8, left: 0, bottom: 0 }}>
        <XAxis dataKey="time" tick={{ fontSize: 11 }} minTickGap={30} stroke="currentColor" className="text-muted" />
        <YAxis tick={{ fontSize: 11 }} width={70} domain={["auto", "auto"]} tickFormatter={fmt} stroke="currentColor" className="text-muted" />
        <Tooltip formatter={(v: number) => (fmt ? fmt(v) : v)} contentStyle={{ background: "rgb(var(--panel))", border: "1px solid rgb(var(--line))", borderRadius: 8 }} />
        <Area type="monotone" dataKey={dataKey} stroke={color} fill={color} fillOpacity={0.15} strokeWidth={2} />
      </AreaChart>
    </ResponsiveContainer>
  );
}

export function PredictionLine({ data, height = 220 }: { data: any[]; height?: number }) {
  return (
    <ResponsiveContainer width="100%" height={height}>
      <LineChart data={data} margin={{ top: 8, right: 8, left: 0, bottom: 0 }}>
        <XAxis dataKey="name" tick={{ fontSize: 11 }} />
        <YAxis tick={{ fontSize: 11 }} width={60} />
        <Tooltip contentStyle={{ background: "rgb(var(--panel))", border: "1px solid rgb(var(--line))", borderRadius: 8 }} />
        <ReferenceLine y={0} stroke="#888" />
        <Line dataKey="value" stroke="#4f8cff" strokeWidth={2} />
      </LineChart>
    </ResponsiveContainer>
  );
}

export function Donut({ data, height = 190 }: { data: { name: string; value: number }[]; height?: number }) {
  return (
    <div className="flex items-center gap-4">
      <div style={{ width: height, height }}>
        <ResponsiveContainer>
          <PieChart>
            <Pie data={data} dataKey="value" nameKey="name" innerRadius="58%" outerRadius="92%" paddingAngle={2} isAnimationActive={false}>
              {data.map((_, i) => <Cell key={i} fill={PALETTE[i % PALETTE.length]} />)}
            </Pie>
            <Tooltip formatter={(v: number) => `${v}%`} contentStyle={{ background: "rgb(var(--panel))", border: "1px solid rgb(var(--line))", borderRadius: 8 }} />
          </PieChart>
        </ResponsiveContainer>
      </div>
      <div className="flex-1 space-y-1.5 text-sm">
        {data.map((d, i) => (
          <div key={d.name} className="flex items-center gap-2">
            <span className="h-2.5 w-2.5 rounded-sm" style={{ background: PALETTE[i % PALETTE.length] }} />
            <span>{d.name}</span><span className="ml-auto text-muted">{d.value}%</span>
          </div>
        ))}
      </div>
    </div>
  );
}

export function HBars({ data, height = 260 }: { data: { name: string; value: number }[]; height?: number }) {
  return (
    <ResponsiveContainer width="100%" height={height}>
      <BarChart data={data} layout="vertical" margin={{ left: 10, right: 20 }}>
        <XAxis type="number" tick={{ fontSize: 11 }} />
        <YAxis type="category" dataKey="name" width={150} tick={{ fontSize: 11 }} />
        <Tooltip contentStyle={{ background: "rgb(var(--panel))", border: "1px solid rgb(var(--line))", borderRadius: 8 }} />
        <RBar dataKey="value" fill="#4f8cff" radius={[0, 4, 4, 0]} />
      </BarChart>
    </ResponsiveContainer>
  );
}

export function VolumeBars({ data, height = 220 }: { data: { time: string; volume_ratio: number; label: string }[]; height?: number }) {
  return (
    <ResponsiveContainer width="100%" height={height}>
      <BarChart data={data} margin={{ top: 8, right: 8, left: 0, bottom: 0 }}>
        <XAxis dataKey="time" tick={{ fontSize: 10 }} minTickGap={30} />
        <YAxis tick={{ fontSize: 11 }} width={40} />
        <Tooltip contentStyle={{ background: "rgb(var(--panel))", border: "1px solid rgb(var(--line))", borderRadius: 8 }} />
        <ReferenceLine y={1} stroke="#f59e0b" strokeDasharray="4 4" />
        <RBar dataKey="volume_ratio" name="Volume ÷ 20-day avg">
          {data.map((d, i) => <Cell key={i} fill={d.label === "HIGH RISK" ? "#ef4444" : d.label === "WATCH" ? "#f59e0b" : "#4f8cff"} />)}
        </RBar>
      </BarChart>
    </ResponsiveContainer>
  );
}
