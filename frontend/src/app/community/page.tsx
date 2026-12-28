"use client";

import React, { useEffect, useState } from "react";
import { Flag, Send, Shield, Trash2 } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { LoadingBlock, PageHeader } from "@/components/ui";
import { apiFetch, buildWsUrl } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { formatDate } from "@/lib/types";

export default function CommunityPage() {
  const { user } = useAuth();
  const isMod = user && ["PRINCIPAL", "ADMIN", "TEACHER", "SUPER_ADMIN"].includes(user.role);
  const [channels, setChannels] = useState<any[]>([]);
  const [activeId, setActiveId] = useState("");
  const [messages, setMessages] = useState<any[]>([]);
  const [body, setBody] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    apiFetch("/comms/community-channels/?page_size=50")
      .then((d) => {
        const list = d.results || [];
        setChannels(list);
        if (list[0]) setActiveId(list[0].id);
      })
      .finally(() => setLoading(false));
  }, []);

  const loadMessages = (chId: string) => {
    apiFetch(`/comms/community-messages/?channel=${chId}&page_size=100`)
      .then((d) => setMessages(d.results || []))
      .catch(() => {});
  };

  useEffect(() => {
    if (!activeId) return;
    loadMessages(activeId);
    let ws: WebSocket | null = null;
    try {
      ws = new WebSocket(buildWsUrl(`/community/${activeId}/`));
      ws.onmessage = (evt) => {
        try {
          const msg = JSON.parse(evt.data);
          setMessages((prev) => (prev.some((m) => m.id === msg.id) ? prev : [...prev, msg]));
        } catch {}
      };
    } catch {}
    return () => { try { ws?.close(); } catch {} };
  }, [activeId]);

  const send = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!body.trim() || !activeId) return;
    setError(null);
    try {
      const m = await apiFetch("/comms/community-messages/", {
        method: "POST",
        body: JSON.stringify({ channel: activeId, body }),
      });
      setBody("");
      setMessages((prev) => (prev.some((x) => x.id === m.id) ? prev : [...prev, m]));
    } catch (err: any) {
      setError(err.message);
    }
  };

  const modDelete = async (id: string) => {
    const reason = window.prompt("Moderation removal reason:", "Violated class guidelines");
    if (!reason) return;
    await apiFetch(`/comms/community-messages/${id}/moderate-delete/`, { method: "POST", body: JSON.stringify({ reason }) });
    loadMessages(activeId);
  };

  const reportMsg = async (id: string) => {
    const reason = window.prompt("Why are you reporting this message?");
    if (!reason) return;
    await apiFetch(`/comms/community-messages/${id}/report/`, { method: "POST", body: JSON.stringify({ reason }) });
    window.alert("Message reported to class moderators.");
  };

  return (
    <AppShell>
      <PageHeader
        title="Class Community"
        subtitle="Restricted, moderated discussion channels scoped to your assigned class. Zero public access."
      />
      <div className="mb-4 rounded-lg bg-brand-50 border border-brand-200 px-4 py-2.5 text-xs text-brand-800 flex items-center gap-2">
        <Shield className="h-4 w-4 shrink-0" />
        <span>Automated safety filtering and moderator review protect student communication channels.</span>
      </div>
      {loading ? <LoadingBlock /> : (
        <div className="grid lg:grid-cols-12 gap-5">
          <div className="lg:col-span-4 card p-3 space-y-1 max-h-[560px] overflow-y-auto">
            {channels.map((ch) => (
              <button
                key={ch.id}
                onClick={() => setActiveId(ch.id)}
                className={`w-full text-left px-3 py-2.5 rounded-lg text-sm transition ${
                  activeId === ch.id ? "bg-navy-900 text-white" : "hover:bg-slate-50 text-slate-800"
                }`}
              >
                <p className="font-medium truncate">{ch.name}</p>
                <p className={`text-[11px] ${activeId === ch.id ? "text-slate-300" : "text-slate-500"}`}>{ch.message_count} messages</p>
              </button>
            ))}
          </div>

          <div className="lg:col-span-8 card flex flex-col h-[560px]">
            <div className="px-5 py-3.5 border-b border-slate-100 font-semibold text-sm text-slate-900">
              {channels.find((c) => c.id === activeId)?.name || "Select a channel"}
            </div>
            <div className="flex-1 overflow-y-auto p-5 space-y-3">
              {messages.length === 0 ? (
                <p className="text-sm text-slate-400 text-center py-12">No messages yet. Start a respectful class discussion.</p>
              ) : (
                messages.map((m) => (
                  <div key={m.id} className={`p-3 rounded-xl text-sm ${m.is_deleted ? "bg-slate-100 text-slate-400 italic" : "bg-slate-50"}`}>
                    <div className="flex items-center justify-between gap-2 text-xs mb-1">
                      <span className="font-semibold text-slate-900">{m.author_name} <span className="text-slate-400 font-normal">· {m.author_role}</span></span>
                      <div className="flex items-center gap-2">
                        <span className="text-slate-400">{formatDate(m.created_at)}</span>
                        {!m.is_deleted && (
                          <button onClick={() => reportMsg(m.id)} title="Report" className="text-slate-400 hover:text-amber-600"><Flag className="h-3.5 w-3.5" /></button>
                        )}
                        {isMod && !m.is_deleted && (
                          <button onClick={() => modDelete(m.id)} title="Moderator delete" className="text-slate-400 hover:text-rose-600"><Trash2 className="h-3.5 w-3.5" /></button>
                        )}
                      </div>
                    </div>
                    <p className="text-slate-700">{m.is_deleted ? `Removed by moderator (${m.deletion_reason})` : m.body}</p>
                  </div>
                ))
              )}
            </div>
            <form onSubmit={send} className="p-3 border-t border-slate-100 space-y-2">
              {error && <p className="text-xs text-rose-600 px-1">{error}</p>}
              <div className="flex gap-2">
                <input className="input" placeholder="Post a respectful class message..." value={body} onChange={(e) => setBody(e.target.value)} />
                <button type="submit" className="btn-navy"><Send className="h-4 w-4" /></button>
              </div>
            </form>
          </div>
        </div>
      )}
    </AppShell>
  );
}
