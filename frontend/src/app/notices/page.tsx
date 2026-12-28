"use client";

import React, { useEffect, useState } from "react";
import { Check, Plus } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { LoadingBlock, Modal, PageHeader, StatusBadge } from "@/components/ui";
import { apiFetch } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { formatDate } from "@/lib/types";

export default function NoticesPage() {
  const { user } = useAuth();
  const canCreate = user && ["PRINCIPAL", "ADMIN", "TEACHER", "SUPER_ADMIN"].includes(user.role);
  const canApprove = user && ["PRINCIPAL", "SUPER_ADMIN"].includes(user.role);
  const [notices, setNotices] = useState<any[]>([]);
  const [sections, setSections] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [open, setOpen] = useState(false);
  const [form, setForm] = useState({ title: "", content: "", audience: "SCHOOL", priority: "NORMAL", target_section: "" });

  const load = async () => {
    setLoading(true);
    try {
      const [n, s] = await Promise.all([
        apiFetch("/comms/notices/?page_size=50"),
        apiFetch("/academics/sections/?page_size=100").catch(() => ({ results: [] })),
      ]);
      setNotices(n.results || []);
      setSections(s.results || []);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { load(); }, []);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    await apiFetch("/comms/notices/", {
      method: "POST",
      body: JSON.stringify({ ...form, target_section: form.audience === "CLASS" ? form.target_section : null }),
    });
    setOpen(false);
    setForm({ title: "", content: "", audience: "SCHOOL", priority: "NORMAL", target_section: "" });
    load();
  };

  const approve = async (id: string) => {
    await apiFetch(`/comms/notices/${id}/approve/`, { method: "POST" });
    load();
  };

  return (
    <AppShell>
      <PageHeader
        title="Notices & Announcements"
        subtitle="School-wide, class-wise, parent, student, and emergency alerts with Principal approval."
        actions={canCreate && <button onClick={() => setOpen(true)} className="btn-navy"><Plus className="h-4 w-4" /> Publish Notice</button>}
      />
      {loading ? <LoadingBlock /> : (
        <div className="space-y-3">
          {notices.map((n) => (
            <div key={n.id} className="card p-5 space-y-2">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <StatusBadge value={n.audience} />
                  <StatusBadge value={n.priority} />
                  {!n.is_approved && <StatusBadge value="PENDING APPROVAL" />}
                </div>
                <span className="text-xs text-slate-500">{formatDate(n.created_at)}</span>
              </div>
              <h3 className="text-base font-semibold text-slate-900">{n.title}</h3>
              <p className="text-sm text-slate-600 leading-relaxed">{n.content}</p>
              <div className="flex items-center justify-between pt-2 border-t border-slate-100 text-xs text-slate-500">
                <span>By {n.created_by_name || "Office"} {n.target_section_label && `· ${n.target_section_label}`}</span>
                {canApprove && !n.is_approved && (
                  <button onClick={() => approve(n.id)} className="btn-primary !py-1 !px-3 !text-xs">
                    <Check className="h-3.5 w-3.5" /> Approve
                  </button>
                )}
              </div>
            </div>
          ))}
        </div>
      )}

      <Modal open={open} title="Publish Notice" onClose={() => setOpen(false)}>
        <form onSubmit={submit} className="space-y-3">
          <div><label className="label">Title</label><input className="input" required value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} /></div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="label">Audience</label>
              <select className="input" value={form.audience} onChange={(e) => setForm({ ...form, audience: e.target.value })}>
                <option value="SCHOOL">School-Wide</option><option value="CLASS">Class-Wise</option>
                <option value="PARENTS">Parents Only</option><option value="STUDENTS">Students Only</option>
                <option value="STAFF">Staff Only</option><option value="EMERGENCY">Emergency Alert</option>
              </select>
            </div>
            <div>
              <label className="label">Priority</label>
              <select className="input" value={form.priority} onChange={(e) => setForm({ ...form, priority: e.target.value })}>
                <option value="NORMAL">Normal</option><option value="HIGH">High</option><option value="URGENT">Urgent</option><option value="LOW">Low</option>
              </select>
            </div>
          </div>
          {form.audience === "CLASS" && (
            <div>
              <label className="label">Target Section</label>
              <select className="input" required value={form.target_section} onChange={(e) => setForm({ ...form, target_section: e.target.value })}>
                <option value="">Select section</option>
                {sections.map((s) => <option key={s.id} value={s.id}>{s.label}</option>)}
              </select>
            </div>
          )}
          <div><label className="label">Message</label><textarea className="input" required rows={4} value={form.content} onChange={(e) => setForm({ ...form, content: e.target.value })} /></div>
          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setOpen(false)} className="btn-secondary">Cancel</button>
            <button type="submit" className="btn-navy">Publish</button>
          </div>
        </form>
      </Modal>
    </AppShell>
  );
}
