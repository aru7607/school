"use client";

import React, { useEffect, useState } from "react";
import { MessageSquarePlus, Plus, Send } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { LoadingBlock, Modal, PageHeader, StatusBadge } from "@/components/ui";
import { apiFetch } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { formatDate } from "@/lib/types";

export default function ComplaintsPage() {
  const { user } = useAuth();
  const isMgmt = user && ["PRINCIPAL", "ADMIN", "SUPER_ADMIN"].includes(user.role);
  const [items, setItems] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [open, setOpen] = useState(false);
  const [selected, setSelected] = useState<any>(null);
  const [comment, setComment] = useState("");
  const [form, setForm] = useState({ title: "", category: "TRANSPORT", priority: "MEDIUM", description: "" });
  const [msg, setMsg] = useState<string | null>(null);

  const load = async () => {
    setLoading(true);
    try {
      const d = await apiFetch("/comms/complaints/?page_size=50");
      setItems(d.results || []);
      if (selected) {
        const refreshed = (d.results || []).find((x: any) => x.id === selected.id);
        if (refreshed) setSelected(refreshed);
      }
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { load(); }, []);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiFetch("/comms/complaints/", { method: "POST", body: JSON.stringify(form) });
      setOpen(false);
      setForm({ title: "", category: "TRANSPORT", priority: "MEDIUM", description: "" });
      setMsg("Complaint submitted privately to school management.");
      load();
    } catch (err: any) {
      setMsg(`Error: ${err.message}`);
    }
  };

  const updateStatus = async (status: string) => {
    if (!selected) return;
    const updated = await apiFetch(`/comms/complaints/${selected.id}/update-status/`, {
      method: "POST",
      body: JSON.stringify({ status, note: `Updated to ${status}` }),
    });
    setSelected(updated);
    load();
  };

  const postComment = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selected || !comment.trim()) return;
    await apiFetch(`/comms/complaints/${selected.id}/comment/`, {
      method: "POST",
      body: JSON.stringify({ body: comment }),
    });
    setComment("");
    load();
  };

  return (
    <AppShell>
      <PageHeader
        title="Complaints & Grievances"
        subtitle="Private, tracked complaint lifecycle with comments, assignments, and full status history."
        actions={<button onClick={() => setOpen(true)} className="btn-navy"><Plus className="h-4 w-4" /> Submit Complaint</button>}
      />
      {msg && <div className="mb-4 card p-3 text-xs bg-emerald-50 border-emerald-200 text-emerald-800">{msg}</div>}
      {loading ? <LoadingBlock /> : (
        <div className="grid lg:grid-cols-12 gap-5">
          <div className="lg:col-span-5 space-y-3">
            {items.map((c) => (
              <button
                key={c.id}
                onClick={() => setSelected(c)}
                className={`w-full text-left card p-4 transition ${selected?.id === c.id ? "ring-2 ring-brand-600" : "hover:bg-slate-50"}`}
              >
                <div className="flex items-center justify-between gap-2 mb-1">
                  <StatusBadge value={c.status} />
                  <span className="text-[11px] text-slate-500">{formatDate(c.created_at)}</span>
                </div>
                <p className="text-sm font-semibold text-slate-900">{c.title}</p>
                <p className="text-xs text-slate-500 mt-1">{c.category} · Priority: {c.priority} · By {c.submitted_by_name}</p>
              </button>
            ))}
            {items.length === 0 && <div className="card p-8 text-center text-sm text-slate-500">No complaints recorded.</div>}
          </div>

          <div className="lg:col-span-7">
            {selected ? (
              <div className="card p-5 space-y-5">
                <div>
                  <div className="flex flex-wrap items-center justify-between gap-2 mb-2">
                    <div className="flex gap-2"><StatusBadge value={selected.status} /><StatusBadge value={selected.priority} /></div>
                    {isMgmt && (
                      <select className="input !w-auto !py-1 !text-xs" value={selected.status} onChange={(e) => updateStatus(e.target.value)}>
                        {["SUBMITTED", "UNDER_REVIEW", "ASSIGNED", "RESOLVED", "CLOSED"].map((st) => (
                          <option key={st} value={st}>{st.replace("_", " ")}</option>
                        ))}
                      </select>
                    )}
                  </div>
                  <h2 className="text-lg font-semibold text-slate-900">{selected.title}</h2>
                  <p className="text-sm text-slate-600 mt-2">{selected.description}</p>
                </div>

                <div className="border-t border-slate-100 pt-4">
                  <h3 className="text-xs font-semibold uppercase text-slate-500 mb-2">Status History</h3>
                  <div className="space-y-1.5 text-xs">
                    {(selected.status_history || []).map((h: any) => (
                      <div key={h.id} className="flex justify-between text-slate-600">
                        <span>{h.old_status ? `${h.old_status} → ` : ""}<strong>{h.new_status}</strong> {h.note && `(${h.note})`}</span>
                        <span className="text-slate-400">{h.changed_by_name}</span>
                      </div>
                    ))}
                  </div>
                </div>

                <div className="border-t border-slate-100 pt-4 space-y-3">
                  <h3 className="text-xs font-semibold uppercase text-slate-500">Discussion & Updates</h3>
                  {(selected.comments || []).map((cm: any) => (
                    <div key={cm.id} className="p-3 rounded-lg bg-slate-50 text-xs">
                      <p className="font-semibold text-slate-900">{cm.author_name} <span className="text-slate-400 font-normal">({cm.author_role})</span></p>
                      <p className="text-slate-700 mt-1">{cm.body}</p>
                    </div>
                  ))}
                  <form onSubmit={postComment} className="flex gap-2">
                    <input className="input" placeholder="Add a reply or update..." value={comment} onChange={(e) => setComment(e.target.value)} />
                    <button type="submit" className="btn-navy"><Send className="h-4 w-4" /></button>
                  </form>
                </div>
              </div>
            ) : (
              <div className="card p-10 text-center text-sm text-slate-500 flex flex-col items-center gap-2">
                <MessageSquarePlus className="h-6 w-6 text-slate-400" />
                <span>Select a complaint to inspect its private timeline and comments.</span>
              </div>
            )}
          </div>
        </div>
      )}

      <Modal open={open} title="Submit Private Complaint" onClose={() => setOpen(false)}>
        <form onSubmit={submit} className="space-y-3">
          <div><label className="label">Title</label><input className="input" required value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} /></div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="label">Category</label>
              <select className="input" value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value })}>
                <option value="ACADEMIC">Academic</option><option value="TRANSPORT">Transport</option>
                <option value="FEES">Fees & Billing</option><option value="FACILITY">Facility</option>
                <option value="BEHAVIOR">Conduct</option><option value="OTHER">Other</option>
              </select>
            </div>
            <div>
              <label className="label">Priority</label>
              <select className="input" value={form.priority} onChange={(e) => setForm({ ...form, priority: e.target.value })}>
                <option value="LOW">Low</option><option value="MEDIUM">Medium</option><option value="HIGH">High</option><option value="URGENT">Urgent</option>
              </select>
            </div>
          </div>
          <div><label className="label">Description</label><textarea className="input" required rows={4} value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} /></div>
          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setOpen(false)} className="btn-secondary">Cancel</button>
            <button type="submit" className="btn-navy">Submit Privately</button>
          </div>
        </form>
      </Modal>
    </AppShell>
  );
}
