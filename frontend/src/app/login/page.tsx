"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { AlertCircle, Lock, Mail, ShieldCheck } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { useAuth } from "@/lib/auth";

interface DemoAccount {
  role: string;
  label: string;
  email: string;
  school: string;
}

export default function LoginPage() {
  const { login, user } = useAuth();
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [demoAccounts, setDemoAccounts] = useState<DemoAccount[]>([]);
  const [defaultPwd, setDefaultPwd] = useState("Password@123");

  useEffect(() => {
    if (user) router.replace("/dashboard");
  }, [user, router]);

  useEffect(() => {
    apiFetch("/auth/demo-credentials/", { auth: false })
      .then((d) => {
        if (d?.enabled) {
          setDemoAccounts(d.accounts || []);
          if (d.default_password) setDefaultPwd(d.default_password);
        }
      })
      .catch(() => {});
  }, []);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setBusy(true);
    try {
      const u = await login(email.trim(), password);
      router.push(u.role === "SUPER_ADMIN" ? "/super-admin" : "/dashboard");
    } catch (err: any) {
      setError(err.message || "Invalid email or password.");
    } finally {
      setBusy(false);
    }
  };

  const quickFill = (accEmail: string) => {
    setEmail(accEmail);
    setPassword(defaultPwd);
    setError(null);
  };

  return (
    <div className="min-h-screen grid lg:grid-cols-12 bg-surface">
      <div className="hidden lg:flex lg:col-span-5 bg-navy-900 text-white p-10 flex-col justify-between relative overflow-hidden">
        <div>
          <Link href="/" className="flex items-center gap-2.5">
            <div className="h-9 w-9 rounded-lg bg-brand-600 flex items-center justify-center font-bold">S</div>
            <span className="text-lg font-semibold tracking-tight">SchoolOS</span>
          </Link>
          <h2 className="mt-12 text-3xl font-semibold leading-snug">
            Connected campus operations, secured per school tenant.
          </h2>
          <p className="mt-4 text-sm text-slate-300 leading-relaxed">
            Every role signs into one unified backend with strict JWT authentication, backend RBAC,
            isolated school_id queries, and audit logging.
          </p>
        </div>

        <div className="rounded-xl overflow-hidden border border-white/10 mt-8">
          <img
            src="/images/school-library.jpg"
            alt="School library"
            className="w-full h-48 object-cover"
          />
          <div className="p-4 bg-navy-800/90 text-xs text-slate-300 flex items-center gap-2">
            <ShieldCheck className="h-4 w-4 text-brand-500 shrink-0" />
            <span>Demo data for Greenfield Public Academy (900 students) is 100% fictional.</span>
          </div>
        </div>
      </div>

      <div className="lg:col-span-7 flex items-center justify-center p-6 sm:p-10">
        <div className="w-full max-w-lg space-y-6">
          <div>
            <h1 className="text-2xl font-semibold text-slate-900">Sign in to SchoolOS</h1>
            <p className="text-sm text-slate-500 mt-1">Enter your school email and password to continue.</p>
          </div>

          <form onSubmit={handleSubmit} className="card p-6 space-y-4">
            {error && (
              <div className="flex items-start gap-2 rounded-lg bg-rose-50 border border-rose-200 px-3 py-2.5 text-xs text-rose-700">
                <AlertCircle className="h-4 w-4 shrink-0 mt-0.5" />
                <span>{error}</span>
              </div>
            )}
            <div>
              <label className="label" htmlFor="login-email">Email address</label>
              <div className="relative">
                <Mail className="h-4 w-4 text-slate-400 absolute left-3 top-2.5" />
                <input
                  id="login-email"
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  className="input pl-9"
                  placeholder="principal@greenfield.demo"
                />
              </div>
            </div>
            <div>
              <div className="flex items-center justify-between mb-1.5">
                <label className="label !mb-0" htmlFor="login-password">Password</label>
                <Link href="/forgot-password" className="text-xs font-medium text-brand-600 hover:underline">
                  Forgot password?
                </Link>
              </div>
              <div className="relative">
                <Lock className="h-4 w-4 text-slate-400 absolute left-3 top-2.5" />
                <input
                  id="login-password"
                  type="password"
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className="input pl-9"
                  placeholder="••••••••"
                />
              </div>
            </div>
            <button id="login-submit" type="submit" disabled={busy} className="btn-navy w-full !py-2.5">
              {busy ? "Signing in..." : "Sign in"}
            </button>
          </form>

          {demoAccounts.length > 0 && (
            <div className="card p-5">
              <div className="flex items-center justify-between mb-3">
                <p className="text-xs font-semibold uppercase tracking-wide text-slate-600">
                  Fictional Demo Logins (password: <code className="text-slate-900">{defaultPwd}</code>)
                </p>
                <span className="badge bg-amber-50 text-amber-800 border border-amber-200">DEMO</span>
              </div>
              <div className="grid sm:grid-cols-2 gap-2">
                {demoAccounts.map((acc) => (
                  <button
                    key={acc.email}
                    type="button"
                    onClick={() => quickFill(acc.email)}
                    className="text-left rounded-lg border border-slate-200 px-3 py-2 hover:border-brand-600 hover:bg-brand-50/40 transition"
                  >
                    <p className="text-xs font-semibold text-slate-900">{acc.label}</p>
                    <p className="text-[11px] text-slate-500 truncate">{acc.email}</p>
                  </button>
                ))}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
