"use client";
import Link from "next/link";
import { useMemo, useState } from "react";
import { compact, inr } from "@/lib/api";
import { Card, Change, ErrorBox, ModeBadge, PageHeader, Skeleton, useApi } from "@/components/ui";

export default function Markets() {
  const ov = useApi<any>("/market/overview");
  const all = useApi<any[]>("/stocks");
  const [sort, setSort] = useState<{ k: string; asc: boolean }>({ k: "change_pct", asc: false });
  const [filter, setFilter] = useState("");
  const rows = useMemo(() => {
    const r = (all.data || []).filter((x) => !filter || x.sector === filter);
    return [...r].sort((a, b) => (a[sort.k] > b[sort.k] ? 1 : -1) * (sort.asc ? 1 : -1));
  }, [all.data, sort, filter]);
  const sectors = Array.from(new Set((all.data || []).map((x) => x.sector))).sort();
  const th = (k: string, label: string, right = true) => (
    <th className={"cursor-pointer select-none " + (right ? "text-right" : "")} onClick={() => setSort({ k, asc: sort.k === k ? !sort.asc : false })}>
      {label}{sort.k === k ? (sort.asc ? " ▲" : " ▼") : ""}
    </th>
  );
  return (
    <div>
      <PageHeader title="Markets" sub="Indian indices and large-cap stocks" />
      {all.error && <ErrorBox msg={all.error} retry={all.reload} />}
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {(ov.data?.indices || []).map((q: any) => (
          <Link key={q.symbol} href={`/stocks/${q.symbol}`} className="card hover:border-accent/50">
            <div className="card-title"><span>{q.name}</span><ModeBadge mode={q.data_mode} /></div>
            <div className="text-xl font-bold">{q.price.toLocaleString("en-IN")}</div>
            <Change v={q.change_pct} className="text-sm" />
          </Link>
        ))}
      </div>
      <Card className="mt-4" title={`All stocks (${rows.length})`} right={
        <select className="input w-48" value={filter} onChange={(e) => setFilter(e.target.value)}>
          <option value="">All sectors</option>{sectors.map((s) => <option key={s}>{s}</option>)}
        </select>}>
        {all.loading ? <Skeleton rows={10} /> : (
          <div className="overflow-x-auto">
            <table className="tbl">
              <thead><tr>{th("symbol", "Symbol", false)}<th>Sector</th>{th("price", "Price")}{th("change_pct", "Change")}{th("open", "Open")}{th("high", "High")}{th("low", "Low")}{th("volume", "Volume")}<th>Source</th></tr></thead>
              <tbody>{rows.map((r) => (
                <tr key={r.symbol} className="hover:bg-panel2">
                  <td><Link href={`/stocks/${r.symbol}`} className="font-semibold hover:text-accent">{r.symbol}</Link><div className="text-[11px] text-muted">{r.name}</div></td>
                  <td className="text-muted">{r.sector}</td><td className="text-right">{inr(r.price)}</td><td className="text-right"><Change v={r.change_pct} /></td>
                  <td className="text-right">{inr(r.open)}</td><td className="text-right">{inr(r.high)}</td><td className="text-right">{inr(r.low)}</td>
                  <td className="text-right">{compact(r.volume)}</td><td><ModeBadge mode={r.data_mode} /></td>
                </tr>))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </div>
  );
}
