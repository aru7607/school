"use client";

import React, { useEffect, useState } from "react";
import { CloudOff, Download, RefreshCw, Save, Send } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { LoadingBlock, PageHeader, StatCard, StatusBadge } from "@/components/ui";
import { apiDownload, apiFetch } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { formatDate } from "@/lib/types";

const OFFLINE_KEY = "schoolos_offline_attendance_drafts";

export default function AttendancePage() {
  const { user } = useAuth();
  const isMarker = user && ["PRINCIPAL", "ADMIN", "TEACHER", "SUPER_ADMIN"].includes(user.role);
  const isApprover = user && ["PRINCIPAL", "ADMIN", "SUPER_ADMIN"].includes(user.role);

  const [tab, setTab] = useState<"mark" | "history" | "corrections">("mark");
  const [sections, setSections] = useState<any[]>([]);
  const [sectionId, setSectionId] = useState("");
  const [attDate, setAttDate] = useState(new Date().toISOString().slice(0, 10));
  const [students, setStudents] = useState<any[]>([]);
  const [marks, setMarks] = useState<Record<string, { status: string; remarks: string }>>({});
  const [existingRecords, setExistingRecords] = useState<any[]>([]);
  const [summary, setSummary] = useState<any>(null);
  const [corrections, setCorrections] = useState<any[]>([]);
  const [draftCount, setDraftCount] = useState(0);
  const [msg, setMsg] = useState<{ tone: "ok" | "warn" | "err"; text: string } | null>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (!user) return;
    if (!isMarker) {
      setTab("history");
    } else {
      apiFetch("/academics/sections/?page_size=100").then((d) => {
        const list = d.results || [];
        setSections(list);
        if (list[0]) setSectionId(list[0].id);
      }).catch(() => {});
    }
    const saved = JSON.parse(localStorage.getItem(OFFLINE_KEY) || "[]");
    setDraftCount(saved.length);
    loadReports();
  }, [user]);

  const loadReports = async () => {
    const [sum, recs, corrs] = await Promise.all([
      apiFetch("/attendance/records/summary/").catch(() => null),
      apiFetch("/attendance/records/?page_size=50").catch(() => ({ results: [] })),
      isMarker ? apiFetch("/attendance/corrections/?page_size=50").catch(() => ({ results: [] })) : Promise.resolve({ results: [] }),
    ]);
    setSummary(sum);
    setExistingRecords(recs.results || []);
    setCorrections(corrs.results || []);
  };

  useEffect(() => {
    if (!sectionId || !isMarker) return;
    setLoading(true);
    Promise.all([
      apiFetch(`/academics/students/?section=${sectionId}&page_size=100`),
      apiFetch(`/attendance/records/?section=${sectionId}&date=${attDate}&page_size=100`),
    ])
      .then(([stData, attData]) => {
        const list = stData.results || [];
        setStudents(list);
        const existingMap: Record<string, any> = {};
        (attData.results || []).forEach((r: any) => { existingMap[r.student] = r; });
        const nextMarks: Record<string, { status: string; remarks: string }> = {};
        list.forEach((s: any) => {
          nextMarks[s.id] = {
            status: existingMap[s.id]?.status || "PRESENT",
            remarks: existingMap[s.id]?.remarks || "",
          };
        });
        setMarks(nextMarks);
      })
      .finally(() => setLoading(false));
  }, [sectionId, attDate, isMarker]);

  const submitAttendance = async (overwrite = false) => {
    setMsg(null);
    const records = students.map((s) => ({
      student: s.id,
      status: marks[s.id]?.status || "PRESENT",
      remarks: marks[s.id]?.remarks || "",
    }));
    try {
      const res = await apiFetch("/attendance/records/mark-bulk/", {
        method: "POST",
        body: JSON.stringify({ section: sectionId, date: attDate, records, overwrite, send_absence_alerts: true }),
      });
      setMsg({ tone: "ok", text: `Saved ${res.created_count} new / ${res.updated_count} updated (${res.absent_count} absent alerts queued in ${res.notifications_mode}).` });
      loadReports();
    } catch (err: any) {
      if (err.status === 409) {
        setMsg({ tone: "warn", text: "Attendance already exists for this class and date. Click 'Confirm Overwrite' or submit a correction request." });
      } else if (!navigator.onLine) {
        saveOfflineDraft();
      } else {
        setMsg({ tone: "err", text: err.message });
      }
    }
  };

  const saveOfflineDraft = () => {
    const existing = JSON.parse(localStorage.getItem(OFFLINE_KEY) || "[]");
    const newDrafts = students.map((s) => ({
      student: s.id,
      section: sectionId,
      date: attDate,
      status: marks[s.id]?.status || "PRESENT",
      remarks: marks[s.id]?.remarks || "",
      base_version: 0,
    }));
    const merged = [...existing, ...newDrafts];
    localStorage.setItem(OFFLINE_KEY, JSON.stringify(merged));
    setDraftCount(merged.length);
    setMsg({ tone: "warn", text: `Saved ${newDrafts.length} attendance draft entries offline in browser storage.` });
  };

  const syncOffline = async () => {
    const drafts = JSON.parse(localStorage.getItem(OFFLINE_KEY) || "[]");
    if (!drafts.length) return;
    try {
      const res = await apiFetch("/attendance/records/sync-offline/", {
        method: "POST",
        body: JSON.stringify({ drafts }),
      });
      localStorage.removeItem(OFFLINE_KEY);
      setDraftCount(0);
      setMsg({
        tone: res.conflict_count > 0 ? "warn" : "ok",
        text: `Synced ${res.synced_count} offline draft(s). Conflicts detected: ${res.conflict_count}.`,
      });
      loadReports();
    } catch (err: any) {
      setMsg({ tone: "err", text: `Sync failed: ${err.message}` });
    }
  };

  const requestCorrection = async (rec: any, newStatus: string) => {
    const reason = window.prompt(`Reason for changing ${rec.student_name} from ${rec.status} to ${newStatus}?`);
    if (!reason) return;
    try {
      await apiFetch("/attendance/corrections/", {
        method: "POST",
        body: JSON.stringify({ record: rec.id, requested_status: newStatus, reason }),
      });
      setMsg({ tone: "ok", text: "Correction request submitted for Principal/Admin review." });
      loadReports();
    } catch (err: any) {
      setMsg({ tone: "err", text: err.message });
    }
  };

  const reviewCorrection = async (id: string, review_status: "APPROVED" | "REJECTED") => {
    await apiFetch(`/attendance/corrections/${id}/review/`, {
      method: "POST",
      body: JSON.stringify({ review_status }),
    });
    loadReports();
  };

  return (
    <AppShell>
      <PageHeader
        title="Attendance Management"
        subtitle="Duplicate-protected digital attendance with offline drafts, conflict detection, and correction approvals."
        actions={
          <>
            {isMarker && draftCount > 0 && (
              <button onClick={syncOffline} className="btn-secondary border-amber-300 text-amber-800 bg-amber-50">
                <RefreshCw className="h-4 w-4" /> Sync Offline Drafts ({draftCount})
              </button>
            )}
            {isMarker && (
              <button onClick={() => apiDownload("/attendance/records/export/", "attendance_report.xlsx")} className="btn-secondary">
                <Download className="h-4 w-4" /> Export Excel
              </button>
            )}
          </>
        }
      />

      {summary && (
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-4 mb-5">
          <StatCard label="Attendance Rate" value={`${summary.percentage}%`} tone="emerald" />
          <StatCard label="Present" value={(summary.present || 0).toLocaleString()} tone="blue" />
          <StatCard label="Late" value={(summary.late || 0).toLocaleString()} tone="amber" />
          <StatCard label="Absent" value={(summary.absent || 0).toLocaleString()} tone="rose" />
        </div>
      )}

      <div className="inline-flex rounded-lg border border-slate-200 bg-white p-1 mb-4">
        {isMarker && (
          <button onClick={() => setTab("mark")} className={`px-3 py-1.5 text-xs font-medium rounded-md ${tab === "mark" ? "bg-navy-900 text-white" : "text-slate-600"}`}>
            Mark Class Attendance
          </button>
        )}
        <button onClick={() => setTab("history")} className={`px-3 py-1.5 text-xs font-medium rounded-md ${tab === "history" ? "bg-navy-900 text-white" : "text-slate-600"}`}>
          Records & History
        </button>
        {isMarker && (
          <button onClick={() => setTab("corrections")} className={`px-3 py-1.5 text-xs font-medium rounded-md ${tab === "corrections" ? "bg-navy-900 text-white" : "text-slate-600"}`}>
            Correction Requests ({corrections.filter((c) => c.review_status === "PENDING").length})
          </button>
        )}
      </div>

      {msg && (
        <div className={`mb-4 card px-4 py-3 text-xs flex flex-wrap items-center justify-between gap-2 ${
          msg.tone === "ok" ? "bg-emerald-50 border-emerald-200 text-emerald-800" :
          msg.tone === "warn" ? "bg-amber-50 border-amber-200 text-amber-800" : "bg-rose-50 border-rose-200 text-rose-800"
        }`}>
          <span>{msg.text}</span>
          {msg.tone === "warn" && msg.text.includes("Overwrite") && (
            <button onClick={() => submitAttendance(true)} className="btn-navy !py-1 !px-3 !text-xs">Confirm Overwrite</button>
          )}
        </div>
      )}

      {tab === "mark" && isMarker && (
        <div className="card overflow-hidden">
          <div className="p-4 border-b border-slate-100 flex flex-wrap items-end justify-between gap-3">
            <div className="flex flex-wrap gap-3">
              <div>
                <label className="label">Class / Section</label>
                <select className="input min-w-[180px]" value={sectionId} onChange={(e) => setSectionId(e.target.value)}>
                  {sections.map((s) => <option key={s.id} value={s.id}>{s.label}</option>)}
                </select>
              </div>
              <div>
                <label className="label">Date</label>
                <input className="input" type="date" value={attDate} onChange={(e) => setAttDate(e.target.value)} />
              </div>
            </div>
            <div className="flex flex-wrap gap-2">
              <button onClick={saveOfflineDraft} className="btn-secondary">
                <CloudOff className="h-4 w-4" /> Save Offline Draft
              </button>
              <button onClick={() => submitAttendance(false)} className="btn-navy">
                <Send className="h-4 w-4" /> Submit Attendance
              </button>
            </div>
          </div>

          {loading ? (
            <LoadingBlock />
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full">
                <thead>
                  <tr>
                    <th className="th">Roll</th><th className="th">Student ID</th><th className="th">Name</th>
                    <th className="th">Status</th><th className="th">Remarks</th>
                  </tr>
                </thead>
                <tbody>
                  {students.map((st) => {
                    const current = marks[st.id]?.status || "PRESENT";
                    return (
                      <tr key={st.id} className="hover:bg-slate-50">
                        <td className="td tabular-nums">{st.roll_number ?? "—"}</td>
                        <td className="td font-mono text-xs">{st.student_code}</td>
                        <td className="td font-medium text-slate-900">{st.full_name}</td>
                        <td className="td">
                          <div className="inline-flex gap-1">
                            {(["PRESENT", "ABSENT", "LATE"] as const).map((opt) => (
                              <button
                                key={opt}
                                type="button"
                                onClick={() => setMarks((m) => ({ ...m, [st.id]: { ...m[st.id], status: opt } }))}
                                className={`px-2.5 py-1 rounded-md text-xs font-medium border transition ${
                                  current === opt
                                    ? opt === "PRESENT" ? "bg-emerald-600 text-white border-emerald-600"
                                      : opt === "ABSENT" ? "bg-rose-600 text-white border-rose-600"
                                      : "bg-amber-500 text-white border-amber-500"
                                    : "bg-white text-slate-600 border-slate-200 hover:bg-slate-50"
                                }`}
                              >
                                {opt[0]}
                              </button>
                            ))}
                          </div>
                        </td>
                        <td className="td">
                          <input
                            className="input !py-1 !text-xs"
                            placeholder="Optional note..."
                            value={marks[st.id]?.remarks || ""}
                            onChange={(e) => setMarks((m) => ({ ...m, [st.id]: { ...m[st.id], remarks: e.target.value } }))}
                          />
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {tab === "history" && (
        <div className="card overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full">
              <thead>
                <tr>
                  <th className="th">Date</th><th className="th">Student</th><th className="th">Class</th>
                  <th className="th">Status</th><th className="th">Marked By</th><th className="th">Ver.</th>
                  {isMarker && <th className="th">Correction</th>}
                </tr>
              </thead>
              <tbody>
                {existingRecords.map((r) => (
                  <tr key={r.id} className="hover:bg-slate-50">
                    <td className="td">{formatDate(r.date)}</td>
                    <td className="td font-medium text-slate-900">{r.student_name} <span className="text-xs text-slate-400">({r.student_code})</span></td>
                    <td className="td">{r.section_label}</td>
                    <td className="td"><StatusBadge value={r.status} /></td>
                    <td className="td text-xs text-slate-500">{r.marked_by_name}</td>
                    <td className="td text-xs tabular-nums">v{r.version}</td>
                    {isMarker && (
                      <td className="td">
                        <button
                          onClick={() => requestCorrection(r, r.status === "ABSENT" ? "PRESENT" : "ABSENT")}
                          className="btn-secondary !py-1 !px-2 !text-xs"
                        >
                          <Save className="h-3 w-3" /> Request Edit
                        </button>
                      </td>
                    )}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {tab === "corrections" && isMarker && (
        <div className="card overflow-hidden">
          <table className="w-full">
            <thead>
              <tr>
                <th className="th">Student</th><th className="th">Date</th><th className="th">Change</th>
                <th className="th">Reason</th><th className="th">Status</th><th className="th">Action</th>
              </tr>
            </thead>
            <tbody>
              {corrections.length === 0 ? (
                <tr><td colSpan={6} className="td text-center text-slate-500 py-8">No correction requests yet.</td></tr>
              ) : (
                corrections.map((c) => (
                  <tr key={c.id}>
                    <td className="td font-medium">{c.student_name}</td>
                    <td className="td">{formatDate(c.attendance_date)}</td>
                    <td className="td text-xs">{c.current_status} → <strong>{c.requested_status}</strong></td>
                    <td className="td text-xs">{c.reason}</td>
                    <td className="td"><StatusBadge value={c.review_status} /></td>
                    <td className="td">
                      {isApprover && c.review_status === "PENDING" ? (
                        <div className="flex gap-1.5">
                          <button onClick={() => reviewCorrection(c.id, "APPROVED")} className="btn-primary !py-1 !px-2 !text-xs">Approve</button>
                          <button onClick={() => reviewCorrection(c.id, "REJECTED")} className="btn-danger !py-1 !px-2 !text-xs">Reject</button>
                        </div>
                      ) : "—"}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      )}
    </AppShell>
  );
}
