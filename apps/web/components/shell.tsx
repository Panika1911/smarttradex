"use client";
import clsx from "clsx";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import {
  Activity, AlertTriangle, Bell, Bot, BriefcaseBusiness, Filter, Gauge, LayoutDashboard, LineChart, LogOut,
  Menu, Moon, Newspaper, Search, Settings, ShieldAlert, Sparkles, Star, Sun, X,
} from "lucide-react";
import { api, clearSession, getToken, getUser, pct } from "@/lib/api";
import { ModeBadge } from "./ui";

const NAV = [
  { href: "/dashboard", label: "Dashboard", icon: LayoutDashboard },
  { href: "/markets", label: "Markets", icon: LineChart },
  { href: "/watchlist", label: "Watchlist", icon: Star },
  { href: "/screener", label: "Screener", icon: Filter },
  { href: "/paper-trading", label: "Paper Trading", icon: Activity },
  { href: "/portfolio", label: "Portfolio", icon: BriefcaseBusiness },
  { href: "/ai-insights", label: "AI Insights", icon: Sparkles },
  { href: "/news", label: "News", icon: Newspaper },
  { href: "/risk", label: "Risk", icon: Gauge },
  { href: "/anomalies", label: "Anomalies", icon: ShieldAlert },
  { href: "/alerts", label: "Alerts", icon: Bell },
  { href: "/assistant", label: "AI Assistant", icon: Bot },
  { href: "/settings", label: "Settings", icon: Settings },
];

export function Logo({ small = false }: { small?: boolean }) {
  return (
    <div className="flex items-center gap-2.5">
      <div className={clsx("flex items-center justify-center rounded-lg bg-gradient-to-br from-accent to-accent2 font-extrabold text-white", small ? "h-7 w-7 text-xs" : "h-9 w-9 text-sm")}>S↗</div>
      <span className={clsx("font-bold tracking-tight", small ? "text-base" : "text-lg")}>SmartTradeX</span>
    </div>
  );
}

export function ThemeToggle() {
  const [dark, setDark] = useState(true);
  useEffect(() => { setDark(document.documentElement.classList.contains("dark")); }, []);
  const flip = () => {
    const d = !dark;
    setDark(d);
    document.documentElement.classList.toggle("dark", d);
    try { localStorage.setItem("stx_theme", d ? "dark" : "light"); } catch {}
    window.dispatchEvent(new Event("stx-theme"));
  };
  return <button onClick={flip} className="btn-ghost h-9 w-9 p-0" aria-label="Toggle theme">{dark ? <Sun size={16} /> : <Moon size={16} />}</button>;
}

function GlobalSearch() {
  const [q, setQ] = useState("");
  const [res, setRes] = useState<any[]>([]);
  const [open, setOpen] = useState(false);
  const router = useRouter();
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => {  // debounced search
    if (!q.trim()) { setRes([]); return; }
    const t = setTimeout(() => api(`/stocks/search?q=${encodeURIComponent(q)}`).then(setRes).catch(() => setRes([])), 300);
    return () => clearTimeout(t);
  }, [q]);
  useEffect(() => {
    const h = (e: MouseEvent) => { if (box.current && !box.current.contains(e.target as Node)) setOpen(false); };
    document.addEventListener("mousedown", h);
    return () => document.removeEventListener("mousedown", h);
  }, []);
  const go = (s: string) => { setOpen(false); setQ(""); router.push(`/stocks/${s}`); };
  return (
    <div ref={box} className="relative w-full max-w-md">
      <Search size={16} className="absolute left-3 top-2.5 text-muted" />
      <input className="input pl-9" placeholder="Search stocks (e.g. INFY, TCS, RELIANCE)…" value={q}
        onChange={(e) => { setQ(e.target.value); setOpen(true); }} onFocus={() => setOpen(true)}
        onKeyDown={(e) => { if (e.key === "Enter" && res[0]) go(res[0].symbol); }} />
      {open && res.length > 0 && (
        <div className="absolute z-40 mt-1 w-full overflow-hidden rounded-xl border border-line bg-panel shadow-xl">
          {res.map((r) => (
            <button key={r.symbol} onClick={() => go(r.symbol)} className="flex w-full items-center gap-3 px-3 py-2 text-left text-sm hover:bg-panel2">
              <span className="w-24 font-semibold">{r.symbol}</span>
              <span className="flex-1 truncate text-muted">{r.name} · {r.exchange}</span>
              <span>₹{r.price.toLocaleString("en-IN")}</span>
              <span className={r.change_pct >= 0 ? "text-up" : "text-down"}>{pct(r.change_pct)}</span>
            </button>
          ))}
        </div>
      )}
    </div>
  );
}

