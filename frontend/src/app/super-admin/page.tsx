"use client";

import React, { useEffect, useState } from "react";
import { Building2, Plus, Server } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { LoadingBlock, Modal, PageHeader, StatCard, StatusBadge } from "@/components/ui";
import { apiFetch } from "@/lib/api";

export default function SuperAdminPage() {
  const [schools, setSchools] = useState<any[]>([]);
  const [plans, setPlans] = useState<any[]>([]);
  const [health, setHealth] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [open, setOpen] = useState(false);
  const [form, setForm] = useState({ name: "", slug: "", code: "", email: "", city: "", country: "India", subscription_plan: "" });
  const [msg, setMsg] = useState<string | null>(null);

  const load = async () => {
    setLoading(true);
    try {
      const [s, p, h] = await Promise.all([
        apiFetch("/core/schools/?page_size=50"),
        apiFetch("/core/plans/?page_size=50"),
        apiFetch("/core/health/", { auth: false }),
      ]);
      setSchools(s.results || []);
      setPlans(p.results || []);
      setHealth(h);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const createSchool = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiFetch("/core/schools/", { method: "POST", body: JSON.stringify(form) });
      setOpen(false);
      setMsg("New school tenant created cleanly.");
      setForm({ name: "", slug: "", code: "", email: "", city: "", country: "India", subscription_plan: "" });
      load();
    } catch (err: any) {
      setMsg(`Error: ${err.message}`);
    }
  };

  const toggleStatus = async (s: any) => {
    const next = s.status === "ACTIVE" ? "SUSPENDED" : "ACTIVE";
    await apiFetch(`/core/schools/${s.id}/`, { method: "PATCH", body: JSON.stringify({ status: next }) });
    load();
  };

  return (
    <AppShell>
      <PageHeader
        title="Super Admin Console"
        subtitle="Manage registered schools, subscriptions, and live platform health."
        actions={
          <button onClick={() => setOpen(true)} className="btn-navy">
            <Plus className="h-4 w-4" /> Register School
          </button>
        }
      />
      {msg && <div className="mb-4 card p-3 text-xs bg-brand-50 text-brand-700 border-brand-200">{msg}</div>}
      {loading ? (
        <LoadingBlock />
      ) : (
        <div className="space-y-6">
          <div className="grid sm:grid-cols-3 gap-4">
            <StatCard label="Schools" value={schools.length} icon={<Building2 className="h-5 w-5" />} tone="navy" />
            <StatCard label="Database Status" value={health?.database?.ok ? "Healthy" : "Down"} sublabel={health?.database?.engine} icon={<Server className="h-5 w-5" />} tone="emerald" />
            <StatCard label="Subscription Tiers" value={plans.length} icon={<Building2 className="h-5 w-5" />} tone="blue" />
          </div>

          <div className="card overflow-hidden">
            <div className="px-5 py-4 border-b border-slate-100"><h2 className="text-sm font-semibold">Registered Tenant Schools</h2></div>
            <div className="overflow-x-auto">
              <table className="w-full">
                <thead>
                  <tr>
                    <th className="th">School Name</th>
                    <th className="th">Slug / Code</th>
                    <th className="th">Plan</th>
                    <th className="th">Students</th>
                    <th className="th">Users</th>
                    <th className="th">Status</th>
                    <th className="th">Action</th>
                  </tr>
                </thead>
                <tbody>
                  {schools.map((s) => (
                    <tr key={s.id} className="hover:bg-slate-50">
                      <td className="td font-medium text-slate-900">{s.name}</td>
                      <td className="td font-mono text-xs">{s.slug} / {s.code}</td>
                      <td className="td">{s.subscription_plan_name || "—"}</td>
                      <td className="td tabular-nums">{s.student_count}</td>
                      <td className="td tabular-nums">{s.user_count}</td>
                      <td className="td"><StatusBadge value={s.status} /></td>
                      <td className="td">
                        <button onClick={() => toggleStatus(s)} className="btn-secondary !py-1 !px-2.5 !text-xs">
                          {s.status === "ACTIVE" ? "Suspend" : "Activate"}
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          <div className="card p-5">
            <h2 className="text-sm font-semibold mb-3">Platform Integrations (Live Status)</h2>
            <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-3">
              {health?.integrations && Object.entries(health.integrations).map(([k, v]: any) => (
                <div key={k} className="p-3 rounded-lg border border-slate-200 bg-slate-50/60">
                  <div className="flex items-center justify-between mb-1">
                    <span className="text-xs font-semibold uppercase text-slate-700">{k.replace("_", " ")}</span>
                    <StatusBadge value={v.is_mock ? "MOCK / SANDBOX" : "LIVE"} />
                  </div>
                  <p className="text-xs text-slate-600">{v.label}</p>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      <Modal open={open} title="Register New School Tenant" onClose={() => setOpen(false)}>
        <form onSubmit={createSchool} className="space-y-3">
          <div><label className="label">School Name</label><input className="input" required value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} /></div>
          <div className="grid grid-cols-2 gap-3">
            <div><label className="label">Slug (URL)</label><input className="input" required placeholder="sunset-high" value={form.slug} onChange={(e) => setForm({ ...form, slug: e.target.value })} /></div>
            <div><label className="label">Code</label><input className="input" required placeholder="SSH" value={form.code} onChange={(e) => setForm({ ...form, code: e.target.value })} /></div>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div><label className="label">Contact Email</label><input className="input" type="email" required value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} /></div>
            <div><label className="label">City</label><input className="input" value={form.city} onChange={(e) => setForm({ ...form, city: e.target.value })} /></div>
          </div>
          <div>
            <label className="label">Subscription Plan</label>
            <select className="input" value={form.subscription_plan} onChange={(e) => setForm({ ...form, subscription_plan: e.target.value })}>
              <option value="">Select plan</option>
              {plans.map((p) => <option key={p.id} value={p.id}>{p.name} (${p.monthly_price_usd}/mo)</option>)}
            </select>
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setOpen(false)} className="btn-secondary">Cancel</button>
            <button type="submit" className="btn-navy">Create Tenant</button>
          </div>
        </form>
      </Modal>
    </AppShell>
  );
}
