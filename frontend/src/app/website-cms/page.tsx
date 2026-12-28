"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { ExternalLink, Save } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { LoadingBlock, PageHeader, StatusBadge } from "@/components/ui";
import { apiFetch } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { formatDate } from "@/lib/types";

export default function WebsiteCmsPage() {
  const { user } = useAuth();
  const [cfg, setCfg] = useState<any>(null);
  const [inquiries, setInquiries] = useState<any[]>([]);
  const [msg, setMsg] = useState<string | null>(null);

  const load = async () => {
    const [c, inq] = await Promise.all([
      apiFetch("/website/cms/"),
      apiFetch("/website/inquiries/?page_size=50").catch(() => ({ results: [] })),
    ]);
    setCfg(c);
    setInquiries(inq.results || []);
  };

  useEffect(() => { load(); }, []);

  const save = async (e: React.FormEvent) => {
    e.preventDefault();
    await apiFetch("/website/cms/", { method: "PATCH", body: JSON.stringify(cfg) });
    setMsg("Public school website content updated live.");
  };

  return (
    <AppShell>
      <PageHeader
        title="School Website CMS"
        subtitle="Edit your school's public homepage, about section, admissions message, and review incoming inquiries."
        actions={user?.school_slug && (
          <Link href={`/site/${user.school_slug}`} target="_blank" className="btn-navy">
            Preview Public Site <ExternalLink className="h-4 w-4" />
          </Link>
        )}
      />
      {msg && <div className="mb-4 card p-3 text-xs bg-emerald-50 border-emerald-200 text-emerald-800">{msg}</div>}
      {!cfg ? <LoadingBlock /> : (
        <div className="grid lg:grid-cols-12 gap-6">
          <form onSubmit={save} className="lg:col-span-7 card p-5 space-y-4">
            <h2 className="text-sm font-semibold">Homepage & Admissions Content</h2>
            <div><label className="label">Hero Headline</label><input className="input" value={cfg.hero_headline || ""} onChange={(e) => setCfg({ ...cfg, hero_headline: e.target.value })} /></div>
            <div><label className="label">Hero Subheadline</label><textarea className="input" rows={3} value={cfg.hero_subheadline || ""} onChange={(e) => setCfg({ ...cfg, hero_subheadline: e.target.value })} /></div>
            <div><label className="label">About the School</label><textarea className="input" rows={3} value={cfg.about_text || ""} onChange={(e) => setCfg({ ...cfg, about_text: e.target.value })} /></div>
            <div><label className="label">Principal&apos;s Message</label><textarea className="input" rows={3} value={cfg.principal_message || ""} onChange={(e) => setCfg({ ...cfg, principal_message: e.target.value })} /></div>
            <div><label className="label">Admissions Notice</label><textarea className="input" rows={2} value={cfg.admissions_text || ""} onChange={(e) => setCfg({ ...cfg, admissions_text: e.target.value })} /></div>
            <div className="grid sm:grid-cols-2 gap-3">
              <div><label className="label">Public Email</label><input className="input" value={cfg.contact_email || ""} onChange={(e) => setCfg({ ...cfg, contact_email: e.target.value })} /></div>
              <div><label className="label">Public Phone</label><input className="input" value={cfg.contact_phone || ""} onChange={(e) => setCfg({ ...cfg, contact_phone: e.target.value })} /></div>
            </div>
            <label className="flex items-center gap-2 text-xs text-slate-700">
              <input type="checkbox" checked={!!cfg.admissions_open} onChange={(e) => setCfg({ ...cfg, admissions_open: e.target.checked })} />
              Admissions Open for New Inquiries
            </label>
            <button type="submit" className="btn-navy"><Save className="h-4 w-4" /> Save Changes</button>
          </form>

          <div className="lg:col-span-5 card p-5 space-y-3">
            <h2 className="text-sm font-semibold">Admission Inquiries ({inquiries.length})</h2>
            <div className="space-y-3 max-h-[540px] overflow-y-auto">
              {inquiries.length === 0 ? <p className="text-xs text-slate-500">No inquiries yet.</p> : inquiries.map((inq) => (
                <div key={inq.id} className="p-3 rounded-lg bg-slate-50 border border-slate-100 text-xs space-y-1">
                  <div className="flex justify-between">
                    <span className="font-semibold text-slate-900">{inq.student_name} ({inq.applying_for_class})</span>
                    <StatusBadge value={inq.status} />
                  </div>
                  <p className="text-slate-600">Parent: {inq.parent_name} · {inq.parent_phone}</p>
                  <p className="text-slate-500">{inq.message}</p>
                  <p className="text-[11px] text-slate-400">{formatDate(inq.created_at)}</p>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </AppShell>
  );
}
