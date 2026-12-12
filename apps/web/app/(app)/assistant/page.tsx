"use client";
import clsx from "clsx";
import { useEffect, useRef, useState } from "react";
import { Bot, Plus, Send, Trash2 } from "lucide-react";
import { api } from "@/lib/api";
import { toast, useApi } from "@/components/ui";

type Msg = { role: "user" | "assistant"; content: string };
const SUGGESTIONS = ["Why is INFY bullish?", "What is the risk of my portfolio?", "Which stocks in my watchlist have strong momentum?", "Explain RSI", "What does MACD mean?", "Should I buy TCS now?"];

// minimal formatting: **bold**, _italic_, line breaks (rendered as React nodes, never as raw HTML)
function Rich({ text }: { text: string }) {
  return <>{text.split("\n").map((line, i) => (
    <div key={i} className={line.trim() === "" ? "h-2" : ""}>
      {line.split(/(\*\*[^*]+\*\*|_[^_]+_)/).map((p, j) =>
        p.startsWith("**") ? <b key={j}>{p.slice(2, -2)}</b> : p.startsWith("_") && p.endsWith("_") && p.length > 2 ? <i key={j} className="text-muted">{p.slice(1, -1)}</i> : <span key={j}>{p}</span>)}
    </div>))}</>;
}

export default function Assistant() {
  const convs = useApi<any[]>("/assistant/conversations");
  const [cid, setCid] = useState<string | null>(null);
  const [msgs, setMsgs] = useState<Msg[]>([]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const end = useRef<HTMLDivElement>(null);
  useEffect(() => { end.current?.scrollIntoView({ behavior: "smooth" }); }, [msgs, busy]);

  const open = async (id: string) => { const c = await api(`/assistant/conversations/${id}`); setCid(id); setMsgs(c.messages); };
  const del = async (id: string) => { await api(`/assistant/conversations/${id}`, { method: "DELETE" }); if (id === cid) { setCid(null); setMsgs([]); } convs.reload(); };
  const send = async (text = input) => {
    if (!text.trim() || busy) return;
    setInput("");
    setMsgs((m) => [...m, { role: "user", content: text }]);
    setBusy(true);
    try {
      const r = await api("/assistant", { body: { message: text, conversation_id: cid } });
      setCid(r.conversation_id);
      setMsgs((m) => [...m, { role: "assistant", content: r.reply }]);
      convs.reload();
    } catch (e: any) { toast(e.message, "err"); } finally { setBusy(false); }
  };

  return (
    <div className="grid h-[calc(100vh-150px)] gap-4 lg:grid-cols-[260px_1fr]">
      <div className="card flex flex-col overflow-hidden">
        <button className="btn mb-3" onClick={() => { setCid(null); setMsgs([]); }}><Plus size={16} />New chat</button>
        <div className="text-xs font-semibold text-muted">PREVIOUS CHATS</div>
        <div className="mt-2 flex-1 space-y-1 overflow-y-auto">
          {convs.data?.map((c) => (
            <div key={c.id} className={clsx("group flex items-center rounded-lg px-2 py-2 text-sm", c.id === cid ? "bg-accent/10" : "hover:bg-panel2")}>
              <button className="flex-1 truncate text-left" onClick={() => open(c.id)}>{c.title}</button>
              <button className="hidden text-muted hover:text-down group-hover:block" onClick={() => del(c.id)}><Trash2 size={14} /></button>
            </div>))}
          {convs.data?.length === 0 && <p className="text-xs text-muted">No chats yet.</p>}
        </div>
      </div>
      <div className="card flex flex-col overflow-hidden">
        <div className="card-title"><span className="flex items-center gap-2"><Bot size={16} className="text-accent" />SmartTradeX AI</span><span className="pill bg-accent/15 text-accent">Grounded on your platform data</span></div>
        <div className="flex-1 space-y-3 overflow-y-auto pr-1">
          {msgs.length === 0 && (
            <div className="py-10 text-center">
              <Bot size={40} className="mx-auto text-accent" />
              <p className="mt-2 text-sm text-muted">Ask about stocks, indicators or your paper portfolio.</p>
              <div className="mt-4 flex flex-wrap justify-center gap-2">{SUGGESTIONS.map((s) => <button key={s} className="btn-ghost text-xs" onClick={() => send(s)}>{s}</button>)}</div>
            </div>)}
          {msgs.map((m, i) => (
            <div key={i} className={clsx("flex", m.role === "user" ? "justify-end" : "justify-start")}>
              <div className={clsx("max-w-[80%] rounded-2xl px-4 py-3 text-sm leading-relaxed", m.role === "user" ? "bg-accent text-white" : "bg-panel2")}><Rich text={m.content} /></div>
            </div>))}
          {busy && <div className="text-sm text-muted">SmartTradeX AI is thinking…</div>}
          <div ref={end} />
        </div>
        <form className="mt-3 flex gap-2" onSubmit={(e) => { e.preventDefault(); send(); }}>
          <input className="input flex-1" value={input} onChange={(e) => setInput(e.target.value)} placeholder="Ask about your stocks, portfolio or indicators…" maxLength={1000} />
          <button className="btn" disabled={busy || !input.trim()}><Send size={16} /></button>
        </form>
        <p className="mt-2 text-xs italic text-muted">The assistant explains data available in SmartTradeX. It is not a financial advisor and does not give buy/sell instructions.</p>
      </div>
    </div>
  );
}
