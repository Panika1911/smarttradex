// Small typed client for the SmartTradeX FastAPI backend.
export const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

export function getToken(): string | null {
  if (typeof window === "undefined") return null;
  try { return localStorage.getItem("stx_token"); } catch { return null; }
}
// in-memory + per-tab cache of GET responses (see useApi); cleared whenever the user changes
export const apiMemo = new Map<string, unknown>();
export function dropApiCache() {
  apiMemo.clear();
  try { Object.keys(sessionStorage).filter((k) => k.startsWith("stx:")).forEach((k) => sessionStorage.removeItem(k)); } catch { /* ignore */ }
}
/** Wakes the free-tier server early (it sleeps after 15 idle minutes). */
export function wakeBackend() {
  if (typeof window === "undefined") return;
  fetch(`${API_URL}/api/health`, { cache: "no-store" }).catch(() => undefined);
}
export function setSession(token: string, user: unknown) {
  dropApiCache();
  localStorage.setItem("stx_token", token);
  localStorage.setItem("stx_user", JSON.stringify(user));
}
export function clearSession() {
  dropApiCache();
  localStorage.removeItem("stx_token");
  localStorage.removeItem("stx_user");
}
export function getUser(): { email: string; full_name: string } | null {
  try { return JSON.parse(localStorage.getItem("stx_user") || "null"); } catch { return null; }
}

export async function api<T = any>(path: string, opts: { method?: string; body?: unknown } = {}): Promise<T> {
  const headers: Record<string, string> = { "Content-Type": "application/json" };
  const token = getToken();
  if (token) headers.Authorization = `Bearer ${token}`;
  let res: Response;
  try {
    res = await fetch(`${API_URL}/api${path}`, {
      method: opts.method || (opts.body ? "POST" : "GET"),
      headers,
      body: opts.body ? JSON.stringify(opts.body) : undefined,
      cache: "no-store",
    });
  } catch {
    throw new ApiError(0, "Cannot reach the SmartTradeX backend. Is it running on " + API_URL + "?");
  }
  if (res.status === 401 && typeof window !== "undefined" && !path.startsWith("/auth")) {
    clearSession();
    window.location.href = "/login";
  }
  if (res.status === 204) return undefined as T;
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const d = (data as any).detail;
    const msg = Array.isArray(d) ? d.map((x: any) => x.msg).join("; ") : d || res.statusText;
    throw new ApiError(res.status, msg);
  }
  return data as T;
}

// ---------- formatting helpers ----------
export const inr = (v: number | null | undefined, d = 2) =>
  v == null ? "—" : "₹" + v.toLocaleString("en-IN", { minimumFractionDigits: d, maximumFractionDigits: d });
export const num = (v: number | null | undefined, d = 2) =>
  v == null ? "—" : v.toLocaleString("en-IN", { minimumFractionDigits: d, maximumFractionDigits: d });
export const pct = (v: number | null | undefined, d = 2) => (v == null ? "—" : `${v > 0 ? "+" : ""}${v.toFixed(d)}%`);
export const compact = (v: number | null | undefined) => {
  if (v == null) return "—";
  if (v >= 1e7) return (v / 1e7).toFixed(2) + " Cr";
  if (v >= 1e5) return (v / 1e5).toFixed(2) + " L";
  if (v >= 1e3) return (v / 1e3).toFixed(1) + "K";
  return String(v);
};
