"use client";

import React, { useEffect, useState } from "react";
import { Database, Download, FileSpreadsheet, Upload } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { PageHeader, StatusBadge } from "@/components/ui";
import { apiDownload, apiFetch } from "@/lib/api";
import { formatDate } from "@/lib/types";

const TARGET_FIELDS = [
  { key: "student_code", label: "Student ID *" },
  { key: "full_name", label: "Full Name *" },
  { key: "class_name", label: "Class *" },
  { key: "section_name", label: "Section" },
  { key: "roll_number", label: "Roll Number" },
  { key: "gender", label: "Gender" },
  { key: "parent_name", label: "Parent Name" },
  { key: "parent_phone", label: "Parent Phone" },
  { key: "parent_email", label: "Parent Email" },
];

export default function ImportExportPage() {
  const [jobs, setJobs] = useState<any[]>([]);
  const [activeJob, setActiveJob] = useState<any>(null);
  const [mapping, setMapping] = useState<Record<string, string>>({});
  const [overwrite, setOverwrite] = useState(false);
  const [file, setFile] = useState<File | null>(null);
  const [msg, setMsg] = useState<string | null>(null);

  const loadJobs = () => {
    apiFetch("/academics/import-jobs/?page_size=20").then((d) => setJobs(d.results || [])).catch(() => {});
  };

  useEffect(() => { loadJobs(); }, []);

  const upload = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!file) return;
    const fd = new FormData();
    fd.append("file", file);
    fd.append("entity_type", "STUDENTS");
    try {
      const job = await apiFetch("/academics/import-jobs/", { method: "POST", body: fd });
      setActiveJob(job);
      const autoMap: Record<string, string> = {};
      TARGET_FIELDS.forEach((f) => {
        const hit = (job.headers || []).find((h: string) => h.toLowerCase().includes(f.key.split("_")[0]));
        if (hit) autoMap[f.key] = hit;
      });
      setMapping(autoMap);
      setMsg(`Uploaded and preserved original file: ${job.original_filename} (${job.total_rows} rows).`);
      loadJobs();
    } catch (err: any) {
      setMsg(`Upload error: ${err.message}`);
    }
  };

  const preview = async () => {
    if (!activeJob) return;
    const job = await apiFetch(`/academics/import-jobs/${activeJob.id}/preview/`, {
      method: "POST",
      body: JSON.stringify({ column_mapping: mapping }),
    });
    setActiveJob(job);
    loadJobs();
  };

  const commit = async () => {
    if (!activeJob) return;
    const job = await apiFetch(`/academics/import-jobs/${activeJob.id}/commit/`, {
      method: "POST",
      body: JSON.stringify({ column_mapping: mapping, overwrite_existing: overwrite }),
    });
    setActiveJob(job);
    setMsg(`Import completed: +${job.created_count} created, ${job.updated_count} updated, ${job.skipped_count} skipped, ${job.error_count} errors.`);
    loadJobs();
  };

  return (
    <AppShell>
      <PageHeader
        title="Excel / CSV Import & Backups"
        subtitle="Column mapping, validation, duplicate detection, preview, explicit overwrite confirmation, error reports, and full JSON backups."
        actions={
          <>
            <button onClick={() => apiDownload("/academics/students/export/?export_format=xlsx", "students.xlsx")} className="btn-secondary">
              <Download className="h-4 w-4" /> Export Students
            </button>
            <button onClick={() => apiDownload("/core/backup-export/", "schoolos-backup.json")} className="btn-navy">
              <Database className="h-4 w-4" /> Download School Backup
            </button>
          </>
        }
      />

      {msg && <div className="mb-4 card px-4 py-3 text-xs bg-brand-50 text-brand-800 border-brand-200">{msg}</div>}

      <div className="card p-5 mb-6 space-y-4">
        <h2 className="text-sm font-semibold text-slate-900 flex items-center gap-2">
          <FileSpreadsheet className="h-4 w-4 text-brand-600" /> Step 1: Upload CSV or Excel (.xlsx)
        </h2>
        <form onSubmit={upload} className="flex flex-wrap items-center gap-3">
          <input type="file" accept=".csv,.xlsx" onChange={(e) => setFile(e.target.files?.[0] || null)} className="text-sm" />
          <button type="submit" disabled={!file} className="btn-navy"><Upload className="h-4 w-4" /> Upload & Parse Headers</button>
        </form>
        <p className="text-[11px] text-slate-500">Original uploaded files are always preserved for auditability. Existing records are never overwritten without your explicit confirmation below.</p>
      </div>

      {activeJob && (
        <div className="card p-5 mb-6 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold text-slate-900">Step 2: Map Columns & Validate ({activeJob.original_filename})</h2>
            <StatusBadge value={activeJob.status} />
          </div>
          <div className="grid sm:grid-cols-3 gap-3">
            {TARGET_FIELDS.map((f) => (
              <div key={f.key}>
                <label className="label">{f.label}</label>
                <select className="input" value={mapping[f.key] || ""} onChange={(e) => setMapping({ ...mapping, [f.key]: e.target.value })}>
                  <option value="">— Ignore —</option>
                  {(activeJob.headers || []).map((h: string) => <option key={h} value={h}>{h}</option>)}
                </select>
              </div>
            ))}
          </div>
          <div className="flex flex-wrap items-center gap-4 pt-2">
            <button onClick={preview} className="btn-secondary">Validate & Preview</button>
            <label className="flex items-center gap-2 text-xs text-slate-700 cursor-pointer">
              <input type="checkbox" checked={overwrite} onChange={(e) => setOverwrite(e.target.checked)} />
              Explicitly overwrite matching existing student IDs
            </label>
            <button onClick={commit} className="btn-primary">Commit Import</button>
            {activeJob.error_count > 0 && (
              <button onClick={() => apiDownload(`/academics/import-jobs/${activeJob.id}/error-report/`, `errors-${activeJob.id}.csv`)} className="btn-danger">
                Download Error Report ({activeJob.error_count})
              </button>
            )}
          </div>
          {activeJob.preview_summary?.sample_rows && (
            <div className="bg-slate-50 rounded-lg p-3 text-xs space-y-1">
              <p className="font-semibold text-slate-800">
                Preview: {activeJob.preview_summary.valid_new} new · {activeJob.preview_summary.duplicates_found} duplicates · {activeJob.preview_summary.error_count} errors
              </p>
            </div>
          )}
        </div>
      )}

      <div className="card overflow-hidden">
        <div className="px-5 py-3.5 border-b border-slate-100 text-sm font-semibold">Import Audit History</div>
        <table className="w-full">
          <thead><tr><th className="th">File</th><th className="th">Rows</th><th className="th">Created</th><th className="th">Updated</th><th className="th">Skipped</th><th className="th">Errors</th><th className="th">Status</th><th className="th">Date</th></tr></thead>
          <tbody>
            {jobs.length === 0 ? (
              <tr><td colSpan={8} className="td text-center py-6 text-slate-500">No import jobs yet.</td></tr>
            ) : jobs.map((j) => (
              <tr key={j.id}>
                <td className="td font-medium">{j.original_filename}</td>
                <td className="td tabular-nums">{j.total_rows}</td>
                <td className="td tabular-nums text-emerald-700">{j.created_count}</td>
                <td className="td tabular-nums">{j.updated_count}</td>
                <td className="td tabular-nums">{j.skipped_count}</td>
                <td className="td tabular-nums text-rose-600">{j.error_count}</td>
                <td className="td"><StatusBadge value={j.status} /></td>
                <td className="td text-xs">{formatDate(j.created_at)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </AppShell>
  );
}
