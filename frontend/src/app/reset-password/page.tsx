"use client";

import React, { Suspense, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { apiFetch } from "@/lib/api";

function ResetForm() {
  const sp = useSearchParams();
  const [token, setToken] = useState(sp.get("token") || "");
  const [newPassword, setNewPassword] = useState("");
  const [done, setDone] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      const res = await apiFetch("/auth/reset-password/", {
        method: "POST",
        auth: false,
        body: JSON.stringify({ token, new_password: newPassword }),
      });
      setDone(res.detail);
    } catch (err: any) {
      setError(err.message);
    }
  };

  return (
    <div className="min-h-screen flex items-center justify-center bg-surface p-6">
      <div className="w-full max-w-md card p-6 space-y-4">
        <h1 className="text-xl font-semibold text-slate-900">Set new password</h1>
        {done ? (
          <div className="space-y-3 text-sm text-emerald-700 bg-emerald-50 border border-emerald-200 p-4 rounded-lg">
            <p>{done}</p>
            <Link href="/login" className="btn-navy w-full">Go to Sign In</Link>
          </div>
        ) : (
          <form onSubmit={submit} className="space-y-4">
            {error && <p className="text-xs text-rose-600">{error}</p>}
            <div>
              <label className="label">Reset Token</label>
              <input className="input" required value={token} onChange={(e) => setToken(e.target.value)} />
            </div>
            <div>
              <label className="label">New Password (min 8 chars)</label>
              <input className="input" type="password" minLength={8} required value={newPassword} onChange={(e) => setNewPassword(e.target.value)} />
            </div>
            <button className="btn-navy w-full">Reset Password</button>
          </form>
        )}
      </div>
    </div>
  );
}

export default function ResetPasswordPage() {
  return (
    <Suspense fallback={<div className="p-8 text-sm">Loading...</div>}>
      <ResetForm />
    </Suspense>
  );
}
