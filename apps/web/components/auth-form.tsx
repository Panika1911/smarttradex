"use client";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { api, setSession, wakeBackend } from "@/lib/api";
import { Logo } from "./shell";

export function AuthForm({ mode }: { mode: "login" | "register" }) {
  const router = useRouter();
  useEffect(() => { wakeBackend(); }, []); // start waking the server while the user types
  const [email, setEmail] = useState(mode === "login" ? "demo@smarttradex.app" : "");
  const [password, setPassword] = useState(mode === "login" ? "Demo@1234" : "");
  const [name, setName] = useState("");
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setErr("");
    if (mode === "register" && password.length < 8) return setErr("Password must be at least 8 characters");
    setBusy(true);
    try {
      const r = await api(`/auth/${mode}`, { body: mode === "login" ? { email, password } : { email, password, full_name: name } });
      setSession(r.access_token, r.user);
      router.push("/dashboard");
    } catch (e: any) { setErr(e.message); } finally { setBusy(false); }
  };
  return (
    <div className="flex min-h-screen">
      <div className="hidden flex-1 flex-col justify-center bg-gradient-to-br from-[#0f1d3d] to-[#1b1446] p-16 text-white lg:flex">
        <Logo />
        <h2 className="mt-8 text-4xl font-extrabold leading-tight">Learn the market<br />without risking money.</h2>
        <p className="mt-4 max-w-md text-white/70">Every new account starts with ₹10,00,000 of virtual capital for paper trading, AI analysis and risk insights.</p>
      </div>
      <div className="flex flex-1 items-center justify-center p-6">
        <form onSubmit={submit} className="card w-full max-w-md p-8">
          <div className="lg:hidden"><Logo /></div>
          <h1 className="mt-2 text-2xl font-bold">{mode === "login" ? "Welcome back" : "Create your account"}</h1>
          <p className="mt-1 text-sm text-muted">{mode === "login" ? "Log in to continue to your dashboard" : "Start paper trading with virtual money"}</p>
          {mode === "register" && (<><label className="label">Full name</label><input className="input" value={name} onChange={(e) => setName(e.target.value)} placeholder="Your name" /></>)}
          <label className="label">Email address</label>
          <input className="input" type="email" required value={email} onChange={(e) => setEmail(e.target.value)} />
          <label className="label">Password</label>
          <input className="input" type="password" required value={password} onChange={(e) => setPassword(e.target.value)} placeholder={mode === "register" ? "At least 8 characters" : ""} />
          {err && <p className="mt-3 rounded-lg bg-down/10 p-2 text-sm text-down">{err}</p>}
          <button className="btn mt-5 w-full py-2.5" disabled={busy}>{busy ? "Please wait…" : mode === "login" ? "Log In" : "Create Account"}</button>
          <p className="mt-4 text-center text-sm text-muted">
            {mode === "login" ? <>No account? <Link className="text-accent" href="/register">Register</Link></> : <>Have an account? <Link className="text-accent" href="/login">Log in</Link></>}
          </p>
          <p className="mt-4 text-center text-xs text-muted">Passwords are stored as bcrypt hashes · JWT session<br />Academic prototype — paper trading only, no real money.</p>
        </form>
      </div>
    </div>
  );
}
