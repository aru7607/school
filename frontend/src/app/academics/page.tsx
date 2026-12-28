"use client";

import React, { useEffect, useState } from "react";
import { Plus } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { LoadingBlock, Modal, PageHeader, StatusBadge } from "@/components/ui";
import { apiFetch } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { formatDate } from "@/lib/types";

const DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];

export default function AcademicsPage() {
  const { user } = useAuth();
  const canManage = user && ["PRINCIPAL", "ADMIN", "TEACHER", "SUPER_ADMIN"].includes(user.role);
  const [tab, setTab] = useState<"homework" | "timetable" | "exams" | "marks" | "syllabus" | "targets">("homework");
  const [loading, setLoading] = useState(true);
  const [sections, setSections] = useState<any[]>([]);
  const [subjects, setSubjects] = useState<any[]>([]);
  const [homework, setHomework] = useState<any[]>([]);
  const [timetable, setTimetable] = useState<any[]>([]);
  const [exams, setExams] = useState<any[]>([]);
  const [marks, setMarks] = useState<any[]>([]);
  const [syllabus, setSyllabus] = useState<any[]>([]);
  const [targets, setTargets] = useState<any[]>([]);
  const [hwOpen, setHwOpen] = useState(false);
  const [hwForm, setHwForm] = useState({ section: "", subject: "", title: "", description: "", due_date: "", kind: "HOMEWORK", max_points: 20 });
  const [msg, setMsg] = useState<string | null>(null);

  const loadAll = async () => {
    setLoading(true);
    try {
      const [sec, subj, hw, tt, ex, mk, syl, tgt] = await Promise.all([
        apiFetch("/academics/sections/?page_size=100").catch(() => ({ results: [] })),
        apiFetch("/academics/subjects/?page_size=100").catch(() => ({ results: [] })),
        apiFetch("/academics/homework/?page_size=50").catch(() => ({ results: [] })),
        apiFetch("/academics/timetable/?page_size=100").catch(() => ({ results: [] })),
        apiFetch("/academics/examinations/?page_size=50").catch(() => ({ results: [] })),
        apiFetch("/academics/marks/?page_size=100").catch(() => ({ results: [] })),
        apiFetch("/academics/syllabus/?page_size=50").catch(() => ({ results: [] })),
        apiFetch("/academics/targets/?page_size=50").catch(() => ({ results: [] })),
      ]);
      setSections(sec.results || []);
      setSubjects(subj.results || []);
      setHomework(hw.results || []);
      setTimetable(tt.results || []);
      setExams(ex.results || []);
      setMarks(mk.results || []);
      setSyllabus(syl.results || []);
      setTargets(tgt.results || []);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAll();
  }, []);

  const createHomework = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiFetch("/academics/homework/", { method: "POST", body: JSON.stringify(hwForm) });
      setHwOpen(false);
      setMsg("Homework published successfully.");
      loadAll();
    } catch (err: any) {
      setMsg(`Error: ${err.message}`);
    }
  };

  const togglePublishExam = async (ex: any) => {
    await apiFetch(`/academics/examinations/${ex.id}/`, {
      method: "PATCH",
      body: JSON.stringify({ is_published: !ex.is_published }),
    });
    loadAll();
  };

  return (
    <AppShell>
      <PageHeader
        title="Academic Management"
        subtitle="Homework, timetables, examinations, marks, report cards, syllabus tracking, and weekly targets."
        actions={
          canManage && (
            <button onClick={() => setHwOpen(true)} className="btn-navy">
              <Plus className="h-4 w-4" /> Assign Homework
            </button>
          )
        }
      />

      {msg && <div className="mb-4 card px-4 py-2.5 text-xs bg-brand-50 text-brand-800">{msg}</div>}

      <div className="flex flex-wrap gap-1 rounded-lg border border-slate-200 bg-white p-1 mb-5 w-fit">
        {(["homework", "timetable", "exams", "marks", "syllabus", "targets"] as const).map((t) => (
          <button
            key={t}
            onClick={() => setTab(t)}
            className={`px-3 py-1.5 text-xs font-medium rounded-md capitalize ${tab === t ? "bg-navy-900 text-white" : "text-slate-600 hover:bg-slate-50"}`}
          >
            {t}
          </button>
        ))}
      </div>

      {loading ? (
        <LoadingBlock />
      ) : tab === "homework" ? (
        <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-4">
          {homework.map((hw) => (
            <div key={hw.id} className="card p-5 space-y-2">
              <div className="flex items-start justify-between gap-2">
                <span className="badge bg-brand-50 text-brand-700">{hw.subject_name}</span>
                <span className="text-[11px] text-slate-500">Due {formatDate(hw.due_date)}</span>
              </div>
              <h3 className="text-sm font-semibold text-slate-900">{hw.title}</h3>
              <p className="text-xs text-slate-600">{hw.description}</p>
              <div className="pt-2 border-t border-slate-100 flex items-center justify-between text-[11px] text-slate-500">
                <span>{hw.section_label}</span>
                <span>{hw.submission_count} submissions · {hw.max_points} pts</span>
              </div>
            </div>
          ))}
        </div>
      ) : tab === "timetable" ? (
        <div className="card overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full">
              <thead>
                <tr>
                  <th className="th">Day</th><th className="th">Period</th><th className="th">Time</th>
                  <th className="th">Class</th><th className="th">Subject</th><th className="th">Teacher</th><th className="th">Room</th>
                </tr>
              </thead>
              <tbody>
                {timetable.map((tt) => (
                  <tr key={tt.id} className="hover:bg-slate-50">
                    <td className="td font-medium">{DAYS[tt.day_of_week] ?? tt.day_label}</td>
                    <td className="td">P{tt.period_number}</td>
                    <td className="td text-xs tabular-nums">{String(tt.start_time).slice(0, 5)}–{String(tt.end_time).slice(0, 5)}</td>
                    <td className="td">{tt.section_label}</td>
                    <td className="td font-medium text-slate-900">{tt.subject_name}</td>
                    <td className="td text-xs">{tt.teacher_name}</td>
                    <td className="td text-xs">{tt.room}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      ) : tab === "exams" ? (
        <div className="grid md:grid-cols-2 gap-4">
          {exams.map((ex) => (
            <div key={ex.id} className="card p-5 space-y-3">
              <div className="flex items-start justify-between">
                <div>
                  <h3 className="text-base font-semibold text-slate-900">{ex.name}</h3>
                  <p className="text-xs text-slate-500">{ex.term} · {formatDate(ex.start_date)} to {formatDate(ex.end_date)}</p>
                </div>
                <StatusBadge value={ex.is_published ? "PUBLISHED" : "DRAFT"} />
              </div>
              <p className="text-xs text-slate-600">{ex.description}</p>
              <div className="flex items-center justify-between pt-2 border-t border-slate-100 text-xs">
                <span className="text-slate-600">Avg score: <strong>{ex.average_score ?? "—"}</strong> · {ex.subject_count} subject papers</span>
                {user && ["PRINCIPAL", "ADMIN"].includes(user.role) && (
                  <button onClick={() => togglePublishExam(ex)} className="btn-secondary !py-1 !px-2.5 !text-xs">
                    {ex.is_published ? "Unpublish" : "Publish Results"}
                  </button>
                )}
              </div>
            </div>
          ))}
        </div>
      ) : tab === "marks" ? (
        <div className="card overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full">
              <thead>
                <tr>
                  <th className="th">Student</th><th className="th">Exam</th><th className="th">Subject</th>
                  <th className="th">Score</th><th className="th">%</th><th className="th">Grade</th><th className="th">Remarks</th>
                </tr>
              </thead>
              <tbody>
                {marks.map((m) => (
                  <tr key={m.id} className="hover:bg-slate-50">
                    <td className="td font-medium">{m.student_name} <span className="text-xs text-slate-400">({m.student_code})</span></td>
                    <td className="td text-xs">{m.examination_name}</td>
                    <td className="td">{m.subject_name}</td>
                    <td className="td tabular-nums font-medium">{m.is_absent ? "AB" : `${m.marks_obtained} / ${m.max_marks}`}</td>
                    <td className="td tabular-nums">{m.percentage}%</td>
                    <td className="td"><span className="badge bg-navy-900 text-white">{m.grade}</span></td>
                    <td className="td text-xs text-slate-500">{m.remarks}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      ) : tab === "syllabus" ? (
        <div className="grid md:grid-cols-2 gap-4">
          {syllabus.map((s) => (
            <div key={s.id} className="card p-4 space-y-2">
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold text-brand-700">{s.subject_name} · {s.section_label}</span>
                <StatusBadge value={s.status} />
              </div>
              <h3 className="text-sm font-medium text-slate-900">{s.unit_title}</h3>
              <div className="w-full bg-slate-100 rounded-full h-2 overflow-hidden">
                <div className="bg-brand-600 h-2 rounded-full" style={{ width: `${s.completion_percent}%` }} />
              </div>
              <div className="flex justify-between text-[11px] text-slate-500">
                <span>{s.completion_percent}% complete</span>
                <span>Target: {formatDate(s.target_date)}</span>
              </div>
            </div>
          ))}
        </div>
      ) : (
        <div className="grid md:grid-cols-2 gap-4">
          {targets.map((t) => (
            <div key={t.id} className="card p-4 space-y-2">
              <div className="flex items-center justify-between">
                <span className="badge bg-slate-100 text-slate-700">{t.horizon}</span>
                <span className="text-xs text-slate-500">{t.section_label}</span>
              </div>
              <h3 className="text-sm font-semibold text-slate-900">{t.title}</h3>
              <p className="text-xs text-slate-600">{t.target_metric}</p>
              <div className="w-full bg-slate-100 rounded-full h-2">
                <div className="bg-emerald-600 h-2 rounded-full" style={{ width: `${t.progress_percent}%` }} />
              </div>
              <p className="text-[11px] text-slate-500">{formatDate(t.period_start)} – {formatDate(t.period_end)} · {t.progress_percent}%</p>
            </div>
          ))}
        </div>
      )}

      <Modal open={hwOpen} title="Assign Homework or Assignment" onClose={() => setHwOpen(false)}>
        <form onSubmit={createHomework} className="space-y-3">
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="label">Class & Section</label>
              <select className="input" required value={hwForm.section} onChange={(e) => setHwForm({ ...hwForm, section: e.target.value })}>
                <option value="">Select section</option>
                {sections.map((s) => <option key={s.id} value={s.id}>{s.label}</option>)}
              </select>
            </div>
            <div>
              <label className="label">Subject</label>
              <select className="input" required value={hwForm.subject} onChange={(e) => setHwForm({ ...hwForm, subject: e.target.value })}>
                <option value="">Select subject</option>
                {subjects.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
              </select>
            </div>
          </div>
          <div><label className="label">Title</label><input className="input" required value={hwForm.title} onChange={(e) => setHwForm({ ...hwForm, title: e.target.value })} /></div>
          <div><label className="label">Description</label><textarea className="input" required rows={3} value={hwForm.description} onChange={(e) => setHwForm({ ...hwForm, description: e.target.value })} /></div>
          <div className="grid grid-cols-3 gap-3">
            <div><label className="label">Due Date</label><input className="input" type="date" required value={hwForm.due_date} onChange={(e) => setHwForm({ ...hwForm, due_date: e.target.value })} /></div>
            <div>
              <label className="label">Type</label>
              <select className="input" value={hwForm.kind} onChange={(e) => setHwForm({ ...hwForm, kind: e.target.value })}>
                <option value="HOMEWORK">Homework</option><option value="ASSIGNMENT">Assignment</option>
              </select>
            </div>
            <div><label className="label">Max Points</label><input className="input" type="number" value={hwForm.max_points} onChange={(e) => setHwForm({ ...hwForm, max_points: Number(e.target.value) })} /></div>
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setHwOpen(false)} className="btn-secondary">Cancel</button>
            <button type="submit" className="btn-navy">Publish</button>
          </div>
        </form>
      </Modal>
    </AppShell>
  );
}
