"use client";

import React, { useEffect, useRef, useState } from "react";
import dynamic from "next/dynamic";
import { AlertTriangle, MapPin, Navigation, Play, Square } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { LoadingBlock, PageHeader, StatusBadge } from "@/components/ui";
import { apiFetch, buildWsUrl } from "@/lib/api";
import { useAuth } from "@/lib/auth";

const BusMap = dynamic(() => import("@/components/BusMap"), { ssr: false });

export default function TransportPage() {
  const { user } = useAuth();
  const isDriver = user?.role === "DRIVER";
  const [buses, setBuses] = useState<any[]>([]);
  const [selectedId, setSelectedId] = useState<string>("");
  const [loading, setLoading] = useState(true);
  const [sharingGps, setSharingGps] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);
  const watchRef = useRef<number | null>(null);

  const load = async () => {
    try {
      const d = await apiFetch("/transport/buses/?page_size=50");
      const list = d.results || [];
      setBuses(list);
      if (!selectedId && list[0]) setSelectedId(list[0].id);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
    const timer = setInterval(load, 15000);
    return () => {
      clearInterval(timer);
      if (watchRef.current !== null && navigator.geolocation) {
        navigator.geolocation.clearWatch(watchRef.current);
      }
    };
  }, []);

  useEffect(() => {
    if (!selectedId) return;
    let ws: WebSocket | null = null;
    try {
      ws = new WebSocket(buildWsUrl(`/transport/bus/${selectedId}/`));
      ws.onmessage = () => load();
    } catch {}
    return () => { try { ws?.close(); } catch {} };
  }, [selectedId]);

  const selectedBus = buses.find((b) => b.id === selectedId) || buses[0];

  const startTrip = async (bus: any) => {
    const route = bus.routes?.[0];
    if (!route) return setMsg("No route assigned to this bus.");
    await apiFetch("/transport/bus-trips/start-trip/", {
      method: "POST",
      body: JSON.stringify({ bus: bus.id, route: route.id, shift: "MORNING_PICKUP" }),
    });
    setMsg(`Trip started for ${bus.bus_number}. GPS sharing is now unlocked for active duty.`);
    load();
  };

  const endTrip = async (bus: any) => {
    if (!bus.active_trip) return;
    if (watchRef.current !== null && navigator.geolocation) {
      navigator.geolocation.clearWatch(watchRef.current);
      watchRef.current = null;
    }
    setSharingGps(false);
    await apiFetch(`/transport/bus-trips/${bus.active_trip.id}/end-trip/`, { method: "POST" });
    setMsg(`Trip ended for ${bus.bus_number}. GPS sharing stopped automatically.`);
    load();
  };

  const startDeviceGps = (bus: any) => {
    if (!bus.active_trip) return setMsg("Start an active trip before sharing GPS.");
    if (!navigator.geolocation) return setMsg("Browser geolocation is not supported on this device.");
    setSharingGps(true);
    watchRef.current = navigator.geolocation.watchPosition(
      async (pos) => {
        try {
          await apiFetch(`/transport/bus-trips/${bus.active_trip.id}/ping-gps/`, {
            method: "POST",
            body: JSON.stringify({
              latitude: Number(pos.coords.latitude.toFixed(6)),
              longitude: Number(pos.coords.longitude.toFixed(6)),
              speed_kmh: pos.coords.speed ? Number((pos.coords.speed * 3.6).toFixed(1)) : null,
              accuracy_meters: Number(pos.coords.accuracy.toFixed(1)),
              source: "DEVICE_GPS",
            }),
          });
          setMsg("Sharing live device GPS coordinates.");
          load();
        } catch (err: any) {
          setMsg(`GPS upload error: ${err.message}`);
        }
      },
      (err) => {
        setSharingGps(false);
        setMsg(`Geolocation permission/error: ${err.message}`);
      },
      { enableHighAccuracy: true, maximumAge: 5000 }
    );
  };

  const sendSimulatedPing = async (bus: any) => {
    if (!bus.active_trip) return setMsg("Start a trip first.");
    const stop = bus.routes?.[0]?.stops?.[Math.floor(Math.random() * (bus.routes?.[0]?.stops?.length || 1))];
    const lat = Number(stop?.latitude || 12.9716) + (Math.random() - 0.5) * 0.004;
    const lng = Number(stop?.longitude || 77.5946) + (Math.random() - 0.5) * 0.004;
    await apiFetch(`/transport/bus-trips/${bus.active_trip.id}/ping-gps/`, {
      method: "POST",
      body: JSON.stringify({ latitude: Number(lat.toFixed(6)), longitude: Number(lng.toFixed(6)), speed_kmh: 26, source: "SIMULATED_TEST" }),
    });
    setMsg("Sent clearly-labeled SIMULATED_TEST coordinate ping (demo testing only).");
    load();
  };

  const triggerEmergency = async (bus: any) => {
    if (!bus.active_trip) return;
    const note = window.prompt("Emergency alert details for Principal & Admin:", "Vehicle breakdown — requesting assistance");
    if (!note) return;
    await apiFetch(`/transport/bus-trips/${bus.active_trip.id}/emergency/`, {
      method: "POST",
      body: JSON.stringify({ message: note }),
    });
    setMsg("EMERGENCY alert broadcast to school Principal and Admin.");
    load();
  };

  return (
    <AppShell>
      <PageHeader
        title="Transport & Live Bus Tracking"
        subtitle="OpenStreetMap live view with duty-gated GPS sharing, staleness detection, and emergency alerts."
      />
      {msg && <div className="mb-4 card px-4 py-2.5 text-xs bg-brand-50 text-brand-800 border-brand-200">{msg}</div>}
      {loading ? <LoadingBlock /> : (
        <div className="grid lg:grid-cols-12 gap-5">
          <div className="lg:col-span-4 space-y-3">
            {buses.map((b) => {
              const loc = b.latest_location;
              return (
                <div
                  key={b.id}
                  onClick={() => setSelectedId(b.id)}
                  className={`card p-4 cursor-pointer transition space-y-2 ${selectedId === b.id ? "ring-2 ring-brand-600" : "hover:bg-slate-50"}`}
                >
                  <div className="flex items-center justify-between">
                    <span className="font-semibold text-slate-900">{b.bus_number}</span>
                    <StatusBadge value={b.active_trip ? b.active_trip.status : "OFF DUTY"} />
                  </div>
                  <p className="text-xs text-slate-500">{b.routes?.[0]?.name || "No route"} · Driver: {b.driver_name || "Unassigned"}</p>
                  {loc ? (
                    <div className="flex flex-wrap items-center gap-1.5 text-[11px]">
                      <StatusBadge value={loc.is_live ? "LIVE GPS" : loc.source === "SIMULATED_TEST" ? "SIMULATED TEST" : "STALE"} />
                      <span className="text-slate-500">{loc.seconds_ago}s ago</span>
                      {loc.eta_minutes != null && <span className="text-brand-700 font-medium">ETA ~{loc.eta_minutes}m</span>}
                    </div>
                  ) : (
                    <p className="text-[11px] text-slate-400">No GPS coordinates recorded yet.</p>
                  )}
                </div>
              );
            })}
          </div>

          <div className="lg:col-span-8 space-y-4">
            <div className="card p-4">
              <div className="flex items-center justify-between mb-3">
                <h2 className="text-sm font-semibold text-slate-900">
                  {selectedBus ? `${selectedBus.bus_number} — ${selectedBus.routes?.[0]?.name || "Route Map"}` : "Fleet Map"}
                </h2>
                <span className="text-[11px] text-slate-500">Provider: OpenStreetMap (Leaflet) · Auto-refresh 15s</span>
              </div>
              <BusMap buses={buses} selectedBusId={selectedId} />
            </div>

            {selectedBus && (isDriver || ["PRINCIPAL", "ADMIN", "SUPER_ADMIN"].includes(user?.role || "")) && (
              <div className="card p-5 space-y-3">
                <h3 className="text-sm font-semibold text-slate-900">Duty Trip & GPS Controls ({selectedBus.bus_number})</h3>
                <p className="text-xs text-slate-500">
                  Location sharing is strictly blocked on the backend unless a trip is <strong>ACTIVE</strong>. Ending a trip terminates GPS duty immediately.
                </p>
                <div className="flex flex-wrap gap-2">
                  {!selectedBus.active_trip ? (
                    <button onClick={() => startTrip(selectedBus)} className="btn-navy">
                      <Play className="h-4 w-4" /> Start Authorised Trip
                    </button>
                  ) : (
                    <>
                      <button onClick={() => startDeviceGps(selectedBus)} disabled={sharingGps} className="btn-primary">
                        <Navigation className="h-4 w-4" /> {sharingGps ? "Sharing Device GPS..." : "Share Device GPS"}
                      </button>
                      <button onClick={() => sendSimulatedPing(selectedBus)} className="btn-secondary">
                        <MapPin className="h-4 w-4" /> Send Test Ping (SIMULATED)
                      </button>
                      <button onClick={() => triggerEmergency(selectedBus)} className="btn-danger">
                        <AlertTriangle className="h-4 w-4" /> Emergency Alert
                      </button>
                      <button onClick={() => endTrip(selectedBus)} className="btn-secondary">
                        <Square className="h-4 w-4" /> End Trip & Stop GPS
                      </button>
                    </>
                  )}
                </div>
              </div>
            )}

            {selectedBus?.routes?.[0]?.stops && (
              <div className="card p-5">
                <h3 className="text-sm font-semibold text-slate-900 mb-3">Route Stops ({selectedBus.routes[0].code})</h3>
                <div className="grid sm:grid-cols-2 gap-2">
                  {selectedBus.routes[0].stops.map((st: any) => (
                    <div key={st.id} className="p-3 rounded-lg bg-slate-50 text-xs flex justify-between">
                      <span className="font-medium text-slate-900">#{st.sequence} {st.name}</span>
                      <span className="text-slate-500">{st.estimated_pickup_time?.slice(0, 5)}</span>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        </div>
      )}
    </AppShell>
  );
}
