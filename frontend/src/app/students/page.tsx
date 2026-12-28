"use client";

import React, { useCallback, useEffect, useState } from "react";
import { ArrowRightLeft, Download, History, Plus, Search } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { EmptyState, LoadingBlock, Modal, PageHeader, PaginationBar, StatusBadge } from "@/components/ui";
import { apiDownload, apiFetch } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { formatDate } from "@/lib/types";

export default function StudentsPage() {
  const { user } = useAuth();
  const [students, setStudents] = useState<any[]>([]);
  const [count, setCount] = useState(0);
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState("");
  const [sectionFilter, setSectionFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [sections, setSections] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [msg, setMsg] = useState<string | null>(null);

  const [createOpen, setCreateOpen] = useState(false);
  const [profileStudent, setProfileStudent] = useState<any>(null);
  const [historyRows, setHistoryRows] = useState<any[]>([]);
  const [transferStudent, setTransferStudent] = useState<any>(null);
  const [transferForm, setTransferForm] = useState({ to_section: "", reason: "" });

  const [form, setForm] = useState({
    student_code: "", full_name: "", section: "", roll_number: "",
    gender: "OTHER", date_of_birth: "", parent_name: "", parent_phone: "",
    parent_email: "", emergency_contact: "", address: "",
  });

  const canEdit = user && ["PRINCIPAL", "ADMIN", "SUPER_ADMIN"].includes(user.role);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const qs = new URLSearchParams({ page: String(page), page_size: "25" });
      if (search) qs.set("search", search);
      if (sectionFilter) qs.set("section", sectionFilter);
      if (statusFilter) qs.set("status", statusFilter);
      const data = await apiFetch(`/academics/students/?${qs}`);
      setStudents(data.results || []);
      setCount(data.count || 0);
    } finally {
      setLoading(false);
    }
  }, [page, search, sectionFilter, statusFilter]);

  useEffect(() => {
    apiFetch("/academics/sections/?page_size=100").then((d) => setSections(d.results || [])).catch(() => {});
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiFetch("/academics/students/", {
        method: "POST",
        body: JSON.stringify({
          ...form,
          roll_number: form.roll_number ? Number(form.roll_number) : null,
          date_of_birth: form.date_of_birth || null,
        }),
      });
      setCreateOpen(false);
      setMsg("Student enrolled successfully.");
      setForm({ student_code: "", full_name: "", section: "", roll_number: "", gender: "OTHER", date_of_birth: "", parent_name: "", parent_phone: "", parent_email: "", emergency_contact: "", address: "" });
      load();
    } catch (err: any) {
      setMsg(`Error: ${err.message}`);
    }
  };

  const openProfile = async (st: any) => {
    setProfileStudent(st);
    const h = await apiFetch(`/academics/students/${st.id}/history/`).catch(() => []);
    setHistoryRows(h || []);
  };

  const handleTransfer = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!transferStudent) return;
    try {
      await apiFetch(`/academics/students/${transferStudent.id}/transfer/`, {
        method: "POST",
        body: JSON.stringify(transferForm),
      });
      setTransferStudent(null);
      setTransferForm({ to_section: "", reason: "" });
      setMsg("Student transferred and history recorded.");
      load();
    } catch (err: any) {
      setMsg(`Transfer failed: ${err.message}`);
    }
  };

  return (
    <AppShell>
      <PageHeader
        title="Student Management"
        subtitle={`${count.toLocaleString()} student record(s) visible to your role.`}
        actions={
          <>
            <button onClick={() => apiDownload("/academics/students/export/?export_format=xlsx", "students.xlsx")} className="btn-secondary">
              <Download className="h-4 w-4" /> Export Excel
            </button>
            <button onClick={() => apiDownload("/academics/students/export/?export_format=csv", "students.csv")} className="btn-secondary">
              CSV
            </button>
            {canEdit && (
              <button onClick={() => setCreateOpen(true)} className="btn-navy">
                <Plus className="h-4 w-4" /> Add Student
              </button>
            )}
          </>
        }
      />

      {msg && (
        <div className="mb-4 card px-4 py-2.5 text-xs bg-brand-50 text-brand-800 border-brand-200 flex items-center justify-between">
          <span>{msg}</span>
          <button onClick={() => setMsg(null)} className="font-semibold">×</button>
        </div>
      )}

      {/* Filters */}
      <div className="card p-4 mb-5 grid sm:grid-cols-4 gap-3">
        <div className="sm:col-span-2 relative">
          <Search className="h-4 w-4 text-slate-400 absolute left-3 top-2.5" />
          <input
            className="input pl-9"
            placeholder="Search by ID, name, parent, email..."
            value={search}
            onChange={(e) => { setSearch(e.target.value); setPage(1); }}
          />
        </div>
        <select className="input" value={sectionFilter} onChange={(e) => { setSectionFilter(e.target.value); setPage(1); }}>
          <option value="">All Classes & Sections</option>
          {sections.map((s) => <option key={s.id} value={s.id}>{s.label}</option>)}
        </select>
        <select className="input" value={statusFilter} onChange={(e) => { setStatusFilter(e.target.value); setPage(1); }}>
          <option value="">All Statuses</option>
          <option value="ACTIVE">Active</option>
          <option value="TRANSFERRED">Transferred</option>
          <option value="GRADUATED">Graduated</option>
          <option value="INACTIVE">Inactive</option>
        </select>
      </div>

      {loading ? (
        <LoadingBlock />
      ) : students.length === 0 ? (
        <EmptyState title="No students found" description="Adjust your filters or add a new student record." />
      ) : (
        <div className="card overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full">
              <thead>
                <tr>
                  <th className="th">Student ID</th>
                  <th className="th">Full Name</th>
                  <th className="th">Class</th>
                  <th className="th">Roll</th>
                  <th className="th">Parent Contact</th>
                  <th className="th">Attendance</th>
                  <th className="th">Status</th>
                  <th className="th">Actions</th>
                </tr>
              </thead>
              <tbody>
                {students.map((st) => (
                  <tr key={st.id} className="hover:bg-slate-50/70">
                    <td className="td font-mono text-xs text-slate-600">{st.student_code}</td>
                    <td className="td font-medium text-slate-900">
                      <button onClick={() => openProfile(st)} className="hover:text-brand-600 hover:underline text-left">
                        {st.full_name}
                      </button>
                    </td>
                    <td className="td">{st.section_label}</td>
                    <td className="td tabular-nums">{st.roll_number ?? "—"}</td>
                    <td className="td text-xs">
                      <p className="text-slate-800">{st.parent_name || "—"}</p>
                      <p className="text-slate-500">{st.parent_phone || st.parent_email}</p>
                    </td>
                    <td className="td tabular-nums font-medium">
                      {st.attendance_percentage != null ? `${st.attendance_percentage}%` : "—"}
                    </td>
                    <td className="td"><StatusBadge value={st.status} /></td>
                    <td className="td">
                      <div className="flex items-center gap-1.5">
                        <button onClick={() => openProfile(st)} className="btn-secondary !py-1 !px-2 !text-xs" title="Profile & History">
                          <History className="h-3.5 w-3.5" />
                        </button>
                        {canEdit && (
                          <button
                            onClick={() => { setTransferStudent(st); setTransferForm({ to_section: "", reason: "" }); }}
                            className="btn-secondary !py-1 !px-2 !text-xs"
                            title="Transfer Class"
                          >
                            <ArrowRightLeft className="h-3.5 w-3.5" />
                          </button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <PaginationBar count={count} page={page} onPageChange={setPage} />
        </div>
      )}

      {/* Create Student Modal */}
      <Modal open={createOpen} title="Enroll New Student" onClose={() => setCreateOpen(false)}>
        <form onSubmit={handleCreate} className="space-y-3">
          <div className="grid sm:grid-cols-2 gap-3">
            <div><label className="label">Student ID *</label><input className="input" required value={form.student_code} onChange={(e) => setForm({ ...form, student_code: e.target.value })} placeholder="GPA-0901" /></div>
            <div><label className="label">Full Name *</label><input className="input" required value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} /></div>
            <div>
              <label className="label">Class & Section *</label>
              <select className="input" required value={form.section} onChange={(e) => setForm({ ...form, section: e.target.value })}>
                <option value="">Select section</option>
                {sections.map((s) => <option key={s.id} value={s.id}>{s.label}</option>)}
              </select>
            </div>
            <div><label className="label">Roll Number</label><input className="input" type="number" value={form.roll_number} onChange={(e) => setForm({ ...form, roll_number: e.target.value })} /></div>
            <div><label className="label">Date of Birth</label><input className="input" type="date" value={form.date_of_birth} onChange={(e) => setForm({ ...form, date_of_birth: e.target.value })} /></div>
            <div>
              <label className="label">Gender</label>
              <select className="input" value={form.gender} onChange={(e) => setForm({ ...form, gender: e.target.value })}>
                <option value="MALE">Male</option><option value="FEMALE">Female</option><option value="OTHER">Other</option>
              </select>
            </div>
            <div><label className="label">Parent Name</label><input className="input" value={form.parent_name} onChange={(e) => setForm({ ...form, parent_name: e.target.value })} /></div>
            <div><label className="label">Parent Phone</label><input className="input" value={form.parent_phone} onChange={(e) => setForm({ ...form, parent_phone: e.target.value })} /></div>
            <div><label className="label">Parent Email</label><input className="input" type="email" value={form.parent_email} onChange={(e) => setForm({ ...form, parent_email: e.target.value })} /></div>
            <div><label className="label">Emergency Contact</label><input className="input" value={form.emergency_contact} onChange={(e) => setForm({ ...form, emergency_contact: e.target.value })} /></div>
          </div>
          <div><label className="label">Address</label><textarea className="input" rows={2} value={form.address} onChange={(e) => setForm({ ...form, address: e.target.value })} /></div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setCreateOpen(false)} className="btn-secondary">Cancel</button>
            <button type="submit" className="btn-navy">Save Student</button>
          </div>
        </form>
      </Modal>

      {/* Profile & History Modal */}
      <Modal open={!!profileStudent} title={profileStudent ? `Student Profile: ${profileStudent.full_name}` : ""} onClose={() => setProfileStudent(null)}>
        {profileStudent && (
          <div className="space-y-4 text-sm">
            <div className="grid grid-cols-2 gap-3 bg-slate-50 rounded-lg p-4 text-xs">
              <div><span className="text-slate-500">Student ID</span><p className="font-semibold">{profileStudent.student_code}</p></div>
              <div><span className="text-slate-500">Class</span><p className="font-semibold">{profileStudent.section_label}</p></div>
              <div><span className="text-slate-500">Parent</span><p className="font-semibold">{profileStudent.parent_name || "—"}</p></div>
              <div><span className="text-slate-500">Phone / Email</span><p className="font-semibold">{profileStudent.parent_phone || profileStudent.parent_email || "—"}</p></div>
              <div><span className="text-slate-500">Admission Date</span><p className="font-semibold">{formatDate(profileStudent.admission_date)}</p></div>
              <div><span className="text-slate-500">Transport</span><p className="font-semibold">{profileStudent.transport_assignment ? `${profileStudent.transport_assignment.bus_number} (${profileStudent.transport_assignment.route_name})` : "Not assigned"}</p></div>
            </div>
            <div>
              <h3 className="text-xs font-semibold uppercase text-slate-500 mb-2">Class Transfer & Admission History</h3>
              <div className="space-y-2">
                {historyRows.map((h) => (
                  <div key={h.id} className="p-3 rounded-lg border border-slate-200 text-xs">
                    <p className="font-medium text-slate-900">{h.from_section_label} → {h.to_section_label}</p>
                    <p className="text-slate-500 mt-0.5">{formatDate(h.effective_date)} · {h.reason} · By {h.changed_by_name}</p>
                  </div>
                ))}
              </div>
            </div>
          </div>
        )}
      </Modal>

      {/* Transfer Modal */}
      <Modal open={!!transferStudent} title={`Transfer ${transferStudent?.full_name || ""}`} onClose={() => setTransferStudent(null)}>
        <form onSubmit={handleTransfer} className="space-y-3">
          <p className="text-xs text-slate-500">Current class: <strong>{transferStudent?.section_label}</strong></p>
          <div>
            <label className="label">Target Class & Section</label>
            <select className="input" required value={transferForm.to_section} onChange={(e) => setTransferForm({ ...transferForm, to_section: e.target.value })}>
              <option value="">Select destination section</option>
              {sections.map((s) => <option key={s.id} value={s.id}>{s.label}</option>)}
            </select>
          </div>
          <div><label className="label">Reason for transfer</label><input className="input" required value={transferForm.reason} onChange={(e) => setTransferForm({ ...transferForm, reason: e.target.value })} placeholder="Section balancing / parent request" /></div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setTransferStudent(null)} className="btn-secondary">Cancel</button>
            <button type="submit" className="btn-navy">Confirm Transfer</button>
          </div>
        </form>
      </Modal>
    </AppShell>
  );
}
