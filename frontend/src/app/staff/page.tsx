"use client";

import React, { useEffect, useState } from "react";
import { Plus, Search } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { LoadingBlock, Modal, PageHeader, StatusBadge } from "@/components/ui";
import { apiFetch } from "@/lib/api";

export default function StaffPage() {
  const [tab, setTab] = useState<"teachers" | "staff">("teachers");
  const [teachers, setTeachers] = useState<any[]>([]);
  const [staff, setStaff] = useState<any[]>([]);
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [open, setOpen] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);
  const [form, setForm] = useState({
    first_name: "", last_name: "", user_email: "", user_phone: "",
    employee_code: "", department: "Mathematics", qualification: "M.Sc., B.Ed.",
    designation: "Administrative Officer", category: "ADMIN", user_role: "ADMIN",
  });

  const load = async () => {
    setLoading(true);
    try {
      const qs = search ? `?search=${encodeURIComponent(search)}&page_size=100` : "?page_size=100";
      const [t, s] = await Promise.all([
        apiFetch(`/auth/teachers/${qs}`),
        apiFetch(`/auth/staff/${qs}`),
      ]);
      setTeachers(t.results || []);
      setStaff(s.results || []);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, [search]);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      if (tab === "teachers") {
        await apiFetch("/auth/teachers/", { method: "POST", body: JSON.stringify(form) });
      } else {
        await apiFetch("/auth/staff/", { method: "POST", body: JSON.stringify(form) });
      }
      setOpen(false);
      setMsg("Record added successfully.");
      load();
    } catch (err: any) {
      setMsg(`Error: ${err.message}`);
    }
  };

  return (
    <AppShell>
      <PageHeader
        title="Staff & Teachers"
        subtitle={`${teachers.length} teachers · ${staff.length} administrative & support staff.`}
        actions={
          <button onClick={() => setOpen(true)} className="btn-navy">
            <Plus className="h-4 w-4" /> Add {tab === "teachers" ? "Teacher" : "Staff"}
          </button>
        }
      />
      {msg && <div className="mb-4 card p-3 text-xs bg-brand-50 text-brand-700">{msg}</div>}
      <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
        <div className="inline-flex rounded-lg border border-slate-200 bg-white p-1">
          <button onClick={() => setTab("teachers")} className={`px-3 py-1.5 text-xs font-medium rounded-md ${tab === "teachers" ? "bg-navy-900 text-white" : "text-slate-600"}`}>
            Teachers ({teachers.length})
          </button>
          <button onClick={() => setTab("staff")} className={`px-3 py-1.5 text-xs font-medium rounded-md ${tab === "staff" ? "bg-navy-900 text-white" : "text-slate-600"}`}>
            Support & Admin Staff ({staff.length})
          </button>
        </div>
        <div className="relative w-64">
          <Search className="h-4 w-4 text-slate-400 absolute left-3 top-2.5" />
          <input className="input pl-9" placeholder="Search staff..." value={search} onChange={(e) => setSearch(e.target.value)} />
        </div>
      </div>

      {loading ? (
        <LoadingBlock />
      ) : (
        <div className="card overflow-hidden">
          <div className="overflow-x-auto">
            {tab === "teachers" ? (
              <table className="w-full">
                <thead>
                  <tr>
                    <th className="th">Code</th><th className="th">Name</th><th className="th">Email</th>
                    <th className="th">Department</th><th className="th">Sections</th><th className="th">Status</th>
                  </tr>
                </thead>
                <tbody>
                  {teachers.map((t) => (
                    <tr key={t.id} className="hover:bg-slate-50">
                      <td className="td font-mono text-xs">{t.employee_code}</td>
                      <td className="td font-medium text-slate-900">{t.full_name}</td>
                      <td className="td text-xs">{t.email}</td>
                      <td className="td">{t.department}</td>
                      <td className="td tabular-nums">{t.assigned_sections_count}</td>
                      <td className="td"><StatusBadge value={t.is_active ? "ACTIVE" : "INACTIVE"} /></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            ) : (
              <table className="w-full">
                <thead>
                  <tr>
                    <th className="th">Code</th><th className="th">Name</th><th className="th">Designation</th>
                    <th className="th">Category</th><th className="th">Email</th><th className="th">Status</th>
                  </tr>
                </thead>
                <tbody>
                  {staff.map((s) => (
                    <tr key={s.id} className="hover:bg-slate-50">
                      <td className="td font-mono text-xs">{s.employee_code}</td>
                      <td className="td font-medium text-slate-900">{s.full_name}</td>
                      <td className="td">{s.designation}</td>
                      <td className="td">{s.category}</td>
                      <td className="td text-xs">{s.email}</td>
                      <td className="td"><StatusBadge value={s.is_active ? "ACTIVE" : "INACTIVE"} /></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </div>
        </div>
      )}

      <Modal open={open} title={`Add New ${tab === "teachers" ? "Teacher" : "Staff Member"}`} onClose={() => setOpen(false)}>
        <form onSubmit={handleCreate} className="space-y-3">
          <div className="grid grid-cols-2 gap-3">
            <div><label className="label">First Name</label><input className="input" required value={form.first_name} onChange={(e) => setForm({ ...form, first_name: e.target.value })} /></div>
            <div><label className="label">Last Name</label><input className="input" value={form.last_name} onChange={(e) => setForm({ ...form, last_name: e.target.value })} /></div>
            <div><label className="label">Email</label><input className="input" type="email" required value={form.user_email} onChange={(e) => setForm({ ...form, user_email: e.target.value })} /></div>
            <div><label className="label">Employee Code</label><input className="input" required value={form.employee_code} onChange={(e) => setForm({ ...form, employee_code: e.target.value })} /></div>
            {tab === "teachers" ? (
              <>
                <div><label className="label">Department</label><input className="input" value={form.department} onChange={(e) => setForm({ ...form, department: e.target.value })} /></div>
                <div><label className="label">Qualification</label><input className="input" value={form.qualification} onChange={(e) => setForm({ ...form, qualification: e.target.value })} /></div>
              </>
            ) : (
              <>
                <div><label className="label">Designation</label><input className="input" value={form.designation} onChange={(e) => setForm({ ...form, designation: e.target.value })} /></div>
                <div>
                  <label className="label">Category</label>
                  <select className="input" value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value })}>
                    <option value="ADMIN">Administration</option><option value="ACCOUNTING">Accounting</option>
                    <option value="LIBRARY">Library</option><option value="LAB">Lab</option><option value="SUPPORT">Support</option>
                  </select>
                </div>
              </>
            )}
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setOpen(false)} className="btn-secondary">Cancel</button>
            <button type="submit" className="btn-navy">Save Record</button>
          </div>
        </form>
      </Modal>
    </AppShell>
  );
}
