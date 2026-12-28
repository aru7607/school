"use client";

import React, { useEffect, useState } from "react";
import { Plus } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { LoadingBlock, Modal, PageHeader, StatusBadge } from "@/components/ui";
import { apiFetch } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { formatDate } from "@/lib/types";

export default function PollsPage() {
  const { user } = useAuth();
  const canCreate = user && ["PRINCIPAL", "TEACHER", "SUPER_ADMIN"].includes(user.role);
  const [polls, setPolls] = useState<any[]>([]);
  const [sections, setSections] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [open, setOpen] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);
  const [form, setForm] = useState({
    question: "", description: "", scope: user?.role === "TEACHER" ? "CLASS" : "SCHOOL",
    target_section: "", option1: "", option2: "", option3: "",
    end_date: new Date(Date.now() + 7 * 86400000).toISOString().slice(0, 16),
  });

  const load = async () => {
    setLoading(true);
    try {
      const [p, s] = await Promise.all([
        apiFetch("/comms/polls/?page_size=50"),
        apiFetch("/academics/sections/?page_size=100").catch(() => ({ results: [] })),
      ]);
      setPolls(p.results || []);
      setSections(s.results || []);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { load(); }, []);

  const vote = async (pollId: string, optionId: string) => {
    try {
      await apiFetch(`/comms/polls/${pollId}/vote/`, { method: "POST", body: JSON.stringify({ option: optionId }) });
      setMsg("Your vote has been recorded (one vote per user enforced by database constraint).");
      load();
    } catch (err: any) {
      setMsg(err.message);
    }
  };

  const createPoll = async (e: React.FormEvent) => {
    e.preventDefault();
    const opts = [form.option1, form.option2, form.option3].filter((x) => x.trim());
    await apiFetch("/comms/polls/", {
      method: "POST",
      body: JSON.stringify({
        question: form.question,
        description: form.description,
        scope: user?.role === "TEACHER" ? "CLASS" : form.scope,
        target_section: (user?.role === "TEACHER" || form.scope === "CLASS") ? form.target_section : null,
        start_date: new Date().toISOString(),
        end_date: new Date(form.end_date).toISOString(),
        option_texts: opts,
      }),
    });
    setOpen(false);
    load();
  };

  return (
    <AppShell>
      <PageHeader
        title="Polls & Surveys"
        subtitle="School-wide polls (Principal) and class polls (Teacher) with duplicate-vote prevention."
        actions={canCreate && <button onClick={() => setOpen(true)} className="btn-navy"><Plus className="h-4 w-4" /> Create Poll</button>}
      />
      {msg && <div className="mb-4 card p-3 text-xs bg-brand-50 text-brand-800">{msg}</div>}
      {loading ? <LoadingBlock /> : (
        <div className="grid md:grid-cols-2 gap-5">
          {polls.map((poll) => {
            const total = poll.total_votes || 0;
            return (
              <div key={poll.id} className="card p-5 space-y-4">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <div className="flex gap-2 mb-1.5">
                      <StatusBadge value={poll.scope} />
                      {poll.target_section_label && <span className="badge bg-slate-100 text-slate-600">{poll.target_section_label}</span>}
                    </div>
                    <h3 className="text-base font-semibold text-slate-900">{poll.question}</h3>
                    {poll.description && <p className="text-xs text-slate-500 mt-1">{poll.description}</p>}
                  </div>
                </div>
                <div className="space-y-2.5">
                  {poll.options.map((opt: any) => {
                    const pct = total ? Math.round((opt.vote_count / total) * 100) : 0;
                    const chosen = poll.user_voted_option_id === opt.id;
                    return (
                      <button
                        key={opt.id}
                        disabled={!!poll.user_voted_option_id}
                        onClick={() => vote(poll.id, opt.id)}
                        className={`w-full text-left rounded-lg border p-3 transition relative overflow-hidden ${
                          chosen ? "border-brand-600 bg-brand-50/40" : "border-slate-200 hover:border-brand-400"
                        } disabled:cursor-default`}
                      >
                        <div className="absolute inset-y-0 left-0 bg-brand-100/60 transition-all" style={{ width: `${poll.user_voted_option_id ? pct : 0}%` }} />
                        <div className="relative flex items-center justify-between text-sm">
                          <span className="font-medium text-slate-900">{opt.text} {chosen && "✓"}</span>
                          <span className="text-xs font-semibold tabular-nums text-slate-600">
                            {opt.vote_count} ({pct}%)
                          </span>
                        </div>
                      </button>
                    );
                  })}
                </div>
                <div className="text-[11px] text-slate-500 flex justify-between pt-2 border-t border-slate-100">
                  <span>{total} vote(s)</span>
                  <span>Closes {formatDate(poll.end_date)}</span>
                </div>
              </div>
            );
          })}
        </div>
      )}

      <Modal open={open} title="Create Poll" onClose={() => setOpen(false)}>
        <form onSubmit={createPoll} className="space-y-3">
          <div><label className="label">Question</label><input className="input" required value={form.question} onChange={(e) => setForm({ ...form, question: e.target.value })} /></div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="label">Scope</label>
              <select className="input" value={form.scope} onChange={(e) => setForm({ ...form, scope: e.target.value })} disabled={user?.role === "TEACHER"}>
                <option value="SCHOOL">School-Wide</option><option value="CLASS">Assigned Class</option>
              </select>
            </div>
            <div><label className="label">Expiry</label><input className="input" type="datetime-local" required value={form.end_date} onChange={(e) => setForm({ ...form, end_date: e.target.value })} /></div>
          </div>
          {(form.scope === "CLASS" || user?.role === "TEACHER") && (
            <div>
              <label className="label">Target Section</label>
              <select className="input" required value={form.target_section} onChange={(e) => setForm({ ...form, target_section: e.target.value })}>
                <option value="">Select section</option>
                {sections.map((s) => <option key={s.id} value={s.id}>{s.label}</option>)}
              </select>
            </div>
          )}
          <div><label className="label">Option 1 *</label><input className="input" required value={form.option1} onChange={(e) => setForm({ ...form, option1: e.target.value })} /></div>
          <div><label className="label">Option 2 *</label><input className="input" required value={form.option2} onChange={(e) => setForm({ ...form, option2: e.target.value })} /></div>
          <div><label className="label">Option 3 (optional)</label><input className="input" value={form.option3} onChange={(e) => setForm({ ...form, option3: e.target.value })} /></div>
          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setOpen(false)} className="btn-secondary">Cancel</button>
            <button type="submit" className="btn-navy">Launch Poll</button>
          </div>
        </form>
      </Modal>
    </AppShell>
  );
}
