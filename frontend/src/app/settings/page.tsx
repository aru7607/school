"use client";

import React, { useEffect, useState } from "react";
import { Save, Shield } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { PageHeader, StatusBadge } from "@/components/ui";
import { apiFetch } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { formatDate } from "@/lib/types";

export default function SettingsPage() {
  const { user, refreshUser } = useAuth();
  const isMgmt = user && ["PRINCIPAL", "ADMIN", "SUPER_ADMIN"].includes(user.role);
  const [tab, setTab] = useState<"profile" | "integrations" | "audits" | "privacy">("profile");
  const [profile, setProfile] = useState({ first_name: "", last_name: "", phone: "", bio: "" });
  const [pwd, setPwd] = useState({ current_password: "", new_password: "" });
  const [integrations, setIntegrations] = useState<any>(null);
  const [audits, setAudits] = useState<any[]>([]);
  const [privacyReqs, setPrivacyReqs] = useState<any[]>([]);
  const [privForm, setPrivForm] = useState({ request_type: "DATA_EXPORT", reason: "" });
  const [msg, setMsg] = useState<string | null>(null);

  useEffect(() => {
    if (!user) return;
    setProfile({ first_name: user.first_name || "", last_name: user.last_name || "", phone: user.phone || "", bio: user.bio || "" });
    if (isMgmt) {
      apiFetch("/core/integrations/status/").then(setIntegrations).catch(() => {});
      apiFetch("/core/audit-logs/?page_size=40").then((d) => setAudits(d.results || [])).catch(() => {});
    }
    apiFetch("/core/privacy-requests/?page_size=25").then((d) => setPrivacyReqs(d.results || [])).catch(() => {});
  }, [user, isMgmt]);

  const saveProfile = async (e: React.FormEvent) => {
    e.preventDefault();
    await apiFetch("/auth/me/", { method: "PATCH", body: JSON.stringify(profile) });
    await refreshUser();
    setMsg("Profile updated.");
  };

  const changePassword = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiFetch("/auth/change-password/", { method: "POST", body: JSON.stringify(pwd) });
      setPwd({ current_password: "", new_password: "" });
      setMsg("Password changed successfully.");
    } catch (err: any) {
      setMsg(`Error: ${err.message}`);
    }
  };

  const submitPrivacy = async (e: React.FormEvent) => {
    e.preventDefault();
    await apiFetch("/core/privacy-requests/", { method: "POST", body: JSON.stringify(privForm) });
    setPrivForm({ request_type: "DATA_EXPORT", reason: "" });
    const d = await apiFetch("/core/privacy-requests/?page_size=25");
    setPrivacyReqs(d.results || []);
    setMsg("Privacy request logged for review.");
  };

  return (
    <AppShell>
      <PageHeader title="Settings, Security & Integrations" subtitle="Profile controls, external integration status, audit trail, and data privacy requests." />
      {msg && <div className="mb-4 card p-3 text-xs bg-brand-50 text-brand-800 border-brand-200">{msg}</div>}

      <div className="flex flex-wrap gap-1 rounded-lg border border-slate-200 bg-white p-1 mb-5 w-fit">
        <button onClick={() => setTab("profile")} className={`px-3 py-1.5 text-xs font-medium rounded-md ${tab === "profile" ? "bg-navy-900 text-white" : "text-slate-600"}`}>Profile & Password</button>
        {isMgmt && <button onClick={() => setTab("integrations")} className={`px-3 py-1.5 text-xs font-medium rounded-md ${tab === "integrations" ? "bg-navy-900 text-white" : "text-slate-600"}`}>Integrations</button>}
        {isMgmt && <button onClick={() => setTab("audits")} className={`px-3 py-1.5 text-xs font-medium rounded-md ${tab === "audits" ? "bg-navy-900 text-white" : "text-slate-600"}`}>Audit Logs</button>}
        <button onClick={() => setTab("privacy")} className={`px-3 py-1.5 text-xs font-medium rounded-md ${tab === "privacy" ? "bg-navy-900 text-white" : "text-slate-600"}`}>Data Privacy</button>
      </div>

      {tab === "profile" && (
        <div className="grid lg:grid-cols-2 gap-5">
          <form onSubmit={saveProfile} className="card p-5 space-y-3">
            <h2 className="text-sm font-semibold">Profile Details</h2>
            <div className="grid grid-cols-2 gap-3">
              <div><label className="label">First Name</label><input className="input" value={profile.first_name} onChange={(e) => setProfile({ ...profile, first_name: e.target.value })} /></div>
              <div><label className="label">Last Name</label><input className="input" value={profile.last_name} onChange={(e) => setProfile({ ...profile, last_name: e.target.value })} /></div>
            </div>
            <div><label className="label">Phone</label><input className="input" value={profile.phone} onChange={(e) => setProfile({ ...profile, phone: e.target.value })} /></div>
            <div><label className="label">Bio</label><textarea className="input" rows={2} value={profile.bio} onChange={(e) => setProfile({ ...profile, bio: e.target.value })} /></div>
            <button type="submit" className="btn-navy"><Save className="h-4 w-4" /> Save Profile</button>
          </form>

          <form onSubmit={changePassword} className="card p-5 space-y-3">
            <h2 className="text-sm font-semibold">Change Password</h2>
            <div><label className="label">Current Password</label><input className="input" type="password" required value={pwd.current_password} onChange={(e) => setPwd({ ...pwd, current_password: e.target.value })} /></div>
            <div><label className="label">New Password (min 8 chars)</label><input className="input" type="password" minLength={8} required value={pwd.new_password} onChange={(e) => setPwd({ ...pwd, new_password: e.target.value })} /></div>
            <button type="submit" className="btn-secondary">Update Password</button>
          </form>
        </div>
      )}

      {tab === "integrations" && isMgmt && (
        <div className="space-y-4">
          <div className="card p-4 text-xs text-slate-600 flex items-center gap-2 bg-slate-50">
            <Shield className="h-4 w-4 text-brand-600 shrink-0" />
            <span>External providers are configured exclusively through environment variables (see <code>.env.example</code>). Secrets are never exposed to the browser.</span>
          </div>
          <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
            {integrations && Object.entries(integrations).map(([key, v]: any) => (
              <div key={key} className="card p-5 space-y-2">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-semibold uppercase text-slate-800">{key.replace("_", " ")}</span>
                  <StatusBadge value={v.is_mock ? "MOCK / SANDBOX" : "LIVE"} />
                </div>
                <p className="text-sm font-medium text-slate-900">{v.label}</p>
                <p className="text-xs text-slate-500">Provider code: <code>{v.provider}</code></p>
              </div>
            ))}
          </div>
        </div>
      )}

      {tab === "audits" && isMgmt && (
        <div className="card overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full">
              <thead><tr><th className="th">Time</th><th className="th">Actor</th><th className="th">Action</th><th className="th">Resource</th><th className="th">Summary</th></tr></thead>
              <tbody>
                {audits.map((a) => (
                  <tr key={a.id}>
                    <td className="td text-xs whitespace-nowrap">{formatDate(a.created_at)}</td>
                    <td className="td text-xs">{a.actor_email || "System"} <span className="text-slate-400">({a.actor_role})</span></td>
                    <td className="td"><StatusBadge value={a.action} /></td>
                    <td className="td text-xs font-mono">{a.resource_type}</td>
                    <td className="td text-xs text-slate-700">{a.summary}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {tab === "privacy" && (
        <div className="grid lg:grid-cols-2 gap-5">
          <form onSubmit={submitPrivacy} className="card p-5 space-y-3">
            <h2 className="text-sm font-semibold">Request Data Export or Deletion</h2>
            <div>
              <label className="label">Request Type</label>
              <select className="input" value={privForm.request_type} onChange={(e) => setPrivForm({ ...privForm, request_type: e.target.value })}>
                <option value="DATA_EXPORT">Export My Data</option>
                <option value="DATA_DELETION">Delete My Data (Subject to Retention Law)</option>
              </select>
            </div>
            <div><label className="label">Reason / Details</label><textarea className="input" rows={3} required value={privForm.reason} onChange={(e) => setPrivForm({ ...privForm, reason: e.target.value })} /></div>
            <button type="submit" className="btn-navy">Submit Request</button>
          </form>

          <div className="card p-5 space-y-3">
            <h2 className="text-sm font-semibold">My / School Privacy Requests</h2>
            {privacyReqs.length === 0 ? <p className="text-xs text-slate-500">No requests submitted.</p> : privacyReqs.map((r) => (
              <div key={r.id} className="p-3 rounded-lg bg-slate-50 text-xs space-y-1">
                <div className="flex justify-between">
                  <span className="font-semibold">{r.request_type.replace("_", " ")}</span>
                  <StatusBadge value={r.status} />
                </div>
                <p className="text-slate-600">{r.reason}</p>
                <p className="text-slate-400">{r.requester_name} · {formatDate(r.created_at)}</p>
              </div>
            ))}
          </div>
        </div>
      )}
    </AppShell>
  );
}
