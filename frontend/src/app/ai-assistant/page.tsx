"use client";

import React, { useEffect, useState } from "react";
import { BookOpenCheck, Plus, Send, ShieldAlert, Sparkles } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { Modal, PageHeader, StatusBadge } from "@/components/ui";
import { apiFetch } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { formatDate } from "@/lib/types";

interface ChatMsg {
  role: "user" | "assistant";
  text: string;
  sources?: any[];
  provider?: string;
  requiresApproval?: boolean;
}

export default function AIAssistantPage() {
  const { user } = useAuth();
  const isMgmt = user && ["PRINCIPAL", "ADMIN", "SUPER_ADMIN"].includes(user.role);
  const [tab, setTab] = useState<"chat" | "kb" | "approvals">("chat");
  const [query, setQuery] = useState("");
  const [messages, setMessages] = useState<ChatMsg[]>([
    {
      role: "assistant",
      text: "Hello! Ask me about school reopening dates, exam schedules, homework, syllabus, policies, attendance, or your authorized fee balances. I answer strictly from approved school documents and database records with citations.",
    },
  ]);
  const [busy, setBusy] = useState(false);
  const [docs, setDocs] = useState<any[]>([]);
  const [approvals, setApprovals] = useState<any[]>([]);
  const [docOpen, setDocOpen] = useState(false);
  const [docForm, setDocForm] = useState({ title: "", category: "POLICY", content: "" });

  const loadKb = () => {
    apiFetch("/ai/documents/?page_size=50").then((d) => setDocs(d.results || [])).catch(() => {});
    apiFetch("/ai/approvals/?page_size=50").then((d) => setApprovals(d.results || [])).catch(() => {});
  };

  useEffect(() => { loadKb(); }, []);

  const ask = async (e: React.FormEvent, preset?: string) => {
    e.preventDefault();
    const q = (preset ?? query).trim();
    if (!q) return;
    setMessages((m) => [...m, { role: "user", text: q }]);
    setQuery("");
    setBusy(true);
    try {
      const res = await apiFetch("/ai/ask/", { method: "POST", body: JSON.stringify({ query: q }) });
      setMessages((m) => [
        ...m,
        {
          role: "assistant",
          text: res.answer,
          sources: res.sources || [],
          provider: res.provider,
          requiresApproval: res.requires_approval,
        },
      ]);
      if (res.requires_approval) loadKb();
    } catch (err: any) {
      setMessages((m) => [...m, { role: "assistant", text: `Error: ${err.message}` }]);
    } finally {
      setBusy(false);
    }
  };

  const addDoc = async (e: React.FormEvent) => {
    e.preventDefault();
    await apiFetch("/ai/documents/", { method: "POST", body: JSON.stringify(docForm) });
    setDocOpen(false);
    setDocForm({ title: "", category: "POLICY", content: "" });
    loadKb();
  };

  const reviewApproval = async (id: string, status: "APPROVED" | "REJECTED") => {
    await apiFetch(`/ai/approvals/${id}/review/`, { method: "POST", body: JSON.stringify({ status }) });
    loadKb();
  };

  return (
    <AppShell>
      <PageHeader
        title="AI School Assistant"
        subtitle="Role-scoped Retrieval-Augmented Generation (RAG) with source citations and zero-hallucination guardrails."
        actions={isMgmt && <button onClick={() => setDocOpen(true)} className="btn-navy"><Plus className="h-4 w-4" /> Add KB Document</button>}
      />

      <div className="mb-4 rounded-lg bg-amber-50 border border-amber-200 px-4 py-2.5 text-xs text-amber-900 flex items-center gap-2">
        <ShieldAlert className="h-4 w-4 shrink-0" />
        <span>
          Default mode uses <strong>Grounded Extractive RAG</strong> (no external LLM API key required). Sensitive actions are always queued for Principal/Admin approval.
        </span>
      </div>

      <div className="inline-flex rounded-lg border border-slate-200 bg-white p-1 mb-4">
        <button onClick={() => setTab("chat")} className={`px-3 py-1.5 text-xs font-medium rounded-md ${tab === "chat" ? "bg-navy-900 text-white" : "text-slate-600"}`}>Assistant Chat</button>
        <button onClick={() => setTab("kb")} className={`px-3 py-1.5 text-xs font-medium rounded-md ${tab === "kb" ? "bg-navy-900 text-white" : "text-slate-600"}`}>Knowledge Base ({docs.length})</button>
        <button onClick={() => setTab("approvals")} className={`px-3 py-1.5 text-xs font-medium rounded-md ${tab === "approvals" ? "bg-navy-900 text-white" : "text-slate-600"}`}>Approval Queue ({approvals.filter((a) => a.status === "PENDING").length})</button>
      </div>

      {tab === "chat" ? (
        <div className="card flex flex-col h-[540px]">
          <div className="flex-1 overflow-y-auto p-5 space-y-4">
            {messages.map((m, i) => (
              <div key={i} className={`flex ${m.role === "user" ? "justify-end" : "justify-start"}`}>
                <div className={`max-w-[80%] rounded-xl px-4 py-3 text-sm ${m.role === "user" ? "bg-navy-900 text-white" : "bg-slate-50 border border-slate-200 text-slate-800"}`}>
                  {m.role === "assistant" && (
                    <div className="flex items-center gap-1.5 text-[11px] font-semibold text-brand-700 mb-1">
                      <Sparkles className="h-3 w-3" /> SchoolOS AI {m.provider && `· ${m.provider}`}
                    </div>
                  )}
                  <p className="whitespace-pre-wrap leading-relaxed">{m.text}</p>
                  {m.requiresApproval && <div className="mt-2"><StatusBadge value="PENDING APPROVAL" /></div>}
                  {m.sources && m.sources.length > 0 && (
                    <div className="mt-2.5 pt-2 border-t border-slate-200 flex flex-wrap gap-1.5">
                      {m.sources.map((s, idx) => (
                        <span key={idx} className="badge bg-white border border-slate-200 text-slate-600 text-[10px]">
                          <BookOpenCheck className="h-3 w-3 text-brand-600" /> {s.type}: {s.title}
                        </span>
                      ))}
                    </div>
                  )}
                </div>
              </div>
            ))}
          </div>
          <div className="px-4 py-2 border-t border-slate-100 flex flex-wrap gap-1.5">
            {["When does school reopen?", "What are the upcoming exam dates?", "Show my fee balance", "What is the attendance policy?"].map((q) => (
              <button key={q} type="button" onClick={(e) => ask(e, q)} className="text-[11px] px-2.5 py-1 rounded-md bg-slate-100 hover:bg-brand-50 hover:text-brand-700 text-slate-600">
                {q}
              </button>
            ))}
          </div>
          <form onSubmit={ask} className="p-3 border-t border-slate-100 flex gap-2">
            <input className="input" placeholder="Ask about policies, exams, homework, or fees..." value={query} onChange={(e) => setQuery(e.target.value)} />
            <button disabled={busy} className="btn-navy"><Send className="h-4 w-4" /></button>
          </form>
        </div>
      ) : tab === "kb" ? (
        <div className="grid md:grid-cols-2 gap-4">
          {docs.map((d) => (
            <div key={d.id} className="card p-5 space-y-2">
              <div className="flex items-center justify-between">
                <StatusBadge value={d.category} />
                <span className="text-[11px] text-slate-500">{d.chunk_count} indexed chunk(s)</span>
              </div>
              <h3 className="text-sm font-semibold text-slate-900">{d.title}</h3>
              <p className="text-xs text-slate-600 leading-relaxed">{d.content}</p>
            </div>
          ))}
        </div>
      ) : (
        <div className="card overflow-hidden">
          <table className="w-full">
            <thead><tr><th className="th">Requested By</th><th className="th">Action</th><th className="th">Date</th><th className="th">Status</th><th className="th">Review</th></tr></thead>
            <tbody>
              {approvals.length === 0 ? (
                <tr><td colSpan={5} className="td text-center py-8 text-slate-500">No approval requests queued.</td></tr>
              ) : (
                approvals.map((a) => (
                  <tr key={a.id}>
                    <td className="td font-medium">{a.requested_by_name}</td>
                    <td className="td text-xs">{a.action_summary}</td>
                    <td className="td text-xs">{formatDate(a.created_at)}</td>
                    <td className="td"><StatusBadge value={a.status} /></td>
                    <td className="td">
                      {isMgmt && a.status === "PENDING" ? (
                        <div className="flex gap-1.5">
                          <button onClick={() => reviewApproval(a.id, "APPROVED")} className="btn-primary !py-1 !px-2 !text-xs">Approve</button>
                          <button onClick={() => reviewApproval(a.id, "REJECTED")} className="btn-danger !py-1 !px-2 !text-xs">Reject</button>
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

      <Modal open={docOpen} title="Add Approved Knowledge Document" onClose={() => setDocOpen(false)}>
        <form onSubmit={addDoc} className="space-y-3">
          <div><label className="label">Title</label><input className="input" required value={docForm.title} onChange={(e) => setDocForm({ ...docForm, title: e.target.value })} /></div>
          <div>
            <label className="label">Category</label>
            <select className="input" value={docForm.category} onChange={(e) => setDocForm({ ...docForm, category: e.target.value })}>
              <option value="POLICY">Policy</option><option value="CALENDAR">Calendar</option>
              <option value="SYLLABUS">Syllabus</option><option value="FEES">Fees</option>
              <option value="TRANSPORT">Transport</option><option value="FAQ">FAQ</option>
            </select>
          </div>
          <div><label className="label">Document Content</label><textarea className="input" required rows={5} value={docForm.content} onChange={(e) => setDocForm({ ...docForm, content: e.target.value })} /></div>
          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setDocOpen(false)} className="btn-secondary">Cancel</button>
            <button type="submit" className="btn-navy">Index Document</button>
          </div>
        </form>
      </Modal>
    </AppShell>
  );
}
