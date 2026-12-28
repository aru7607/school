"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { Calendar, CheckCircle2, Mail, MapPin, Phone } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { formatDate } from "@/lib/types";

export default function PublicSchoolSitePage() {
  const params = useParams<{ slug: string }>();
  const slug = params?.slug || "greenfield";
  const [site, setSite] = useState<any>(null);
  const [error, setError] = useState<string | null>(null);
  const [form, setForm] = useState({ student_name: "", applying_for_class: "Grade 6", parent_name: "", parent_email: "", parent_phone: "", message: "" });
  const [sent, setSent] = useState(false);

  useEffect(() => {
    apiFetch(`/website/public/${slug}/`, { auth: false })
      .then(setSite)
      .catch((e) => setError(e.message));
  }, [slug]);

  const submitInquiry = async (e: React.FormEvent) => {
    e.preventDefault();
    await apiFetch(`/website/public/${slug}/inquire/`, { method: "POST", auth: false, body: JSON.stringify(form) });
    setSent(true);
  };

  if (error) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-surface p-6">
        <div className="card p-8 text-center">
          <h1 className="text-lg font-semibold">School website not found</h1>
          <Link href="/" className="btn-navy mt-4">Back to SchoolOS</Link>
        </div>
      </div>
    );
  }

  if (!site) {
    return <div className="min-h-screen flex items-center justify-center text-sm text-slate-500">Loading school website...</div>;
  }

  const { school, config, events, announcements } = site;

  return (
    <div className="min-h-screen bg-white text-slate-900">
      <header className="sticky top-0 z-30 bg-white/95 backdrop-blur border-b border-slate-200">
        <div className="max-w-6xl mx-auto px-6 h-16 flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            <div className="h-8 w-8 rounded-lg bg-navy-900 text-white font-bold text-xs flex items-center justify-center">{school.code}</div>
            <span className="font-semibold text-sm sm:text-base text-navy-900">{school.name}</span>
          </div>
          <nav className="hidden md:flex items-center gap-6 text-xs font-medium text-slate-600">
            <a href="#about" className="hover:text-navy-900">About</a>
            <a href="#academics" className="hover:text-navy-900">Academics</a>
            <a href="#events" className="hover:text-navy-900">Events</a>
            <a href="#admissions" className="hover:text-navy-900">Admissions</a>
            <a href="#contact" className="hover:text-navy-900">Contact</a>
          </nav>
          <Link href="/login" className="btn-navy !py-1.5 !px-3.5 !text-xs">Portal Login</Link>
        </div>
      </header>

      {/* Hero */}
      <section className="relative bg-navy-900 text-white">
        <div className="max-w-6xl mx-auto px-6 py-16 lg:py-24 grid lg:grid-cols-2 gap-10 items-center">
          <div>
            {school.is_demo && (
              <p className="text-[11px] font-semibold uppercase tracking-widest text-amber-300 mb-3">
                Fictional Demo School Website
              </p>
            )}
            <h1 className="text-3xl lg:text-5xl font-semibold tracking-tight leading-tight">
              {config.hero_headline}
            </h1>
            <p className="mt-4 text-base text-slate-300 leading-relaxed">{config.hero_subheadline}</p>
            <div className="mt-7 flex flex-wrap gap-3">
              <a href="#admissions" className="btn-primary">Apply / Inquire Now</a>
              <Link href="/login" className="inline-flex items-center rounded-lg border border-white/25 px-4 py-2 text-sm font-medium text-white hover:bg-white/10">
                Parent & Student Portal
              </Link>
            </div>
          </div>
          <div className="rounded-2xl overflow-hidden border border-white/10 shadow-2xl">
            <img src="/images/campus-hero.jpg" alt={school.name} className="w-full h-[320px] object-cover" />
          </div>
        </div>
      </section>

      {/* About */}
      <section id="about" className="max-w-6xl mx-auto px-6 py-16 grid lg:grid-cols-2 gap-10">
        <div>
          <p className="text-xs font-semibold uppercase tracking-wider text-brand-600 mb-2">About Our School</p>
          <h2 className="text-2xl font-semibold text-navy-900 mb-3">Academic Year {school.academic_year_label}</h2>
          <p className="text-sm text-slate-600 leading-relaxed">{config.about_text}</p>
          {config.principal_message && (
            <div className="mt-6 p-5 rounded-xl bg-surface border border-slate-200">
              <p className="text-xs font-semibold uppercase text-slate-500 mb-1">Principal&apos;s Message</p>
              <p className="text-sm text-slate-700 italic leading-relaxed">&ldquo;{config.principal_message}&rdquo;</p>
            </div>
          )}
        </div>
        <div className="grid grid-cols-2 gap-4">
          <img src="/images/science-lab.jpg" alt="STEM laboratory" className="w-full h-56 object-cover rounded-xl border border-slate-200" />
          <img src="/images/school-library.jpg" alt="Campus library" className="w-full h-56 object-cover rounded-xl border border-slate-200 mt-6" />
        </div>
      </section>

      {/* Academics */}
      <section id="academics" className="bg-surface border-y border-slate-200 py-14">
        <div className="max-w-6xl mx-auto px-6">
          <h2 className="text-2xl font-semibold text-navy-900 mb-6">Academic Highlights</h2>
          <div className="grid sm:grid-cols-3 gap-5">
            {(config.academics_highlights || []).map((h: any, i: number) => (
              <div key={i} className="card p-5">
                <h3 className="text-sm font-semibold text-slate-900">{h.title}</h3>
                <p className="text-xs text-slate-600 mt-1.5">{h.desc}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Events & Announcements */}
      <section id="events" className="max-w-6xl mx-auto px-6 py-16 grid lg:grid-cols-2 gap-10">
        <div>
          <h2 className="text-xl font-semibold text-navy-900 mb-4">Upcoming Events</h2>
          <div className="space-y-3">
            {events.map((ev: any) => (
              <div key={ev.id} className="card p-4 flex items-start gap-3">
                <Calendar className="h-5 w-5 text-brand-600 shrink-0 mt-0.5" />
                <div>
                  <h3 className="text-sm font-semibold text-slate-900">{ev.title}</h3>
                  <p className="text-xs text-slate-500">{formatDate(ev.start_date)} · {ev.location}</p>
                </div>
              </div>
            ))}
          </div>
        </div>
        <div>
          <h2 className="text-xl font-semibold text-navy-900 mb-4">Public Announcements</h2>
          <div className="space-y-3">
            {announcements.map((a: any) => (
              <div key={a.id} className="card p-4">
                <h3 className="text-sm font-semibold text-slate-900">{a.title}</h3>
                <p className="text-xs text-slate-600 mt-1">{a.content}</p>
                <p className="text-[11px] text-slate-400 mt-1">{formatDate(a.created_at)}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Admissions Inquiry */}
      <section id="admissions" className="bg-surface border-t border-slate-200 py-16">
        <div className="max-w-4xl mx-auto px-6 grid md:grid-cols-2 gap-8 items-start">
          <div>
            <h2 className="text-2xl font-semibold text-navy-900">Admissions Inquiry</h2>
            <p className="text-sm text-slate-600 mt-2 leading-relaxed">{config.admissions_text}</p>
            <div id="contact" className="mt-6 space-y-2.5 text-xs text-slate-600">
              <p className="flex items-center gap-2"><MapPin className="h-4 w-4 text-brand-600" /> {school.address}, {school.city}, {school.state}</p>
              <p className="flex items-center gap-2"><Mail className="h-4 w-4 text-brand-600" /> {config.contact_email || school.email}</p>
              <p className="flex items-center gap-2"><Phone className="h-4 w-4 text-brand-600" /> {config.contact_phone || school.phone}</p>
            </div>
          </div>
          <div className="card p-6">
            {sent ? (
              <div className="text-center py-6 space-y-2">
                <CheckCircle2 className="h-8 w-8 text-emerald-600 mx-auto" />
                <h3 className="text-sm font-semibold text-slate-900">Inquiry Received</h3>
                <p className="text-xs text-slate-600">Our admissions office has logged your request cleanly.</p>
              </div>
            ) : (
              <form onSubmit={submitInquiry} className="space-y-3">
                <div><label className="label">Student Name *</label><input className="input" required value={form.student_name} onChange={(e) => setForm({ ...form, student_name: e.target.value })} /></div>
                <div><label className="label">Applying For Class *</label><input className="input" required value={form.applying_for_class} onChange={(e) => setForm({ ...form, applying_for_class: e.target.value })} /></div>
                <div><label className="label">Parent Name *</label><input className="input" required value={form.parent_name} onChange={(e) => setForm({ ...form, parent_name: e.target.value })} /></div>
                <div className="grid grid-cols-2 gap-3">
                  <div><label className="label">Email *</label><input className="input" type="email" required value={form.parent_email} onChange={(e) => setForm({ ...form, parent_email: e.target.value })} /></div>
                  <div><label className="label">Phone *</label><input className="input" required value={form.parent_phone} onChange={(e) => setForm({ ...form, parent_phone: e.target.value })} /></div>
                </div>
                <div><label className="label">Message</label><textarea className="input" rows={2} value={form.message} onChange={(e) => setForm({ ...form, message: e.target.value })} /></div>
                <button type="submit" className="btn-navy w-full">Submit Admission Inquiry</button>
              </form>
            )}
          </div>
        </div>
      </section>
    </div>
  );
}
