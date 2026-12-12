"use client";
import clsx from "clsx";
import { api, inr } from "@/lib/api";
import { Card, Empty, ModeBadge, PageHeader, Skeleton, toast, useApi } from "@/components/ui";
import { OrderTicket } from "@/components/order-ticket";

export default function PaperTrading() {
  const orders = useApi<any[]>("/paper-trading/orders");
  const pf = useApi<any>("/portfolio");
  const refresh = () => { orders.reload(); pf.reload(); };
  const cancel = async (id: string) => { try { await api(`/paper-trading/orders/${id}/cancel`, { method: "POST" }); toast("Order cancelled"); refresh(); } catch (e: any) { toast(e.message, "err"); } };
  const statusCls = (s: string) => s === "FILLED" ? "bg-up/15 text-up" : s === "PENDING" ? "bg-warn/15 text-warn" : "bg-down/15 text-down";
  return (
    <div>
      <PageHeader title="Paper Trading" sub="Simulated orders with virtual funds only — market and limit orders, stop-loss and target" />
      <div className="grid gap-4 lg:grid-cols-[380px_1fr]">
        <OrderTicket onDone={refresh} />
        <div className="space-y-4">
          <Card title="Open positions">
            {!pf.data ? <Skeleton rows={3} /> : pf.data.holdings.length === 0 ? <Empty>No open positions yet. Place your first paper trade.</Empty> : (
              <table className="tbl"><thead><tr><th>Symbol</th><th className="text-right">Qty</th><th className="text-right">Avg price</th><th className="text-right">LTP</th><th className="text-right">P&L</th></tr></thead>
                <tbody>{pf.data.holdings.map((h: any) => (
                  <tr key={h.symbol}><td className="font-semibold">{h.symbol}</td><td className="text-right">{h.quantity}</td><td className="text-right">{inr(h.avg_price)}</td><td className="text-right">{inr(h.ltp)}</td>
                    <td className={clsx("text-right font-medium", h.pnl >= 0 ? "text-up" : "text-down")}>{inr(h.pnl)} ({h.pnl_pct.toFixed(2)}%)</td></tr>))}
                </tbody></table>)}
          </Card>
          <Card title="Order history & trade log">
            {!orders.data ? <Skeleton rows={5} /> : orders.data.length === 0 ? <Empty>No orders yet.</Empty> : (
              <div className="overflow-x-auto"><table className="tbl">
                <thead><tr><th>Time</th><th>Symbol</th><th>Side</th><th>Type</th><th className="text-right">Qty</th><th className="text-right">Price</th><th className="text-right">Realised P&L</th><th>Status</th><th>Note</th><th /></tr></thead>
                <tbody>{orders.data.map((o) => (
                  <tr key={o.id}>
                    <td className="whitespace-nowrap text-muted">{new Date(o.created_at).toLocaleString("en-IN", { dateStyle: "short", timeStyle: "short" })}</td>
                    <td className="font-semibold">{o.symbol}</td><td className={o.side === "BUY" ? "text-up" : "text-down"}>{o.side}</td><td>{o.order_type}</td>
                    <td className="text-right">{o.quantity}</td><td className="text-right">{inr(o.price)}</td>
                    <td className={clsx("text-right", (o.realised_pnl || 0) >= 0 ? "text-up" : "text-down")}>{o.realised_pnl != null ? inr(o.realised_pnl) : "—"}</td>
                    <td><span className={clsx("pill", statusCls(o.status))}>{o.status}</span></td>
                    <td className="max-w-[220px] truncate text-xs text-muted" title={o.note}>{o.note || <ModeBadge mode={o.data_mode} />}</td>
                    <td>{o.status === "PENDING" && <button className="text-xs text-down underline" onClick={() => cancel(o.id)}>Cancel</button>}</td>
                  </tr>))}
                </tbody></table></div>)}
          </Card>
        </div>
      </div>
    </div>
  );
}
