"use client";
import { useEffect, useState } from "react";
import { api, API_URL, getUser } from "@/lib/api";
import { Card, PageHeader, toast, useApi } from "@/components/ui";
import { ThemeToggle } from "@/components/shell";

export default function Settings() {
  const health = useApi<any>("/health");
  const [user, setUser] = useState<any>(null);
  useEffect(() => { setUser(getUser()); }, []);
  const setMode = async (m: string) => {
    try { await api(`/settings/data-mode?mode=${m}`, { method: "POST" }); toast(`Data mode set to ${m}`); health.reload(); } catch (e: any) { toast(e.message, "err"); }
  };
  const reset = async () => {
    if (!confirm("Reset your paper portfolio to ₹10,00,000 and delete all orders?")) return;
    await api("/paper-trading/reset", { method: "POST" }); toast("Paper portfolio reset");
  };
  const mode = health.data?.data_mode;
  return (
    <div className="max-w-3xl space-y-4">
      <PageHeader title="Settings" />
      <Card title="Account"><div className="text-sm">{user?.full_name || "—"}<div className="text-muted">{user?.email}</div></div></Card>
      <Card title="Data mode">
        <div className="space-y-2 text-sm">
          {[["DEMO", "Demo / Historical", "Uses the bundled dataset only. Works without internet or any API key."], ["API", "External API (with fallback)", "Yahoo Finance first; falls back to the demo dataset automatically if it is unreachable."]].map(([k, t, d]) => (
            <label key={k} className="flex cursor-pointer items-start gap-3 rounded-lg border border-line p-3 hover:bg-panel2">
              <input type="radio" name="mode" checked={mode === k} onChange={() => setMode(k)} className="mt-1" />
              <div><div className="font-semibold">{t}</div><div className="text-muted">{d}</div></div>
            </label>))}
        </div>
      </Card>
      <Card title="Appearance"><div className="flex items-center gap-3 text-sm"><ThemeToggle /> Switch between dark and light mode</div></Card>
      <Card title="Paper portfolio"><button className="btn !bg-down" onClick={reset}>Reset portfolio to ₹10,00,000</button></Card>
      <Card title="System">
        <div className="space-y-1 text-sm">
          <div>Backend: <code>{API_URL}</code> · status <b>{health.data?.status ?? "offline"}</b></div>
          <div>Model: {health.data?.model_version ?? "—"}</div>
          <div>API documentation: <a className="text-accent" href={`${API_URL}/docs`} target="_blank">{API_URL}/docs</a></div>
        </div>
      </Card>
    </div>
  );
}