export function AppShell({ children }: { children: React.ReactNode }) {
  const path = usePathname();
  const router = useRouter();
  const [ready, setReady] = useState(false);
  const [mode, setMode] = useState<string>("");
  const [menu, setMenu] = useState(false);
  const [user, setUser] = useState<{ email: string; full_name: string } | null>(null);
  useEffect(() => {
    if (!getToken()) { router.replace("/login"); return; }
    setUser(getUser());
    setReady(true);
    api("/health").then((h) => setMode(h.data_mode)).catch(() => setMode("OFFLINE"));
  }, [router]);
  useEffect(() => { setMenu(false); }, [path]);
  if (!ready) return null;
  const initials = (user?.full_name || user?.email || "U").split(/[\s@]/).filter(Boolean).slice(0, 2).map((s) => s[0]?.toUpperCase()).join("");
  return (
    <div className="flex min-h-screen">
      <aside className={clsx("fixed inset-y-0 left-0 z-30 w-60 border-r border-line bg-panel p-4 transition-transform lg:static lg:translate-x-0", menu ? "translate-x-0" : "-translate-x-full")}>
        <div className="mb-6 flex items-center justify-between"><Link href="/dashboard"><Logo /></Link><button className="lg:hidden" onClick={() => setMenu(false)}><X size={18} /></button></div>
        <nav className="space-y-0.5">
          {NAV.map(({ href, label, icon: Icon }) => {
            const active = path === href || (href !== "/dashboard" && path.startsWith(href));
            return (
              <Link key={href} href={href} className={clsx("flex items-center gap-3 rounded-lg px-3 py-2 text-sm", active ? "bg-accent/10 font-semibold text-accent" : "text-muted hover:bg-panel2 hover:text-fg")}>
                <Icon size={17} />{label}
              </Link>
            );
          })}
        </nav>
        <div className="mt-6 rounded-xl border border-line bg-panel2 p-3 text-xs text-muted">
          <div className="font-semibold text-fg">Virtual capital ₹10,00,000</div>
          Academic project · paper trading only · no real money
        </div>
      </aside>
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-20 flex h-16 items-center gap-3 border-b border-line bg-bg/90 px-4 backdrop-blur lg:px-6">
          <button className="lg:hidden" onClick={() => setMenu(true)}><Menu size={20} /></button>
          <GlobalSearch />
          <div className="flex-1" />
          <span className="hidden text-xs text-muted sm:inline">DATA MODE</span>
          {mode === "OFFLINE" ? <span className="pill bg-down/15 text-down"><AlertTriangle size={12} className="mr-1" />API OFFLINE</span> : <ModeBadge mode={mode === "API" ? "LIVE / FALLBACK" : "DEMO"} />}
          <ThemeToggle />
          <div className="flex items-center gap-2">
            <div className="flex h-9 w-9 items-center justify-center rounded-full bg-accent/20 text-xs font-bold text-accent" title={user?.email}>{initials}</div>
            <button className="btn-ghost h-9 w-9 p-0" title="Log out" onClick={() => { clearSession(); router.push("/login"); }}><LogOut size={16} /></button>
          </div>
        </header>
        <main className="flex-1 p-4 lg:p-6">{children}</main>
        <footer className="border-t border-line px-6 py-3 text-xs text-muted">
          SmartTradeX — academic prototype. Prices may be DEMO/HISTORICAL data. AI output is analysis, not financial advice.
        </footer>
      </div>
    </div>
  );
}
