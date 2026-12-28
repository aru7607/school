"use client";

import React, { useEffect, useState } from "react";
import { Check, Compass, Plus } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { LoadingBlock, Modal, PageHeader, StatusBadge } from "@/components/ui";
import { apiFetch } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { formatDate } from "@/lib/types";

export default function TripsPage() {
  const { user } = useAuth();
  const canCreate = user && ["PRINCIPAL", "ADMIN", "TEACHER", "SUPER_ADMIN"].includes(user.role);
  const canApprove = user && ["PRINCIPAL", "SUPER_ADMIN"].includes(user.role);
  const [trips, setTrips] = useState<any[]>([]);
  const [events, setEvents] = useState<any[]>([]);
  const [buses, setBuses] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [open, setOpen] = useState(false);
  const [selectedTrip, setSelectedTrip] = useState<any>(null);
  const [stage, setStage] = useState<"DEPARTURE" | "DESTINATION" | "RETURN">("DEPARTURE");
  const [form, setForm] = useState({ title: "", destination: "", description: "", departure_time: "", return_time: "", bus: "" });
  const [msg, setMsg] = useState<string | null>(null);

  const load = async () => {
    setLoading(true);
    try {
      const [t, e, b] = await Promise.all([
        apiFetch("/transport/school-trips/?page_size=50"),
        apiFetch("/comms/events/?page_size=25"),
        apiFetch("/transport/buses/?page_size=50").catch(() => ({ results: [] })),
      ]);
      setTrips(t.results || []);
      setEvents(e.results || []);
      setBuses(b.results || []);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { load(); }, []);

  const createTrip = async (e: React.FormEvent) => {
    e.preventDefault();
    await apiFetch("/transport/school-trips/", {
      method: "POST",
      body: JSON.stringify({ ...form, bus: form.bus || null }),
    });
    setOpen(false);
    setMsg("Field trip submitted.");
    load();
  };

  const approveTrip = async (id: string) => {
    await apiFetch(`/transport/school-trips/${id}/approve/`, { method: "POST" });
    setMsg("Trip approved by Principal.");
    load();
  };

  const markAllStage = async (trip: any, stageName: "DEPARTURE" | "DESTINATION" | "RETURN") => {
    const entries = (trip.participants || []).map((p: any) => ({ student: p.student, status: "PRESENT" }));
    await apiFetch(`/transport/school-trips/${trip.id}/mark-stage-attendance/`, {
      method: "POST",
      body: JSON.stringify({ stage: stageName, entries }),
    });
    setMsg(`Marked ${stageName} trip attendance (${entries.length} students — stored separately from classroom attendance).`);
    setSelectedTrip(null);
    load();
  };

  return (
    <AppShell>
      <PageHeader
        title="Trips & School Events"
        subtitle="Field trip approvals and 3-stage attendance (Departure / Destination / Return) kept strictly separate from classroom attendance."
        actions={canCreate && <button onClick={() => setOpen(true)} className="btn-navy"><Plus className="h-4 w-4" /> Plan Field Trip</button>}
      />
      {msg && <div className="mb-4 card p-3 text-xs bg-emerald-50 border-emerald-200 text-emerald-800">{msg}</div>}
      {loading ? <LoadingBlock /> : (
        <div className="space-y-6">
          <div className="grid lg:grid-cols-2 gap-4">
            {trips.map((tr) => (
              <div key={tr.id} className="card p-5 space-y-3">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <h3 className="text-base font-semibold text-slate-900">{tr.title}</h3>
                    <p className="text-xs text-slate-500">{tr.destination} · {formatDate(tr.departure_time)}</p>
                  </div>
                  <StatusBadge value={tr.status} />
                </div>
                <p className="text-xs text-slate-600">{tr.description}</p>
                <div className="text-xs text-slate-500 flex flex-wrap gap-3">
                  <span>Bus: <strong>{tr.bus_number || "TBD"}</strong></span>
                  <span>Lead: <strong>{tr.lead_teacher_name || "TBD"}</strong></span>
                  <span>Students: <strong>{tr.participant_count}</strong></span>
                </div>
                <div className="flex flex-wrap gap-2 pt-2 border-t border-slate-100">
                  {canApprove && tr.status === "PENDING_APPROVAL" && (
                    <button onClick={() => approveTrip(tr.id)} className="btn-primary !py-1 !px-3 !text-xs">
                      <Check className="h-3.5 w-3.5" /> Approve Trip
                    </button>
                  )}
                  {canCreate && (
                    <button onClick={() => setSelectedTrip(tr)} className="btn-secondary !py-1 !px-3 !text-xs">
                      <Compass className="h-3.5 w-3.5" /> Trip Attendance
                    </button>
                  )}
                </div>
              </div>
            ))}
          </div>

          <div className="card p-5">
            <h2 className="text-sm font-semibold text-slate-900 mb-3">Upcoming School Events Calendar</h2>
            <div className="grid sm:grid-cols-3 gap-3">
              {events.map((ev) => (
                <div key={ev.id} className="p-3.5 rounded-lg bg-slate-50 border border-slate-100">
                  <span className="badge bg-brand-50 text-brand-700 text-[10px]">{ev.category}</span>
                  <h3 className="text-sm font-semibold text-slate-900 mt-1.5">{ev.title}</h3>
                  <p className="text-xs text-slate-500 mt-0.5">{formatDate(ev.start_date)} · {ev.location}</p>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      <Modal open={open} title="Plan School Field Trip" onClose={() => setOpen(false)}>
        <form onSubmit={createTrip} className="space-y-3">
          <div><label className="label">Trip Title</label><input className="input" required value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} /></div>
          <div><label className="label">Destination</label><input className="input" required value={form.destination} onChange={(e) => setForm({ ...form, destination: e.target.value })} /></div>
          <div className="grid grid-cols-2 gap-3">
            <div><label className="label">Departure</label><input className="input" type="datetime-local" required value={form.departure_time} onChange={(e) => setForm({ ...form, departure_time: e.target.value })} /></div>
            <div><label className="label">Return</label><input className="input" type="datetime-local" required value={form.return_time} onChange={(e) => setForm({ ...form, return_time: e.target.value })} /></div>
          </div>
          <div>
            <label className="label">Assign Bus</label>
            <select className="input" value={form.bus} onChange={(e) => setForm({ ...form, bus: e.target.value })}>
              <option value="">Select bus</option>
              {buses.map((b) => <option key={b.id} value={b.id}>{b.bus_number}</option>)}
            </select>
          </div>
          <div><label className="label">Description</label><textarea className="input" rows={3} value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} /></div>
          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setOpen(false)} className="btn-secondary">Cancel</button>
            <button type="submit" className="btn-navy">Submit for Approval</button>
          </div>
        </form>
      </Modal>

      <Modal open={!!selectedTrip} title={`3-Stage Trip Attendance — ${selectedTrip?.title || ""}`} onClose={() => setSelectedTrip(null)}>
        {selectedTrip && (
          <div className="space-y-4">
            <div className="flex gap-2">
              {(["DEPARTURE", "DESTINATION", "RETURN"] as const).map((s) => (
                <button key={s} onClick={() => setStage(s)} className={`px-3 py-1.5 rounded-lg text-xs font-medium ${stage === s ? "bg-navy-900 text-white" : "bg-slate-100 text-slate-600"}`}>
                  {s}
                </button>
              ))}
            </div>
            <p className="text-xs text-slate-500">Participants ({selectedTrip.participants?.length || 0}). Stored in <code>TripAttendance</code>, separate from daily classroom attendance.</p>
            <div className="max-h-60 overflow-y-auto space-y-1.5 text-xs">
              {(selectedTrip.participants || []).map((p: any) => {
                const marked = (selectedTrip.trip_attendance || []).find((ta: any) => ta.student === p.student && ta.stage === stage);
                return (
                  <div key={p.id} className="flex justify-between p-2 rounded bg-slate-50">
                    <span>{p.student_name} ({p.student_code})</span>
                    {marked ? <StatusBadge value={marked.status} /> : <span className="text-slate-400">Unmarked</span>}
                  </div>
                );
              })}
            </div>
            <button onClick={() => markAllStage(selectedTrip, stage)} className="btn-navy w-full">
              Mark All Present for {stage} Stage
            </button>
          </div>
        )}
      </Modal>
    </AppShell>
  );
}
