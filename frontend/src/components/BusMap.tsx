"use client";

import React, { useEffect, useRef } from "react";
import L from "leaflet";
import "leaflet/dist/leaflet.css";

interface Stop {
  id: string;
  name: string;
  sequence: number;
  latitude: number | string;
  longitude: number | string;
}

interface BusItem {
  id: string;
  bus_number: string;
  registration_plate: string;
  driver_name: string;
  active_trip?: any;
  latest_location?: {
    latitude: number;
    longitude: number;
    speed_kmh: number | null;
    source: string;
    is_live: boolean;
    is_stale: boolean;
    seconds_ago: number;
    eta_minutes: number | null;
  } | null;
  routes?: { id: string; name: string; stops: Stop[] }[];
}

export default function BusMap({ buses, selectedBusId }: { buses: BusItem[]; selectedBusId?: string }) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<L.Map | null>(null);
  const layerRef = useRef<L.LayerGroup | null>(null);

  useEffect(() => {
    if (!containerRef.current || mapRef.current) return;
    const map = L.map(containerRef.current, { center: [12.9716, 77.5946], zoom: 12 });
    L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
      attribution: "&copy; OpenStreetMap contributors",
      maxZoom: 19,
    }).addTo(map);
    layerRef.current = L.layerGroup().addTo(map);
    mapRef.current = map;
    return () => {
      map.remove();
      mapRef.current = null;
    };
  }, []);

  useEffect(() => {
    const map = mapRef.current;
    const group = layerRef.current;
    if (!map || !group) return;
    group.clearLayers();
    const bounds: [number, number][] = [];

    const filtered = selectedBusId ? buses.filter((b) => b.id === selectedBusId) : buses;
    filtered.forEach((b) => {
      const route = b.routes?.[0];
      if (route?.stops?.length) {
        const pts: [number, number][] = route.stops.map((s) => [Number(s.latitude), Number(s.longitude)]);
        L.polyline(pts, { color: "#2563EB", weight: 3, opacity: 0.65, dashArray: "6 6" }).addTo(group);
        route.stops.forEach((s) => {
          const pt: [number, number] = [Number(s.latitude), Number(s.longitude)];
          bounds.push(pt);
          L.circleMarker(pt, {
            radius: 5,
            color: "#0B1628",
            weight: 1.5,
            fillColor: "#FFFFFF",
            fillOpacity: 1,
          })
            .bindPopup(`<strong>${s.name}</strong><br/>Stop #${s.sequence} · ${route.name}`)
            .addTo(group);
        });
      }
      if (b.latest_location) {
        const loc = b.latest_location;
        const pt: [number, number] = [loc.latitude, loc.longitude];
        bounds.push(pt);
        const color = loc.is_live ? "#059669" : loc.is_stale ? "#94A3B8" : "#D97706";
        const tag = loc.is_live ? "LIVE GPS" : loc.source === "SIMULATED_TEST" ? "SIMULATED TEST" : "STALE";
        const icon = L.divIcon({
          className: "",
          html: `<div style="background:${color};color:#fff;font-weight:700;font-size:10px;padding:4px 8px;border-radius:999px;border:2px solid #fff;box-shadow:0 2px 6px rgba(0,0,0,.25);white-space:nowrap;">${b.bus_number}</div>`,
          iconAnchor: [24, 12],
        });
        L.marker(pt, { icon })
          .bindPopup(
            `<strong>${b.bus_number}</strong> (${tag})<br/>Driver: ${b.driver_name || "Unassigned"}<br/>Updated: ${loc.seconds_ago}s ago${loc.eta_minutes != null ? `<br/>Est. ETA: ${loc.eta_minutes} min` : ""}`
          )
          .addTo(group);
      }
    });

    if (bounds.length > 0) {
      map.fitBounds(bounds, { padding: [36, 36], maxZoom: 14 });
    }
  }, [buses, selectedBusId]);

  return <div ref={containerRef} className="w-full h-[380px] rounded-xl border border-slate-200 bg-slate-100" />;
}
