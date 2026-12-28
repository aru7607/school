"use client";

import React, { useState } from "react";
import Link from "next/link";
import { ArrowLeft, CheckCircle2 } from "lucide-react";
import { apiFetch } from "@/lib/api";

export default function ForgotPasswordPage() {
  const [email, setEmail] = useState("");
  const [result, setResult] = useState<any>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const res = await apiFetch("/auth/forgot-password/", {
        method: "POST",
        auth: false,
        body: JSON.stringify({ email }),
      });
      setResult(res);
    } catch (err: any) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="min-h-screen flex items-center justify-center bg-surface p-6">
      <div className="w-full max-w-md card p-6 space-y-4">
        <Link href="/login" className="inline-flex items-center gap-1.5 text-xs text-slate-500 hover:text-slate-900">
          <ArrowLeft className="h-3.5 w-3.5" /> Back to login
        </Link>
        <h1 className="text-xl font-semibold text-slate-900">Reset your password</h1>
        <p className="text-sm text-slate-500">Enter your account email to generate a password reset token.</p>
        {result ? (
          <div className="rounded-lg bg-emerald-50 border border-emerald-200 p-4 text-xs text-emerald-800 space-y-2">
            <div className="flex items-center gap-2 font-semibold">
              <CheckCircle2 className="h-4 w-4" /> {result.detail}
            </div>
            <p>Delivery adapter: <strong>{result.delivery_mode}</strong></p>
            {result.dev_reset_token && (
              <div className="p-2 bg-white rounded border border-emerald-200 break-all">
                <p className="text-[11px] text-slate-500 mb-1">Dev/Demo Reset Token:</p>
                <code>{result.dev_reset_token}</code>
                <div className="mt-2">
                  <Link href={`/reset-password?token=${encodeURIComponent(result.dev_reset_token)}`} className="text-brand-600 font-medium hover:underline">
                    Proceed to Reset Password →
                  </Link>
                </div>
              </div>
            )}
          </div>
        ) : (
          <form onSubmit={submit} className="space-y-4">
            {error && <p className="text-xs text-rose-600">{error}</p>}
            <div>
              <label className="label">Account Email</label>
              <input className="input" type="email" required value={email} onChange={(e) => setEmail(e.target.value)} />
            </div>
            <button className="btn-navy w-full" disabled={busy}>
              {busy ? "Issuing token..." : "Request Reset Token"}
            </button>
          </form>
        )}
      </div>
    </div>
  );
}
