"use client";
import { useEffect, useRef, useState } from "react";
import { api, pct } from "@/lib/api";

export type Hit = { symbol: string; name: string; exchange: string; price: number | null; change_pct: number | null; is_index?: boolean };

/** Debounced stock search: built-in stocks plus any NSE / BSE / US stock found live. */
export function useSymbolSearch(q: string, opts: { stocksOnly?: boolean } = {}) {
  const [res, setRes] = useState<Hit[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const seq = useRef(0);
  useEffect(() => {
    const text = q.trim();
    if (!text) { setRes([]); setLoading(false); setError(""); return; }
    setLoading(true);
    const id = ++seq.current;
    const t = setTimeout(() => {
      api<Hit[]>(`/stocks/search?q=${encodeURIComponent(text)}`)
        .then((r) => { if (id === seq.current) { setRes(opts.stocksOnly ? r.filter((x) => !x.is_index) : r); setError(""); } })
        .catch((e) => { if (id === seq.current) { setRes([]); setError(e.message); } })
        .finally(() => { if (id === seq.current) setLoading(false); });
    }, 300);
    return () => clearTimeout(t);
  }, [q, opts.stocksOnly]);
  return { res, loading, error };
}

export function SearchResults({ q, res, loading, error, onPick }: {
  q: string; res: Hit[]; loading: boolean; error: string; onPick: (symbol: string) => void;
}) {
  if (!q.trim()) return null;
  return (
    <div className="absolute z-40 mt-1 max-h-80 w-full overflow-y-auto rounded-xl border border-line bg-panel shadow-xl">
      {loading && res.length === 0 && <div className="px-3 py-2 text-sm text-muted">Searching… (the first search can take up to a minute while the server wakes up)</div>}
      {!loading && error && <div className="px-3 py-2 text-sm text-down">{error}</div>}
      {!loading && !error && res.length === 0 && (
        <div className="px-3 py-2 text-sm text-muted">No stocks found for “{q.trim()}”. Try the company name (e.g. Tata Motors) or the NSE symbol.</div>
      )}
      {res.map((r) => (
        <button key={r.symbol} type="button" onMouseDown={(e) => e.preventDefault()} onClick={() => onPick(r.symbol)}
          className="flex w-full items-center gap-3 px-3 py-2 text-left text-sm hover:bg-panel2">
          <span className="w-28 shrink-0 truncate font-semibold">{r.symbol}</span>
          <span className="flex-1 truncate text-muted">{r.name} · {r.exchange}</span>
          {r.price != null ? (
            <>
              <span className="shrink-0">₹{r.price.toLocaleString("en-IN")}</span>
              <span className={(r.change_pct ?? 0) >= 0 ? "shrink-0 text-up" : "shrink-0 text-down"}>{pct(r.change_pct)}</span>
            </>
          ) : <span className="shrink-0 text-xs text-accent">View →</span>}
        </button>
      ))}
    </div>
  );
}
